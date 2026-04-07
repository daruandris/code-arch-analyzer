import igraph as ig
import math
from code_arch_analyzer.model.evaluation.config import PARAMS, THRESHOLDS
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index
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
        self.max_nr_func = 0.0
        self.max_bc_class = 0.0
        self.max_nr_mod = 0.0
        self.max_bc_mod = 0.0
        self.max_coreness = 0.0
        self._criticality_cache_dirty = True

    def _get_class_vertices(self) -> list:
        index = get_graph_index(self.graph)
        return [
            self.graph.vs[vertex_id]
            for vertex_id in index.get_vertices_of_types(
                ("class", "abstractclass", "interface")
            )
        ]

    def _get_code_bearing_modules(self) -> list:
        index = get_graph_index(self.graph)
        return [
            self.graph.vs[vertex_id]
            for vertex_id in index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, vertex_id) == "code_bearing"
        ]

    @staticmethod
    def _first_present_attr(v: ig.Vertex, *names: str, default=0.0):
        attrs = v.attributes()
        for name in names:
            if name in attrs:
                value = attrs.get(name)
                return default if value is None else value
        return default

    def mark_criticality_cache_dirty(self):
        self._criticality_cache_dirty = True

    def refresh_criticality_cache(self):
        self._precompute_max_criticality()

    def _ensure_criticality_cache(self):
        if self._criticality_cache_dirty:
            self._precompute_max_criticality()

    def _precompute_max_criticality(self):
        index = get_graph_index(self.graph)
        func_ids = index.get_vertices_of_types(("function", "method"))
        class_vertices = self._get_class_vertices()
        modules = [
            self.graph.vs[vertex_id]
            for vertex_id in index.vertices_by_type.get("module", [])
        ]

        self.max_nr_func = max(
            [
                self._first_present_attr(
                    self.graph.vs[vertex_id], "FunctionNR", "NodeRank", default=0.0
                )
                for vertex_id in func_ids
            ],
            default=0.0,
        )
        self.max_bc_class = max(
            [
                self._first_present_attr(v, "ClassBC", default=0.0)
                for v in class_vertices
            ],
            default=0.0,
        )
        self.max_nr_mod = max(
            [
                self._first_present_attr(v, "ModuleNR", "NodeRank", default=0.0)
                for v in modules
            ],
            default=0.0,
        )
        self.max_bc_mod = max(
            [
                self._first_present_attr(v, "ModuleBC", "BC", default=0.0)
                for v in modules
            ],
            default=0.0,
        )
        self.max_coreness = max(
            [self._first_present_attr(v, "Coreness", default=0.0) for v in modules],
            default=0.0,
        )
        self._criticality_cache_dirty = False

    def _calculate_scaled_score(
        self, components: list[tuple[float, float]], penalty: float = 0.0
    ) -> float | None:
        """
        Dinamikusan felskálázza a súlyokat, ha valamelyik metrika hiányzik (None).
        components: (eredeti_súly, metrika_értéke) párosok listája.
        """
        # Csak azokat tartjuk meg, ahol van kiszámolt adat
        valid_components = [(w, v) for w, v in components if v is not None]

        # Ha egyetlen részmetrika sincs, az adott minőségi attribútum sem értelmezhető
        if not valid_components:
            return None

        total_weight = sum(w for w, v in valid_components)
        if total_weight == 0.0:
            return None

        # Visszaskálázott értékek összege
        scaled_score = sum((w / total_weight) * v for w, v in valid_components)

        # Büntetések levonása
        final_score = scaled_score - penalty
        return max(0.0, min(100.0, final_score))

    # --- KRITIKUSSÁG (X) SZÁMÍTÁSA ---

    def _get_x_func(self, v: ig.Vertex) -> float:
        self._ensure_criticality_cache()
        nr = self._first_present_attr(v, "FunctionNR", "NodeRank", default=0.0)
        if self.max_nr_func <= 0.0:
            return 0.0
        return math.log(1.0 + nr) / math.log(1.0 + self.max_nr_func)

    def _get_x_class(self, v: ig.Vertex) -> float:
        self._ensure_criticality_cache()
        bc = self._first_present_attr(v, "ClassBC", default=0.0)
        if self.max_bc_class <= 0.0:
            return 0.0
        return math.log(1.0 + bc) / math.log(1.0 + self.max_bc_class)

    def _get_x_mod(self, v: ig.Vertex) -> float:
        self._ensure_criticality_cache()
        w1, w2, w3 = 0.4, 0.4, 0.2  # [cite: 371]
        nr = self._first_present_attr(v, "ModuleNR", "NodeRank", default=0.0)
        bc = self._first_present_attr(v, "ModuleBC", "BC", default=0.0)
        core = self._first_present_attr(v, "Coreness", default=0.0)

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
        index = get_graph_index(self.graph)
        target_ids = index.get_vertices_of_types(tuple(node_types))
        if len(target_ids) == 0:
            return 0.0

        total_penalty = sum(
            self._calculate_metric_penalty_for_node(
                self.graph.vs[vertex_id], metric_name, threshold
            )
            for vertex_id in target_ids
        )
        pen_g = (total_penalty / len(target_ids)) * 100.0
        return min(100.0, pen_g)

    def get_global_rule_penalty(self, rule_name: str, node_types: list) -> float:
        index = get_graph_index(self.graph)
        target_ids = index.get_vertices_of_types(tuple(node_types))
        if len(target_ids) == 0:
            return 0.0

        total_penalty = sum(
            self._calculate_rule_penalty_for_node(self.graph.vs[vertex_id], rule_name)
            for vertex_id in target_ids
        )
        pen_g = (total_penalty / len(target_ids)) * 100.0
        return min(100.0, pen_g)

    # =========================================================
    # --- P_ NORMALIZÁLT METRIKÁK (LOKÁLIS ÉS MODULSZINTŰ) ---
    # =========================================================
    def calculate_p_clustcoef(self) -> float | None:
        index = get_graph_index(self.graph)
        valid_funcs = [
            self.graph.vs[vertex_id]
            for vertex_id in index.get_vertices_of_types(("function", "method"))
            if (self.graph.vs[vertex_id].attributes().get("FO") or 0.0) >= 2.0
        ]

        if not valid_funcs:
            return None

        cc_values = [v.attributes().get("ClustCoef") for v in valid_funcs]
        valid_cc = [val for val in cc_values if val is not None]

        if not valid_cc:
            return None

        avg_cc = sum(valid_cc) / len(valid_cc)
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
            return None

        total_score = 0.0
        valid_count = 0

        for v in valid_classes:
            lcom4_val = v.attributes().get("LCOM4")

            # Kihagyjuk azokat az osztályokat, amiknek nincs metódusa (None lett az LCOM4)
            if lcom4_val is None:
                continue

            lcom4 = max(1.0, lcom4_val)
            score = 100.0 * math.exp(-gamma * (lcom4 - 1.0))
            total_score += score
            valid_count += 1

        if valid_count == 0:
            return None

        return total_score / valid_count

    def calculate_p_tcc(self) -> float:
        valid_classes = [
            v
            for v in self._get_class_vertices()
            if (v.attributes().get("NOM") or 0.0) >= 2.0
        ]

        if len(valid_classes) < 2:
            return None

        tcc_values = [v.attributes().get("TCC") for v in valid_classes]
        valid_tcc = [val for val in tcc_values if val is not None]

        if len(valid_tcc) < 2:
            return None

        k = 4.5
        avg = sum(valid_tcc) / len(valid_tcc)
        return (1 - math.exp(-k * avg)) * 100.0

    def calculate_p_d(self) -> float:
        modules = self._get_code_bearing_modules()

        # Csak azokat a modulokat vesszük figyelembe, amelyeknek van értelmes D értéke
        valid_d_values = [
            v.attributes().get("D")
            for v in modules
            if v.attributes().get("D") is not None
        ]

        if not valid_d_values:
            return None

        avg_d = sum(valid_d_values) / len(valid_d_values)
        return (1.0 - avg_d) * 100.0

    # ==================================
    # --- GLOBÁLIS METRIKÁK (P_G) ---
    # ==================================

    def calculate_p_pc(self) -> float:
        pc = self.graph["PC"] if "PC" in self.graph.attributes() else None
        if pc is None:
            return None
        return (1.0 - pc) * 100.0

    def calculate_p_clustcost(self) -> float:
        clc = (
            self.graph["ClustCost"] if "ClustCost" in self.graph.attributes() else None
        )
        if clc is None:
            return None

        index = get_graph_index(self.graph)
        v_func_total = len(index.get_vertices_of_types(("function", "method")))
        e_call_unique = len(
            {
                (index.edge_sources[edge_id], index.edge_targets[edge_id])
                for edge_id in index.edge_ids_by_label.get("calls", ())
            }
        )

        if e_call_unique == 0 or v_func_total == 0:
            return None

        lam = PARAMS.get("lambda_cost", 2)
        max_possible_cost = e_call_unique * (v_func_total**lam)

        ratio = clc / max_possible_cost if max_possible_cost > 0 else 0.0
        score = (1.0 - ratio) * 100.0
        return max(0.0, min(100.0, score))

    def calculate_p_mq(self) -> float:
        mq = self.graph["MQ"] if "MQ" in self.graph.attributes() else None
        if mq is None:
            return None

        v_mod = len(self._get_code_bearing_modules())
        if v_mod <= 1:
            return None

        return (mq / v_mod) * 100.0

    def calculate_p_degeneracy(self) -> float:
        deg = (
            self.graph["Degeneracy"]
            if "Degeneracy" in self.graph.attributes()
            else None
        )
        if deg is None:
            return None
        v_mod = len(self._get_code_bearing_modules())
        delta = 1.0  # Hangolható

        if v_mod <= 1:
            return None

        return 100.0 * math.exp(-delta * (deg / v_mod))

    def calculate_p_q(self) -> float:
        q = self.graph["Q"] if "Q" in self.graph.attributes() else None
        if q is None:
            return None

        alpha = 10.0
        return 100.0 * (1.0 / (1.0 + math.exp(-alpha * (q - 0.15))))

    # =========================================================
    # --- VÉGSŐ MINŐSÉGI ATTRIBÚTUMOK (P1 - P7) ---
    # =========================================================

    def calculate_p1_modularity(self) -> float:
        p_q = self.calculate_p_q()
        p_mq = self.calculate_p_mq()
        p_clustcost = self.calculate_p_clustcost()

        components = [(0.35, p_q), (0.35, p_mq), (0.30, p_clustcost)]
        return self._calculate_scaled_score(components)

    def calculate_p2_complexity(self) -> float | None:
        p_tcc = self.calculate_p_tcc()
        p_lcom4 = self.calculate_p_lcom4()
        p_clustcoef = self.calculate_p_clustcoef()

        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )
        pen_rfc = self.get_global_metric_penalty(
            "RFC", THRESHOLDS["RFC_max"], ["class"]
        )
        pen_nom = self.get_global_metric_penalty(
            "NOM", THRESHOLDS["NOM_max"], ["class", "interface", "abstractclass"]
        )

        components = [(0.4, p_tcc), (0.3, p_lcom4), (0.3, p_clustcoef)]
        total_penalty = 0.4 * pen_cbo + 0.4 * pen_rfc + 0.2 * pen_nom

        return self._calculate_scaled_score(components, penalty=total_penalty)

    def calculate_p3_understandability(self) -> float | None:
        p_d = self.calculate_p_d()
        p_clustcoef = self.calculate_p_clustcoef()

        pen_dit = self.get_global_metric_penalty(
            "DIT", THRESHOLDS["DIT_max"], ["class"]
        )
        pen_noc = self.get_global_metric_penalty(
            "NOC", THRESHOLDS["NOC_max"], ["class"]
        )

        components = [(0.6, p_d), (0.4, p_clustcoef)]
        total_penalty = 0.5 * pen_dit + 0.5 * pen_noc

        return self._calculate_scaled_score(components, penalty=total_penalty)

    def calculate_p4_reusability(self) -> float | None:
        p_q = self.calculate_p_q()
        p_mq = self.calculate_p_mq()
        p_clustcost = self.calculate_p_clustcost()
        p_d = self.calculate_p_d()

        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )
        pen_dip = self.get_global_rule_penalty("Rule_DIP", ["class", "module"])
        pen_isp = self.get_global_rule_penalty(
            "Rule_ISP", ["interface", "abstractclass"]
        )

        components = [(0.175, p_q), (0.175, p_mq), (0.15, p_clustcost), (0.5, p_d)]
        total_penalty = pen_cbo + pen_dip + (pen_isp * 0.5)

        return self._calculate_scaled_score(components, penalty=total_penalty)

    def calculate_p5_adaptability(self) -> float | None:
        p_degeneracy = self.calculate_p_degeneracy()
        p_d = self.calculate_p_d()
        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )

        components = [(0.7, p_degeneracy), (0.3, p_d)]
        total_penalty = pen_cbo

        return self._calculate_scaled_score(components, penalty=total_penalty)

    def calculate_p6_testability(self) -> float:
        p_lcom4 = self.calculate_p_lcom4()
        p_tcc = self.calculate_p_tcc()
        pen_lod = self.get_global_rule_penalty("Rule_LoD", ["class"])

        components = [(0.5, p_lcom4), (0.5, p_tcc)]

        return self._calculate_scaled_score(components, penalty=pen_lod)

    def calculate_p7_resilience(self) -> float | None:
        p_pc = self.calculate_p_pc()
        p_degeneracy = self.calculate_p_degeneracy()

        pen_sdp = self.get_global_rule_penalty("Rule_SDP", ["module"])
        pen_cbo = self.get_global_metric_penalty(
            "CBO", THRESHOLDS["CBO_max"], ["class"]
        )

        components = [(0.7, p_pc), (0.3, p_degeneracy)]
        total_penalty = pen_sdp + pen_cbo

        p7_raw = self._calculate_scaled_score(components, penalty=total_penalty)

        # Ha a _calculate_scaled_score None-t adott vissza, nem tudjuk tovább vizsgálni
        if p7_raw is None:
            return None

        # ADP szabály megsértésének ellenőrzése (csak a legvégén felez)
        adp_passed = (
            self.graph["Rule_ADP_passed"]
            if "Rule_ADP_passed" in self.graph.attributes()
            else True
        )
        if not adp_passed:
            return p7_raw / 2.0

        return p7_raw
