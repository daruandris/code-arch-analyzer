import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric


class ModuleMetricBase(NodeMetric):
    def _get_module_classes(self, module_id: int) -> set[int]:
        classes = set()
        queue = [module_id]
        visited = {module_id}

        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains":
                    target = e.target
                    if target not in visited:
                        visited.add(target)
                        queue.append(target)
                        target_type = self.graph.vs[target]["type"]
                        if target_type in ["class", "abstractclass", "interface"]:
                            classes.add(target)
        return classes


class CaMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return 0.0

        c_m = self._get_module_classes(vertex_id)
        if not c_m:
            return 0.0

        external_dependents = set()

        for class_id in c_m:
            for edge_id in self.graph.incident(class_id, mode="in"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    source_id = e.source
                    source_type = self.graph.vs[source_id]["type"]
                    if (
                        source_type
                        in ["class", "abstractclass", "extclass", "interface"]
                        and source_id not in c_m
                    ):
                        external_dependents.add(source_id)

        return float(len(external_dependents))


class CeMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return 0.0

        c_m = self._get_module_classes(vertex_id)
        if not c_m:
            return 0.0

        external_dependencies = set()

        for class_id in c_m:
            for edge_id in self.graph.incident(class_id, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    target_id = e.target
                    target_type = self.graph.vs[target_id]["type"]
                    if (
                        target_type
                        in ["class", "abstractclass", "extclass", "interface"]
                        and target_id not in c_m
                    ):
                        external_dependencies.add(target_id)

        return float(len(external_dependencies))


class InstabilityMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return 0.0

        ca = v.attributes().get("Ca", 0.0)
        ce = v.attributes().get("Ce", 0.0)

        total = ca + ce
        if total > 0:
            return float(ce / total)
        return 0.0


class AbstractnessMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return 0.0

        c_m = self._get_module_classes(vertex_id)
        total_classes = len(c_m)

        if total_classes == 0:
            return 0.0

        abstract_count = sum(
            1
            for cid in c_m
            if self.graph.vs[cid]["type"] in ["abstractclass", "interface"]
        )

        return float(abstract_count / total_classes)


class DistanceMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return 0.0

        a = v.attributes().get("A", 0.0)
        i = v.attributes().get("I", 0.0)

        return float(abs(a + i - 1.0))


class MrMetric(ModuleMetricBase):
    def _get_v_m(self, module_id: int) -> set[int]:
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

    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return 0.0

        v_m = self._get_v_m(vertex_id)
        coh_edges = set()
        coup_edges = set()

        for node_id in v_m:
            for edge_id in self.graph.incident(node_id, mode="all"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains":
                    continue

                src = e.source
                tgt = e.target

                if src in v_m and tgt in v_m:
                    coh_edges.add(edge_id)
                elif src in v_m or tgt in v_m:
                    coup_edges.add(edge_id)

        coh = len(coh_edges)
        coup = len(coup_edges)

        if coup > 0:
            return float(coh / coup)
        return float("inf")


class BCMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache = None

    def _is_leaf_module(self, module_id: int) -> bool:
        for edge_id in self.graph.incident(module_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_type = self.graph.vs[e.target]["type"]
                if target_type in [
                    "class",
                    "abstractclass",
                    "interface",
                    "function",
                    "method",
                    "attribute",
                ]:
                    return True
        return False

    def _get_module_content(self, module_id: int) -> set[int]:
        content = set()
        queue = [module_id]
        visited = {module_id}
        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains":
                    target = e.target
                    if target not in visited:
                        visited.add(target)
                        queue.append(target)
                        content.add(target)
        return content

    def _build_cache(self):
        self._bc_cache = {}
        leaf_modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module" and self._is_leaf_module(v.index)
        ]
        if not leaf_modules:
            return

        g_mod_dep = ig.Graph(directed=True)
        g_mod_dep.add_vertices(len(leaf_modules))
        mod_to_idx = {m: i for i, m in enumerate(leaf_modules)}
        node_to_mod = {}

        for m in leaf_modules:
            for node in self._get_module_content(m):
                node_to_mod[node] = m

        edge_weights = {}
        target_labels = {"calls", "references", "inherits", "implements"}

        # Tényleges tartalom közötti függőségek keresése
        for src_node, src_mod in node_to_mod.items():
            for edge_id in self.graph.incident(src_node, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] in target_labels:
                    tgt_node = e.target
                    if tgt_node in node_to_mod:
                        tgt_mod = node_to_mod[tgt_node]
                        if src_mod != tgt_mod:
                            pair = (mod_to_idx[src_mod], mod_to_idx[tgt_mod])
                            edge_weights[pair] = edge_weights.get(pair, 0.0) + 1.0

        edges = list(edge_weights.keys())
        # Távolság inverz súlyozással (több kapcsolat = kisebb távolság)
        weights = [1.0 / w for w in edge_weights.values()]

        g_mod_dep.add_edges(edges)

        n = len(leaf_modules)
        norm_factor = max(1.0, float((n - 1) * (n - 2)))

        if edges:
            bc_values = g_mod_dep.betweenness(weights=weights, directed=True)
            for i, m in enumerate(leaf_modules):
                self._bc_cache[m] = float(bc_values[i]) / norm_factor
        else:
            for m in leaf_modules:
                self._bc_cache[m] = 0.0

    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        if self._bc_cache is None:
            self._build_cache()

        if vertex_id in self._bc_cache:
            return self._bc_cache[vertex_id]
        return None
