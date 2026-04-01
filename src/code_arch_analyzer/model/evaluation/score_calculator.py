import igraph as ig
from code_arch_analyzer.model.evaluation.config import THRESHOLDS


class ScoreCalculator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    def calculate_p_nom(self) -> float:
        class_vertices = [
            v
            for v in self.graph.vs
            if v["type"] in ["class", "abstractclass", "extclass"]
        ]
        if not class_vertices:
            return 100.0

        compliant_count = sum(
            1
            for v in class_vertices
            if v.attributes().get("NOM", 0) <= THRESHOLDS["NOM_max"]
        )
        return (compliant_count / len(class_vertices)) * 100.0

    # Ide jön majd a többi (calculate_p_dit, calculate_p_cbo, stb.)
