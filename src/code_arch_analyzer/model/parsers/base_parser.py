from abc import ABC, abstractmethod


class BaseParser(ABC):
    def __init__(self, file_system):
        self._file_system = file_system
        self._language = None
        self._parser = None
        self._query = None
        self._module_name = ""
        self._graph_nodes = []
        self._graph_edges = []
        self._collected_nodes = []

    def analyze_file(self, path: str, code: str) -> dict:
        if not self._language or not self._parser or not code:
            return None

        self._graph_nodes = []
        self._graph_edges = []
        self._collected_nodes = []
        self._module_name = path.replace("\\", "/")

        try:
            source_bytes = code.encode("utf-8")
        except Exception as e:
            print(f"Hiba a kódolásakor ({path}): {e}")
            return None

        tree = self._parser.parse(source_bytes)
        self._extract_data(tree)

        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
            if "ts_node" in node_copy:
                del node_copy["ts_node"]
            final_nodes.append(node_copy)

        return {"nodes": final_nodes, "edges": self._graph_edges}

    def _load_query(self, filename: str) -> str:
        current_dir = self._file_system.dirname(__file__)
        query_path = self._file_system.join_path(
            current_dir, "..", "..", "resources", "queries", filename
        )

        query_content = self._file_system.read_file(query_path)
        if not query_content:
            print(f"Figyelem: Nem található vagy üres a lekérdezés: {filename}")
        return query_content

    def _extract_data(self, tree):
        self._process_nodes(tree)
        self._custom_pre_edges(tree)
        self._build_edges()
        self._custom_post_edges(tree)
        self._process_calls(tree)
        self._process_references(tree)

    def _custom_pre_edges(self, tree):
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

    def _find_node_by_name_and_type(self, name: str, valid_types: tuple):
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in valid_types:
                return node["id"]
        return None

    def _find_target_by_name(self, name: str):
        return self._find_node_by_name_and_type(
            name, ("function", "method", "class", "attribute")
        )

    def _ensure_external_node(self, name: str, extra_nodes: list):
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

    def _find_graph_parent(self, node: dict):
        current = node.get("ts_node").parent if node.get("ts_node") else None
        while current:
            for candidate in self._collected_nodes:
                c_node = candidate.get("ts_node")
                if c_node and c_node.id == current.id:
                    return candidate
            current = current.parent
        return None

    def _find_enclosing_caller(self, ts_node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                c_node = candidate.get("ts_node")
                if (
                    c_node
                    and c_node.id == current.id
                    and candidate.get("type") in ("function", "method", "class")
                ):
                    return candidate["id"]
            current = current.parent
        return self._module_name

    def _find_enclosing_class(self, ts_node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                c_node = candidate.get("ts_node")
                if (
                    c_node
                    and c_node.id == current.id
                    and candidate.get("type") in ("class", "abstractclass", "interface")
                ):
                    return candidate["id"]
            current = current.parent
        return None
