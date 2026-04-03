import igraph as ig
import math
from code_arch_analyzer.model.evaluation.config import THRESHOLDS, PARAMS
from code_arch_analyzer.model.evaluation.graph_utils import (
    get_module_category,
    is_data_class,
)


class ScoreCalculator:
    def __init__(self, graph: ig.Graph, alpha: float = 1.0):
        self.graph = graph
        self.alpha = alpha  # Büntetés szorzója (penalizációs faktor)
        self._precompute_max_criticality()

    def _get_class_vertices(self) -> list:
        return [
            v
            for v in self.graph.vs
            if v["type"] in ["class", "abstractclass", "interface"]
        ]

    def _get_code_bearing_modules(self) -> list:
        # Csak a tényleges kódot tartalmazó modulok kigyűjtése [cite: 349]
        return [
            v
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]

    def _precompute_max_criticality(self):
        self.max_nr_func = max(
            [
                v.attributes().get("NodeRank", 0.0) or 0.0
                for v in self.graph.vs
                if v["type"] in ["function", "method"]
            ],
            default=0.0,
        )
        self.max_bc_class = max(
            [
                v.attributes().get("ClassBC", 0.0) or 0.0
                for v in self._get_class_vertices()
            ],
            default=0.0,
        )
        modules = [v for v in self.graph.vs if v["type"] == "module"]
        self.max_nr_mod = max(
            [v.attributes().get("NodeRank", 0.0) or 0.0 for v in modules], default=0.0
        )
        self.max_bc_mod = max(
            [v.attributes().get("BC", 0.0) or 0.0 for v in modules], default=0.0
        )
        self.max_coreness = max(
            [v.attributes().get("Coreness", 0.0) or 0.0 for v in modules], default=0.0
        )

    # --- KRITIKUSSÁG (X) SZÁMÍTÁSA ---

    def _get_x_func(self, v: ig.Vertex) -> float:
        nr = v.attributes().get("NodeRank", 0.0) or 0.0
        if self.max_nr_func <= 0.0:
            return 0.0
        return math.log(1.0 + nr) / math.log(1.0 + self.max_nr_func)

    def _get_x_class(self, v: ig.Vertex) -> float:
        bc = v.attributes().get("ClassBC", 0.0) or 0.0
        if self.max_bc_class <= 0.0:
            return 0.0
        return math.log(1.0 + bc) / math.log(1.0 + self.max_bc_class)

    def _get_x_mod(self, v: ig.Vertex) -> float:
        w1, w2, w3 = 0.4, 0.4, 0.2  # [cite: 371]
        nr = v.attributes().get("NodeRank", 0.0) or 0.0
        bc = v.attributes().get("BC", 0.0) or 0.0
        core = v.attributes().get("Coreness", 0.0) or 0.0

        t1 = (
            (math.log(1.0 + nr) / math.log(1.0 + self.max_nr_mod))
            if self.max_nr_mod > 0
            else 0.0
        )
        t2 = (
            (math.log(1.0 + bc) / math.log(1.0 + self.max_bc_mod))
            if self.max_bc_mod > 0
            else 0.0
        )
        t3 = (core / self.max_coreness) if self.max_coreness > 0 else 0.0

        return w1 * t1 + w2 * t2 + w3 * t3

    # --- BÜNTETÉSEK (PENALTIES) SZÁMÍTÁSA ---

    def _calculate_class_penalty(
        self, v: ig.Vertex, metric_value: float, threshold: float
    ) -> float:
        if metric_value <= threshold or threshold == 0.0:
            return 0.0

        delta_m = (metric_value - threshold) / threshold  # [cite: 367]
        x_class = self._get_x_class(v)

        pen_m = delta_m * (1.0 + self.alpha * x_class)  # [cite: 372]

        # Opcionális vizualizációs / aggregációs adat mentése
        if "penalties" not in v.attributes() or v["penalties"] is None:
            v["penalties"] = 0.0
        v["penalties"] += pen_m

        return pen_m

    # =========================================================
    # --- P_ NORMALIZÁLT METRIKÁK (LOKÁLIS ÉS MODULSZINTŰ) ---
    # =========================================================
    def calculate_p_clustcoef(self) -> float:
        valid_funcs = [
            v
            for v in self.graph.vs
            if v["type"] in ["function", "method"]
            and v.attributes().get("FO", 0.0) >= 2.0
        ]

        if not valid_funcs:
            return 100.0

        total_cc = sum(v.attributes().get("ClustCoef", 0.0) or 0.0 for v in valid_funcs)
        avg_cc = total_cc / len(valid_funcs)

        return (1.0 - avg_cc) * 100.0

    def calculate_p_lcom4(self) -> float:
        gamma = 0.5
        valid_classes = [
            v
            for v in self.graph.vs
            # CSAK 'class' típus! abstractclass is ki van zárva a doksi szerint
            if v["type"] == "class" and not is_data_class(self.graph, v.index)
        ]

        if not valid_classes:
            return 100.0

        total_score = 0.0
        for v in valid_classes:
            lcom4 = max(1.0, v.attributes().get("LCOM4", 1.0))
            score = 100.0 * math.exp(-gamma * (lcom4 - 1.0))
            total_score += score

        return total_score / len(valid_classes)

    def calculate_p_tcc(self) -> float:
        valid_classes = [
            v
            for v in self._get_class_vertices()
            if v.attributes().get("NOM", 0.0) >= 2.0
        ]

        if not valid_classes:
            return 100.0

        total_tcc = sum(
            (
                v.attributes().get("TCC")
                if v.attributes().get("TCC") is not None
                else 0.0
            )
            for v in valid_classes
        )
        return (total_tcc / len(valid_classes)) * 100.0

    def calculate_p_d(self) -> float:
        modules = self._get_code_bearing_modules()
        valid_modules = []

        for m in modules:
            class_count = sum(
                1
                for edge_id in self.graph.incident(m.index, mode="out")
                if self.graph.es[edge_id]["label"] == "contains"
                and self.graph.vs[self.graph.es[edge_id].target]["type"]
                in ["class", "abstractclass", "interface"]
            )
            if class_count > 0:
                valid_modules.append(m)

        if not valid_modules:
            return 100.0

        avg_d = sum(v.attributes().get("D", 0.0) for v in modules) / len(modules)
        return (1.0 - avg_d) * 100.0

    def calculate_p_mr(self) -> float:
        modules = self._get_code_bearing_modules()
        if not modules:
            return 100.0

        kopt = 0.8  # [cite: 356]
        total_score = 0.0
        valid_count = 0

        for v in modules:
            mr = v.attributes().get("Mr", 0.0)
            if mr == -1.0:  # Végtelen (nincs külső csatolás)
                total_score += 100.0
                valid_count += 1
            elif mr >= 0:
                total_score += 100.0 * (1.0 - math.exp(-kopt * mr))
                valid_count += 1

        if valid_count == 0:
            return 100.0
        return total_score / valid_count

    # ==================================
    # --- GLOBÁLIS METRIKÁK (P_G) ---
    # ==================================

    def calculate_p_pc(self) -> float:
        pc = self.graph["PC"] if "PC" in self.graph.attributes() else 0.0
        return (1.0 - pc) * 100.0

    def calculate_p_clustcost(self) -> float:
        clc = self.graph["ClustCost"] if "ClustCost" in self.graph.attributes() else 0.0

        # Összes függvény/metódus a projektben
        v_func_total = len(
            [v for v in self.graph.vs if v["type"] in ["function", "method"]]
        )

        # Egyedi hívások megszámlálása
        unique_calls = set()
        for e in self.graph.es.select(label="calls"):
            unique_calls.add((e.source, e.target))
        e_call_unique = len(unique_calls)

        # Ha nincs hívás, vagy nincs függvény -> Tökéletes költség (100%)
        if e_call_unique == 0 or v_func_total == 0:
            return 100.0

        lam = PARAMS.get("lambda_cost", 2)
        # Az elméleti legrosszabb eset (minden hívás modulon kívüli) a viszonyítási alap
        max_possible_cost = e_call_unique * (v_func_total**lam)

        ratio = clc / max_possible_cost if max_possible_cost > 0 else 0.0
        score = (1.0 - ratio) * 100.0
        return max(0.0, min(100.0, score))

    def calculate_p_mq(self) -> float:
        mq = self.graph["MQ"] if "MQ" in self.graph.attributes() else 0.0
        v_mod = len(self._get_code_bearing_modules())

        if v_mod == 0:
            return 0.0

        divisor = math.log(v_mod + math.e)
        return (mq / divisor) * 100.0

    def calculate_p_cs(self) -> float:
        cs = self.graph["CS"] if "CS" in self.graph.attributes() else 0.0
        return max(0.0, (1.0 - cs) * 100.0)

    def calculate_p_degeneracy(self) -> float:
        deg = (
            self.graph["Degeneracy"] if "Degeneracy" in self.graph.attributes() else 0.0
        )
        v_mod = len(self._get_code_bearing_modules())
        delta = 1.0  # Hangolható

        if v_mod == 0:
            return 100.0
        return 100.0 * math.exp(-delta * (deg / v_mod))

    def calculate_p_q(self) -> float:
        logical_units = [
            v
            for v in self.graph.vs
            if v["type"] in ["class", "abstractclass", "function"]
        ]
        if not logical_units:
            return 100.0
        q = self.graph["Q"] if "Q" in self.graph.attributes() else 0.0
        alpha = 10.0

        return 100.0 * (1.0 / (1.0 + math.exp(-alpha * (q - 0.15))))

    def calculate_p_dl(self) -> float:
        dl_norm = self.graph["DL"] if "DL" in self.graph.attributes() else 0.0
        return dl_norm * 100.0

    def calculate_p_se(self) -> float:
        se_norm = self.graph["SE"] if "SE" in self.graph.attributes() else 0.0
        beta = 2.0  # [cite: 364]

        return 100.0 * math.exp(-beta * se_norm)
