import igraph as ig

from code_arch_analyzer.model.evaluation.config import CONFIG
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric


class FOMetric(NodeMetric):
    #get the call number of a function
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in ("function", "method"):
            return None

        count = 0
        for e in self.graph_index.out_edge_ids_by_label[id].get(
            "calls", []
        ):
            target = self.graph.es[e].target
            if self.graph_index.vertex_types[target] in (
                "function",
                "method",
            ) and self.graph_index.is_regular_method(target):
                count += 1

        return float(count)


class ClustCoefMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self.pairs: set[tuple[int, int]] | None = None

    def get_all_pairs(self) -> None:
        pairs: set[tuple[int, int]] = set()
        for edge in self.graph.es:
            if edge.attributes().get("label") != "calls":
                continue
            src, tgt = edge.source, edge.target
            u, w = (src, tgt) if src <= tgt else (tgt, src)
            pairs.add((u, w))
        self.pairs = pairs

    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in ("function", "method"):
            return None

        #find all neighbours
        neighbors: set[int] = set()
        for edgeid in self.graph_index.all_edge_ids_by_label[id].get(
            "calls", []
        ):
            edge = self.graph.es[edgeid]
            other_id = edge.target if edge.source == id else edge.source
            if self.graph_index.vertex_types[other_id] in (
                "function",
                "method",
            ) and self.graph_index.is_regular_method(other_id):
                neighbors.add(other_id)

        count = len(neighbors)
        if count < 2:
            return None
        if self.pairs is None:
            self.get_all_pairs()

        # count how many pairs of the neighbors are connected
        e_n = 0
        neighbors_list = list(neighbors)
        for i in range(count):
            for j in range(i + 1, count):
                u = neighbors_list[i]
                w = neighbors_list[j]
                pair = (u, w) if u <= w else (w, u)
                if pair in self.pairs:
                    e_n += 1

        cc_v = (2.0 * e_n) / (count * (count - 1))
        return float(cc_v)


class FunctionNRMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._all_nr: dict[int, float] | None = None

    def _build_cache(self) -> None:
        edges: list[tuple[int, int]] = []
        functions = self.graph_index.get_vertices_of_types(("function", "method"))
        if not functions:
            self._all_nr = {}
            return

        callgraph = ig.Graph(directed=True)
        callgraph.add_vertices(len(functions))
        original_ids = {f: i for i, f in enumerate(functions)}

        
        for f in functions:
            for edge_id in self.graph_index.out_edge_ids_by_label[f].get(
                "calls", []
            ):
                target_id = self.graph.es[edge_id].target
                if target_id in original_ids:
                    edges.append((original_ids[f], original_ids[target_id]))

        if edges:
            callgraph.add_edges(edges)

        pr_values = callgraph.pagerank(damping=CONFIG["params"]["node_rank_damping"])
        self._all_nr = {
            func_id: float(pr_values[i]) for i, func_id in enumerate(functions)
        }

    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] not in ("function", "method"):
            return None

        if self._all_nr is None:
            self._build_cache()

        return self._all_nr.get(id, 0.0)
