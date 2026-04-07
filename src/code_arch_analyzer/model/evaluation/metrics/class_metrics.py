from collections import deque

import igraph as ig

from code_arch_analyzer.model.evaluation.metrics.base_metric import (
    NodeMetric,
    NodeMetricWithInheritance,
)


def is_regular_method(v: ig.Vertex) -> bool:
    name = str(v.attributes().get("name", "")).lower()
    if not name:
        return True

    short_name = name.split(":")[-1].split(".")[-1]
    if short_name.startswith("get") or short_name.startswith("set"):
        return False
    return short_name not in [
        "__init__",
        "<init>",
        "new",
        "constructor",
        "clinit",
        "<clinit>",
    ]


class NOMMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        method_count = sum(
            1
            for child_id in self.graph_index.contains_children[vertex_id]
            if self.graph_index.vertex_types[child_id] == "method"
        )
        return float(method_count)


class NOCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        child_count = len(
            self.graph_index.in_edge_ids_by_label[vertex_id].get("inherits", [])
        )
        return float(child_count)


class DITMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        max_depth = 0
        queue = deque([(vertex_id, 0)])
        visited = {vertex_id}

        while queue:
            curr_node, depth = queue.popleft()
            max_depth = max(max_depth, depth)

            for edge_id in self.graph_index.out_edge_ids_by_label[curr_node].get(
                "inherits", []
            ):
                parent_id = self.graph.es[edge_id].target
                if parent_id not in visited:
                    visited.add(parent_id)
                    queue.append((parent_id, depth + 1))

        return float(max_depth)


class CBOMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        sigma_c = {vertex_id, *self.graph_index.contains_children[vertex_id]}
        coupled_classes: set[int] = set()

        for node_id in sigma_c:
            for edge_id in self.graph_index.all_edge_ids[node_id]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") in [
                    "contains",
                    "inherits",
                    "implements",
                ]:
                    continue

                other_id = edge.target if edge.source == node_id else edge.source
                other_class_id = self._get_class_of(other_id)
                if other_class_id is not None and other_class_id != vertex_id:
                    coupled_classes.add(other_class_id)

        return float(len(coupled_classes))

    def _get_class_of(self, node_id: int) -> int | None:
        class_id = self.graph_index.get_enclosing_class(node_id)
        if class_id is None:
            return None
        if self.graph_index.vertex_types[class_id] in [
            "class",
            "abstractclass",
            "extclass",
            "interface",
        ]:
            return class_id
        return None


class RFCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        methods: set[int] = {
            child_id
            for child_id in self.graph_index.contains_children[vertex_id]
            if self.graph_index.vertex_types[child_id] == "method"
        }

        queue = deque([vertex_id])
        visited = {vertex_id}
        while queue:
            curr = queue.popleft()
            for edge_id in self.graph_index.out_edge_ids_by_label[curr].get(
                "inherits", []
            ):
                parent_id = self.graph.es[edge_id].target
                if parent_id not in visited:
                    visited.add(parent_id)
                    queue.append(parent_id)
                    for child_id in self.graph_index.contains_children[parent_id]:
                        if self.graph_index.vertex_types[child_id] == "method":
                            methods.add(child_id)

        rfc_set = set(methods)
        for method_id in methods:
            for edge_id in self.graph_index.out_edge_ids_by_label[method_id].get(
                "calls", []
            ):
                target_id = self.graph.es[edge_id].target
                if self.graph_index.vertex_types[target_id] in ["method", "function"]:
                    rfc_set.add(target_id)

        return float(len(rfc_set))


class LCOM4Metric(NodeMetricWithInheritance):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._undirected_call_pairs: set[tuple[int, int]] | None = None

    def _build_call_pair_cache(self) -> None:
        pairs: set[tuple[int, int]] = set()
        for edge in self.graph.es:
            if edge.attributes().get("label") != "calls":
                continue
            src, tgt = edge.source, edge.target
            u, w = (src, tgt) if src <= tgt else (tgt, src)
            pairs.add((u, w))
        self._undirected_call_pairs = pairs

    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in ["class", "abstractclass"]:
            return None

        methods = [
            child_id
            for child_id in self.graph_index.contains_children[vertex_id]
            if self.graph_index.vertex_types[child_id] == "method"
            and self.graph_index.is_regular_method(child_id)
        ]
        if not methods:
            return None

        attributes = self._get_all_attributes(vertex_id)
        method_refs = {
            method_id: {
                self.graph.es[edge_id].target
                for edge_id in self.graph_index.out_edge_ids_by_label[method_id].get(
                    "references", []
                )
            }
            for method_id in methods
        }

        if self._undirected_call_pairs is None:
            self._build_call_pair_cache()

        lcom_graph = ig.Graph(directed=False)
        lcom_graph.add_vertices(len(methods))
        method_to_idx = {method_id: i for i, method_id in enumerate(methods)}

        edges_to_add: list[tuple[int, int]] = []
        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]
                pair = (m1, m2) if m1 <= m2 else (m2, m1)
                connected = pair in self._undirected_call_pairs
                if not connected and method_refs[m1].intersection(
                    method_refs[m2]
                ).intersection(attributes):
                    connected = True
                if connected:
                    edges_to_add.append((method_to_idx[m1], method_to_idx[m2]))

        if edges_to_add:
            lcom_graph.add_edges(edges_to_add)

        return float(len(lcom_graph.connected_components()))


class TCCMetric(NodeMetricWithInheritance):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in ["class", "abstractclass"]:
            return None

        methods = [
            child_id
            for child_id in self.graph_index.contains_children[vertex_id]
            if self.graph_index.vertex_types[child_id] == "method"
            and self.graph_index.is_regular_method(child_id)
        ]

        attributes = self._get_all_attributes(vertex_id)
        n_m = len(methods)
        np = (n_m * (n_m - 1)) / 2.0
        if np <= 0:
            return 1.0

        method_refs = {
            method_id: {
                self.graph.es[edge_id].target
                for edge_id in self.graph_index.out_edge_ids_by_label[method_id].get(
                    "references", []
                )
            }
            for method_id in methods
        }

        e_share = 0
        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]
                if (
                    method_refs[m1]
                    .intersection(method_refs[m2])
                    .intersection(attributes)
                ):
                    e_share += 1

        return float(e_share / np)


class ClassBCMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache: dict[int, float | None] | None = None

    def _get_class_of(self, node_id: int) -> int | None:
        class_id = self.graph_index.get_enclosing_class(node_id)
        if class_id is None:
            return None
        if self.graph_index.vertex_types[class_id] in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return class_id
        return None

    def _build_cache(self) -> None:
        self._bc_cache = {}
        classes = self.graph_index.get_vertices_of_types(
            ("abstractclass", "class", "interface")
        )
        if len(classes) <= 2:
            self._bc_cache = {class_id: None for class_id in classes}
            return

        g_class_dep = ig.Graph(directed=True)
        g_class_dep.add_vertices(len(classes))
        class_to_idx = {class_id: i for i, class_id in enumerate(classes)}
        edge_weights: dict[tuple[int, int], float] = {}
        target_labels = {"calls", "references", "inherits", "implements"}

        for edge in self.graph.es:
            if edge.attributes().get("label") not in target_labels:
                continue
            src_class = self._get_class_of(edge.source)
            tgt_class = self._get_class_of(edge.target)
            if (
                src_class is not None
                and tgt_class is not None
                and src_class != tgt_class
            ):
                pair = (class_to_idx[src_class], class_to_idx[tgt_class])
                edge_weights[pair] = edge_weights.get(pair, 0.0) + 1.0

        edges = list(edge_weights.keys())
        weights = [1.0 / weight for weight in edge_weights.values()]
        if edges:
            g_class_dep.add_edges(edges)

        n = len(classes)
        norm_factor = max(1.0, float((n - 1) * (n - 2)))
        if edges:
            bc_values = g_class_dep.betweenness(weights=weights, directed=True)
            for i, class_id in enumerate(classes):
                self._bc_cache[class_id] = float(bc_values[i]) / norm_factor
        else:
            for class_id in classes:
                self._bc_cache[class_id] = 0.0

    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        if self._bc_cache is None:
            self._build_cache()

        return self._bc_cache.get(vertex_id, 0.0)
