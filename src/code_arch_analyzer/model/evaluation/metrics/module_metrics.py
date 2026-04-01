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
                        if target_type in [
                            "class",
                            "abstractclass",
                            "extclass",
                            "interface",
                        ]:
                            classes.add(target)
        return classes


class CaMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["module", "extmodule"]:
            return 0.0

        c_m = self._get_module_classes(vertex_id)
        if not c_m:
            return 0.0

        external_dependents = set()

        # Végignézzük a modul osztályaira (c_m) mutató bejövő éleket
        for class_id in c_m:
            for edge_id in self.graph.incident(class_id, mode="in"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":  # Bármilyen függőség, ami nem szerkezeti
                    source_id = e.source
                    source_type = self.graph.vs[source_id]["type"]
                    # Ha a forrás is osztály (vagy ha metódus, akkor meg kellene keresni az osztályát,
                    # de az elmélet u ∈ V_class-t ír)
                    if (
                        source_type
                        in [
                            "class",
                            "abstractclass",
                            "extclass",
                            "interface",
                        ]
                        and source_id not in c_m
                    ):
                        external_dependents.add(source_id)

        return float(len(external_dependents))


class CeMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["module", "extmodule"]:
            return 0.0

        c_m = self._get_module_classes(vertex_id)
        if not c_m:
            return 0.0

        external_dependencies = set()

        # Végignézzük a modul osztályaiból (c_m) kiinduló éleket
        for class_id in c_m:
            for edge_id in self.graph.incident(class_id, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    target_id = e.target
                    target_type = self.graph.vs[target_id]["type"]
                    if (
                        target_type
                        in [
                            "class",
                            "abstractclass",
                            "extclass",
                            "interface",
                        ]
                        and target_id not in c_m
                    ):
                        external_dependencies.add(target_id)

        return float(len(external_dependencies))


class InstabilityMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["module", "extmodule"]:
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
        if v["type"] not in ["module", "extmodule"]:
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
        if v["type"] not in ["module", "extmodule"]:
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
        if v["type"] not in ["module", "extmodule"]:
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

                # Ha mindkét végpont a modulon belül van
                if src in v_m and tgt in v_m:
                    coh_edges.add(edge_id)
                # Ha csak az egyik végpont van a modulban (kifelé vagy befelé mutató)
                elif src in v_m or tgt in v_m:
                    coup_edges.add(edge_id)

        coh = len(coh_edges)
        coup = len(coup_edges)

        if coup > 0:
            return float(coh / coup)
        return float("inf")  # Ha nincs külső csatolás, az arány végtelen (+∞)


class BCMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache = None  # Cache a gyorsításhoz

    def _build_cache(self):
        self._bc_cache = {}
        # 1. Összegyűjtjük a modulokat
        modules = [
            v.index for v in self.graph.vs if v["type"] in ["module", "extmodule"]
        ]
        if not modules:
            return

        # 2. Felépítjük a G_imp logikai leképezését a betweenness számításhoz
        g_imp = ig.Graph(directed=True)
        g_imp.add_vertices(len(modules))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = []
        weights = []
        for m in modules:
            for edge_id in self.graph.incident(m, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "imports":
                    target = e.target
                    if self.graph.vs[target]["type"] in ["module", "extmodule"]:
                        edges.append((mod_to_idx[m], mod_to_idx[target]))
                        # A távolság az élsúly reciprokaként van definiálva d(u,v) = 1/w(e)
                        w = e.attributes().get("weight", 1)
                        weights.append(1.0 / w if w else 1.0)

        g_imp.add_edges(edges)

        # 3. Kiszámoljuk az igraph rendkívül gyors, beépített BC algoritmusával
        if edges:
            bc_values = g_imp.betweenness(weights=weights, directed=True)
            for i, m in enumerate(modules):
                self._bc_cache[m] = float(bc_values[i])
        else:
            for m in modules:
                self._bc_cache[m] = 0.0

    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["module", "extmodule"]:
            return 0.0

        if self._bc_cache is None:
            self._build_cache()

        return self._bc_cache.get(vertex_id, 0.0)
