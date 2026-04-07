import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.function_metrics import *
from code_arch_analyzer.model.evaluation.metrics.class_metrics import *
from code_arch_analyzer.model.evaluation.metrics.module_metrics import *
from code_arch_analyzer.model.evaluation.metrics.global_metrics import *
from code_arch_analyzer.model.evaluation.rules.rules import *
from code_arch_analyzer.model.evaluation.antipatterns.antipatterns import *
from code_arch_analyzer.model.evaluation.score_calculator import ScoreCalculator
from code_arch_analyzer.model.evaluation.config import METRIC_TARGET_TYPES, THRESHOLDS
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


class Evaluator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.graph_index = get_graph_index(graph)
        self.score_calculator = ScoreCalculator(self.graph)
        self.node_metrics = {
            "FO": FOMetric(self.graph),
            "ClustCoef": ClustCoefMetric(self.graph),
            "FunctionNR": FunctionNRMetric(self.graph),
            "NOM": NOMMetric(self.graph),
            "NOC": NOCMetric(self.graph),
            "DIT": DITMetric(self.graph),
            "CBO": CBOMetric(self.graph),
            "RFC": RFCMetric(self.graph),
            "LCOM4": LCOM4Metric(self.graph),
            "TCC": TCCMetric(self.graph),
            "ClassBC": ClassBCMetric(self.graph),
            "Ca": CaMetric(self.graph),
            "Ce": CeMetric(self.graph),
            "A": AbstractnessMetric(self.graph),
            # I és D szigorúan Ca, Ce és A után!
            "I": InstabilityMetric(self.graph),
            "D": DistanceMetric(self.graph),
            "ModuleBC": ModuleBCMetric(self.graph),
            "ModuleNR": ModuleNRMetric(self.graph),
            "Coreness": CorenessMetric(self.graph),
        }
        self.global_metrics = {
            "PC": PCMetric(self.graph),
            "ClustCost": ClustCostMetric(self.graph),
            "MQ": MQMetric(self.graph),
            "Degeneracy": DegeneracyMetric(self.graph),
            "Q": QMetric(self.graph),
        }

        self.rules = {
            "Rule_ADP": ADPRule(self.graph),
            "Rule_SDP": SDPRule(self.graph),
            "Rule_DIP": DIPRule(self.graph),
            "Rule_ISP": ISPRule(self.graph),
            "Rule_LoD": LoDRule(self.graph),
        }

        self.antipatterns_node = {
            "AntiPattern_TheBlob": TheBlobAntiPattern(self.graph),
            "AntiPattern_LavaFlow": LavaFlowAntiPattern(self.graph),
            "AntiPattern_SwissArmyKnife": SwissArmyKnifeAntiPattern(self.graph),
        }

        self.antipatterns_global = {
            "AntiPattern_FunctionalDecomp": FunctionalDecompositionAntiPattern(
                self.graph
            ),
            "AntiPattern_Spaghetti": SpaghettiCodeAntiPattern(self.graph),
            "AntiPattern_StovePipe": StovePipeSystemAntiPattern(self.graph),
        }

    def evaluate(self, use_ai: bool = False):
        self._calculate_node_metrics()
        self.score_calculator.refresh_criticality_cache()
        self._calculate_global_metrics()
        self._evaluate_rules()
        self._evaluate_antipatterns(use_ai)

    def _evaluate_rules(self):
        for rule_name, rule_instance in self.rules.items():
            violations = rule_instance.get_violations()

            self.graph[f"{rule_name}_passed"] = len(violations) == 0

            for v_index in violations:
                v = self.graph.vs[v_index]
                if "violations" not in v.attributes() or v["violations"] is None:
                    v["violations"] = []
                v["violations"].append(rule_name)

    def _evaluate_antipatterns(self, use_ai: bool = False):
        # Csomópont szintű antiminták
        for ap_name, ap_instance in self.antipatterns_node.items():
            if not use_ai and ap_name == "AntiPattern_LavaFlow":
                continue
            violations = ap_instance.detect()
            for v_index in violations:
                v = self.graph.vs[v_index]
                if "violations" not in v.attributes() or v["violations"] is None:
                    v["violations"] = []
                v["violations"].append(ap_name)

        # Globális antiminták
        for ap_name, ap_instance in self.antipatterns_global.items():
            result = ap_instance.detect()
            self.graph[f"{ap_name}_violated"] = result["violated"]
            self.graph[f"{ap_name}_risk"] = result["risk"]
            self.graph[f"{ap_name}_scope"] = result.get("scope")
            self.graph[f"{ap_name}_detected_on_modules"] = result.get(
                "detected_on_modules", []
            )
            self.graph[f"{ap_name}_scope_results"] = result.get("scope_results", [])
            self.graph[f"{ap_name}_details"] = result.get("details", {})

    def _calculate_node_metrics(self):
        for metric_name, metric_calculator in self.node_metrics.items():
            valid_types = METRIC_TARGET_TYPES.get(metric_name, set())
            target_vertex_ids = self.graph_index.get_vertices_of_types(valid_types)
            for vertex_id in target_vertex_ids:
                vertex = self.graph.vs[vertex_id]
                val = metric_calculator.calculate(vertex_id)
                if val is not None:
                    vertex[metric_name] = val
        self.score_calculator.mark_criticality_cache_dirty()

    def _calculate_global_metrics(self):
        for metric_name, metric_calculator in self.global_metrics.items():
            val = metric_calculator.calculate()
            self.graph[metric_name] = val

    def _build_penalty_bundle(
        self,
        metric_or_rule_name: str,
        *,
        metric_threshold: float | None = None,
        node_types: list[str],
    ) -> dict:
        sc = self.score_calculator

        if metric_threshold is not None:
            with_criticality = sc.get_global_metric_penalty(
                metric_or_rule_name,
                metric_threshold,
                node_types,
                apply_criticality=True,
                as_percentage=True,
            )
            without_criticality = sc.get_global_metric_penalty(
                metric_or_rule_name,
                metric_threshold,
                node_types,
                apply_criticality=False,
                as_percentage=True,
            )
        else:
            with_criticality = sc.get_global_rule_penalty(
                metric_or_rule_name,
                node_types,
                apply_criticality=True,
                as_percentage=True,
            )
            without_criticality = sc.get_global_rule_penalty(
                metric_or_rule_name,
                node_types,
                apply_criticality=False,
                as_percentage=True,
            )

        return {
            "with_criticality": with_criticality,
            "without_criticality": without_criticality,
        }

    def get_frontend_metrics(self) -> dict:
        self.score_calculator.refresh_criticality_cache()
        sc = self.score_calculator

        percentages = {
            "P_ClustCoef": sc.calculate_p_clustcoef(),
            "P_LCOM4": sc.calculate_p_lcom4(),
            "P_TCC": sc.calculate_p_tcc(),
            "P_D": sc.calculate_p_d(),
            "P_PC": sc.calculate_p_pc(),
            "P_ClustCost": sc.calculate_p_clustcost(),
            "P_MQ": sc.calculate_p_mq(),
            "P_Degeneracy": sc.calculate_p_degeneracy(),
            "P_Q": sc.calculate_p_q(),
        }

        rules_status = {
            rule_name: self.graph[f"{rule_name}_passed"]
            if f"{rule_name}_passed" in self.graph.attributes()
            else False
            for rule_name in self.rules
        }

        penalties = {
            "Metric_CBO": self._build_penalty_bundle(
                "CBO",
                metric_threshold=THRESHOLDS["CBO_max"],
                node_types=["class"],
            ),
            "Metric_RFC": self._build_penalty_bundle(
                "RFC",
                metric_threshold=THRESHOLDS["RFC_max"],
                node_types=["class"],
            ),
            "Metric_NOM": self._build_penalty_bundle(
                "NOM",
                metric_threshold=THRESHOLDS["NOM_max"],
                node_types=["class", "interface", "abstractclass"],
            ),
            "Metric_DIT": self._build_penalty_bundle(
                "DIT",
                metric_threshold=THRESHOLDS["DIT_max"],
                node_types=["class"],
            ),
            "Metric_NOC": self._build_penalty_bundle(
                "NOC",
                metric_threshold=THRESHOLDS["NOC_max"],
                node_types=["class"],
            ),
            "Rule_ADP": self._build_penalty_bundle("Rule_ADP", node_types=["module"]),
            "Rule_SDP": self._build_penalty_bundle("Rule_SDP", node_types=["module"]),
            "Rule_DIP": self._build_penalty_bundle(
                "Rule_DIP", node_types=["class", "module"]
            ),
            "Rule_ISP": self._build_penalty_bundle(
                "Rule_ISP", node_types=["interface", "abstractclass"]
            ),
            "Rule_LoD": self._build_penalty_bundle("Rule_LoD", node_types=["class"]),
        }

        def count_violations(ap_name: str) -> int:
            return sum(
                1
                for v in self.graph.vs
                if ap_name in (v.attributes().get("violations") or [])
            )

        antipatterns = {
            "Global_FunctionalDecomp": {
                "violated": self.graph["AntiPattern_FunctionalDecomp_violated"]
                if "AntiPattern_FunctionalDecomp_violated" in self.graph.attributes()
                else False,
                "risk": self.graph["AntiPattern_FunctionalDecomp_risk"]
                if "AntiPattern_FunctionalDecomp_risk" in self.graph.attributes()
                else 0.0,
                "scope": self.graph["AntiPattern_FunctionalDecomp_scope"]
                if "AntiPattern_FunctionalDecomp_scope" in self.graph.attributes()
                else None,
                "detected_on_modules": self.graph[
                    "AntiPattern_FunctionalDecomp_detected_on_modules"
                ]
                if "AntiPattern_FunctionalDecomp_detected_on_modules"
                in self.graph.attributes()
                else [],
                "scope_results": self.graph["AntiPattern_FunctionalDecomp_scope_results"]
                if "AntiPattern_FunctionalDecomp_scope_results"
                in self.graph.attributes()
                else [],
            },
            "Global_Spaghetti": {
                "violated": self.graph["AntiPattern_Spaghetti_violated"]
                if "AntiPattern_Spaghetti_violated" in self.graph.attributes()
                else False,
                "risk": self.graph["AntiPattern_Spaghetti_risk"]
                if "AntiPattern_Spaghetti_risk" in self.graph.attributes()
                else 0.0,
                "scope": self.graph["AntiPattern_Spaghetti_scope"]
                if "AntiPattern_Spaghetti_scope" in self.graph.attributes()
                else None,
                "detected_on_modules": self.graph[
                    "AntiPattern_Spaghetti_detected_on_modules"
                ]
                if "AntiPattern_Spaghetti_detected_on_modules" in self.graph.attributes()
                else [],
                "scope_results": self.graph["AntiPattern_Spaghetti_scope_results"]
                if "AntiPattern_Spaghetti_scope_results" in self.graph.attributes()
                else [],
            },
            "Global_StovePipe": {
                "violated": self.graph["AntiPattern_StovePipe_violated"]
                if "AntiPattern_StovePipe_violated" in self.graph.attributes()
                else False,
                "risk": self.graph["AntiPattern_StovePipe_risk"]
                if "AntiPattern_StovePipe_risk" in self.graph.attributes()
                else 0.0,
                "scope": self.graph["AntiPattern_StovePipe_scope"]
                if "AntiPattern_StovePipe_scope" in self.graph.attributes()
                else None,
                "details": self.graph["AntiPattern_StovePipe_details"]
                if "AntiPattern_StovePipe_details" in self.graph.attributes()
                else {},
            },
            "Node_TheBlob_Count": count_violations("AntiPattern_TheBlob"),
            "Node_LavaFlow_Count": count_violations("AntiPattern_LavaFlow"),
            "Node_SwissArmyKnife_Count": count_violations("AntiPattern_SwissArmyKnife"),
        }

        attributes = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_StructuralComplexity": sc.calculate_p2_structural_complexity(),
            "P3_OODesignQuality": sc.calculate_p3_oo_design_quality(
                apply_criticality=True
            ),
            "P4_SystemRisk": sc.calculate_p4_system_risk(apply_criticality=True),
        }

        attributes_without_criticality = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_StructuralComplexity": sc.calculate_p2_structural_complexity(),
            "P3_OODesignQuality": sc.calculate_p3_oo_design_quality(
                apply_criticality=False
            ),
            "P4_SystemRisk": sc.calculate_p4_system_risk(apply_criticality=False),
        }
        print({
            "percentages": percentages,
            "rules": rules_status,
            "penalties": penalties,
            "antipatterns": antipatterns,
            "attributes": attributes,
            "attributes_without_criticality": attributes_without_criticality,
        })
        return {
            "percentages": percentages,
            "rules": rules_status,
            "penalties": penalties,
            "antipatterns": antipatterns,
            "attributes": attributes,
            "attributes_without_criticality": attributes_without_criticality,
        }
