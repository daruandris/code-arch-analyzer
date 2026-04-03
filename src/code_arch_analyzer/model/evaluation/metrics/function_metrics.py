from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric
from code_arch_analyzer.model.evaluation.config import PARAMS
import igraph as ig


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


class FOMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]

        if v["type"] not in ["function", "method"]:
            return None

        fo_count = 0
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "calls":
                target_v = self.graph.vs[e.target]
                if target_v["type"] in ["function", "method"] and is_regular_method(
                    target_v
                ):
                    fo_count += 1

        return float(fo_count)


class ClustCoefMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]

        if v["type"] not in ["function", "method"]:
            return None

        neighbors = set()
        for edge_id in self.graph.incident(vertex_id, mode="all"):
            e = self.graph.es[edge_id]
            if e["label"] == "calls":
                other_id = e.target if e.source == vertex_id else e.source
                other_v = self.graph.vs[other_id]
                if other_v["type"] in ["function", "method"] and is_regular_method(
                    other_v
                ):
                    neighbors.add(other_id)

        k_v = len(neighbors)
        # Ha nincs legalább 2 szomszéd, nem képezhető háromszög, így nem értelmezhető
        if k_v < 2:
            return None

        e_n = 0
        neighbors_list = list(neighbors)

        for i in range(len(neighbors_list)):
            for j in range(i + 1, len(neighbors_list)):
                u = neighbors_list[i]
                w = neighbors_list[j]

                edges_between = self.graph.es.select(_between=([u], [w]))
                if any(e["label"] == "calls" for e in edges_between):
                    e_n += 1

        cc_v = (2.0 * e_n) / (k_v * (k_v - 1))
        return float(cc_v)

class FunctionNRMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._nr_cache = None

    def _build_cache(self):
        self._nr_cache = {}
        # Csak a function és method csúcsok [cite: 174]
        funcs = [v.index for v in self.graph.vs if v["type"] in ["function", "method"]]
        if not funcs:
            return

        g_call = ig.Graph(directed=True)
        g_call.add_vertices(len(funcs))
        func_to_idx = {f: i for i, f in enumerate(funcs)}

        edges = []
        for e in self.graph.es.select(label="calls"):
            if e.source in func_to_idx and e.target in func_to_idx:
                edges.append((func_to_idx[e.source], func_to_idx[e.target]))
        
        g_call.add_edges(edges)
        
        # d=0.85 a standard csillapítási tényező (damping factor)
        pr_values = g_call.pagerank(damping=PARAMS.get("node_rank_damping", 0.85))
        
        for i, f in enumerate(funcs):
            self._nr_cache[f] = float(pr_values[i])

    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["function", "method"]:
            return None
        if self._nr_cache is None:
            self._build_cache()
        return self._nr_cache.get(vertex_id, 0.0)