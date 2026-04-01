# evaluation/metrics/function_metrics.py
import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric

class FanOutMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        
        # Csak függvényeken és metódusokon értelmezett
        if v["type"] not in ["function", "method"]:
            return 0.0
            
        fo_count = 0
        # Kifok (out-degree) vizsgálata a 'calls' élek mentén
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "calls":
                target_v = self.graph.vs[e.target]
                if target_v["type"] in ["function", "method"]:
                    fo_count += 1
                    
        return float(fo_count)


class ClusteringCoefficientMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        
        if v["type"] not in ["function", "method"]:
            return 0.0
            
        # 1. N(v) - szomszédok halmazának megkeresése (irányítatlan logikával)
        neighbors = set()
        for edge_id in self.graph.incident(vertex_id, mode="all"):
            e = self.graph.es[edge_id]
            if e["label"] == "calls":
                other_id = e.target if e.source == vertex_id else e.source
                other_v = self.graph.vs[other_id]
                if other_v["type"] in ["function", "method"]:
                    neighbors.add(other_id)
                    
        k_v = len(neighbors)
        
        # Ha a szomszédok száma kisebb mint 2, a CC definíció szerint 0
        if k_v < 2:
            return 0.0
            
        # 2. E_N(v) - Szomszédok közötti élek számának meghatározása
        e_n = 0
        neighbors_list = list(neighbors)
        
        # Végigiterálunk a szomszéd párokon
        for i in range(len(neighbors_list)):
            for j in range(i + 1, len(neighbors_list)):
                u = neighbors_list[i]
                w = neighbors_list[j]
                
                # Megnézzük, van-e 'calls' él u és w között (bármely irányban)
                # Az igraph select(_between=...) gyorsan visszaadja a két csúcs közötti éleket
                edges_between = self.graph.es.select(_between=([u], [w]))
                if any(e["label"] == "calls" for e in edges_between):
                    e_n += 1
                    
        # 3. Képlet alkalmazása
        cc_v = (2.0 * e_n) / (k_v * (k_v - 1))
        return float(cc_v)