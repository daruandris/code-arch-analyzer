from code_arch_analyzer.model.evaluation.metrics.base_metric import GlobalMetric
from code_arch_analyzer.model.evaluation.config import PARAMS


class DensityMetric(GlobalMetric):
    def _is_leaf_module(self, module_id: int) -> bool:
        for edge_id in self.graph.incident(module_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_v = self.graph.vs[e.target]
                # Minden olyan típust nézünk, ami érdemi kódot képvisel
                if target_v["type"] in ["class", "abstractclass", "interface", "function", "method", "attribute"]:
                    return True
        return False

    def _get_module_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] == "module":
            return node_id
        
        # Rekurzívan követjük a 'contains' éleket befelé (a szülő felé)
        for edge_id in self.graph.incident(node_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                return self._get_module_of(e.source)
        return None

    def calculate(self) -> float:
        # Csak a tényleges kódot tartalmazó (levél) modulokat vesszük alapul
        leaf_modules = [
            v.index for v in self.graph.vs 
            if v["type"] == "module" and self._is_leaf_module(v.index)
        ]
        v_mod_count = len(leaf_modules)

        # Ha nincs legalább két modul, a sűrűség 0
        if v_mod_count <= 1:
            return 0.0

        # Egyedi moduláris függőségi párok gyűjtése (forrás_modul, cél_modul)
        unique_dependencies = set()

        for edge in self.graph.es:
            # Csak az imports éleket vizsgáljuk a moduláris függőségi gráfhoz
            if edge["label"] == "imports":
                src_mod = self._get_module_of(edge.source)
                tgt_mod = self._get_module_of(edge.target)

                # Csak akkor számít, ha:
                # 1. Mindkét végpont egyértelműen beazonosítható modulhoz tartozik
                # 2. Nem ugyanazon a modulon belüli hivatkozás
                # 3. Mindkét modul a kódot tartalmazó (levél) modulok közé tartozik
                if (src_mod is not None and tgt_mod is not None and 
                    src_mod != tgt_mod and 
                    src_mod in leaf_modules and tgt_mod in leaf_modules):
                    unique_dependencies.add((src_mod, tgt_mod))

        e_imp_count = len(unique_dependencies)
        
        # A sűrűség kiszámítása a lehetséges összes modul-pár arányában
        return float(e_imp_count) / (v_mod_count * (v_mod_count - 1))

class PCMetric(GlobalMetric):
    def calculate(self) -> float:
        v_total = self.graph.vcount()
        if v_total == 0:
            return 0.0

        reachable_counts = self.graph.neighborhood_size(
            vertices=self.graph.vs, order=v_total, mode="out"
        )
        e_tc = sum(reachable_counts)

        return float(e_tc) / (v_total * v_total)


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
                if target_v["type"] in ["class", "abstractclass", "interface", "function", "method", "attribute"]:
                    return True
        return False

    def calculate(self) -> float:
        # Csak a levélmodulokat (tényleges kódot tartalmazókat) szűrjük ki
        leaf_modules = [
            v.index for v in self.graph.vs 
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