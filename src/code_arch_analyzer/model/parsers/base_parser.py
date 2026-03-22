from abc import ABC, abstractmethod


class BaseParser(ABC):
    def __init__(self):
        self._language = None
        self._parser = None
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

    @abstractmethod
    def _extract_data(self, tree):
        pass
    
    def post_process(self, graph_builder):
        pass