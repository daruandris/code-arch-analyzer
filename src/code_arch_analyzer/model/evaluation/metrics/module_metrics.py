import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric
from code_arch_analyzer.model.evaluation.graph_utils import get_module_category
from code_arch_analyzer.model.evaluation.config import PARAMS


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
    def _get_class_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] in ["class", "abstractclass", "interface"]:
            return node_id
        for edge_id in self.graph.incident(node_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                return self._get_class_of(e.source)
        return None

    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        v_m = {vertex_id}
        queue = [vertex_id]
        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains" and e.target not in v_m:
                    v_m.add(e.target)
                    queue.append(e.target)

        external_dependents = set()

        for node_id in v_m:
            for edge_id in self.graph.incident(node_id, mode="in"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    source_id = e.source

                    # Ha a függőséget okozó elem nincs benne a mi modulunkban
                    if source_id not in v_m:
                        source_class_id = self._get_class_of(source_id)
                        if source_class_id is not None:
                            external_dependents.add(source_class_id)

        return float(len(external_dependents))


class CeMetric(ModuleMetricBase):
    def _get_class_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] in ["class", "abstractclass", "interface"]:
            return node_id
        for edge_id in self.graph.incident(node_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                return self._get_class_of(e.source)
        return None

    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        # Itt ne csak az osztályokat, hanem a modul TELJES tartalmát lekérjük
        v_m = {vertex_id}
        queue = [vertex_id]
        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains" and e.target not in v_m:
                    v_m.add(e.target)
                    queue.append(e.target)

        external_dependencies = set()

        for node_id in v_m:
            for edge_id in self.graph.incident(node_id, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    target_id = e.target

                    # Ha a célpont nincs benne a mi modulunkban
                    if target_id not in v_m:
                        target_class_id = self._get_class_of(target_id)
                        if target_class_id is not None:
                            external_dependencies.add(target_class_id)

        return float(len(external_dependencies))


class InstabilityMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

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
            return None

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
            return None

        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None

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
            return None

        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None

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
        return -1.0


class ModuleBCMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache = None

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
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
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


class ModuleNRMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._nr_cache = None

    def _get_module_of(self, node_id: int) -> int | None:
        # Felgöngyölíti az éleket a modulig
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        for e in self.graph.es[self.graph.incident(node_id, mode="in")]:
            if e["label"] == "contains":
                return self._get_module_of(e.source)
        return None

    def _build_cache(self):
        self._nr_cache = {}
        # Csak valós kódot tartalmazó modulok!
        modules = [
            v.index
            for v in self.graph.vs
            if get_module_category(self.graph, v.index) == "code_bearing"
        ]
        if not modules:
            return

        g_imp = ig.Graph(directed=True)
        g_imp.add_vertices(len(modules))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = []
        for e in self.graph.es.select(label="imports"):
            src_mod = self._get_module_of(e.source)
            tgt_mod = self._get_module_of(e.target)
            if src_mod in mod_to_idx and tgt_mod in mod_to_idx and src_mod != tgt_mod:
                edges.append((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        g_imp.add_edges(edges)
        pr_values = g_imp.pagerank(damping=PARAMS.get("node_rank_damping", 0.85))

        for i, m in enumerate(modules):
            self._nr_cache[m] = float(pr_values[i])

    def calculate(self, vertex_id: int) -> float | None:
        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None
        if self._nr_cache is None:
            self._build_cache()
        return self._nr_cache.get(vertex_id, 0.0)


class CorenessMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._coreness_cache = None

    def _get_module_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        for e in self.graph.es[self.graph.incident(node_id, mode="in")]:
            if e["label"] == "contains":
                return self._get_module_of(e.source)
        return None

    def _build_cache(self):
        self._coreness_cache = {}
        modules = [
            v.index
            for v in self.graph.vs
            if get_module_category(self.graph, v.index) == "code_bearing"
        ]
        if not modules:
            return

        g_undir = ig.Graph(directed=False)
        g_undir.add_vertices(len(modules))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = set()
        # Minden érdemi kapcsolatot (hívás, referencia, öröklés, implementálás) felgöngyölítünk
        for e in self.graph.es:
            if e["label"] in ["calls", "references", "inherits", "implements"]:
                src_mod = self._get_module_of(e.source)
                tgt_mod = self._get_module_of(e.target)
                if (
                    src_mod in mod_to_idx
                    and tgt_mod in mod_to_idx
                    and src_mod != tgt_mod
                ):
                    # Irányítatlan él beszúrása
                    u, w = (
                        min(mod_to_idx[src_mod], mod_to_idx[tgt_mod]),
                        max(mod_to_idx[src_mod], mod_to_idx[tgt_mod]),
                    )
                    edges.add((u, w))

        g_undir.add_edges(list(edges))

        # Az igraph beépített k-core algoritmusa tökéletes ide
        coreness_values = g_undir.coreness()

        for i, m in enumerate(modules):
            self._coreness_cache[m] = float(coreness_values[i])

    def calculate(self, vertex_id: int) -> float | None:
        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None
        if self._coreness_cache is None:
            self._build_cache()
        return self._coreness_cache.get(vertex_id, 0.0)
