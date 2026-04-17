import igraph as ig
from typing import Dict, List, Tuple, Any
from code_arch_analyzer.model.constants import (
    VALID_EDGE_TYPES,
    VALID_NODE_TYPES,
    WEIGHTED_EDGE_TYPES,
)


class GraphBuilder:
    # ==========================================
    # INIT & INTERNAL BUFFERING
    # ==========================================

    def __init__(self):
        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._edges: Dict[Tuple[str, str, str], int] = {}
        self._igraph = None

    def get_igraph(self) -> ig.Graph:
        """
        Létrehozza az igraph objektumot bulk beszúrással.
        Ezt csak a legvégén hívja meg az Evaluator, így elkerüljük az I/O overheadet.
        """
        g = ig.Graph(directed=True)
        node_list = list(self._nodes.values())

        if not node_list:
            return g

        # 1. Bulk Vertex Insertion
        g.add_vertices(len(node_list))

        # 2. Bulk Attribute Assignment (villámgyors lista művelet az igraph-ban)
        all_keys = set()
        for n in node_list:
            all_keys.update(n.keys())

        for k in all_keys:
            g.vs[k] = [n.get(k, None) for n in node_list]

        # 3. Bulk Edge Insertion
        id_to_idx = {n["id"]: i for i, n in enumerate(node_list)}
        edge_tuples = []
        labels = []
        weights = []

        for (src, trg, label), weight in self._edges.items():
            if src in id_to_idx and trg in id_to_idx:
                edge_tuples.append((id_to_idx[src], id_to_idx[trg]))
                labels.append(label)
                weights.append(weight)

        if edge_tuples:
            g.add_edges(edge_tuples)
            g.es["label"] = labels
            g.es["weight"] = weights

        self._igraph = g
        return g

    def _cleanup_unresolved_vertices(self) -> None:
        """Eltávolítja az UNRESOLVED node-okat és az izolált unknown node-okat a memóriából."""
        degrees = {nid: 0 for nid in self._nodes}
        for src, trg, _ in self._edges:
            degrees[src] = degrees.get(src, 0) + 1
            degrees[trg] = degrees.get(trg, 0) + 1

        to_delete = set()
        for nid, node in self._nodes.items():
            if nid.startswith("UNRESOLVED_") or (
                node["type"] == "unknown" and degrees.get(nid, 0) == 0
            ):
                to_delete.add(nid)

        if not to_delete:
            return

        for nid in to_delete:
            del self._nodes[nid]

        self._edges = {
            (src, trg, label): weight
            for (src, trg, label), weight in self._edges.items()
            if src not in to_delete and trg not in to_delete
        }

    # ==========================================
    # NODE MANAGEMENT
    # ==========================================

    def add_node(self, node_id: str, node_type: str, **kwargs) -> None:
        if node_type not in VALID_NODE_TYPES:
            print(f"[WARNING] Invalid node type: {node_type} (Node ID: {node_id})")

        if node_id not in self._nodes:
            self._nodes[node_id] = {"id": node_id, "type": node_type, **kwargs}
            self._nodes[node_id].setdefault("name", node_id)
        else:
            self._nodes[node_id]["type"] = node_type
            self._nodes[node_id].update(kwargs)

    def update_node(self, node_id: str, **kwargs) -> None:
        if node_id not in self._nodes:
            raise ValueError(f"Failed to update node, node not found: {node_id}")
        self._nodes[node_id].update(kwargs)

    def get_nodes(self) -> List[Dict[str, Any]]:
        return list(self._nodes.values())

    def set_nodes(self, nodes_list: List[Dict[str, Any]]) -> None:
        self._nodes = {n["id"]: n.copy() for n in nodes_list}

    def iter_nodes(self):
        yield from self._nodes.values()

    # ==========================================
    # EDGE MANAGEMENT
    # ==========================================

    def add_edge(self, src: str, trg: str, label: str, weight: int = 1) -> None:
        if label not in VALID_EDGE_TYPES:
            print(f"[WARNING] Invalid edge type: {label} ({src} -> {trg})")
            raise ValueError(f"Invalid edge type: {label} ({src} -> {trg})")

        if src not in self._nodes:
            self.add_node(src, "unknown", name=src, is_exported=False)
        if trg not in self._nodes:
            self.add_node(trg, "unknown", name=trg, is_exported=False)

        key = (src, trg, label)
        if key in self._edges:
            if label in WEIGHTED_EDGE_TYPES:
                self._edges[key] += weight
        else:
            self._edges[key] = weight

    def get_edges(self) -> List[Tuple[str, str, str, int]]:
        return [
            (src, trg, label, weight)
            for (src, trg, label), weight in self._edges.items()
        ]

    def set_edges(self, new_edges: List[Tuple[str, str, str, int]]) -> None:
        self._edges = {
            (src, trg, label): weight for src, trg, label, weight in new_edges
        }
        self._cleanup_unresolved_vertices()

    def apply_edge_changes(self, edges_to_delete: list, edges_to_add: list) -> None:
        for src, trg, label in edges_to_delete:
            self._edges.pop((src, trg, label), None)

        for src, trg, label, weight in edges_to_add:
            self.add_edge(src, trg, label, weight)

        self._cleanup_unresolved_vertices()

    def iter_edges(self):
        for (src, trg, label), weight in self._edges.items():
            yield (src, trg, label, weight)

    # ==========================================
    # GRAPH EXPORT & STREAMING
    # ==========================================

    def build_graph(self) -> Dict[str, List[Dict[str, Any]]]:
        """Returns the full graph in a Cytoscape.js compatible JSON format."""
        elements = []
        for batch in self.build_graph_stream(batch_size=float("inf")):
            elements.extend(batch["elements"])
        return {"elements": elements}

    def build_graph_stream(self, batch_size: int = 2000):
        """Natív Python objektumok streamelése (Nincs igraph konverziós lassulás)"""
        import_node_ids = {
            nid for nid, node in self._nodes.items() if node.get("type") == "import"
        }
        batch = []

        # Stream nodes
        for nid, node in self._nodes.items():
            if nid not in import_node_ids and not nid.startswith("UNRESOLVED_"):
                data = {k: val for k, val in node.items() if val is not None}
                data.setdefault("label", data.get("name", str(nid)))
                batch.append({"data": data})

                if len(batch) >= batch_size:
                    yield {"elements": batch}
                    batch = []

        # Stream edges
        for i, ((src, trg, label), weight) in enumerate(self._edges.items()):
            if src not in import_node_ids and trg not in import_node_ids:
                batch.append(
                    {
                        "data": {
                            "id": f"e{i}",
                            "source": src,
                            "target": trg,
                            "label": label,
                            "weight": weight,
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

            # Cache the 'contains' relationships for quick lookup
            out_contains = {}
            in_contains = {}
            for src, trg, label in self._edges:
                if label == "contains":
                    out_contains.setdefault(src, []).append(trg)
                    in_contains[trg] = in_contains.get(trg, 0) + 1

            for nid, node in self._nodes.items():
                if node.get("type") != "module":
                    continue

                children = out_contains.get(nid, [])

                # Merge if the module contains exactly one child element
                if len(children) == 1:
                    child_id = children[0]
                    if in_contains.get(child_id, 0) > 1:
                        continue
                    child_node = self._nodes.get(child_id)

                    if child_node and child_node.get("type") == "module":
                        self._merge_passthrough_module(nid, child_id)
                        merged_something = True
                        break  # Break out to restart with fresh edges

            if not merged_something:
                break

    def _merge_passthrough_module(self, parent_id: str, child_id: str) -> None:
        parent_node = self._nodes[parent_id]
        child_node = self._nodes[child_id]

        parent_name = parent_node.get("name", "")
        child_name = child_node.get("name", "")
        child_node["name"] = f"{parent_name}/{child_name}"

        parent_label = parent_node.get("label", parent_name)
        child_label = child_node.get("label", child_name)
        child_node["label"] = f"{parent_label}/{child_label}"

        # Rewire edges efficiently using Python dict comprehension and logic
        new_edges = {}
        for (src, trg, label), weight in self._edges.items():
            if src == parent_id and trg == child_id and label == "contains":
                continue  # Drop the inner edge

            new_src = child_id if src == parent_id else src
            new_trg = child_id if trg == parent_id else trg

            key = (new_src, new_trg, label)
            if key in new_edges and label in WEIGHTED_EDGE_TYPES:
                new_edges[key] += weight
            else:
                new_edges[key] = weight

        self._edges = new_edges
        del self._nodes[parent_id]
