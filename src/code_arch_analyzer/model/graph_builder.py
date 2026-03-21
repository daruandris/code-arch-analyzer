class GraphBuilder:
    def __init__(self):
        # Dictionary-k a duplikációk kiszűrésére és az élsúlyok (ω) gyors számolására
        self._nodes = {}
        self._edges = {}  # formátum: {(src, trg, label): weight}

    def add_node(self, node_id: str, node_type: str, **kwargs):
        if node_id not in self._nodes:
            node = {"id": node_id, "type": node_type}
            node.update(kwargs)
            self._nodes[node_id] = node

    def add_edge(self, src: str, trg: str, label: str, weight: int = 1):
        edge_key = (src, trg, label)
        if edge_key not in self._edges:
            self._edges[edge_key] = weight
        else:
            # Csak a calls és references esetén növeljük az élsúlyt (ω) az elmélet alapján
            if label in ("calls", "references"):
                self._edges[edge_key] += weight

    def get_nodes(self):
        return list(self._nodes.values())

    def get_edges(self):
        # (src, trg, label, weight) listát adunk vissza a könnyű iteráláshoz
        return [(s, t, l, w) for (s, t, l), w in self._edges.items()]

    def set_edges(self, new_edges: list):
        self._edges = {}
        for s, t, l, w in new_edges:
            self.add_edge(s, t, l, w)

    def build_graph(self) -> dict:
        elements = []
        import_node_ids = {n_id for n_id, n in self._nodes.items() if n["type"] == "import"}

        for node_id, node in self._nodes.items():
            if node["type"] != "import":
                elements.append({
                    "data": {
                        "id": str(node["id"]),
                        "label": node.get("name") or str(node["id"]),
                        "type": node.get("type", "")
                    }
                })

        for i, ((source, target, label), weight) in enumerate(self._edges.items()):
            if source not in import_node_ids and target not in import_node_ids:
                elements.append({
                    "data": {
                        "id": f"e{i}",
                        "source": str(source),
                        "target": str(target),
                        "label": label,
                        "weight": weight
                    }
                })

        return {"elements": elements}