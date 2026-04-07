import igraph as ig

from code_arch_analyzer.model.evaluation.config import PARAMS
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric


# ==========================================
# UTILITIES
# ==========================================


def is_regular_method(v: ig.Vertex) -> bool:
    """Checks if a method is a regular operational method (excludes getters, setters, constructors)."""
    name = str(v.attributes().get("name", "")).lower()
    if not name:
        return True

    short_name = name.split(":")[-1].split(".")[-1]
    if short_name.startswith(("get", "set")):
        return False

    return short_name not in {
        "__init__",
        "<init>",
        "new",
        "constructor",
        "clinit",
        "<clinit>",
    }


# ==========================================
# COMPLEXITY & COUPLING METRICS
# ==========================================


class FOMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in ("function", "method"):
            return None

        fo_count = 0
        for edge_id in self.graph_index.out_edge_ids_by_label[vertex_id].get(
            "calls", []
        ):
            target_id = self.graph.es[edge_id].target
            if self.graph_index.vertex_types[target_id] in (
                "function",
                "method",
            ) and self.graph_index.is_regular_method(target_id):
                fo_count += 1

        return float(fo_count)


class ClustCoefMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._call_pair_cache: set[tuple[int, int]] | None = None

    def _build_call_pair_cache(self) -> None:
        pairs: set[tuple[int, int]] = set()
        for edge in self.graph.es:
            if edge.attributes().get("label") != "calls":
                continue
            src, tgt = edge.source, edge.target
            u, w = (src, tgt) if src <= tgt else (tgt, src)
            pairs.add((u, w))
        self._call_pair_cache = pairs

    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in ("function", "method"):
            return None

        neighbors: set[int] = set()
        for edge_id in self.graph_index.all_edge_ids_by_label[vertex_id].get(
            "calls", []
        ):
            edge = self.graph.es[edge_id]
            other_id = edge.target if edge.source == vertex_id else edge.source
            if self.graph_index.vertex_types[other_id] in (
                "function",
                "method",
            ) and self.graph_index.is_regular_method(other_id):
                neighbors.add(other_id)

        k_v = len(neighbors)
        if k_v < 2:
            return None

        if self._call_pair_cache is None:
            self._build_call_pair_cache()

        e_n = 0
        neighbors_list = list(neighbors)
        for i in range(k_v):
            for j in range(i + 1, k_v):
                u = neighbors_list[i]
                w = neighbors_list[j]
                pair = (u, w) if u <= w else (w, u)
                if pair in self._call_pair_cache:
                    e_n += 1

        cc_v = (2.0 * e_n) / (k_v * (k_v - 1))
        return float(cc_v)


# ==========================================
# CENTRALITY METRICS
# ==========================================


class FunctionNRMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._nr_cache: dict[int, float] | None = None

    def _build_cache(self) -> None:
        funcs = self.graph_index.get_vertices_of_types(("function", "method"))
        if not funcs:
            self._nr_cache = {}
            return

        g_call = ig.Graph(directed=True)
        g_call.add_vertices(len(funcs))
        func_to_idx = {func_id: i for i, func_id in enumerate(funcs)}

        edges: list[tuple[int, int]] = []
        for func_id in funcs:
            for edge_id in self.graph_index.out_edge_ids_by_label[func_id].get(
                "calls", []
            ):
                target_id = self.graph.es[edge_id].target
                if target_id in func_to_idx:
                    edges.append((func_to_idx[func_id], func_to_idx[target_id]))

        if edges:
            g_call.add_edges(edges)

        damping = PARAMS.get("node_rank_damping", 0.85)
        pr_values = g_call.pagerank(damping=damping)
        self._nr_cache = {
            func_id: float(pr_values[i]) for i, func_id in enumerate(funcs)
        }

    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] not in ("function", "method"):
            return None

        if self._nr_cache is None:
            self._build_cache()

        return self._nr_cache.get(vertex_id, 0.0)
