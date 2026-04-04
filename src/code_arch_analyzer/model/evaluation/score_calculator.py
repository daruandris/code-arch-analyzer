import igraph as ig
import math
from code_arch_analyzer.model.evaluation.config import PARAMS, THRESHOLDS
from code_arch_analyzer.model.evaluation.graph_utils import (
    get_module_category,
    is_data_class,
)


class ScoreCalculator:
    def __init__(self, graph: ig.Graph, alpha: float = 1.0):
        self.graph = graph
        self.alpha = alpha  # Büntetés szorzója (penalizációs faktor)
        self.rule_weights = {
            "Rule_SDP": 0.8,
            "Rule_DIP": 0.6,
            "Rule_ISP": 0.5,
            "Rule_LoD": 0.4,
        }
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

    def _calculate_metric_penalty_for_node(
        self, v: ig.Vertex, metric_name: str, threshold: float
    ) -> float:
        val = v.attributes().get(metric_name, 0.0) or 0.0
        if val <= threshold or threshold == 0.0:
            return 0.0

        # Delta M kiszámítása
        delta_m = (val - threshold) / threshold

        # NOC és DIT mentesül a kritikusság alól
        if metric_name in ["NOC", "DIT"]:
            return delta_m

        # Többi metrika esetén szorzunk a kritikussággal
        x_val = 0.0
        if v["type"] in ["class", "abstractclass", "interface"]:
            x_val = self._get_x_class(v)
        elif v["type"] in ["function", "method"]:
            x_val = self._get_x_func(v)
        elif v["type"] == "module":
            x_val = self._get_x_mod(v)

        return delta_m * (1.0 + self.alpha * x_val)

    def _calculate_rule_penalty_for_node(self, v: ig.Vertex, rule_name: str) -> float:
        violations = v.attributes().get("violations", []) or []
        if rule_name not in violations:
            return 0.0

        beta = self.rule_weights.get(rule_name, 0.5)

        x_val = 0.0
        if v["type"] in ["class", "abstractclass", "interface"]:
            x_val = self._get_x_class(v)
        elif v["type"] == "module":
            x_val = self._get_x_mod(v)

        return beta * (1.0 + self.alpha * x_val)

    def get_global_metric_penalty(
        self, metric_name: str, threshold: float, node_types: list
    ) -> float:
        targets = self.graph.vs.select(type_in=node_types)
        if len(targets) == 0:
            return 0.0

        total_penalty = sum(
            self._calculate_metric_penalty_for_node(v, metric_name, threshold)
            for v in targets
        )
        pen_g = (total_penalty / len(targets)) * 100.0
        return min(100.0, pen_g)

    def get_global_rule_penalty(self, rule_name: str, node_types: list) -> float:
        targets = self.graph.vs.select(type_in=node_types)
        if len(targets) == 0:
            return 0.0

        total_penalty = sum(
            self._calculate_rule_penalty_for_node(v, rule_name) for v in targets
        )
        pen_g = (total_penalty / len(targets)) * 100.0
        return min(100.0, pen_g)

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
        k = 4.5
        avg = total_tcc / len(valid_classes)
        return (1 - math.exp(-k * avg)) * 100.0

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
            return 100.0

        return (mq / v_mod) * 100.0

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

    # =========================================================
    # --- VÉGSŐ MINŐSÉGI ATTRIBÚTUMOK (P1 - P7) ---
    # =========================================================

    def calculate_p1_modularity(self) -> float:
        p_q = self.calculate_p_q()
        p_mq = self.calculate_p_mq()
        p_dl = self.calculate_p_dl()
        p_clustcost = self.calculate_p_clustcost()

        p1 = 0.35 * max(p_q, p_mq) + 0.35 * p_dl + 0.3 * p_clustcost
        return max(0.0, min(100.0, p1))

    def calculate_p2_complexity(self) -> float:
        p_tcc = self.calculate_p_tcc()
        p_lcom4 = self.calculate_p_lcom4()
        p_clustcoef = (
            self.calculate_p_clustcoef()
        )  # Dokumentumban PTCG-ként jelölve, valószínűleg ClustCoef

        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )
        pen_rfc = self.get_global_metric_penalty(
            "RFC", THRESHOLDS["RFC_max"], ["class"]
        )
        pen_nom = self.get_global_metric_penalty(
            "NOM", THRESHOLDS["NOM_max"], ["class", "interface", "abstractclass"]
        )

        p2 = (
            0.4 * p_tcc
            + 0.3 * p_lcom4
            + 0.3 * p_clustcoef
            - 0.4 * pen_cbo
            - 0.4 * pen_rfc
            - 0.2 * pen_nom
        )
        return max(0.0, min(100.0, p2))

    def calculate_p3_understandability(self) -> float:
        p_d = self.calculate_p_d()
        p_clustcoef = self.calculate_p_clustcoef()

        pen_dit = self.get_global_metric_penalty(
            "DIT", THRESHOLDS["DIT_max"], ["class"]
        )
        pen_noc = self.get_global_metric_penalty(
            "NOC", THRESHOLDS["NOC_max"], ["class"]
        )

        p3 = 0.6 * p_d + 0.4 * p_clustcoef - 0.5 * pen_dit - 0.5 * pen_noc
        return max(0.0, min(100.0, p3))

    def calculate_p4_reusability(self) -> float:
        p_q = self.calculate_p_q()
        p_mq = self.calculate_p_mq()
        p_dl = self.calculate_p_dl()
        p_clustcost = self.calculate_p_clustcost()
        p_d = self.calculate_p_d()

        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )
        pen_dip = self.get_global_rule_penalty("Rule_DIP", ["class", "module"])
        pen_isp = self.get_global_rule_penalty(
            "Rule_ISP", ["interface", "abstractclass"]
        )

        p4 = (
            0.175 * max(p_q, p_mq)
            + 0.175 * p_dl
            + 0.15 * p_clustcost
            + 0.5 * p_d
            - pen_cbo
            - pen_dip
            - (pen_isp * 0.5)
        )
        return max(0.0, min(100.0, p4))

    def calculate_p5_adaptability(self) -> float:
        p_degeneracy = self.calculate_p_degeneracy()
        p_d = self.calculate_p_d()
        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )

        p5 = 0.7 * p_degeneracy + 0.3 * p_d - pen_cbo
        return max(0.0, min(100.0, p5))

    def calculate_p6_testability(self) -> float:
        p_lcom4 = self.calculate_p_lcom4()
        p_tcc = self.calculate_p_tcc()
        pen_lod = self.get_global_rule_penalty("Rule_LoD", ["class"])

        p6 = 0.5 * p_lcom4 + 0.5 * p_tcc - pen_lod
        return max(0.0, min(100.0, p6))

    def calculate_p7_resilience(self) -> float:
        p_pc = self.calculate_p_pc()
        p_degeneracy = self.calculate_p_degeneracy()

        pen_sdp = self.get_global_rule_penalty("Rule_SDP", ["module"])
        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )

        p7_raw = 0.7 * p_pc + 0.3 * p_degeneracy - pen_sdp - pen_cbo
        p7_raw = max(0.0, min(100.0, p7_raw))

        # ADP szabály megsértésének ellenőrzése (csak a legvégén felez)
        adp_passed = (
            self.graph["Rule_ADP_passed"]
            if "Rule_ADP_passed" in self.graph.attributes()
            else True
        )
        if not adp_passed:
            return p7_raw / 2.0

        return p7_raw
