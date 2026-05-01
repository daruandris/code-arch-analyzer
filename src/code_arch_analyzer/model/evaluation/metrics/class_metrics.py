from collections import deque
import igraph as ig
from code_arch_analyzer.model.evaluation.graph_utils import is_data_class
from code_arch_analyzer.model.evaluation.metrics.base_metric import (
    NodeMetric,
    NodeMetricWithAttributes,
)


class NOMMetric(NodeMetric):
    #number of methods
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        count = sum(
            1
            for child_id in self.graph_index.contains_children[id]
            if self.graph_index.vertex_types[child_id] == "method"
        )
        return float(count)

#number of childrens
class NOCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        return float(len(
            self.graph_index.in_edge_ids_by_label[vertex_id].get("inherits", [])))

#depth of inheritance tree
class DITMetric(NodeMetric):
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        max_depth = 0
        queue = deque([(id, 0)])
        visited = {id}

        while queue:
            node, depth = queue.popleft()
            max_depth = max(max_depth, depth)

            for e_id in self.graph_index.out_edge_ids_by_label[node].get(
                "inherits", []
            ):
                parentid = self.graph.es[e_id].target
                if parentid not in visited:
                    visited.add(parentid)
                    queue.append((parentid, depth + 1))

        return float(max_depth)


class CBOMetric(NodeMetric):
    #measuers coupling between classes
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        coupled_classes: set[int] = set()

        for c in {id, *self.graph_index.contains_children[id]}:
            for eid in self.graph_index.all_edge_ids[c]:
                edge = self.graph.es[eid]
                if edge.attributes().get("label") in [
                    "contains",
                    "inherits",
                    "implements",
                ]:
                    continue
                
                # if the other node is in another class ->coupling
                other_id = edge.target if edge.source == c else edge.source
                other_class_id = self._get_class_of(other_id)
                if other_class_id is not None and other_class_id != id:
                    coupled_classes.add(other_class_id)

        return float(len(coupled_classes))

    def _get_class_of(self, id: int) -> int | None:
        class_id = self.graph_index.get_enclosing_class(id)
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
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        methods: set[int] = {
            child_id
            for child_id in self.graph_index.contains_children[id]
            if self.graph_index.vertex_types[child_id] == "method"
        }

        #bfs for collecting inherited methods
        q = deque([id])
        visited = {id}
        while q:
            curr = q.popleft()
            for eid in self.graph_index.out_edge_ids_by_label[curr].get(
                "inherits", []
            ):
                parent_id = self.graph.es[eid].target
                if parent_id not in visited:
                    visited.add(parent_id)
                    q.append(parent_id)
                    for child in self.graph_index.contains_children[parent_id]:
                        if self.graph_index.vertex_types[child] == "method":
                            methods.add(child)

        #get all external functions,methods called by the methods
        rfc_set = set(methods)
        for m in methods:
            for e in self.graph_index.out_edge_ids_by_label[m].get(
                "calls", []
            ):
                target = self.graph.es[e].target
                if self.graph_index.vertex_types[target] in ["method", "function"]:
                    rfc_set.add(target)

        return float(len(rfc_set))


class LCOM4Metric(NodeMetricWithAttributes):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._pairs: set[tuple[int, int]] | None = None

    def get_pairs(self) -> None:
        pairs: set[tuple[int, int]] = set()
        for e in self.graph.es:
            if e.attributes().get("label") != "calls":
                continue
            src, tgt = e.source, e.target
            u, w = (src, tgt) if src <= tgt else (tgt, src)
            pairs.add((u, w))
        self._pairs = pairs

    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in ["class", "abstractclass"]:
            return None

        #only regulars
        methods = [
            c
            for c in self.graph_index.contains_children[id]
            if self.graph_index.vertex_types[c] == "method"
            and self.graph_index.is_regular_method(c)
        ]
        if not methods:
            return None

        attributes = self._get_all_attributes(id)
        #get the referenced attributes
        refs = {
            m_id: {
                self.graph.es[e].target
                for e in self.graph_index.out_edge_ids_by_label[m_id].get(
                    "references", []
                )
            }
            for m_id in methods
        }

        if self._pairs is None:
            self.get_pairs()

        #graph for methods
        lcom_graph = ig.Graph(directed=False)
        lcom_graph.add_vertices(len(methods))
        #to get the original graph id
        get_ids = {method_id: i for i, method_id in enumerate(methods)}

        # make edges for methods if they call each other or share attribute
        edges: list[tuple[int, int]] = []
        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]
                pair = (m1, m2) if m1 <= m2 else (m2, m1)
                connected = pair in self._pairs
                if not connected and refs[m1].intersection(
                    refs[m2]
                ).intersection(attributes):
                    connected = True
                if connected:
                    edges.append((get_ids[m1], get_ids[m2]))

        if edges:
            lcom_graph.add_edges(edges)

        return float(len(lcom_graph.connected_components()))


class TCCMetric(NodeMetricWithAttributes):
    def calculate(self, id: int) -> float | None:
        #only classes without dataclasses
        if self.graph_index.vertex_types[id] not in ["class", "abstractclass"] or is_data_class(self.graph, id):
            return None
        #only regular PUBLIC methods
        methods = [
            c
            for c in self.graph_index.contains_children[id]
            if self.graph_index.vertex_types[c] == "method"
            and self.graph_index.is_regular_method(c)
            and self.graph.vs[c].attributes().get("visibility", "public")
            == "public"
        ]

        attributes = self._get_all_attributes(id)
        n_m = len(methods)
        #maximum connections between methods
        max = (n_m * (n_m - 1)) / 2.0
        if max <= 0:
            return None

        method_refs = {
            m: {
                self.graph.es[e].target
                for e in self.graph_index.out_edge_ids_by_label[m].get(
                    "references", []
                )
            }
            for m in methods
        }

        # count method pairs share attribute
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

        return float(e_share / max)


class ClassBCMetric(NodeMetric):
    #calculate betweenes centrality of a class
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self.all_bc: dict[int, float | None] | None = None

    def _get_class_of(self, node: int) -> int | None:
        cls = self.graph_index.get_enclosing_class(node)
        if cls is None:
            return None
        if self.graph_index.vertex_types[cls] in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return cls
        return None

    def _all_bc(self) -> None:
        self.all_bc = {}
        classes = self.graph_index.get_vertices_of_types(
            ("abstractclass", "class", "interface")
        )
        if len(classes) <= 2:
            self.all_bc = {c: None for c in classes}
            return
        
        # graph, only class-class depedencies, meaning calls, references, inheritance, implementation
        dep_graph = ig.Graph(directed=True)
        dep_graph.add_vertices(len(classes))
        class_to_id = {class_id: i for i, class_id in enumerate(classes)}
        weights: dict[tuple[int, int], float] = {}
        for edge in self.graph.es:
            if edge.attributes().get("label") not in {"calls", "references", "inherits", "implements"}:
                continue
            src = self._get_class_of(edge.source)
            targets = self._get_class_of(edge.target)
            if (
                src is not None
                and targets is not None
                and src != targets
            ):
                pair = (class_to_id[src], class_to_id[targets])
                weights[pair] = weights.get(pair, 0.0) + 1.0

        edges = list(weights.keys())
        weights = [1.0 / weight for weight in weights.values()]
        if edges:
            dep_graph.add_edges(edges)

        n = len(classes)
        if edges:
            bc_values = dep_graph.betweenness(weights=weights, directed=True)
            for i, classid in enumerate(classes):
                self.all_bc[classid] = float(bc_values[i]) / max(1.0, float((n - 1) * (n - 2)))
        else:
            for classid in classes:
                self.all_bc[classid] = 0.0

    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in [
            "class",
            "abstractclass",
            "interface",
        ]:
            return None

        if self.all_bc is None:
            self._all_bc()

        return self.all_bc.get(id, 0.0)
