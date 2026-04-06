from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric
from code_arch_analyzer.model.evaluation.config import PARAMS
import igraph as ig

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
        v = self.graph.vs[vertex_id]

        if v["type"] not in ("function", "method"):
            return None

        # Count outgoing 'calls' edges pointing to valid regular functions or methods
        fo_count = sum(
            1
            for edge_id in self.graph.incident(vertex_id, mode="out")
            if self.graph.es[edge_id]["label"] == "calls"
            and self.graph.vs[self.graph.es[edge_id].target]["type"]
            in ("function", "method")
            and is_regular_method(self.graph.vs[self.graph.es[edge_id].target])
        )

        return float(fo_count)


class ClustCoefMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]

        if v["type"] not in ("function", "method"):
            return None

        # 1. Collect unique neighbors connected via "calls"
        neighbors = set()
        for edge_id in self.graph.incident(vertex_id, mode="all"):
            e = self.graph.es[edge_id]
            if e["label"] == "calls":
                other_id = e.target if e.source == vertex_id else e.source
                other_v = self.graph.vs[other_id]
                if other_v["type"] in ("function", "method") and is_regular_method(
                    other_v
                ):
                    neighbors.add(other_id)

        k_v = len(neighbors)

        # If there are fewer than 2 neighbors, a triangle cannot be formed, so CC is undefined
        if k_v < 2:
            return None

        e_n = 0
        neighbors_list = list(neighbors)

        # 2. Count edges strictly between the neighbors
        for i in range(k_v):
            for j in range(i + 1, k_v):
                u = neighbors_list[i]
                w = neighbors_list[j]

                edges_between = self.graph.es.select(_between=([u], [w]))
                if any(e["label"] == "calls" for e in edges_between):
                    e_n += 1

        cc_v = (2.0 * e_n) / (k_v * (k_v - 1))
        return float(cc_v)


# ==========================================
# CENTRALITY METRICS
# ==========================================


class FunctionNRMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._nr_cache = None

    def _build_cache(self):
        # Extract only function and method vertices
        funcs = [v.index for v in self.graph.vs if v["type"] in ("function", "method")]
        if not funcs:
            self._nr_cache = {}
            return

        g_call = ig.Graph(directed=True)
        g_call.add_vertices(len(funcs))
        func_to_idx = {f: i for i, f in enumerate(funcs)}

        # Build the call subgraph for PageRank
        edges = [
            (func_to_idx[e.source], func_to_idx[e.target])
            for e in self.graph.es.select(label="calls")
            if e.source in func_to_idx and e.target in func_to_idx
        ]
        g_call.add_edges(edges)

        # Calculate PageRank with the configured damping factor (default 0.85)
        damping = PARAMS.get("node_rank_damping", 0.85)
        pr_values = g_call.pagerank(damping=damping)

        # Cache the results mapped to original vertex indices
        self._nr_cache = {f: float(pr_values[i]) for i, f in enumerate(funcs)}

    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]

        if v["type"] not in ("function", "method"):
            return None

        if self._nr_cache is None:
            self._build_cache()

        return self._nr_cache.get(vertex_id, 0.0)
