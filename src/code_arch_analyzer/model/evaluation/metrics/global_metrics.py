import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import GlobalMetric
from code_arch_analyzer.model.evaluation.config import PARAMS
from code_arch_analyzer.model.evaluation.graph_utils import get_module_category

# ==========================================
# UTILITIES
# ==========================================


def _get_module_of_node(graph: ig.Graph, node_id: int) -> int | None:
    """Recursively walks up the 'contains' edges to find the enclosing module of a node."""
    node = graph.vs[node_id]
    if node["type"] == "module":
        return node_id

    for e in graph.es[graph.incident(node_id, mode="in")]:
        if e["label"] == "contains":
            return _get_module_of_node(graph, e.source)

    return None


# ==========================================
# COMPLEXITY & COST METRICS
# ==========================================


class PCMetric(GlobalMetric):
    def calculate(self) -> float | None:
        # 1. Kigyűjtjük a tényleges kódot tartalmazó modulokat
        modules = [
            v
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]
        n = len(modules)

        if n <= 1:
            return None

        # 2. Létrehozunk egy dedikált Modul-gráfot
        g_mod = ig.Graph(directed=True)
        g_mod.add_vertices(n)
        mod_to_idx = {m.index: i for i, m in enumerate(modules)}

        # 3. Behúzzuk a modulok közötti éleket (kihagyva a contains/hierarchia éleket)
        edges = set()
        for e in self.graph.es:
            if e["label"] in [
                "calls",
                "references",
                "inherits",
                "implements",
                "imports",
            ]:
                src_mod = _get_module_of_node(self.graph, e.source)
                tgt_mod = _get_module_of_node(self.graph, e.target)

                # Ha két különböző modul között van hivatkozás, behúzzuk az élt
                if (
                    src_mod in mod_to_idx
                    and tgt_mod in mod_to_idx
                    and src_mod != tgt_mod
                ):
                    edges.add((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        g_mod.add_edges(list(edges))

        # 4. Tranzitív lezárás (MacCormack féle PC számítás a modulokon)
        reachable_counts = g_mod.neighborhood_size(
            vertices=g_mod.vs, order=n, mode="out"
        )

        total_reachable_pairs = sum(reachable_counts)
        max_possible_pairs = n * n

        raw_pc = total_reachable_pairs / float(max_possible_pairs)

        # A raw_pc lesz pl. az Apache-nál 0.096, Spagettinél 0.33
        return raw_pc


class ClustCostMetric(GlobalMetric):
    def calculate(self) -> float:
        func_to_module, module_func_counts = self._map_functions_to_modules()

        v_func_internal = set(func_to_module.keys())
        n = len(v_func_internal)
        if n == 0:
            return None

        return self._calculate_clustering_cost(
            func_to_module, module_func_counts, v_func_internal, n
        )

    def _map_functions_to_modules(self) -> tuple[dict, dict]:
        """Maps internal functions to their enclosing modules and counts them."""
        func_to_module = {}
        modules = [v.index for v in self.graph.vs if v["type"] == "module"]
        module_func_counts = {m: 0 for m in modules}

        for m in modules:
            queue = [m]
            visited = {m}
            while queue:
                curr = queue.pop(0)
                for edge_id in self.graph.incident(curr, mode="out"):
                    e = self.graph.es[edge_id]
                    if e["label"] == "contains":
                        tgt = e.target
                        if tgt not in visited:
                            visited.add(tgt)
                            queue.append(tgt)
                            if self.graph.vs[tgt]["type"] in ("function", "method"):
                                func_to_module[tgt] = m
                                module_func_counts[m] += 1

        return func_to_module, module_func_counts

    def _calculate_clustering_cost(
        self,
        func_to_module: dict,
        module_func_counts: dict,
        v_func_internal: set,
        n: int,
    ) -> float:
        lam = PARAMS.get("lambda_cost", 2)
        clc = 0.0

        # Collect unique calls to eliminate multiplicity
        unique_calls = {
            (e.source, e.target)
            for e in self.graph.es
            if e["label"] == "calls"
            and e.source in v_func_internal
            and e.target in v_func_internal
        }

        # Calculate architectural penalty for calls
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
    def calculate(self) -> float:
        # Filter for leaf modules (those containing actual code)
        leaf_modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module" and self._is_leaf_module(v.index)
        ]

        if len(leaf_modules) <= 1:
            return None

        return float(sum(self._calculate_module_cf(m) for m in leaf_modules))

    def _is_leaf_module(self, module_id: int) -> bool:
        """Returns True if the module contains meaningful code elements."""
        valid_types = {
            "class",
            "abstractclass",
            "interface",
            "function",
            "method",
            "attribute",
        }
        return any(
            self.graph.vs[e.target]["type"] in valid_types
            for e in self.graph.es[self.graph.incident(module_id, mode="out")]
            if e["label"] == "contains"
        )

    def _get_module_nodes(self, module_id: int) -> set:
        """Collects all nodes transitively contained within a module."""
        v_m = {module_id}
        queue = [module_id]
        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains" and e.target not in v_m:
                    v_m.add(e.target)
                    queue.append(e.target)
        return v_m

    def _calculate_module_cf(self, module_id: int) -> float:
        """Calculates the Cohesion Factor (CF) for a single module."""
        v_m = self._get_module_nodes(module_id)
        coh_m, coup_m = 0, 0

        for node_id in v_m:
            for edge_id in self.graph.incident(node_id, mode="all"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains":
                    continue

                src, tgt = e.source, e.target
                if src in v_m and tgt in v_m:
                    coh_m += 1
                elif src in v_m or tgt in v_m:
                    coup_m += 1

        coh_m //= 2  # Internal edges were counted twice (once for src, once for tgt)

        if coh_m > 0:
            return (2.0 * coh_m) / ((2.0 * coh_m) + coup_m)

        return 0.0


class QMetric(GlobalMetric):
    def calculate(self) -> float:
        import numpy as np  # ide kell importálni, hogy ne zavarja a multiprocesssingot

        # Logikai egységek kigyűjtése
        logical_units = [
            v.index
            for v in self.graph.vs
            if v["type"] in ["class", "abstractclass", "function"]
        ]
        n = len(logical_units)
        if n <= 1:
            return None

        c_to_idx = {c: i for i, c in enumerate(logical_units)}
        A = np.zeros((n, n))

        # Kapcsolatok felgöngyölítése
        for e in self.graph.es:
            if e["label"] in ["calls", "references", "inherits", "implements"]:
                src_lu = self._get_logical_unit_of(e.source)
                tgt_lu = self._get_logical_unit_of(e.target)
                if src_lu in c_to_idx and tgt_lu in c_to_idx and src_lu != tgt_lu:
                    i, j = c_to_idx[src_lu], c_to_idx[tgt_lu]
                    # Súlyozás a statikus hívások/hivatkozások száma alapján
                    weight = float(e.attributes().get("weight", 1.0))
                    A[i, j] += weight
                    A[j, i] += weight

        M_total = np.sum(A) / 2.0
        if M_total == 0:
            return 0.0

        deg = np.sum(A, axis=1)
        # 1. Nyers Newman Q kiszámítása (Ahogy eddig is csináltad)
        q_mod = 0.0
        for i in range(n):
            mod_i = self._get_module_of(logical_units[i])
            for j in range(n):
                mod_j = self._get_module_of(logical_units[j])

                if mod_i is not None and mod_i == mod_j:
                    expected_edges = (deg[i] * deg[j]) / (2.0 * M_total)
                    q_mod += A[i, j] - expected_edges

        raw_q = float(q_mod / (2.0 * M_total))

        # 2. Zanetti-féle normalizáció a nevezővel (Osztás a maximummal)
        # Kiszámoljuk az egyes modulok összesített fokszámát
        module_degrees = {}
        for i in range(n):
            mod_i = self._get_module_of(logical_units[i])
            if mod_i is not None:
                module_degrees[mod_i] = module_degrees.get(mod_i, 0.0) + deg[i]

        # Kiszámoljuk a \sum (a_i * b_i) értéket, ami irányítatlan gráfnál \sum (a_i^2)
        sum_expected_mod_edges = 0.0
        for _, k_m in module_degrees.items():
            sum_expected_mod_edges += (k_m / (2.0 * M_total)) ** 2

        # A Zanetti képlet nevezője: 1 - \sum a_i^2
        normalization_factor = 1.0 - sum_expected_mod_edges

        # Nullával való osztás elkerülése, ha minden él egyetlen modulban van
        if normalization_factor <= 0.0:
            return 0.0

        zanetti_q = raw_q / normalization_factor

        # A modularitás ritkán negatív is lehet, de szoftvereknél a 0.0 alatti érték "egyformán nagyon rossz"
        return max(0.0, float(zanetti_q))

    def _get_logical_unit_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] in ["class", "abstractclass", "function"]:
            return node_id
        for e in self.graph.es.select(_target=node_id, label="contains"):
            return self._get_logical_unit_of(e.source)
        return None

    def _get_module_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        for e in self.graph.es.select(_target=node_id, label="contains"):
            return self._get_module_of(e.source)
        return None


# ==========================================
# GRAPH STRUCTURE & DECOUPLING METRICS
# ==========================================


class DegeneracyMetric(GlobalMetric):
    def calculate(self) -> float:
        # The maximum k-core value among true code-bearing modules
        modules = [
            v
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]

        if len(modules) <= 1:
            return None

        return float(
            max(
                (v.attributes().get("Coreness", 0.0) or 0.0 for v in modules),
                default=0.0,
            )
        )
