from typing import Dict, List, Tuple, Any


class GraphBuilder:
    VALID_NODE_TYPES = {
        "module",
        "extmodule",
        "class",
        "abstractclass",
        "extclass",
        "interface",
        "function",
        "method",
        "attribute",
        "import",
    }

    VALID_EDGE_TYPES = {
        "contains",
        "imports",
        "implements",
        "inherits",
        "calls",
        "references",
        "internal_api_call",
        "interop_call",
        "process_spawn",
        "message_exchange",
    }

    def __init__(self):
        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._edges: Dict[Tuple[str, str, str], int] = {}

    def add_node(self, node_id: str, node_type: str, **kwargs) -> None:
        if node_type not in self.VALID_NODE_TYPES:
            print(
                f"[FIGYELMEZTETÉS] Érvénytelen csúcstípus: {node_type} (Node ID: {node_id})"
            )

        if node_id not in self._nodes:
            node = {"id": node_id, "type": node_type}
            node.update(kwargs)
            self._nodes[node_id] = node

    def add_edge(self, src: str, trg: str, label: str, weight: int = 1) -> None:
        if label not in self.VALID_EDGE_TYPES:
            print(f"[FIGYELMEZTETÉS] Érvénytelen éltípus: {label} ({src} -> {trg})")

        edge_key = (src, trg, label)
        if edge_key not in self._edges:
            self._edges[edge_key] = weight
        else:
            if label in (
                "calls",
                "references",
                "api_call",
                "rpc_call",
                "db_query",
                "message_publish",
            ):
                self._edges[edge_key] += weight

    def get_nodes(self) -> List[Dict[str, Any]]:
        return list(self._nodes.values())

    def set_nodes(self, nodes_list: List[Dict[str, Any]]) -> None:
        self._nodes = {n["id"]: n for n in nodes_list}

    def get_edges(self) -> List[Tuple[str, str, str, int]]:
        return [
            (src, trg, label, weight)
            for (src, trg, label), weight in self._edges.items()
        ]

    def set_edges(self, new_edges: List[Tuple[str, str, str, int]]) -> None:
        self._edges.clear()
        for src, trg, label, weight in new_edges:
            self.add_edge(src, trg, label, weight)

    def build_graph(self) -> Dict[str, List[Dict[str, Any]]]:
        elements = []

        import_node_ids = {
            n_id for n_id, n in self._nodes.items() if n["type"] == "import"
        }

        for node_id, node in self._nodes.items():
            if node["type"] != "import":
                elements.append(
                    {
                        "data": {
                            "id": str(node["id"]),
                            "label": node.get("label")
                            or node.get("name")
                            or str(node["id"]),
                            "type": node.get("type", ""),
                        }
                    }
                )

        for i, ((source, target, label), weight) in enumerate(self._edges.items()):
            if source not in import_node_ids and target not in import_node_ids:
                elements.append(
                    {
                        "data": {
                            "id": f"e{i}",
                            "source": str(source),
                            "target": str(target),
                            "label": label,
                            "weight": weight,
                        }
                    }
                )

        return {"elements": elements}
