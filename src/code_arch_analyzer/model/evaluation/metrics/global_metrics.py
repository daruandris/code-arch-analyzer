import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import GlobalMetric
from code_arch_analyzer.model.evaluation.config import PARAMS
from code_arch_analyzer.model.evaluation.graph_utils import get_module_category


class PCMetric(GlobalMetric):
    def calculate(self) -> float:
        v_total = self.graph.vcount()
        # Ha 1 vagy 0 csúcs van, a nevező 0 lenne, így a propagációs költség 0
        if v_total <= 1:
            return 100.0

        reachable_counts = self.graph.neighborhood_size(
            vertices=self.graph.vs, order=v_total, mode="out"
        )
        e_tc = sum(reachable_counts)

        # Dokumentáció alapján: 2 * |ETC| / (|V| * (|V| - 1))
        return float(2 * e_tc) / (v_total * (v_total - 1))


class ClustCostMetric(GlobalMetric):
    def calculate(self) -> float:
        # Belső függvények és moduljaik feltérképezése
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
                            if self.graph.vs[tgt]["type"] in ["function", "method"]:
                                func_to_module[tgt] = m
                                module_func_counts[m] += 1

        v_func_internal = set(func_to_module.keys())
        n = len(v_func_internal)
        if n == 0:
            return 0.0

        lam = PARAMS.get("lambda_cost", 2)
        clc = 0.0

        # Egyedi élek gyűjtése (multiplicitás kiküszöbölése)
        unique_calls = set()
        for edge in self.graph.es:
            if edge["label"] == "calls":
                src, tgt = edge.source, edge.target
                # Csak belső függvények közötti hívásokat büntetjük az architektúra miatt
                if src in v_func_internal and tgt in v_func_internal:
                    unique_calls.add((src, tgt))

        for src, tgt in unique_calls:
            mod_src = func_to_module[src]
            mod_tgt = func_to_module[tgt]

            if mod_src == mod_tgt:
                n_m = module_func_counts[mod_src]
                clc += n_m**lam
            else:
                clc += n**lam

        return float(clc)


class MQMetric(GlobalMetric):
    def _is_leaf_module(self, module_id: int) -> bool:
        for edge_id in self.graph.incident(module_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_v = self.graph.vs[e.target]
                # Minden olyan típust nézünk, ami érdemi kódot képvisel
                if target_v["type"] in [
                    "class",
                    "abstractclass",
                    "interface",
                    "function",
                    "method",
                    "attribute",
                ]:
                    return True
        return False

    def calculate(self) -> float:
        # Csak a levélmodulokat (tényleges kódot tartalmazókat) szűrjük ki
        leaf_modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module" and self._is_leaf_module(v.index)
        ]

        if not leaf_modules:
            return 0.0

        mq_g = 0.0

        for m in leaf_modules:
            v_m = {m}
            queue = [m]
            while queue:
                curr = queue.pop(0)
                for edge_id in self.graph.incident(curr, mode="out"):
                    e = self.graph.es[edge_id]
                    if e["label"] == "contains" and e.target not in v_m:
                        v_m.add(e.target)
                        queue.append(e.target)

            coh_m = 0
            coup_m = 0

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

            coh_m = coh_m // 2

            if coh_m > 0:
                cf_m = (2.0 * coh_m) / ((2.0 * coh_m) + coup_m)
                mq_g += cf_m

        return float(mq_g)


class CoreSizeMetric(GlobalMetric):
    def calculate(self) -> float:
        # A kódot tartalmazó modulok kigyűjtése [cite: 225]
        modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]
        if not modules:
            return 0.0

        # Gdep felépítése (Modulok közötti függőségek a tartalmuk alapján) [cite: 222]
        g_dep = ig.Graph(directed=True)
        g_dep.add_vertices(len(modules))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = set()
        for e in self.graph.es:
            if e["label"] in ["calls", "references", "inherits", "implements"]:
                src_mod = self._get_module_of(e.source)
                tgt_mod = self._get_module_of(e.target)
                if (
                    src_mod in mod_to_idx
                    and tgt_mod in mod_to_idx
                    and src_mod != tgt_mod
                ):
                    edges.add((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        g_dep.add_edges(list(edges))

        # Erősen összefüggő komponensek (SCC) keresése [cite: 222]
        components = g_dep.connected_components(mode="strong")
        if not components:
            return 0.0

        c_max_size = max(len(c) for c in components)

        # CS = |Cmax| / |Vmod| [cite: 223]
        return float(c_max_size) / len(modules)

    def _get_module_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        for e in self.graph.es[self.graph.incident(node_id, mode="in")]:
            if e["label"] == "contains":
                return self._get_module_of(e.source)
        return None


class DegeneracyMetric(GlobalMetric):
    def calculate(self) -> float:
        # A maximális k-mag érték a valódi kódot tartalmazó modulokon [cite: 224, 225]
        modules = [
            v
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]
        if not modules:
            return 0.0

        max_coreness = max(
            [v.attributes().get("Coreness", 0.0) or 0.0 for v in modules], default=0.0
        )
        return float(max_coreness)  # [cite: 226]


class DLMetric(GlobalMetric):
    def calculate(self) -> float:
        # Gimp felépítése (csak imports élek) [cite: 238]
        modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]  # [cite: 237]
        n = len(modules)
        if n <= 1:
            return 1.0  # Tökéletesen de-csatolt [cite: 241]

        g_imp = ig.Graph(directed=True)
        g_imp.add_vertices(n)
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = set()
        for e in self.graph.es.select(label="imports"):
            src_mod = self._get_module_of(e.source)
            tgt_mod = self._get_module_of(e.target)
            if src_mod in mod_to_idx and tgt_mod in mod_to_idx and src_mod != tgt_mod:
                edges.add((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        g_imp.add_edges(list(edges))

        # SCC komponensek méretei [cite: 239]
        components = g_imp.connected_components(mode="strong")
        sum_c_squared = sum(len(c) ** 2 for c in components)

        # DLnorm(G) = (N^2 - sum(Ci^2)) / (N^2 - N) [cite: 242]
        dl_norm = (n**2 - sum_c_squared) / (n**2 - n)
        return float(dl_norm)

    def _get_module_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        for e in self.graph.es[self.graph.incident(node_id, mode="in")]:
            if e["label"] == "contains":
                return self._get_module_of(e.source)
        return None


class SEMetric(GlobalMetric):
    def calculate(self) -> float:
        import numpy as np  # ide kell importálni, hogy ne zavarja a multiprocesssingot

        # Irányítatlan moduláris gráf Gundir=(Vmod,Eundir) felépítése
        modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]  # [cite: 246]
        n = len(modules)
        if n == 0:
            return 0.0

        adj_matrix = np.zeros((n, n))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        for e in self.graph.es:
            if e["label"] in [
                "calls",
                "references",
                "inherits",
                "implements",
                "imports",
            ]:
                src_mod = self._get_module_of(e.source)
                tgt_mod = self._get_module_of(e.target)
                if (
                    src_mod in mod_to_idx
                    and tgt_mod in mod_to_idx
                    and src_mod != tgt_mod
                ):
                    i, j = mod_to_idx[src_mod], mod_to_idx[tgt_mod]
                    # Szimmetrikus szomszédsági mátrix
                    adj_matrix[i, j] = 1.0
                    adj_matrix[j, i] = 1.0

        # Sajátértékek kiszámítása
        eigenvalues = np.linalg.eigvals(adj_matrix)

        # SE(G) = sum(|lambda_i|) [cite: 249]
        se_g = np.sum(np.abs(eigenvalues))

        # SEnorm(G) = SE(G) / |Vmod| [cite: 249]
        return float(se_g / n)

    def _get_module_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        for e in self.graph.es[self.graph.incident(node_id, mode="in")]:
            if e["label"] == "contains":
                return self._get_module_of(e.source)
        return None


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
            return 0.0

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

        M_total = np.sum(A) / 2.0  #
        if M_total == 0:
            return 0.0

        deg = np.sum(A, axis=1)
        q_mod = 0.0

        # Q moduláris képlet kiszámítása
        for i in range(n):
            mod_i = self._get_module_of(logical_units[i])
            for j in range(n):
                mod_j = self._get_module_of(logical_units[j])

                # Delta függvény: 1, ha azonos modulban vannak
                if mod_i is not None and mod_i == mod_j:
                    expected_edges = (deg[i] * deg[j]) / (2.0 * M_total)
                    q_mod += A[i, j] - expected_edges

        return float(q_mod / (2.0 * M_total))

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
