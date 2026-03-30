import igraph as ig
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
        "unknown",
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
        self._graph = ig.Graph(directed=True)
        self._node_indices: Dict[str, int] = {}

    def get_igraph(self) -> ig.Graph:
        return self._graph

    def _rebuild_indices(self):
        self._node_indices.clear()
        for v in self._graph.vs:
            self._node_indices[v["id"]] = v.index

    def add_node(self, node_id: str, node_type: str, **kwargs) -> None:
        if node_type not in self.VALID_NODE_TYPES:
            print(
                f"[FIGYELMEZTETÉS] Érvénytelen csúcstípus: {node_type} (Node ID: {node_id})"
            )

        if node_id not in self._node_indices:
            v_idx = self._graph.vcount()
            self._graph.add_vertices(1)
            self._node_indices[node_id] = v_idx

            self._graph.vs[v_idx]["name"] = kwargs.get("name", node_id)
            self._graph.vs[v_idx]["id"] = node_id
            self._graph.vs[v_idx]["type"] = node_type

            for k, v in kwargs.items():
                self._graph.vs[v_idx][k] = v
        else:
            v_idx = self._node_indices[node_id]
            self._graph.vs[v_idx]["type"] = node_type
            for k, v in kwargs.items():
                self._graph.vs[v_idx][k] = v

    def add_edge(self, src: str, trg: str, label: str, weight: int = 1) -> None:
        if label not in self.VALID_EDGE_TYPES:
            print(f"[FIGYELMEZTETÉS] Érvénytelen éltípus: {label} ({src} -> {trg})")

        if src not in self._node_indices:
            self.add_node(src, "unknown", name=src, is_exported=False)
        if trg not in self._node_indices:
            self.add_node(trg, "unknown", name=trg, is_exported=False)

        src_idx = self._node_indices[src]
        trg_idx = self._node_indices[trg]

        out_edges = self._graph.incident(src_idx, mode="out")
        existing_eid = None
        for eid in out_edges:
            edge = self._graph.es[eid]
            if edge.target == trg_idx and edge["label"] == label:
                existing_eid = eid
                break

        if existing_eid is not None:
            if label in (
                "calls",
                "references",
                "internal_api_call",
                "interop_call",
                "message_exchange",
            ):
                self._graph.es[existing_eid]["weight"] += weight
        else:
            self._graph.add_edges([(src_idx, trg_idx)])
            new_eid = self._graph.ecount() - 1
            self._graph.es[new_eid]["label"] = label
            self._graph.es[new_eid]["weight"] = weight

    def get_nodes(self) -> List[Dict[str, Any]]:
        return [v.attributes() for v in self._graph.vs]

    def set_nodes(self, nodes_list: List[Dict[str, Any]]) -> None:
        old_edges = self.get_edges()

        self._graph.clear()
        self._node_indices.clear()

        for n in nodes_list:
            kwargs = {k: v for k, v in n.items() if k not in ("id", "type")}
            self.add_node(n["id"], n.get("type", "unknown"), **kwargs)

        for src, trg, label, weight in old_edges:
            self.add_edge(src, trg, label, weight)

    def get_edges(self) -> List[Tuple[str, str, str, int]]:
        return [
            (
                self._graph.vs[e.source]["id"],
                self._graph.vs[e.target]["id"],
                e["label"],
                e["weight"],
            )
            for e in self._graph.es
        ]

    def set_edges(self, new_edges: List[Tuple[str, str, str, int]]) -> None:
        if self._graph.ecount() > 0:
            self._graph.delete_edges(range(self._graph.ecount()))

        for src, trg, label, weight in new_edges:
            self.add_edge(src, trg, label, weight)

        unresolved = [
            v.index
            for v in self._graph.vs
            if v["id"].startswith("UNRESOLVED_")
            or (v["type"] == "unknown" and self._graph.degree(v.index) == 0)
        ]
        if unresolved:
            self._graph.delete_vertices(unresolved)
            self._rebuild_indices()

    def build_graph(self) -> Dict[str, List[Dict[str, Any]]]:
        elements = []
        import_node_indices = {v.index for v in self._graph.vs if v["type"] == "import"}

        for v in self._graph.vs:
            if v.index not in import_node_indices and not v["id"].startswith(
                "UNRESOLVED_"
            ):
                data = {k: val for k, val in v.attributes().items() if val is not None}
                if "label" not in data:
                    data["label"] = data.get("name", str(data.get("id")))
                elements.append({"data": data})

        for i, e in enumerate(self._graph.es):
            if (
                e.source not in import_node_indices
                and e.target not in import_node_indices
            ):
                elements.append(
                    {
                        "data": {
                            "id": f"e{i}",
                            "source": self._graph.vs[e.source]["id"],
                            "target": self._graph.vs[e.target]["id"],
                            "label": e["label"],
                            "weight": e["weight"],
                        }
                    }
                )

        return {"elements": elements}
