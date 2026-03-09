class GraphBuilder:
    def __init__(self):
        self._nodes = []
        self._edges = []

    def add_node(self, node_id: str, node_type: str, **kwargs):
        node = {"id": node_id, "type": node_type}
        node.update(kwargs)
        self._nodes.append(node)

    def add_edge(self, src: str, trg: str, label: str):
        edge = (src, trg, label)
        if edge not in self._edges:
            self._edges.append(edge)

    def get_nodes(self):
        return self._nodes

    def get_edges(self):
        return self._edges

    def set_edges(self, new_edges: list):
        self._edges = new_edges

    def build_graph(self) -> dict:
        elements = []
        import_node_ids = {n["id"] for n in self._nodes if n["type"] == "import"}

        for node in self._nodes:
            if node["type"] != "import":
                elements.append(
                    {
                        "data": {
                            "id": str(node["id"]),
                            "label": node.get("name", str(node["id"])),
                            "type": node.get("type", ""),
                        }
                    }
                )

        for i, (source, target, label) in enumerate(self._edges):
            if source not in import_node_ids and target not in import_node_ids:
                elements.append(
                    {
                        "data": {
                            "id": f"e{i}",
                            "source": str(source),
                            "target": str(target),
                            "label": label,
                        }
                    }
                )

        return {"elements": elements}
