from abc import ABC, abstractmethod
from code_arch_analyzer.model.constants import LANGUAGE_EXTENSIONS

_QUERY_CACHE = {}


class BaseParser(ABC):
    """Base class for all language-specific static parsers.

    The base class owns the mutable parsing state, provides a few shared indexing
    helpers, and standardises how raw tree-sitter matches are translated into the
    graph model used by the rest of the application.
    """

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
        self._graph_edges = set()
        self._collected_nodes = []
        self._nodes_by_id = {}
        self._nodes_by_name = {}
        self._ts_id_to_graph_id = {}

    def analyze_file(self, path: str, code: str) -> dict | None:
        """Parse a single source file and return raw graph nodes and edges.

        A parser instance is reused across files in normal execution, therefore the
        method must fully reset the temporary state before analysing a new file.
        """
        if not self._language or not self._parser or not code:
            return None

        self._graph_nodes = []
        self._graph_edges = set()

        self._collected_nodes = []
        self._nodes_by_id = {}
        self._nodes_by_name = {}
        self._ts_id_to_graph_id = {}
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
        return {"nodes": final_nodes, "edges": list(self._graph_edges)}

    def _determine_language(self, path: str) -> str:
        ext = (
            "." + path.rsplit(".", maxsplit=1)[-1].lower() if "." in path else "unknown"
        )
        for lang, exts in LANGUAGE_EXTENSIONS.items():
            if ext in exts:
                return lang
        return "unknown"

    def _clean_final_nodes(self, node_language: str) -> list[dict]:
        """Remove raw tree-sitter references and attach a language tag."""
        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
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
    # CENTRAL NODE REGISTRATION
    # ==========================================
    def _register_node(self, node: dict):
        """Register a collected node in all temporary indexes.

        Child parsers should always call this helper instead of directly mutating
        the lookup tables. Keeping the registration logic central makes later ID
        rewrites and refactors much safer.
        """
        self._collected_nodes.append(node)

        node_id = node.get("id")
        if node_id:
            self._nodes_by_id[node_id] = node

        name = node.get("name")
        if name:
            self._nodes_by_name.setdefault(name, []).append(node)
            short_name = self._get_short_name(name)
            if short_name != name:
                self._nodes_by_name.setdefault(short_name, []).append(node)

        ts_node = node.get("ts_node")
        if ts_node:
            self._ts_id_to_graph_id[ts_node.id] = node_id

    def _rebuild_node_indexes(self):
        """Rebuild the internal node indexes after node IDs were rewritten.

        Some parsers, especially the C/C++ parser, update IDs after the initial
        node collection phase (for example to append overload arity information).
        Once an ID changes, every O(1) lookup table must be rebuilt, otherwise
        later parent/child and self/super resolution will silently use stale IDs.
        """
        self._nodes_by_id = {}
        self._nodes_by_name = {}
        self._ts_id_to_graph_id = {}

        for node in self._collected_nodes:
            node_id = node.get("id")
            if node_id:
                self._nodes_by_id[node_id] = node

            name = node.get("name")
            if name:
                self._nodes_by_name.setdefault(name, []).append(node)
                short_name = self._get_short_name(name)
                if short_name != name:
                    self._nodes_by_name.setdefault(short_name, []).append(node)

            ts_node = node.get("ts_node")
            if ts_node:
                self._ts_id_to_graph_id[ts_node.id] = node_id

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
        if filename in _QUERY_CACHE:
            return _QUERY_CACHE[filename]

        current_dir = self._file_system.dirname(__file__)
        query_path = self._file_system.join_path(
            current_dir, "..", "..", "resources", "queries", filename
        )

        query_content = self._file_system.read_file(query_path)
        if not query_content:
            print(f"[WARNING] Query file not found or empty: {filename}")
            raise ValueError(f"Query file not found or empty: {filename}")

        _QUERY_CACHE[filename] = query_content
        return query_content

    def _find_node_by_name_and_type(self, name: str, valid_types: tuple) -> str | None:
        for node in self._nodes_by_name.get(name, []):
            if node.get("type") in valid_types:
                return node["id"]
        return None

    def _find_target_by_name(self, name: str) -> str | None:
        target_id = self._find_node_by_name_and_type(
            name, ("function", "method", "class", "attribute")
        )
        if target_id:
            return target_id

        short_name = self._get_short_name(name)
        if short_name != name:
            return self._find_node_by_name_and_type(
                short_name, ("function", "method", "class", "attribute")
            )
        return None

    def _ensure_external_node(self, name: str, extra_nodes: list) -> str:
        ext_id = f"ext_item_{name}"
        if ext_id not in self._nodes_by_id and not any(
            n["id"] == ext_id for n in extra_nodes
        ):
            ext_node = {
                "id": ext_id,
                "name": name,
                "type": "extclass",
                "is_exported": False,
            }
            extra_nodes.append(ext_node)
            self._register_node(ext_node)
        return ext_id

    def _find_graph_parent(self, node: dict) -> dict | None:
        current = node.get("ts_node").parent if node.get("ts_node") else None
        while current:
            graph_id = self._ts_id_to_graph_id.get(current.id)
            if graph_id:
                return self._nodes_by_id[graph_id]
            current = current.parent
        return None

    def _find_enclosing_node_by_types(
        self, ts_node, valid_types: tuple, default_return=None
    ) -> str | None:
        current = ts_node.parent
        while current:
            graph_id = self._ts_id_to_graph_id.get(current.id)
            if graph_id:
                candidate = self._nodes_by_id[graph_id]
                if candidate.get("type") in valid_types:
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
        return expected_id in self._nodes_by_id

    def _add_unresolved_call(
        self,
        caller_id: str,
        target_name: str,
        receiver_name: str,
        arg_count: int | None = None,
        is_new: bool = False,
    ):
        target_id = None
        direct_resolution_allowed = (
            receiver_name is None and arg_count is None and not is_new
        )
        if direct_resolution_allowed:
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

        self._graph_edges.add((caller_id, target_id, "calls"))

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

        self._graph_edges.add((caller_id, target_id, "references"))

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

            if node_id not in self._nodes_by_id:
                new_module = {
                    "id": node_id,
                    "name": current_path,
                    "label": part,
                    "type": "module",
                    "is_exported": True,
                    "ts_node": None,
                }
                self._register_node(new_module)

            if parent_id:
                self._graph_edges.add((parent_id, node_id, "contains"))

            parent_id = node_id

        return parent_id

    def _get_short_name(self, name: str) -> str:
        """Return the display/base name from a potentially qualified backend name."""
        if not name:
            return name
        for sep in ("::", "."):
            if sep in name:
                return name.rsplit(sep, maxsplit=1)[-1]
        return name

    # ==========================================
    # METRICS CALCULATION
    # ==========================================
    def _calculate_cyclomatic_complexity(self, ts_node) -> int:
        """
        Kiszámolja a ciklomatikus komplexitást az AST bejárásával.
        Minden támogatott nyelv (Python, Java, C#, C++, JS/TS) Tree-sitter
        elágazási és iterációs csomópontjait ismeri.
        """
        if not ts_node:
            return 1

        # Kimerítő halmaz az összes támogatott nyelv Tree-sitter csomópontjaira
        branching_types = {
            # --- Feltételes elágazások ---
            "if_statement",
            "elif_clause",  # Python
            # --- Ciklusok ---
            "for_statement",
            "enhanced_for_statement",  # Java
            "foreach_statement",  # C#
            "for_in_statement",  # JS/TS
            "for_of_statement",  # JS/TS
            "while_statement",
            "do_statement",  # C/C++, Java, C#, JS/TS
            # --- Switch és Match esetek ---
            # Magát a switch-et nem számoljuk, csak a case-eket, mert azok az utak!
            "case_statement",  # C/C++, Java, JS/TS
            "switch_case",  # JS/TS
            "case_clause",  # Python (match/case)
            "switch_expression_arm",  # C# (új típusú switch)
            "case_switch_label",  # C#
            # --- Kivételkezelés ---
            "catch_clause",  # Java, C++, C#, JS/TS
            "except_clause",  # Python
            # --- Ternary / Feltételes kifejezések ---
            "conditional_expression",  # C/C++, C#, JS/TS
            "ternary_expression",  # Java
            # --- Logikai operátorok és rövidzárak (Short-circuiting) ---
            "&&",
            "||",
            "and",
            "or",
            "??",  # Null-coalescing (C#, JS/TS)
            "and_pattern",
            "or_pattern",  # Python 3.10+ és C# pattern matching
        }

        cc = 1
        stack = [ts_node]

        while stack:
            current = stack.pop()

            # 1. Közvetlen típus egyezés (pl. if_statement, for_statement)
            if current.type in branching_types:
                cc += 1

            # 2. Bináris / logikai kifejezések vizsgálata (ahol az operátor a lényeg)
            elif current.type in (
                "binary_expression",
                "boolean_operator",
                "coalescing_expression",
            ):
                # Próbáljuk kinyerni az operátort dedikált mezőként
                operator_node = current.child_by_field_name("operator")
                if operator_node and operator_node.type in branching_types:
                    cc += 1
                else:
                    # Néhány Tree-sitter grammar (pl. C/C++, régebbi JS) név nélküli
                    # (anonymous) tokenként tárolja magát az operátort, pl: "&&"
                    for child in current.children:
                        if not child.is_named and child.type in branching_types:
                            cc += 1

            # Gyermekek verembe rakása a mélységi bejáráshoz (DFS)
            stack.extend(current.children)

        return cc
