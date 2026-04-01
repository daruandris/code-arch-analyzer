import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.function_metrics import *
from code_arch_analyzer.model.evaluation.score_calculator import ScoreCalculator

class Evaluator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.score_calculator = ScoreCalculator(self.graph)
        self.node_metrics = {
            "FO": FanOutMetric(self.graph),
            "CC": ClusteringCoefficientMetric(self.graph)
        }

    def evaluate(self):
        self._calculate_node_metrics()
        
        # Később ide jönnek a global metrikák, szabályok (rules) és antiminták (antipatterns)
        
        # Teszteléshez kiíratjuk az eredményeket
        self._print_test_results()

    def _calculate_node_metrics(self):
        # Végigiterálunk a gráf összes csúcsán
        for v in self.graph.vs:
            # Minden beregisztrált metrikát lefuttatunk
            for metric_name, metric_calculator in self.node_metrics.items():
                val = metric_calculator.calculate(v.index)
                
                # Ha a metrika értelmezhető volt a csúcsra (pl. > 0 vagy specifikus típus)
                # Eltároljuk a gráfban, így a JSON exportba is belekerül!
                v[metric_name] = val

    def _print_test_results(self):
        print("\n--- [ ÉRTÉKELÉS EREDMÉNYEI (TESZT) ] ---")
        
        # Kiszámoljuk a P_CC-t az elmélet alapján
        p_cc = self.score_calculator.calculate_p_cc()
        print(f"P_CC (Átlagos Clustering Coefficient): {p_cc:.2f}%")    
        print("----------------------------------------\n")