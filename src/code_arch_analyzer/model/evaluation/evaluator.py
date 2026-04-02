import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.function_metrics import *
from code_arch_analyzer.model.evaluation.metrics.class_metrics import *
from code_arch_analyzer.model.evaluation.metrics.module_metrics import *
from code_arch_analyzer.model.evaluation.metrics.global_metrics import *
from code_arch_analyzer.model.evaluation.rules.rules import *
from code_arch_analyzer.model.evaluation.score_calculator import ScoreCalculator
from code_arch_analyzer.model.evaluation.config import METRIC_TARGET_TYPES


class Evaluator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.score_calculator = ScoreCalculator(self.graph)
        self.node_metrics = {
            "FO": FOMetric(self.graph),
            "ClustCoef": ClustCoefMetric(self.graph),
            "NOM": NOMMetric(self.graph),
            "NOC": NOCMetric(self.graph),
            "DIT": DITMetric(self.graph),
            "CBO": CBOMetric(self.graph),
            "RFC": RFCMetric(self.graph),
            "LCOM4": LCOM4Metric(self.graph),
            "TCC": TCCMetric(self.graph),
            "Ca": CaMetric(self.graph),
            "Ce": CeMetric(self.graph),
            "A": AbstractnessMetric(self.graph),
            # I és D szigorúan Ca, Ce és A után!
            "I": InstabilityMetric(self.graph),
            "D": DistanceMetric(self.graph),
            "Mr": MrMetric(self.graph),
            "BC": BCMetric(self.graph),
        }
        self.global_metrics = {
            "Den": DensityMetric(self.graph),
            "PC": PCMetric(self.graph),
            "ClustCost": ClustCostMetric(self.graph),
            "MQ": MQMetric(self.graph),
        }

        self.rules = {
            "Rule_ADP": ADPRule(self.graph),
            "Rule_SDP": SDPRule(self.graph),
            "Rule_DIP": DIPRule(self.graph),
            "Rule_ISP": ISPRule(self.graph),
            "Rule_LoD": LoDRule(self.graph),
        }

    def evaluate(self):
        self._calculate_node_metrics()
        self._calculate_global_metrics()
        self._evaluate_rules()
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
        return {
            "percentages": {
                "P_ClustCoef": sc.calculate_p_clustcoef(),
                "P_NOM": sc.calculate_p_nom(),
                "P_DIT": sc.calculate_p_dit(),
                "P_NOC": sc.calculate_p_noc(),
                "P_CBO": sc.calculate_p_cbo(),
                "P_RFC": sc.calculate_p_rfc(),
                "P_LCOM4": sc.calculate_p_lcom4(),
                "P_TCC": sc.calculate_p_tcc(),
                "P_D": sc.calculate_p_d(),
                "P_Mr": sc.calculate_p_mr(),
                "P_BC": sc.calculate_p_bc(),
                "P_Den": sc.calculate_p_den(),
                "P_PC": sc.calculate_p_pc(),
                "P_ClustCost": sc.calculate_p_clustcost(),
                "P_MQ": sc.calculate_p_mq(),
            },
            "rules": {
                rule_name: self.graph[f"{rule_name}_passed"]
                for rule_name in self.rules
            }
        }

    def _print_test_results(self):
        print("\n--- [ ÉRTÉKELÉS EREDMÉNYEI (TESZT) ] ---")

        sc = self.score_calculator

        # Függvényszintű
        print(
            f"P_ClustCoef    (Függvények átlagos kohéziója) : {sc.calculate_p_clustcoef():.2f}%"
        )

        # Osztályszintű (Határérték alapú)
        print(f"P_NOM           (Megfelelő metódusszám aránya) : {sc.calculate_p_nom():.2f}%")
        print(f"P_DIT           (Megfelelő öröklési mélység)   : {sc.calculate_p_dit():.2f}%")
        print(f"P_NOC           (Megfelelő gyerekszám aránya)  : {sc.calculate_p_noc():.2f}%")
        print(f"P_CBO           (Laza csatolású osztályok)     : {sc.calculate_p_cbo():.2f}%")
        print(f"P_RFC           (Megfelelő válaszhalmaz)       : {sc.calculate_p_rfc():.2f}%")

        # Osztályszintű (Kohézió)
        print(f"P_LCOM4         (Tökéletesen kohézív oszt.)    : {sc.calculate_p_lcom4():.2f}%")
        print(f"P_TCC           (Átlagos attribútum megosztás) : {sc.calculate_p_tcc():.2f}%")

        # Modulszintű
        print(f"P_D             (Fő szekvenciától való táv.)   : {sc.calculate_p_d():.2f}%")
        print(f"P_Mr            (Moduláris arány)              : {sc.calculate_p_mr():.2f}%")
        print(f"P_BC            (Köztes centralitás hiánya)    : {sc.calculate_p_bc():.2f}%")

        # globális
        print(f"P_Den           (Laza moduláris sűrűség)       : {sc.calculate_p_den():.2f}%")
        print(f"P_PC            (Propagációs védettség)        : {sc.calculate_p_pc():.2f}%")
        print(f"P_ClustCcost    (Függőségek költséghatékonysága): {sc.calculate_p_clustcost():.2f}%")
        print(f"P_MQ            (Modulok minősége)             : {sc.calculate_p_mq():.2f}%")

        print("----------------------------------------\n")

        print("\n--- [ SZABÁLYOK ] ---")
        for rule_name in self.rules:
            passed = self.graph[f"{rule_name}_passed"]
            status = "MEGFELELT" if passed else "MEGSÉRTVE"
            print(f"{rule_name.ljust(25)} : {status}")
        print("----------------------------------------\n")
