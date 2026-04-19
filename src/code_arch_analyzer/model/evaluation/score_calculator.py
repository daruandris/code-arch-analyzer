import math

import igraph as ig

from code_arch_analyzer.model.evaluation.config import (
    CRITICALITY_CONFIG,
    MODULE_DEPENDENCY_EDGE_LABELS,
    NORMALIZATION_PARAMS,
    PARAMS,
    PENALTY_CONFIG,
    QUALITY_ATTRIBUTE_CONFIG,
    THRESHOLDS,
)
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index
from code_arch_analyzer.model.evaluation.graph_utils import (
    get_module_category,
    is_data_class,
)


class ScoreCalculator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.max_nr_func = 0.0
        self.max_bc_class = 0.0
        self.max_nr_mod = 0.0
        self.max_bc_mod = 0.0
        self.max_coreness = 0.0
        self._criticality_cache_dirty = True

    def _get_class_vertices(self) -> list[ig.Vertex]:
        index = get_graph_index(self.graph)
        return [
            self.graph.vs[vertex_id]
            for vertex_id in index.get_vertices_of_types(
                ("class", "abstractclass", "interface")
            )
        ]

    def _get_code_bearing_module_ids(self) -> list[int]:
        index = get_graph_index(self.graph)
        return [
            module_id
            for module_id in index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]

    def _get_code_bearing_modules(self) -> list[ig.Vertex]:
        return [
            self.graph.vs[module_id]
            for module_id in self._get_code_bearing_module_ids()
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

    def _calculate_weighted_average(
        self, components: list[tuple[float, float | None]]
    ) -> float | None:
        valid_components = [(w, v) for w, v in components if v is not None and w > 0.0]
        if not valid_components:
            return None

        total_weight = sum(w for w, _ in valid_components)
        if total_weight <= 0.0:
            return None

        return sum((w / total_weight) * v for w, v in valid_components)

    # --- KRITIKUSSÁG (X) SZÁMÍTÁSA ---

    def _get_alpha_for_vertex(self, v: ig.Vertex) -> float:
        return CRITICALITY_CONFIG["alpha_by_type"].get(v["type"], 0.0)

    def _get_x_func(self, v: ig.Vertex) -> float:
        self._ensure_criticality_cache()
        nr = self._first_present_attr(v, "FunctionNR", "NodeRank", default=0.0)
        if self.max_nr_func <= 0.0:
            return 0.0
        return math.log1p(nr) / math.log1p(self.max_nr_func)

    def _get_x_class(self, v: ig.Vertex) -> float:
        self._ensure_criticality_cache()
        bc = self._first_present_attr(v, "ClassBC", default=0.0)
        if self.max_bc_class <= 0.0:
            return 0.0
        return math.log1p(bc) / math.log1p(self.max_bc_class)

    def _get_x_mod(self, v: ig.Vertex) -> float:
        self._ensure_criticality_cache()
        w1, w2, w3 = CRITICALITY_CONFIG["module_weights"]
        nr = self._first_present_attr(v, "ModuleNR", "NodeRank", default=0.0)
        bc = self._first_present_attr(v, "ModuleBC", "BC", default=0.0)
        core = self._first_present_attr(v, "Coreness", default=0.0)

        t1 = (
            math.log1p(nr) / math.log1p(self.max_nr_mod) if self.max_nr_mod > 0 else 0.0
        )
        t2 = (
            math.log1p(bc) / math.log1p(self.max_bc_mod) if self.max_bc_mod > 0 else 0.0
        )
        t3 = (core / self.max_coreness) if self.max_coreness > 0 else 0.0

        return w1 * t1 + w2 * t2 + w3 * t3

    def _get_x_value(self, v: ig.Vertex) -> float:
        v_type = v["type"]
        if v_type in {"class", "abstractclass", "interface"}:
            return self._get_x_class(v)
        if v_type in {"function", "method"}:
            return self._get_x_func(v)
        if v_type == "module":
            return self._get_x_mod(v)
        return 0.0

    def get_top_critical_modules(self, limit: int = 5) -> list[dict]:
        self._ensure_criticality_cache()
        # Csak a kódot tartalmazó modulokat vizsgáljuk
        modules = self._get_code_bearing_modules()

        scored_modules = []
        for v in modules:
            score = self._get_x_mod(v)
            scored_modules.append((score, v))

        # Csökkenő sorrendbe rendezés a kritikusság (score) alapján
        scored_modules.sort(key=lambda item: item[0], reverse=True)

        result = []
        for score, v in scored_modules[:limit]:
            frontend_id = v.attributes().get("id", v.index)
            label = str(
                v.attributes().get("label") or v.attributes().get("name") or frontend_id
            )
            result.append(
                {"id": frontend_id, "label": label, "criticality_score": score}
            )
        return result

    # --- BÜNTETÉSEK (PENALTIES) SZÁMÍTÁSA ---

    def _calculate_delta_metric(self, metric_value: float, threshold: float) -> float:
        if threshold <= 0.0:
            return 0.0
        overrun_ratio = max(0.0, (metric_value - threshold) / threshold)
        return math.log1p(overrun_ratio)

    def _metric_uses_criticality(self, metric_name: str) -> bool:
        return PENALTY_CONFIG["criticality_enabled"]["metrics"].get(metric_name, False)

    def _rule_uses_criticality(self, rule_name: str) -> bool:
        return PENALTY_CONFIG["criticality_enabled"]["rules"].get(rule_name, False)

    def _calculate_metric_penalty_for_node(
        self,
        v: ig.Vertex,
        metric_name: str,
        threshold: float,
        apply_criticality: bool = True,
    ) -> float:
        val = v.attributes().get(metric_name, 0.0) or 0.0
        delta_m = self._calculate_delta_metric(val, threshold)
        if delta_m <= 0.0:
            return 0.0

        beta = PENALTY_CONFIG["metric_beta"].get(metric_name, 1.0)
        penalty = delta_m * beta

        if apply_criticality and self._metric_uses_criticality(metric_name):
            penalty *= 1.0 + (self._get_alpha_for_vertex(v) * self._get_x_value(v))

        return penalty

    def _calculate_rule_penalty_for_node(
        self,
        v: ig.Vertex,
        rule_name: str,
        apply_criticality: bool = True,
    ) -> float:
        violations = v.attributes().get("violations", []) or []
        if rule_name not in violations:
            return 0.0

        beta = PENALTY_CONFIG["rule_beta"].get(rule_name, 1.0)
        penalty = beta

        if apply_criticality and self._rule_uses_criticality(rule_name):
            penalty *= 1.0 + (self._get_alpha_for_vertex(v) * self._get_x_value(v))

        return penalty

    def get_global_metric_penalty(
        self,
        metric_name: str,
        threshold: float,
        node_types: list[str],
        apply_criticality: bool = True,
        as_percentage: bool = True,
    ) -> float:
        index = get_graph_index(self.graph)
        target_ids = index.get_vertices_of_types(tuple(node_types))
        if not target_ids:
            return 0.0

        total_penalty = sum(
            self._calculate_metric_penalty_for_node(
                self.graph.vs[vertex_id],
                metric_name,
                threshold,
                apply_criticality=apply_criticality,
            )
            for vertex_id in target_ids
        )
        pen_g = min(1.0, total_penalty / len(target_ids))
        return pen_g * 100.0 if as_percentage else pen_g

    def get_global_rule_penalty(
        self,
        rule_name: str,
        node_types: list[str],
        apply_criticality: bool = True,
        as_percentage: bool = True,
    ) -> float:
        index = get_graph_index(self.graph)
        target_ids = index.get_vertices_of_types(tuple(node_types))
        if not target_ids:
            return 0.0

        total_penalty = sum(
            self._calculate_rule_penalty_for_node(
                self.graph.vs[vertex_id],
                rule_name,
                apply_criticality=apply_criticality,
            )
            for vertex_id in target_ids
        )
        pen_g = min(1.0, total_penalty / len(target_ids))
        return pen_g * 100.0 if as_percentage else pen_g

    # =========================================================
    # --- P_ NORMALIZÁLT METRIKÁK (LOKÁLIS ÉS MODULSZINTŰ) ---
    # =========================================================

    def calculate_p_clustcoef(self) -> float | None:
        exponent = NORMALIZATION_PARAMS["clustcoef_exponent"]
        index = get_graph_index(self.graph)
        valid_funcs = [
            self.graph.vs[vertex_id]
            for vertex_id in index.get_vertices_of_types(("function", "method"))
            if (self.graph.vs[vertex_id].attributes().get("FO") or 0.0) >= 2.0
        ]
        if not valid_funcs:
            return None

        valid_cc = [
            v.attributes().get("ClustCoef")
            for v in valid_funcs
            if v.attributes().get("ClustCoef") is not None
        ]
        if not valid_cc:
            return None

        avg_cc = sum(valid_cc) / len(valid_cc)
        return max(0.0, min(100.0, (1.0 - (avg_cc**exponent)) * 100.0))

    def calculate_p_lcom4(self) -> float | None:
        gamma = NORMALIZATION_PARAMS["lcom4_gamma"]
        valid_classes = [
            v
            for v in self.graph.vs
            if v["type"] == "class" and not is_data_class(self.graph, v.index)
        ]
        if not valid_classes:
            return None

        total_score = 0.0
        valid_count = 0
        for v in valid_classes:
            lcom4_val = v.attributes().get("LCOM4")
            if lcom4_val is None:
                continue

            lcom4 = max(1.0, lcom4_val)
            total_score += 100.0 * math.exp(-gamma * (lcom4 - 1.0))
            valid_count += 1

        if valid_count == 0:
            return None
        return total_score / valid_count

    def calculate_p_tcc(self) -> float | None:
        valid_classes = [
            v
            for v in self._get_class_vertices()
            if (v.attributes().get("NOM") or 0.0) >= 2.0
        ]
        if not valid_classes:
            return None

        valid_tcc = [
            v.attributes().get("TCC")
            for v in valid_classes
            if v.attributes().get("TCC") is not None
        ]
        if not valid_tcc:
            return None

        k = NORMALIZATION_PARAMS["tcc_k"]
        avg_tcc = sum(valid_tcc) / len(valid_tcc)
        return (1.0 - math.exp(-k * avg_tcc)) * 100.0

    def calculate_p_d(self) -> float | None:
        valid_d_values = [
            v.attributes().get("D")
            for v in self._get_code_bearing_modules()
            if v.attributes().get("D") is not None
        ]
        if not valid_d_values:
            return None

        avg_d = sum(valid_d_values) / len(valid_d_values)
        return max(0.0, min(100.0, (1.0 - avg_d) * 100.0))

    # ==================================
    # --- GLOBÁLIS METRIKÁK (P_G) ---
    # ==================================

    def calculate_p_pc(self) -> float | None:
        pc = self.graph["PC"] if "PC" in self.graph.attributes() else None
        module_count = len(self._get_code_bearing_module_ids())

        # Ha nincs PC érték, vagy a gráf túl kicsi, nem értékeljük
        if pc is None or module_count <= 1:
            return None

        # Hatványfüggvényes (power-law) normalizálás a méretfüggetlenségért
        # gamma: tolerancia-kitevő, ami a csúcsok számának 10-es alapú logaritmusa
        gamma = max(1.0, math.log10(module_count))

        # Pontszám számítása: 100 * (1 - PC^gamma)
        score = 100.0 * (1.0 - math.pow(pc, gamma))

        # Biztonsági vágás (clamping) 0 és 100 közé
        return max(0.0, min(100.0, score))

    def calculate_p_clustcost(self) -> float | None:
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

    def calculate_p_mq(self) -> float | None:
        mq = self.graph["MQ"] if "MQ" in self.graph.attributes() else None
        v_mod = len(self._get_code_bearing_module_ids())
        if mq is None or v_mod <= 1:
            return None

        mq_avg = mq / v_mod
        k = NORMALIZATION_PARAMS["mq_k"]
        mu = NORMALIZATION_PARAMS["mq_mu"]
        score = 100.0 / (1.0 + math.exp(-k * (mq_avg - mu)))
        return max(0.0, min(100.0, score))

    def _build_module_dependency_edges(self) -> tuple[list[int], set[tuple[int, int]]]:
        index = get_graph_index(self.graph)
        module_ids = self._get_code_bearing_module_ids()
        module_set = set(module_ids)
        edges: set[tuple[int, int]] = set()

        for edge_id, label in enumerate(index.edge_labels):
            if label not in MODULE_DEPENDENCY_EDGE_LABELS:
                continue
            src_mod = index.get_enclosing_module(index.edge_sources[edge_id])
            tgt_mod = index.get_enclosing_module(index.edge_targets[edge_id])
            if (
                src_mod is None
                or tgt_mod is None
                or src_mod == tgt_mod
                or src_mod not in module_set
                or tgt_mod not in module_set
            ):
                continue
            edges.add((src_mod, tgt_mod))

        return module_ids, edges

    def _get_module_dependency_dmax(self) -> float:
        module_ids, edges = self._build_module_dependency_edges()
        if not module_ids:
            return 0.0

        degree_map = {module_id: 0 for module_id in module_ids}
        undirected_edges = {tuple(sorted(edge)) for edge in edges}
        for src_mod, tgt_mod in undirected_edges:
            degree_map[src_mod] += 1
            degree_map[tgt_mod] += 1
        return float(max(degree_map.values(), default=0))

    def calculate_p_degeneracy(self) -> float | None:
        deg = (
            self.graph["Degeneracy"]
            if "Degeneracy" in self.graph.attributes()
            else None
        )
        if deg is None:
            return None

        d_max = self._get_module_dependency_dmax()
        if d_max <= 0.0:
            return None

        delta = NORMALIZATION_PARAMS["degeneracy_delta"]
        return 100.0 * math.exp(-delta * (deg / d_max))

    def calculate_p_q(self) -> float | None:
        q = self.graph["Q"] if "Q" in self.graph.attributes() else None
        if q is None:
            return None

        alpha = NORMALIZATION_PARAMS["q_alpha"]
        midpoint = NORMALIZATION_PARAMS["q_midpoint"]
        return 100.0 / (1.0 + math.exp(-alpha * (q - midpoint)))

    # =========================================================
    # --- VÉGSŐ MINŐSÉGI ATTRIBÚTUMOK (P1 - P4) ---
    # =========================================================

    def _get_penalty_ratio(self, value: float | None) -> float:
        if value is None:
            return 0.0
        return max(0.0, min(1.0, value))

    def _get_complexity_weight_factor(self) -> float:
        valid_d_count = len(
            [
                module
                for module in self._get_code_bearing_modules()
                if module.attributes().get("D") is not None
            ]
        )
        lambda_weight = NORMALIZATION_PARAMS["d_weight_lambda"]
        return 1.0 - math.exp(-lambda_weight * valid_d_count)

    def calculate_p1_modularity(self) -> float | None:
        weights = QUALITY_ATTRIBUTE_CONFIG["P1_Modularity"]
        components = [
            (weights["P_Q"], self.calculate_p_q()),
            (weights["P_MQ"], self.calculate_p_mq()),
            (weights["P_ClustCost"], self.calculate_p_clustcost()),
        ]
        return self._calculate_weighted_average(components)

    def calculate_p2_structural_complexity(
        self, apply_criticality: bool = True
    ) -> float | None:
        weights = QUALITY_ATTRIBUTE_CONFIG["P2_StructuralComplexity"]
        components = [
            (weights["P_PC"], self.calculate_p_pc()),
            (weights["P_ClustCoef"], self.calculate_p_clustcoef()),
            (weights["P_ClustCost"], self.calculate_p_clustcost()),
        ]
        p2_base = self._calculate_weighted_average(components)
        if p2_base is None:
            return None

        penalty_sum = sum(
            [
                self.get_global_metric_penalty(
                    "DIT",
                    THRESHOLDS["DIT_max"],
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_metric_penalty(
                    "NOC",
                    THRESHOLDS["NOC_max"],
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
            ]
        )
        attenuation = 1.0 - min(1.0, penalty_sum)
        return max(0.0, min(100.0, p2_base * attenuation))

    def calculate_p3_oo_design_quality(
        self, apply_criticality: bool = True
    ) -> float | None:
        weights = QUALITY_ATTRIBUTE_CONFIG["P3_OODesignQuality"]
        w_d = self._get_complexity_weight_factor()

        components = [
            (weights["P_TCC"], self.calculate_p_tcc()),
            (weights["P_LCOM4"], self.calculate_p_lcom4()),
            (weights["P_D"] * w_d, self.calculate_p_d()),
        ]

        p3_base = self._calculate_weighted_average(components)
        if p3_base is None:
            return None

        penalty_sum = sum(
            [
                self.get_global_metric_penalty(
                    "CBO",
                    THRESHOLDS["CBO_max"],
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_metric_penalty(
                    "RFC",
                    THRESHOLDS["RFC_max"],
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_metric_penalty(
                    "DIT",
                    THRESHOLDS["DIT_max"],
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_metric_penalty(
                    "NOC",
                    THRESHOLDS["NOC_max"],
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_rule_penalty(
                    "Rule_DIP",
                    ["class", "module"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_rule_penalty(
                    "Rule_ISP",
                    ["interface", "abstractclass"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_rule_penalty(
                    "Rule_LoD",
                    ["class"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
            ]
        )
        attenuation = 1.0 - min(1.0, penalty_sum)
        return max(0.0, min(100.0, p3_base * attenuation))

    def calculate_p4_defect_proneness(
        self, apply_criticality: bool = True
    ) -> float | None:
        weights = QUALITY_ATTRIBUTE_CONFIG.get(
            "P4_DefectProneness", {"P_Degeneracy": 0.4, "P_PC": 0.6}
        )
        components = [
            (weights["P_Degeneracy"], self.calculate_p_degeneracy()),
            (weights["P_PC"], self.calculate_p_pc()),
        ]
        p4_base = self._calculate_weighted_average(components)
        if p4_base is None:
            return None

        penalty_sum = sum(
            [
                self.get_global_rule_penalty(
                    "Rule_ADP",
                    ["module"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
                self.get_global_rule_penalty(
                    "Rule_SDP",
                    ["module"],
                    apply_criticality=apply_criticality,
                    as_percentage=False,
                ),
            ]
        )
        attenuation = 1.0 - min(1.0, penalty_sum)
        return max(0.0, min(100.0, p4_base * attenuation))

    # --- Visszafelé kompatibilis aliasok a régi hívási pontokhoz ---

    def calculate_p2_complexity(self) -> float | None:
        return self.calculate_p2_structural_complexity(apply_criticality=True)

    def calculate_p3_understandability(self) -> float | None:
        return self.calculate_p3_oo_design_quality(apply_criticality=True)

    def calculate_p4_reusability(self) -> float | None:
        return self.calculate_p4_defect_proneness(apply_criticality=True)

    def calculate_p5_adaptability(self) -> float | None:
        return None

    def calculate_p6_testability(self) -> float | None:
        return None

    def calculate_p7_resilience(self) -> float | None:
        return None
