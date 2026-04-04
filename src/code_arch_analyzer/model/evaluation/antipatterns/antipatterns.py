from code_arch_analyzer.model.evaluation.antipatterns.base_antipattern import (
    BaseAntiPattern,
)
from code_arch_analyzer.model.evaluation.config import THRESHOLDS


class TheBlobAntiPattern(BaseAntiPattern):
    def detect(self) -> list[int]:
        violations = []
        nom_max = THRESHOLDS["NOM_max"]
        cbo_max = THRESHOLDS["CBO_max"]

        for v in self.graph.vs.select(
            type_in=["class"]
        ):  # Csak konkrét osztályok [cite: 309]
            nom = v.attributes().get("NOM", 0) or 0
            cbo = v.attributes().get("CBO", 0) or 0
            tcc = v.attributes().get("TCC", 1) or 1

            # Méret és csatolás [cite: 310]
            s_size = min(1.0, max(0.0, (nom - nom_max) / nom_max)) if nom_max > 0 else 0
            s_coup = min(1.0, max(0.0, (cbo - cbo_max) / cbo_max)) if cbo_max > 0 else 0

            # Kohézió hiánya [cite: 311]
            s_coh = 1.0 - tcc

            # Környezet degradálása (N(c) szomszédok átlagos NOM-ja) [cite: 312]
            neighbors = self.graph.neighborhood(v.index, order=1, mode="all")
            coupled_classes = [
                self.graph.vs[n]
                for n in neighbors
                if n != v.index and self.graph.vs[n]["type"] == "class"
            ]

            mu_n = 0
            if coupled_classes:
                mu_n = sum(
                    (n.attributes().get("NOM", 0) or 0) for n in coupled_classes
                ) / len(coupled_classes)
            s_surr = max(0.0, 1.0 - (2 * mu_n) / nom_max) if nom_max > 0 else 0.0

            # Kockázati tényező kiszámítása [cite: 313]
            r = 0.4 * s_size + 0.3 * s_coup + 0.15 * s_coh + 0.15 * s_surr

            v["AntiPattern_TheBlob_Risk"] = r
            if r >= 0.7:
                violations.append(v.index)

        return violations


class LavaFlowAntiPattern(BaseAntiPattern):
    def detect(self) -> list[int]:
        violations = []
        targets = self.graph.vs.select(type_in=["function", "method", "class"])

        # Kezdeti állapot
        for v in targets:
            in_deg = self.graph.degree(
                v.index, mode="in"
            )  # Leegyszerűsítve az InDegUse-t
            # Heurisztika: 'main' nevezetűeket ne büntessük egyből
            is_entry = v["name"] == "main" if "name" in v.attributes() else False
            v["AntiPattern_LavaFlow_Risk"] = (
                1.0 if in_deg == 0 and not is_entry else 0.0
            )

        # Terjedés vizsgálata (Iteratív megközelítés)
        iterations = THRESHOLDS.get("LavaFlow_iterations", 5)
        for _ in range(iterations):
            new_risks = {}
            for w in targets:
                in_edges = self.graph.incident(w.index, mode="in")
                if not in_edges:
                    continue

                risk_sum = 0
                for edge_id in in_edges:
                    e = self.graph.es[edge_id]
                    if e["label"] == "calls":
                        u = self.graph.vs[e.source]
                        risk_sum += (
                            u.attributes().get("AntiPattern_LavaFlow_Risk", 0.0) or 0.0
                        )

                in_deg_use = len(
                    [
                        e
                        for e in in_edges
                        if self.graph.es[e]["label"] in ["calls", "references"]
                    ]
                )
                if in_deg_use > 0:
                    new_risks[w.index] = min(1.0, risk_sum / in_deg_use)

            # Frissítés
            for idx, r in new_risks.items():
                self.graph.vs[idx]["AntiPattern_LavaFlow_Risk"] = r

        for v in targets:
            if v["AntiPattern_LavaFlow_Risk"] >= 0.7:
                violations.append(v.index)

        return violations


class FunctionalDecompositionAntiPattern(BaseAntiPattern):
    def detect(self) -> dict:
        classes = self.graph.vs.select(type_in=["class", "abstractclass"])
        funcs = self.graph.vs.select(type_in=["function", "method"])

        if len(classes) == 0 or len(funcs) == 0:
            return {"violated": False, "risk": 0.0}

        # Strukturális szegénység
        v_poor = [
            c
            for c in classes
            if (c.attributes().get("DIT", 0) or 0) == 0
            and (c.attributes().get("NOC", 0) or 0) == 0
            and (c.attributes().get("NOM", 0) or 0) <= 2
        ]
        s_poor = len(v_poor) / len(classes)

        # Procedurális hívásláncok
        fo_values = [(f.attributes().get("FO", 0) or 0) for f in funcs]
        mu_fo = sum(fo_values) / len(funcs)
        max_fo = max(fo_values) if fo_values else 0

        # Javított heurisztika a csonka képlet alapján
        s_proc = min(1.0, max_fo / (mu_fo * 3)) if mu_fo > 0 else 0.0

        r_g = 0.7 * s_poor + 0.3 * s_proc
        self.graph["AntiPattern_FunctionalDecomp_Risk"] = r_g

        return {"violated": r_g >= 0.7, "risk": r_g}


class SpaghettiCodeAntiPattern(BaseAntiPattern):
    def detect(self) -> dict:
        v_class = self.graph.vs.select(type_in=["class"])
        v_func = self.graph.vs.select(type_in=["function", "method"])

        pc = self.graph["PC"] if "PC" in self.graph.attributes() else 0.0
        clust_cost = (
            self.graph["ClustCost"] if "ClustCost" in self.graph.attributes() else 0.0
        )

        # Heurisztika a Threshold_ClustCost-ra: egyedi hívások száma alapján
        unique_calls = len(
            set((e.source, e.target) for e in self.graph.es.select(label="calls"))
        )
        threshold_cc = unique_calls * THRESHOLDS.get("ClustCost_max_ratio", 0.3)

        # Makró szint [cite: 331]
        cc_ratio = min(1.0, clust_cost / threshold_cc) if threshold_cc > 0 else 0
        s_macro = 0.5 * pc + 0.5 * cc_ratio

        # Mikró szint (LoD sértések aránya) [cite: 332]
        lod_violations = sum(
            1 for c in v_class if "Rule_LoD" in (c.attributes().get("violations") or [])
        )
        s_micro = lod_violations / len(v_class) if len(v_class) > 0 else 0

        # Körök a hívási gráfban [cite: 333]
        call_subgraph = self.graph.subgraph_edges(
            self.graph.es.select(label="calls"), delete_vertices=False
        )
        components = call_subgraph.components(mode="STRONG")
        funcs_in_cycles = sum(len(c) for c in components if len(c) > 1)

        s_cycles = (
            min(1.0, funcs_in_cycles / (len(v_func) * 0.1)) if len(v_func) > 0 else 0
        )  # [cite: 334]

        r_g = 0.4 * s_macro + 0.3 * s_micro + 0.3 * s_cycles  # [cite: 335]
        self.graph["AntiPattern_Spaghetti_Risk"] = r_g

        return {"violated": r_g >= 0.7, "risk": r_g}


class SwissArmyKnifeAntiPattern(BaseAntiPattern):
    def detect(self) -> list[int]:
        violations = []
        nom_max = THRESHOLDS["NOM_max"]
        ca_max = THRESHOLDS["SwissArmyKnife_Ca_max"]

        for i_node in self.graph.vs.select(type_in=["interface", "abstractclass"]):
            nom = i_node.attributes().get("NOM", 0) or 0

            # S1: Interfész mérete
            s1 = min(1.0, nom / nom_max) if nom_max > 0 else 0

            # S2: ISP sértés mértéke (UR átlag)
            impl_edges = self.graph.incident(i_node.index, mode="in")
            impl_classes = [
                self.graph.vs[self.graph.es[e].source]
                for e in impl_edges
                if self.graph.es[e]["label"] == "implements"
            ]

            ur_sum = 0
            for c in impl_classes:
                # Heurisztika: ha megvan az ISP szabálynál az UR, használjuk azt, különben büntetjük
                ur_sum += c.attributes().get(f"UR_{i_node.index}", 0)

            s2 = 1.0 - (ur_sum / len(impl_classes)) if impl_classes else 0.0

            # S3: Afferent coupling (Kitalált heurisztika a csonka doksi alapján)
            in_refs = len(self.graph.incident(i_node.index, mode="in"))
            s3 = min(1.0, in_refs / ca_max)

            r = 0.4 * s1 + 0.4 * s2 + 0.2 * s3
            i_node["AntiPattern_SwissArmyKnife_Risk"] = r

            if r >= 0.7:
                violations.append(i_node.index)

        return violations
