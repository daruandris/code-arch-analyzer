import igraph as ig
from typing import Dict, List, Tuple, Any
from code_arch_analyzer.model.constants import (
    VALID_EDGE_TYPES,
    VALID_NODE_TYPES,
    WEIGHTED_EDGE_TYPES,
)


class GraphBuilder:
    # ==========================================
    # INIT & INTERNAL UTILS
    # ==========================================

    def __init__(self):
        self._graph = ig.Graph(directed=True)
        self._node_indices: Dict[str, int] = {}

    def get_igraph(self) -> ig.Graph:
        return self._graph

    def _rebuild_indices(self) -> None:
        """Rebuilds the internal mapping from node ID to igraph vertex index."""
        self._node_indices.clear()
        for v in self._graph.vs:
            self._node_indices[v["id"]] = v.index

    def _cleanup_unresolved_vertices(self) -> None:
        """Removes vertices that are strictly placeholders or isolated unknowns."""
        unresolved = [
            v.index
            for v in self._graph.vs
            if v["id"].startswith("UNRESOLVED_")
            or (v["type"] == "unknown" and self._graph.degree(v.index) == 0)
        ]
        if unresolved:
            self._graph.delete_vertices(unresolved)
            self._rebuild_indices()

    # ==========================================
    # NODE MANAGEMENT
    # ==========================================

    def add_node(self, node_id: str, node_type: str, **kwargs) -> None:
        if node_type not in VALID_NODE_TYPES:
            print(f"[WARNING] Invalid node type: {node_type} (Node ID: {node_id})")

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

    def update_node(self, node_id: str, **kwargs) -> None:
        if node_id not in self._node_indices:
            raise ValueError(f"Failed to update node, node not found: {node_id}")

        v_idx = self._node_indices[node_id]
        for k, v in kwargs.items():
            self._graph.vs[v_idx][k] = v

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

    def iter_nodes(self):
        for v in self._graph.vs:
            yield v.attributes()

    # ==========================================
    # EDGE MANAGEMENT
    # ==========================================

    def add_edge(self, src: str, trg: str, label: str, weight: int = 1) -> None:
        if label not in VALID_EDGE_TYPES:
            print(f"[WARNING] Invalid edge type: {label} ({src} -> {trg})")
            raise ValueError(f"Invalid edge type: {label} ({src} -> {trg})")

        if src not in self._node_indices:
            self.add_node(src, "unknown", name=src, is_exported=False)
        if trg not in self._node_indices:
            self.add_node(trg, "unknown", name=trg, is_exported=False)

        src_idx = self._node_indices[src]
        trg_idx = self._node_indices[trg]

        out_edges = self._graph.incident(src_idx, mode="out")

        existing_eid = next(
            (
                eid
                for eid in out_edges
                if self._graph.es[eid].target == trg_idx
                and self._graph.es[eid]["label"] == label
            ),
            None,
        )

        if existing_eid is not None:
            if label in WEIGHTED_EDGE_TYPES:
                self._graph.es[existing_eid]["weight"] += weight
        else:
            self._graph.add_edges([(src_idx, trg_idx)])
            new_eid = self._graph.ecount() - 1
            self._graph.es[new_eid]["label"] = label
            self._graph.es[new_eid]["weight"] = weight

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

        self._cleanup_unresolved_vertices()

    def apply_edge_changes(self, edges_to_delete: list, edges_to_add: list) -> None:
        eids_to_delete = []
        for src, trg, label in edges_to_delete:
            if src in self._node_indices and trg in self._node_indices:
                src_idx = self._node_indices[src]
                trg_idx = self._node_indices[trg]

                out_edges = self._graph.incident(src_idx, mode="out")
                for eid in out_edges:
                    edge = self._graph.es[eid]
                    if edge.target == trg_idx and edge["label"] == label:
                        eids_to_delete.append(eid)
                        break

        if eids_to_delete:
            self._graph.delete_edges(eids_to_delete)

        for src, trg, label, weight in edges_to_add:
            self.add_edge(src, trg, label, weight)

        self._cleanup_unresolved_vertices()

    def iter_edges(self):
        for e in self._graph.es:
            yield (
                self._graph.vs[e.source]["id"],
                self._graph.vs[e.target]["id"],
                e["label"],
                e["weight"],
            )

    # ==========================================
    # GRAPH EXPORT & STREAMING
    # ==========================================

    def build_graph(self) -> Dict[str, List[Dict[str, Any]]]:
        """Returns the full graph in a Cytoscape.js compatible JSON format."""
        elements = []
        import_node_indices = {v.index for v in self._graph.vs if v["type"] == "import"}

        for v in self._graph.vs:
            if v.index not in import_node_indices and not v["id"].startswith(
                "UNRESOLVED_"
            ):
                data = {k: val for k, val in v.attributes().items() if val is not None}
                data.setdefault("label", data.get("name", str(data.get("id"))))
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

    def build_graph_stream(self, batch_size: int = 2000):
        """Yields graph elements in batches to prevent memory spikes in large projects."""
        import_node_indices = {v.index for v in self._graph.vs if v["type"] == "import"}
        batch = []

        # Stream nodes
        for v in self._graph.vs:
            if v.index not in import_node_indices and not v["id"].startswith(
                "UNRESOLVED_"
            ):
                data = {k: val for k, val in v.attributes().items() if val is not None}
                data.setdefault("label", data.get("name", str(data.get("id"))))
                batch.append({"data": data})

                if len(batch) >= batch_size:
                    yield {"elements": batch}
                    batch = []

        # Stream edges
        for i, e in enumerate(self._graph.es):
            if (
                e.source not in import_node_indices
                and e.target not in import_node_indices
            ):
                batch.append(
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

                if len(batch) >= batch_size:
                    yield {"elements": batch}
                    batch = []

        # Yield remaining elements
        if batch:
            yield {"elements": batch}

    # ==========================================
    # GRAPH TRANSFORMATIONS
    # ==========================================

    def collapse_passthrough_modules(self) -> None:
        """
        Iteratively finds and merges 'passthrough' modules.
        A passthrough module is one that contains exactly one other module and nothing else.
        It merges the parent into the child to simplify the structural graph.
        """
        while True:
            merged_something = False

            for v in self._graph.vs:
                if v.attributes().get("type") != "module":
                    continue

                out_edges = self._graph.incident(v, mode="out")
                contains_edges = [
                    e_idx
                    for e_idx in out_edges
                    if self._graph.es[e_idx]["label"] == "contains"
                ]

                # Merge if the module contains exactly one child element
                if len(contains_edges) == 1:
                    child_idx = self._graph.es[contains_edges[0]].target
                    child = self._graph.vs[child_idx]

                    if child.attributes().get("type") == "module":
                        self._merge_passthrough_module(parent_node=v, child_node=child)
                        merged_something = True
                        break  # Break out of loop to restart with fresh graph indices

            if not merged_something:
                break

    def _merge_passthrough_module(
        self, parent_node: ig.Vertex, child_node: ig.Vertex
    ) -> None:
        """Handles the rewiring and naming logic for merging a passthrough module."""
        parent_attrs = parent_node.attributes()
        child_attrs = child_node.attributes()

        parent_name = parent_attrs.get("name") or ""
        child_name = child_attrs.get("name") or ""
        child_node["name"] = f"{parent_name}/{child_name}"

        parent_label = parent_attrs.get("label") or parent_name
        child_label = child_attrs.get("label") or child_name
        child_node["label"] = f"{parent_label}/{child_label}"

        # Rewire incoming edges to point to the child
        for e_idx in self._graph.incident(parent_node, mode="in"):
            edge = self._graph.es[e_idx]
            self._graph.add_edge(edge.source, child_node.index, **edge.attributes())

        # Rewire outgoing edges to originate from the child (ignoring the inner edge)
        for e_idx in self._graph.incident(parent_node, mode="out"):
            edge = self._graph.es[e_idx]
            if edge.target != child_node.index:
                self._graph.add_edge(child_node.index, edge.target, **edge.attributes())

        self._graph.delete_vertices(parent_node.index)
        self._rebuild_indices()
