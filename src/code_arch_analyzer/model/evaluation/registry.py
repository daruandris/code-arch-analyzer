# registry.py
from code_arch_analyzer.model.evaluation.metrics.function_metrics import *
from code_arch_analyzer.model.evaluation.metrics.class_metrics import *
from code_arch_analyzer.model.evaluation.metrics.module_metrics import *
from code_arch_analyzer.model.evaluation.metrics.global_metrics import *
from code_arch_analyzer.model.evaluation.rules.rules import *
from code_arch_analyzer.model.evaluation.antipatterns.antipatterns import *


class EvaluationRegistry:
    @staticmethod
    def get_node_metrics(graph):
        return {
            "FO": FOMetric(graph),
            "ClustCoef": ClustCoefMetric(graph),
            "FunctionNR": FunctionNRMetric(graph),
            "NOM": NOMMetric(graph),
            "NOC": NOCMetric(graph),
            "DIT": DITMetric(graph),
            "CBO": CBOMetric(graph),
            "RFC": RFCMetric(graph),
            "LCOM4": LCOM4Metric(graph),
            "TCC": TCCMetric(graph),
            "ClassBC": ClassBCMetric(graph),
            "Ca": CaMetric(graph),
            "Ce": CeMetric(graph),
            "A": AbstractnessMetric(graph),
            "I": InstabilityMetric(graph),
            "D": DistanceMetric(graph),
            "ModuleBC": ModuleBCMetric(graph),
            "ModuleNR": ModuleNRMetric(graph),
            "Coreness": CorenessMetric(graph),
        }

    @staticmethod
    def get_global_metrics(graph):
        return {
            "PC": PCMetric(graph),
            "ClustCost": ClustCostMetric(graph),
            "MQ": MQMetric(graph),
            "Degeneracy": DegeneracyMetric(graph),
            "Q": QMetric(graph),
        }

    @staticmethod
    def get_rules(graph):
        return {
            "Rule_ADP": ADPRule(graph),
            "Rule_SDP": SDPRule(graph),
            "Rule_DIP": DIPRule(graph),
            "Rule_ISP": ISPRule(graph),
        }

    @staticmethod
    def get_antipatterns(graph):
        return {
            "AntiPattern_FunctionalDecomp": FunctionalDecompositionAntiPattern(graph),
            "AntiPattern_TheBlob": TheBlobAntiPattern(graph),
            "AntiPattern_LavaFlow": LavaFlowAntiPattern(graph),
            "AntiPattern_SwissArmyKnife": SwissArmyKnifeAntiPattern(graph),
            "AntiPattern_Spaghetti": SpaghettiCodeAntiPattern(graph),
        }
