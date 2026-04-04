import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.function_metrics import *
from code_arch_analyzer.model.evaluation.metrics.class_metrics import *
from code_arch_analyzer.model.evaluation.metrics.module_metrics import *
from code_arch_analyzer.model.evaluation.metrics.global_metrics import *
from code_arch_analyzer.model.evaluation.rules.rules import *
from code_arch_analyzer.model.evaluation.antipatterns.antipatterns import *
from code_arch_analyzer.model.evaluation.score_calculator import ScoreCalculator
from code_arch_analyzer.model.evaluation.config import METRIC_TARGET_TYPES, THRESHOLDS


class Evaluator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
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
            "Mr": MrMetric(self.graph),
            "ModuleBC": ModuleBCMetric(self.graph),
            "ModuleNR": ModuleNRMetric(self.graph),
            "Coreness": CorenessMetric(self.graph),
        }
        self.global_metrics = {
            "PC": PCMetric(self.graph),
            "ClustCost": ClustCostMetric(self.graph),
            "MQ": MQMetric(self.graph),
            "Cs": CoreSizeMetric(self.graph),
            "Degeneracy": DegeneracyMetric(self.graph),
            "DL": DLMetric(self.graph),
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
        }

    def evaluate(self):
        self._calculate_node_metrics()
        self._calculate_global_metrics()
        self._evaluate_rules()
        self._evaluate_antipatterns()
        self._print_test_results()

    def _evaluate_rules(self):
        for rule_name, rule_instance in self.rules.items():
            violations = rule_instance.get_violations()

            self.graph[f"{rule_name}_passed"] = len(violations) == 0

            for v_index in violations:
                v = self.graph.vs[v_index]
                if "violations" not in v.attributes() or v["violations"] is None:
                    v["violations"] = []
                v["violations"].append(rule_name)

    def _evaluate_antipatterns(self):
        # Csomópont szintű antiminták
        for ap_name, ap_instance in self.antipatterns_node.items():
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

    def _calculate_node_metrics(self):
        for metric_name, metric_calculator in self.node_metrics.items():
            valid_types = METRIC_TARGET_TYPES.get(metric_name, set())
            for v in self.graph.vs:
                if v.attributes().get("type") in valid_types:
                    val = metric_calculator.calculate(v.index)
                    if val is not None:
                        v[metric_name] = val

    def _calculate_global_metrics(self):
        for metric_name, metric_calculator in self.global_metrics.items():
            val = metric_calculator.calculate()
            self.graph[metric_name] = val

    def get_frontend_metrics(self) -> dict:


        sc = self.score_calculator

        # 1. Normalizált alapmetrikák (P_ értékek)
        percentages = {
            "P_ClustCoef": sc.calculate_p_clustcoef(),
            "P_LCOM4": sc.calculate_p_lcom4(),
            "P_TCC": sc.calculate_p_tcc(),
            "P_D": sc.calculate_p_d(),
            "P_Mr": sc.calculate_p_mr(),
            "P_PC": sc.calculate_p_pc(),
            "P_ClustCost": sc.calculate_p_clustcost(),
            "P_MQ": sc.calculate_p_mq(),
            "P_CS": sc.calculate_p_cs(),
            "P_Degeneracy": sc.calculate_p_degeneracy(),
            "P_Q": sc.calculate_p_q(),
            "P_DL": sc.calculate_p_dl(),
        }

        # 2. Strukturális szabályok megfelelősége (True/False)
        rules_status = {
            rule_name: self.graph[f"{rule_name}_passed"]
            if f"{rule_name}_passed" in self.graph.attributes()
            else False
            for rule_name in self.rules
        }

        # 3. Globális büntetések (Kritikussággal súlyozott levonások)
        penalties = {
            "Metric_CBO": sc.get_global_metric_penalty(
                "CBO", THRESHOLDS["CBO_max"], ["class"]
            ),
            "Metric_RFC": sc.get_global_metric_penalty(
                "RFC", THRESHOLDS["RFC_max"], ["class"]
            ),
            "Metric_NOM": sc.get_global_metric_penalty(
                "NOM", THRESHOLDS["NOM_max"], ["class", "interface", "abstractclass"]
            ),
            "Metric_DIT": sc.get_global_metric_penalty(
                "DIT", THRESHOLDS["DIT_max"], ["class"]
            ),
            "Metric_NOC": sc.get_global_metric_penalty(
                "NOC", THRESHOLDS["NOC_max"], ["class"]
            ),
            "Rule_SDP": sc.get_global_rule_penalty("Rule_SDP", ["module"]),
            "Rule_DIP": sc.get_global_rule_penalty("Rule_DIP", ["class", "module"]),
            "Rule_ISP": sc.get_global_rule_penalty(
                "Rule_ISP", ["interface", "abstractclass"]
            ),
            "Rule_LoD": sc.get_global_rule_penalty("Rule_LoD", ["class"]),
        }

        # 4. Antiminták (Globális kockázatok és csomóponti előfordulások)
        # Segédfüggvény a lokális antiminták megszámlálásához
        def count_violations(ap_name: str) -> int:
            return len(
                [
                    v
                    for v in self.graph.vs
                    if ap_name in (v.attributes().get("violations") or [])
                ]
            )

        antipatterns = {
            "Global_FunctionalDecomp": {
                "violated": self.graph["AntiPattern_FunctionalDecomp_violated"]
                if "AntiPattern_FunctionalDecomp_violated" in self.graph.attributes()
                else False,
                "risk": self.graph["AntiPattern_FunctionalDecomp_risk"]
                if "AntiPattern_FunctionalDecomp_risk" in self.graph.attributes()
                else 0.0,
            },
            "Global_Spaghetti": {
                "violated": self.graph["AntiPattern_Spaghetti_violated"]
                if "AntiPattern_Spaghetti_violated" in self.graph.attributes()
                else False,
                "risk": self.graph["AntiPattern_Spaghetti_risk"]
                if "AntiPattern_Spaghetti_risk" in self.graph.attributes()
                else 0.0,
            },
            "Node_TheBlob_Count": count_violations("AntiPattern_TheBlob"),
            "Node_LavaFlow_Count": count_violations("AntiPattern_LavaFlow"),
            "Node_SwissArmyKnife_Count": count_violations("AntiPattern_SwissArmyKnife"),
        }

        # 5. Végső szoftverminőségi attribútumok (P1 - P7)
        attributes = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_Complexity": sc.calculate_p2_complexity(),
            "P3_Understandability": sc.calculate_p3_understandability(),
            "P4_Reusability": sc.calculate_p4_reusability(),
            "P5_Adaptability": sc.calculate_p5_adaptability(),
            "P6_Testability": sc.calculate_p6_testability(),
            "P7_Resilience": sc.calculate_p7_resilience(),
        }

        # Mindent egyetlen JSON-kompatibilis struktúrába csomagolunk
        return {
            "percentages": percentages,
            "rules": rules_status,
            "penalties": penalties,
            "antipatterns": antipatterns,
            "attributes": attributes,
        }

    def _print_test_results(self):
        print("\n--- [ ÉRTÉKELÉS EREDMÉNYEI (TESZT) ] ---")

        sc = self.score_calculator

        # Függvényszintű
        print(
            f"P_ClustCoef    (Függvények átlagos kohéziója) : {sc.calculate_p_clustcoef():.2f}%"
        )

        # Osztályszintű (Határérték alapú)
        # Osztályszintű (Kohézió)
        print(
            f"P_LCOM4         (Tökéletesen kohézív oszt.)    : {sc.calculate_p_lcom4():.2f}%"
        )
        print(
            f"P_TCC           (Átlagos attribútum megosztás) : {sc.calculate_p_tcc():.2f}%"
        )

        # Modulszintű
        print(
            f"P_D             (Fő szekvenciától való táv.)   : {sc.calculate_p_d():.2f}%"
        )
        print(
            f"P_Mr            (Moduláris arány)              : {sc.calculate_p_mr():.2f}%"
        )

        # globális
        print(
            f"P_PC            (Propagációs védettség)        : {sc.calculate_p_pc():.2f}%"
        )
        print(
            f"P_ClustCcost    (Függőségek költséghatékonysága): {sc.calculate_p_clustcost():.2f}%"
        )
        print(
            f"P_MQ            (Modulok minősége)             : {sc.calculate_p_mq():.2f}%"
        )

        print("----------------------------------------\n")

        print("\n--- [ SZABÁLYOK ] ---")
        for rule_name in self.rules:
            passed = self.graph[f"{rule_name}_passed"]
            status = "MEGFELELT" if passed else "MEGSÉRTVE"
            print(f"{rule_name.ljust(25)} : {status}")
        print("----------------------------------------\n")
