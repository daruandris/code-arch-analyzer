import igraph as ig

from code_arch_analyzer.model.evaluation.config import PARAMS
from code_arch_analyzer.model.evaluation.graph_utils import get_module_category
from code_arch_analyzer.model.evaluation.metrics.base_metric import GlobalMetric


# ==========================================
# UTILITIES
# ==========================================


def _get_module_of_node(metric: GlobalMetric, node_id: int) -> int | None:
    return metric.graph_index.get_enclosing_module(node_id)


# ==========================================
# COMPLEXITY & COST METRICS
# ==========================================


class PCMetric(GlobalMetric):
    def calculate(self) -> float | None:
        modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        n = len(modules)
        if n <= 1:
            return None

        g_mod = ig.Graph(directed=True)
        g_mod.add_vertices(n)
        mod_to_idx = {module_id: i for i, module_id in enumerate(modules)}

        edges: set[tuple[int, int]] = set()
        for edge in self.graph.es:
            if edge.attributes().get("label") not in [
                "calls",
                "references",
                "inherits",
                "implements",
                "imports",
            ]:
                continue
            src_mod = _get_module_of_node(self, edge.source)
            tgt_mod = _get_module_of_node(self, edge.target)
            if src_mod in mod_to_idx and tgt_mod in mod_to_idx and src_mod != tgt_mod:
                edges.add((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        if edges:
            g_mod.add_edges(list(edges))

        reachable_counts = g_mod.neighborhood_size(
            vertices=g_mod.vs, order=n, mode="out"
        )
        total_reachable_pairs = sum(reachable_counts)
        max_possible_pairs = n * n
        raw_pc = total_reachable_pairs / float(max_possible_pairs)
        return raw_pc


class ClustCostMetric(GlobalMetric):
    def calculate(self) -> float | None:
        func_to_module, module_func_counts = self._map_functions_to_modules()
        v_func_internal = set(func_to_module.keys())
        n = len(v_func_internal)
        if n == 0:
            return None

        return self._calculate_clustering_cost(
            func_to_module, module_func_counts, v_func_internal, n
        )

    def _map_functions_to_modules(self) -> tuple[dict[int, int], dict[int, int]]:
        func_to_module: dict[int, int] = {}
        modules = list(self.graph_index.vertices_by_type.get("module", []))
        module_func_counts = {module_id: 0 for module_id in modules}

        for module_id in modules:
            for node_id in self.graph_index.get_module_nodes(module_id):
                if self.graph_index.vertex_types[node_id] in ("function", "method"):
                    func_to_module[node_id] = module_id
                    module_func_counts[module_id] += 1

        return func_to_module, module_func_counts

    def _calculate_clustering_cost(
        self,
        func_to_module: dict[int, int],
        module_func_counts: dict[int, int],
        v_func_internal: set[int],
        n: int,
    ) -> float:
        lam = PARAMS.get("lambda_cost", 2)
        clc = 0.0

        unique_calls = {
            (edge.source, edge.target)
            for edge in self.graph.es
            if edge.attributes().get("label") == "calls"
            and edge.source in v_func_internal
            and edge.target in v_func_internal
        }

        for src, tgt in unique_calls:
            mod_src = func_to_module[src]
            mod_tgt = func_to_module[tgt]
            if mod_src == mod_tgt:
                n_m = module_func_counts[mod_src]
                clc += n_m**lam
            else:
                clc += n**lam

        return float(clc)


# ==========================================
# MODULARITY & COHESION METRICS
# ==========================================


class MQMetric(GlobalMetric):
    def calculate(self) -> float | None:
        leaf_modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if self._is_leaf_module(module_id)
        ]
        if len(leaf_modules) <= 1:
            return None
        return float(
            sum(self._calculate_module_cf(module_id) for module_id in leaf_modules)
        )

    def _is_leaf_module(self, module_id: int) -> bool:
        valid_types = {
            "class",
            "abstractclass",
            "interface",
            "function",
            "method",
            "attribute",
        }
        return any(
            self.graph_index.vertex_types[child_id] in valid_types
            for child_id in self.graph_index.contains_children[module_id]
        )

    def _get_module_nodes(self, module_id: int) -> set[int]:
        return set(self.graph_index.get_module_nodes(module_id))

    def _calculate_module_cf(self, module_id: int) -> float:
        v_m = self._get_module_nodes(module_id)
        coh_m = 0
        coup_m = 0

        for node_id in v_m:
            for edge_id in self.graph_index.all_edge_ids[node_id]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") == "contains":
                    continue

                src = edge.source
                tgt = edge.target
                if src in v_m and tgt in v_m:
                    coh_m += 1
                elif src in v_m or tgt in v_m:
                    coup_m += 1

        coh_m //= 2
        if coh_m > 0:
            return (2.0 * coh_m) / ((2.0 * coh_m) + coup_m)
        return 0.0


class QMetric(GlobalMetric):
    def calculate(self) -> float | None:
        import numpy as np

        logical_units = [
            vertex_id
            for vertex_id in self.graph_index.get_vertices_of_types(
                ("abstractclass", "class", "function")
            )
        ]
        n = len(logical_units)
        if n <= 1:
            return None

        c_to_idx = {logical_unit: i for i, logical_unit in enumerate(logical_units)}
        A = np.zeros((n, n))

        for edge in self.graph.es:
            if edge.attributes().get("label") not in [
                "calls",
                "references",
                "inherits",
                "implements",
            ]:
                continue
            src_lu = self._get_logical_unit_of(edge.source)
            tgt_lu = self._get_logical_unit_of(edge.target)
            if src_lu in c_to_idx and tgt_lu in c_to_idx and src_lu != tgt_lu:
                i, j = c_to_idx[src_lu], c_to_idx[tgt_lu]
                weight = float(edge.attributes().get("weight", 1.0))
                A[i, j] += weight
                A[j, i] += weight

        M_total = np.sum(A) / 2.0
        if M_total <= 0:
            return None
        
        # Only keep logical units that are actually assigned to a module.
        unit_modules = [self._get_module_of(lu) for lu in logical_units]
        valid_modules = {m for m in unit_modules if m is not None}

        # Q is not meaningful if there are not at least 2 real modules.
        if len(valid_modules) < 2:
            return None

        deg = np.sum(A, axis=1)
        q_mod = 0.0
        for i in range(n):
            mod_i = self._get_module_of(logical_units[i])
            for j in range(n):
                mod_j = self._get_module_of(logical_units[j])
                if mod_i is not None and mod_i == mod_j:
                    expected_edges = (deg[i] * deg[j]) / (2.0 * M_total)
                    q_mod += A[i, j] - expected_edges

        raw_q = float(q_mod / (2.0 * M_total))

        module_degrees: dict[int, float] = {}
        for i in range(n):
            mod_i = self._get_module_of(logical_units[i])
            if mod_i is not None:
                module_degrees[mod_i] = module_degrees.get(mod_i, 0.0) + deg[i]

        sum_expected_mod_edges = 0.0
        for k_m in module_degrees.values():
            sum_expected_mod_edges += (k_m / (2.0 * M_total)) ** 2

        normalization_factor = 1.0 - sum_expected_mod_edges
        if normalization_factor <= 0.0:
            return 0.0

        zanetti_q = raw_q / normalization_factor
        return max(0.0, float(zanetti_q))

    def _get_logical_unit_of(self, node_id: int) -> int | None:
        current = node_id
        while current is not None:
            current_type = self.graph_index.vertex_types[current]
            if current_type in ["class", "abstractclass", "function"]:
                return current
            current = self.graph_index.contains_parent[current]
        return None

    def _get_module_of(self, node_id: int) -> int | None:
        return self.graph_index.get_enclosing_module(node_id)


# ==========================================
# GRAPH STRUCTURE & DECOUPLING METRICS
# ==========================================


class DegeneracyMetric(GlobalMetric):
    def calculate(self) -> float | None:
        modules = [
            self.graph.vs[module_id]
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        if len(modules) <= 1:
            return None
        return float(
            max(
                (module.attributes().get("Coreness", 0.0) or 0.0 for module in modules),
                default=0.0,
            )
        )
