from abc import ABC, abstractmethod
from code_arch_analyzer.model.constants import LANGUAGE_EXTENSIONS


class BaseParser(ABC):
    # ==========================================
    # INIT & MAIN PIPELINE
    # ==========================================
    def __init__(self, file_system):
        self._file_system = file_system
        self._language = None
        self._parser = None
        self._query = None
        self._module_name = ""
        self._graph_nodes = []
        self._graph_edges = []
        self._collected_nodes = []

    def analyze_file(self, path: str, code: str) -> dict | None:
        """Main entry point to parse a file and extract its architectural elements."""
        if not self._language or not self._parser or not code:
            return None

        self._graph_nodes = []
        self._graph_edges = []
        self._collected_nodes = []
        self._module_name = path.replace("\\", "/")

        try:
            source_bytes = code.encode("utf-8")
        except Exception as e:
            print(f"Error encoding code for file ({path}): {e}")
            raise RuntimeError(f"Error encoding code for file ({path}): {e}") from e

        tree = self._parser.parse(source_bytes)
        self._extract_data(tree)

        node_language = self._determine_language(path)
        final_nodes = self._clean_final_nodes(node_language)

        return {"nodes": final_nodes, "edges": self._graph_edges}

    def _determine_language(self, path: str) -> str:
        ext = (
            "." + path.rsplit(".", maxsplit=1)[-1].lower() if "." in path else "unknown"
        )
        for lang, exts in LANGUAGE_EXTENSIONS.items():
            if ext in exts:
                return lang
        return "unknown"

    def _clean_final_nodes(self, node_language: str) -> list[dict]:
        """Removes the raw tree-sitter node references and applies language tags."""
        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
            # Elegantly remove the ts_node if it exists without throwing KeyError
            node_copy.pop("ts_node", None)
            node_copy["language"] = node_language
            final_nodes.append(node_copy)
        return final_nodes

    def _extract_data(self, tree):
        self._process_nodes(tree)
        self._custom_pre_edges()
        self._build_edges()
        self._custom_post_edges(tree)
        self._process_calls(tree)
        self._process_references(tree)

    # ==========================================
    # ABSTRACT DEFINITIONS & HOOKS
    # ==========================================
    def _custom_pre_edges(self):
        pass

    def _custom_post_edges(self, tree):
        pass

    @abstractmethod
    def _process_nodes(self, tree):
        pass

    @abstractmethod
    def _build_edges(self):
        pass

    @abstractmethod
    def _process_calls(self, tree):
        pass

    @abstractmethod
    def _process_references(self, tree):
        pass

    def post_process(self, graph_builder):
        pass

    # ==========================================
    # HELPER METHODS
    # ==========================================
    def _load_query(self, filename: str) -> str:
        current_dir = self._file_system.dirname(__file__)
        query_path = self._file_system.join_path(
            current_dir, "..", "..", "resources", "queries", filename
        )

        query_content = self._file_system.read_file(query_path)
        if not query_content:
            print(f"[WARNING] Query file not found or empty: {filename}")
            raise ValueError(f"Query file not found or empty: {filename}")
        return query_content

    def _find_node_by_name_and_type(self, name: str, valid_types: tuple) -> str | None:
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in valid_types:
                return node["id"]
        return None

    def _find_target_by_name(self, name: str) -> str | None:
        return self._find_node_by_name_and_type(
            name, ("function", "method", "class", "attribute")
        )

    def _ensure_external_node(self, name: str, extra_nodes: list) -> str:
        ext_id = f"ext_item_{name}"
        exists = any(n["id"] == ext_id for n in self._graph_nodes) or any(
            n["id"] == ext_id for n in extra_nodes
        )
        if not exists:
            extra_nodes.append(
                {
                    "id": ext_id,
                    "name": name,
                    "type": "extclass",
                    "is_exported": False,
                }
            )
        return ext_id

    def _find_graph_parent(self, node: dict) -> dict | None:
        current = node.get("ts_node").parent if node.get("ts_node") else None
        while current:
            for candidate in self._collected_nodes:
                c_node = candidate.get("ts_node")
                if c_node and c_node.id == current.id:
                    return candidate
            current = current.parent
        return None

    def _find_enclosing_node_by_types(
        self, ts_node, valid_types: tuple, default_return=None
    ) -> str | None:
        """Generic method to walk up the AST and find the first matching node type."""
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                c_node = candidate.get("ts_node")
                if (
                    c_node
                    and c_node.id == current.id
                    and candidate.get("type") in valid_types
                ):
                    return candidate["id"]
            current = current.parent
        return default_return

    def _find_enclosing_caller(self, ts_node) -> str:
        return self._find_enclosing_node_by_types(
            ts_node, ("function", "method", "class"), default_return=self._module_name
        )

    def _find_enclosing_class(self, ts_node) -> str | None:
        return self._find_enclosing_node_by_types(
            ts_node, ("class", "abstractclass", "interface")
        )

    def _is_known_attribute(self, class_id: str, attr_name: str) -> bool:
        expected_id = f"{class_id}@attribute_{attr_name}"
        return any(n.get("id") == expected_id for n in self._collected_nodes)

    def _add_unresolved_call(
        self,
        caller_id: str,
        target_name: str,
        receiver_name: str,
        arg_count: int | None = None,
        is_new: bool = False,
    ):
        target_id = self._find_target_by_name(target_name)

        if not target_id:
            self_keywords = ("this", "self")
            super_keywords = ("super", "base")
            arg_str = str(arg_count) if arg_count is not None else "UNKNOWN"

            if is_new:
                target_id = f"UNRESOLVED_METHOD:<init>:{target_name}:{arg_str}"
            elif receiver_name in super_keywords:
                target_id = f"UNRESOLVED_SUPER:{target_name}:{caller_id}:{arg_str}"
            elif receiver_name in self_keywords:
                target_id = f"UNRESOLVED_THIS:{target_name}:{caller_id}:{arg_str}"
            elif receiver_name:
                target_id = f"UNRESOLVED_METHOD:{target_name}:{receiver_name}:{arg_str}"
            else:
                target_id = f"UNRESOLVED_FUNC:{target_name}:UNKNOWN:{arg_str}"

        self._graph_edges.append((caller_id, target_id, "calls"))

    def _add_unresolved_reference(
        self, caller_id: str, class_id: str, target_name: str, receiver_name: str
    ):
        self_keywords = ("this", "self")
        is_local = class_id and self._is_known_attribute(class_id, target_name)

        if receiver_name in self_keywords:
            target_id = (
                f"{class_id}@attribute_{target_name}"
                if is_local
                else f"UNRESOLVED_ATTR:{target_name}:{class_id}"
            )
        elif receiver_name:
            target_id = f"UNRESOLVED_ATTR:{target_name}:{receiver_name}"
        else:
            target_id = f"UNRESOLVED_ATTR:{target_name}:UNKNOWN"

        edge = (caller_id, target_id, "references")
        if edge not in self._graph_edges:
            self._graph_edges.append(edge)

    def _build_module_hierarchy(
        self,
        parts: list,
        separator: str,
        prefix: str = "",
        start_parent_id: str | None = None,
    ) -> str | None:
        if not parts:
            return start_parent_id

        parent_id = start_parent_id
        current_path = ""

        for part in parts:
            current_path = f"{current_path}{separator}{part}" if current_path else part
            node_id = f"{prefix}{current_path}"

            exists = any(n["id"] == node_id for n in self._collected_nodes)
            if not exists:
                self._collected_nodes.append(
                    {
                        "id": node_id,
                        "name": current_path,
                        "label": part,
                        "type": "module",
                        "is_exported": True,
                        "ts_node": None,
                    }
                )

            if parent_id:
                edge = (parent_id, node_id, "contains")
                if edge not in self._graph_edges:
                    self._graph_edges.append(edge)

            parent_id = node_id

        return parent_id
