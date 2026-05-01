import igraph as ig
from code_arch_analyzer.model.evaluation.config import CONFIG
from code_arch_analyzer.model.evaluation.graph_utils import get_module_category
from code_arch_analyzer.model.evaluation.metrics.base_metric import GlobalMetric


def modul_of(metric: GlobalMetric, node_id: int) -> int | None:
    return metric.graph_index.get_enclosing_module(node_id)


class PCMetric(GlobalMetric):
    #calculates changing a node, how affect the other nodes
    def calculate(self) -> float | None:
        #modules only that contains code
        modules = [
            m
            for m in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, m) == "code_bearing"
        ]
        edges: set[tuple[int, int]] = set()
        n = len(modules)
        if n <= 1:
            return None

        #node only graph
        g_mod = ig.Graph(directed=True)
        g_mod.add_vertices(n)
        mod_to_id = {module_id: i for i, module_id in enumerate(modules)}
        for edge in self.graph.es:
            if edge.attributes().get("label") not in [
                "calls",
                "references",
                "inherits",
                "implements",
                "imports",
            ]:
                continue
            source = modul_of(self, edge.source)
            target = modul_of(self, edge.target)
            if source in mod_to_id and target in mod_to_id and source != target:
                edges.add((mod_to_id[source], mod_to_id[target]))

        if edges:
            g_mod.add_edges(list(edges))

        reachable_counts = g_mod.neighborhood_size(
            vertices=g_mod.vs, order=n, mode="out"
        )
        return sum(reachable_counts) / float(n * n)


class ClustCostMetric(GlobalMetric):
    def calculate(self) -> float | None:
        lam = CONFIG["params"]["lambda_cost"]
        func_to_module, counts = self._map_functions_to_modules()
        v_func_internal = set(func_to_module.keys())
        n = len(v_func_internal)
        
        if n == 0:
            return None        
        clc = 0.0
        # only direct calls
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
                n_m = counts[mod_src]
                #in-module calls
                clc += n_m**lam
            else:
                #between module calls
                clc += n**lam
        return float(clc)

    def _map_functions_to_modules(self) -> tuple[dict[int, int], dict[int, int]]:
        #which function is in which module, and sizes.
        func_to_module: dict[int, int] = {}
        modules = list(self.graph_index.vertices_by_type.get("module", []))
        counts = {module_id: 0 for module_id in modules}

        for module_id in modules:
            for node_id in self.graph_index.get_module_nodes(module_id):
                if self.graph_index.vertex_types[node_id] in ("function", "method"):
                    func_to_module[node_id] = module_id
                    counts[module_id] += 1

        return func_to_module, counts
  
class MQMetric(GlobalMetric):
    def calculate(self) -> float | None:
        modules = [
            m
            for m in self.graph_index.vertices_by_type.get("module", [])
            if self._is_leaf_module(m)
        ]
        if len(modules) <= 1:
            return None
        return float(
            sum(self.get_cf(module_id) for module_id in modules)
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

    def get_cf(self, module_id: int) -> float:
        v_m = set(self.graph_index.get_module_nodes(module_id))
        coh = 0
        coup = 0

        for n in v_m:
            for edge_id in self.graph_index.all_edge_ids[n]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") == "contains":
                    continue

                src = edge.source
                tgt = edge.target
                if src in v_m and tgt in v_m:
                    # both in the module
                    coh += 1
                elif src in v_m or tgt in v_m:
                    # no both in the module
                    coup += 1
        # because we iterate through all nodes, internal edges are counted twice
        coh //= 2
        if coh > 0:
            return (2.0 * coh) / ((2.0 * coh) + coup)
        return 0.0


class QMetric(GlobalMetric):
    def calculate(self) -> float | None:
        #need to import here, because if not it crashes process
        import numpy as np

        #classes and functions
        lu = [
            v
            for v in self.graph_index.get_vertices_of_types(
                ("abstractclass", "class", "function")
            )
        ]
        n = len(lu)
        if n <= 1:
            return None

        c_to_id = {l: i for i, l in enumerate(lu)}
        # adjacency matrix to represent all connections between lus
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
            if src_lu in c_to_id and tgt_lu in c_to_id and src_lu != tgt_lu:
                i, j = c_to_id[src_lu], c_to_id[tgt_lu]
                weight = float(edge.attributes().get("weight", 1.0))
                A[i, j] += weight
                A[j, i] += weight

        total = np.sum(A) / 2.0
        if total <= 0:
            return None

        # nly keep logical units that are actually assigned to a module.
        unit_modules = [self._get_module_of(lu) for lu in lu]
        valid_modules = {m for m in unit_modules if m is not None}

        if len(valid_modules) < 2:
            return None

        deg = np.sum(A, axis=1)
        q_mod = 0.0
        for i in range(n):
            mod_i = self._get_module_of(lu[i])
            for j in range(n):
                mod_j = self._get_module_of(lu[j])
                if mod_i is not None and mod_i == mod_j:
                    expected_edges = (deg[i] * deg[j]) / (2.0 * total)
                    q_mod += A[i, j] - expected_edges

        q = float(q_mod / (2.0 * total))

        module_degrees: dict[int, float] = {}
        for i in range(n):
            mod_i = self._get_module_of(lu[i])
            if mod_i is not None:
                module_degrees[mod_i] = module_degrees.get(mod_i, 0.0) + deg[i]

        sum = 0.0
        for k_m in module_degrees.values():
            sum += (k_m / (2.0 * total)) ** 2

        sum = 1.0 - sum
        if sum <= 0.0:
            return 0.0
        return max(0.0, float( q / sum))

    def _get_logical_unit_of(self, id: int) -> int | None:
        current = id
        while current is not None:
            current_type = self.graph_index.vertex_types[current]
            if current_type in ["class", "abstractclass", "function"]:
                return current
            current = self.graph_index.contains_parent[current]
        return None

    def _get_module_of(self, node_id: int) -> int | None:
        return self.graph_index.get_enclosing_module(node_id)


class DegeneracyMetric(GlobalMetric):
    def calculate(self) -> float | None:
        #all modules tha contain code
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
