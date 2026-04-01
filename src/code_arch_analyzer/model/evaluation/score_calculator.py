import igraph as ig
from code_arch_analyzer.model.evaluation.config import THRESHOLDS


class ScoreCalculator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    def calculate_p_cc(self) -> float:
        # Kiválasztjuk a függvényeket és metódusokat (V_func)
        v_func = [v for v in self.graph.vs if v["type"] in ["function", "method"]]
        
        if not v_func:
            return 100.0  # Ha nincs függvény, nincs komplexitás
            
        total_cc = 0.0
        for v in v_func:
            # A metrikát korábban már kiszámoltuk és eltároltuk a csúcsban
            cc_val = v.attributes().get("CC", 0.0)
            total_cc += cc_val
            
        avg_cc = total_cc / len(v_func)
        
        # A képletek alapján a P_CC egy önálló százalékos vagy arányos érték. 
        # Mivel a CC [0,1] között van, 100-zal szorozva százalékot kapunk.
        return avg_cc * 100.0