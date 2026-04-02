from code_arch_analyzer.model.evaluation.metrics.base_metric import GlobalMetric
from code_arch_analyzer.model.evaluation.config import PARAMS


class DensityMetric(GlobalMetric):
    def calculate(self) -> float:
        modules = [v.index for v in self.graph.vs if v["type"] == "module"]
        v_mod = len(modules)

        if v_mod <= 1:
            return 0.0

        e_imp = 0
        for edge in self.graph.es:
            if edge["label"] == "imports":
                src_type = self.graph.vs[edge.source]["type"]
                tgt_type = self.graph.vs[edge.target]["type"]
                if src_type == "module" and tgt_type == "module":
                    e_imp += 1

        return float(e_imp) / (v_mod * (v_mod - 1))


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


class ClCMetric(GlobalMetric):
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
    def calculate(self) -> float:
        modules = [v.index for v in self.graph.vs if v["type"] == "module"]
        if not modules:
            return 0.0

        mq_g = 0.0

        for m in modules:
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
