import igraph as ig
from code_arch_analyzer.model.evaluation.config import THRESHOLDS

class ScoreCalculator:    
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    def _get_class_vertices(self) -> list:
        return [v for v in self.graph.vs if v["type"] in ["class", "abstractclass", "interface"]]

    def calculate_p_cc(self) -> float:
        v_func = [v for v in self.graph.vs if v["type"] in ["function", "method"]]
        if not v_func: return 100.0
        return (sum(v.attributes().get("CC", 0.0) for v in v_func) / len(v_func)) * 100.0

    def calculate_p_nom(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        compliant = sum(1 for v in classes if v.attributes().get("NOM", 0.0) <= THRESHOLDS["NOM_max"])
        return (compliant / len(classes)) * 100.0

    def calculate_p_dit(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        compliant = sum(1 for v in classes if v.attributes().get("DIT", 0.0) <= THRESHOLDS["DIT_max"])
        return (compliant / len(classes)) * 100.0

    def calculate_p_cbo(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        compliant = sum(1 for v in classes if v.attributes().get("CBO", 0.0) <= THRESHOLDS["CBO_max"])
        return (compliant / len(classes)) * 100.0

    def calculate_p_rfc(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        compliant = sum(1 for v in classes if v.attributes().get("RFC", 0.0) <= THRESHOLDS["RFC_max"])
        return (compliant / len(classes)) * 100.0

    def calculate_p_noc(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        compliant = sum(1 for v in classes if v.attributes().get("NOC", 0.0) <= THRESHOLDS["NOC_max"])
        return (compliant / len(classes)) * 100.0

    def calculate_p_lcom4(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        # LCOM4 akkor tökéletes, ha 1 összefüggő komponens van az osztályban
        compliant = sum(1 for v in classes if v.attributes().get("LCOM4", 0.0) == 1.0)
        return (compliant / len(classes)) * 100.0

    def calculate_p_tcc(self) -> float:
        classes = self._get_class_vertices()
        if not classes: return 100.0
        total_tcc = sum(v.attributes().get("TCC", 0.0) for v in classes)
        return (total_tcc / len(classes)) * 100.0