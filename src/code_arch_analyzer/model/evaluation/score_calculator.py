import igraph as ig
import math
from code_arch_analyzer.model.evaluation.config import THRESHOLDS, PARAMS


class ScoreCalculator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    def _get_class_vertices(self) -> list:
        return [
            v
            for v in self.graph.vs
            if v["type"] in ["class", "abstractclass", "interface"]
        ]
    def _get_leaf_module_vertices(self) -> list:
        modules = self._get_module_vertices()
        leaf_modules = []
        for m in modules:
            is_leaf = False
            for edge_id in self.graph.incident(m.index, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains":
                    target_v = self.graph.vs[e.target]
                    if target_v["type"] in ["class", "abstractclass", "interface", "function", "method", "attribute"]:
                        is_leaf = True
                        break
            if is_leaf:
                leaf_modules.append(m)
        return leaf_modules

    def calculate_p_clustcoef(self) -> float:
        # Összes függvény/metódus kigyűjtése
        v_func = [v for v in self.graph.vs if v["type"] in ["function", "method"]]
        if not v_func:
            return 100.0

        # Csak a releváns értékek kiszűrése (nem None és > 0)
        valid_values = [
            v["ClustCoef"] 
            for v in v_func 
            if "ClustCoef" in v.attributes() 
               and v["ClustCoef"] is not None 
               and v["ClustCoef"] > 0
        ]

        if not valid_values:
            return 100.0 

        return (sum(valid_values) / len(valid_values)) * 100.0

    def calculate_p_nom(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        compliant = sum(
            1
            for v in classes
            if v.attributes().get("NOM", 0.0) <= THRESHOLDS["NOM_max"]
        )
        return (compliant / len(classes)) * 100.0

    def calculate_p_dit(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        compliant = sum(
            1
            for v in classes
            if v.attributes().get("DIT", 0.0) <= THRESHOLDS["DIT_max"]
        )
        return (compliant / len(classes)) * 100.0

    def calculate_p_cbo(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        compliant = sum(
            1
            for v in classes
            if v.attributes().get("CBO", 0.0) <= THRESHOLDS["CBO_max"]
        )
        return (compliant / len(classes)) * 100.0

    def calculate_p_rfc(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        compliant = sum(
            1
            for v in classes
            if v.attributes().get("RFC", 0.0) <= THRESHOLDS["RFC_max"]
        )
        return (compliant / len(classes)) * 100.0

    def calculate_p_noc(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        compliant = sum(
            1
            for v in classes
            if v.attributes().get("NOC", 0.0) <= THRESHOLDS["NOC_max"]
        )
        return (compliant / len(classes)) * 100.0

    def calculate_p_lcom4(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        compliant = sum(1 for v in classes if v.attributes().get("LCOM4", 0.0) <= 1.0)
        return (compliant / len(classes)) * 100.0

    def calculate_p_tcc(self) -> float:
        classes = self._get_class_vertices()
        if not classes:
            return 100.0
        total_tcc = sum(v.attributes().get("TCC", 0.0) for v in classes)
        return (total_tcc / len(classes)) * 100.0

    def _get_module_vertices(self) -> list:
        return [v for v in self.graph.vs if v["type"] == "module"]

    def calculate_p_d(self) -> float:
        # Az MQ-nál megírt levélmodul szűrőt használjuk!
        modules = self._get_leaf_module_vertices()
        if not modules:
            return 100.0

        avg_d = sum(v.attributes().get("D", 0.0) for v in modules) / len(modules)
        return (1.0 - avg_d) * 100.0

    def calculate_p_mr(self) -> float:
        modules = self._get_leaf_module_vertices()
        if not modules:
            return 100.0

        target_mr = 2.0 # Ennél az értéknél tekintjük kiválónak a moduláris arányt
        total_score = 0.0
        for v in modules:
            mr = v.attributes().get("Mr", 0.0)
            if mr == -1.0 or mr >= target_mr: # -1.0 a végtelen (nincs külső kapcsolat)
                total_score += 100.0
            else:
                # Lineáris skálázás a célértékig
                total_score += (mr / target_mr) * 100.0

        return total_score / len(modules)

    def calculate_p_bc(self) -> float:
        modules = self._get_module_vertices()

        valid_bc = [
            v["BC"] for v in modules if "BC" in v.attributes() and v["BC"] is not None
        ]
        n = len(valid_bc)
        if n == 0:
            return 100.0

        avg_bc = sum(valid_bc) / n
        return (1.0 - avg_bc) * 100.0

    def get_avg_module_metric(self, metric_name: str) -> float:
        modules = self._get_module_vertices()
        valid_vals = [
            v[metric_name]
            for v in modules
            if metric_name in v.attributes() and v[metric_name] is not None
        ]
        if not valid_vals:
            return 0.0
        return sum(valid_vals) / len(valid_vals)

    def calculate_p_den(self) -> float:
        den = self.graph["Den"] if "Den" in self.graph.attributes() else 0.0
        v_count = len(self._get_module_vertices())
        
        if v_count <= 1:
            return 100.0
            
        # A sűrűséget felszorozzuk a csúcsok számának gyökével a büntetés kiegyenlítésére
        adjusted_den = den * math.sqrt(v_count)
        return max(0.0, (1.0 - adjusted_den) * 100.0)

    def calculate_p_pc(self) -> float:
        pc = self.graph["PC"] if "PC" in self.graph.attributes() else 0.0
        return (1.0 - pc) * 100.0

    def calculate_p_clustcost(self) -> float:
        clc = self.graph["ClustCost"] if "ClustCost" in self.graph.attributes() else 0.0
        v_func = sum(1 for v in self.graph.vs if v["type"] in ["function", "method"])
        e_call = sum(1 for e in self.graph.es if e["label"] == "calls")
        lam = PARAMS.get("lambda_cost", 2)

        if e_call == 0 or v_func == 0:
            return 100.0

        # Eredeti, elméleti maximum szerinti nevező 
        denominator = e_call * (v_func ** lam)

        ratio = clc / denominator
        
        # Érzékenyítés: ha a ratio pici (ami gyakori), a gyökös skálázás "lehúzza" a pontot,
        # hogy ne legyen minden 99.9%. (pl. 0.01-ből 0.1 lesz, ami 90 pontot ad 99 helyett)
        score = (1.0 - math.sqrt(ratio)) * 100.0
        return max(0.0, min(100.0, score))
    
    def calculate_p_mq(self) -> float:
        mq = self.graph["MQ"] if "MQ" in self.graph.attributes() else 0.0
        leaf_modules = self._get_leaf_module_vertices()

        if not leaf_modules:
            return 0.0
            
        avg_cf = mq / len(leaf_modules)
        # Négyzetes erősítés: 0.5-ös átlagos CF esetén csak 25 pontot ad
        return (avg_cf ** 2) * 100.0
