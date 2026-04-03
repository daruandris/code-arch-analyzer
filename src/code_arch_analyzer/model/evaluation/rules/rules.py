from code_arch_analyzer.model.evaluation.rules.base_rules import BaseRule
from code_arch_analyzer.model.evaluation.config import THRESHOLDS


class ADPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        # Csak a modulokat és az imports éleket nézzük
        modules = self.graph.vs.select(type="module")
        subgraph = self.graph.subgraph_edges(
            self.graph.es.select(
                label="imports", _source_in=modules, _target_in=modules
            ),
            delete_vertices=False,
        )

        # Ha nem DAG (Directed Acyclic Graph), akkor kör van benne
        if not subgraph.is_dag():
            # Egy egyszerű kördetektálás: visszakapjuk azokat a csúcsokat, amik körben vannak
            # Megjegyzés: Az iGraph alapból nem adja vissza a körben lévő csúcsokat is_dag() esetén,
            # de a topologikus rendezés hibája alapján vagy feedback arc set-tel kinyerhetjük a "rossz" éleket/csúcsokat.
            feedback_arcs = subgraph.feedback_arc_set()
            violating_nodes = set()
            for edge_id in feedback_arcs:
                edge = subgraph.es[edge_id]
                violating_nodes.add(edge.source)
                violating_nodes.add(edge.target)
            return list(violating_nodes)
        return []


class SDPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        violations = set()
        imports_edges = self.graph.es.select(label="imports")

        for edge in imports_edges:
            u = self.graph.vs[edge.source]
            v = self.graph.vs[edge.target]

            # Ellenőrizzük, hogy mindkét csúcs modul-e, és ki van-e számolva az I metrika
            if u["type"] == "module" and v["type"] == "module":
                i_u = u.attributes().get("I")
                i_v = v.attributes().get("I")

                if (
                    i_u is not None and i_v is not None and (i_u < i_v)
                ):  # Ha a forrás stabilabb (kisebb I), mint a cél, az sérti a szabályt
                    violations.add(u.index)
        return list(violations)


class DIPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def _get_class_of(self, node_index: int) -> int | None:
        node = self.graph.vs[node_index]
        if node["type"] in ["class", "abstractclass", "interface"]:
            return node_index

        # Ha metódus vagy attribútum, keressük meg a szülő osztályát
        for e in self.graph.es.select(_target=node_index, label="contains"):
            parent = self.graph.vs[e.source]
            if parent["type"] in ["class", "abstractclass", "interface"]:
                return parent.index
        return None

    def _get_module_of(self, node_index: int) -> int | None:
        node = self.graph.vs[node_index]
        if node["type"] == "module":
            return node_index

        # Rekurzívan felfelé a contains éleken a modulig
        for e in self.graph.es.select(_target=node_index, label="contains"):
            return self._get_module_of(e.source)
        return None

    def _is_active_class(self, class_index: int) -> bool:
        # False-positive szűrő: DTO-k (adatosztályok) felismerése.
        # Ha van legalább egy metódusa, aminek a Fan-Out (FO) értéke > 0, akkor aktív.
        for e in self.graph.es.select(_source=class_index, label="contains"):
            child = self.graph.vs[e.target]
            if child["type"] == "method":
                if child.attributes().get("FO", 0) > 0:
                    return True
        return False

    def get_violations(self) -> list[int]:
        violations = set()

        # Csak a tényleges függőségeket (hívások és hivatkozások) vizsgáljuk
        dependency_edges = self.graph.es.select(label_in=["calls", "references"])

        for edge in dependency_edges:
            c_u_idx = self._get_class_of(edge.source)
            c_v_idx = self._get_class_of(edge.target)

            # Ha valamelyik végpont nem osztályhoz tartozik, vagy osztályon belüli hívás, átugorjuk
            if c_u_idx is None or c_v_idx is None or c_u_idx == c_v_idx:
                continue

            c_u = self.graph.vs[c_u_idx]
            c_v = self.graph.vs[c_v_idx]

            # 1. B) ELV ELLENŐRZÉSE: Absztrakció nem függhet konkrét implementációtól
            if c_u["type"] in ["interface", "abstractclass"] and c_v["type"] == "class":
                violations.add(c_u_idx)
                continue  # Ha már itt elbukott, mehetünk a következő élre

            # 2. A) ELV ELLENŐRZÉSE: Magas szint nem függhet konkrét alacsony szinttől
            mod_u_idx = self._get_module_of(c_u_idx)
            mod_v_idx = self._get_module_of(c_v_idx)

            # Ha átlépik a modulhatárt...
            if (
                mod_u_idx is not None
                and mod_v_idx is not None
                and mod_u_idx != mod_v_idx
            ):
                # ... és a célpont egy konkrét osztály ...
                if c_v["type"] == "class":
                    # ... és az osztály nem csak egy ártatlan adattároló (DTO):
                    if self._is_active_class(c_v_idx):
                        violations.add(c_u_idx)

        return list(violations)


class ISPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        violations = set()
        theta_nom = THRESHOLDS.get("ISP_NOM_min", 2)
        theta_ur = THRESHOLDS.get("ISP_UR_min", 1 / 3)

        # Keressük meg az összes absztrakt ősosztályt/interface-t
        interfaces = self.graph.vs.select(type_in=["interface", "abstractclass"])

        for i_node in interfaces:
            nom = i_node.attributes().get("NOM", 0)
            if nom < theta_nom:
                continue  # Ha NOM < 20, az interface megfelel

            # Kliensek keresése, amik implementálják
            implementors = []
            for edge in self.graph.es.select(
                _target=i_node.index, label_in=["implements", "inherits"]
            ):
                src = self.graph.vs[edge.source]
                if src["type"] == "class":
                    implementors.append(src)

            # Az Interface metódusai
            i_methods = [
                self.graph.vs[e.target]
                for e in self.graph.es.select(_source=i_node.index, label="contains")
                if self.graph.vs[e.target]["type"] == "method"
            ]
            m_exp_i_len = len(i_methods)

            if m_exp_i_len == 0:
                continue

            for c_node in implementors:
                # A kliens metódusai
                c_methods = [
                    self.graph.vs[e.target]
                    for e in self.graph.es.select(
                        _source=c_node.index, label="contains"
                    )
                    if self.graph.vs[e.target]["type"] == "method"
                ]

                used_methods_count = 0
                for c_m in c_methods:
                    # Megnézzük, van-e a metódusnak kimenő hívása vagy attribútum hivatkozása
                    active_edges = self.graph.es.select(
                        _source=c_m.index, label_in=["calls", "references"]
                    )
                    if (
                        len(active_edges) > 0
                    ):  # Csak az érdemi implementációt (FO > 0) számoljuk
                        out_edges = self.graph.es.select(
                            _source=c_m.index,
                            _target_in=[m.index for m in i_methods],
                            label_in=["implements", "inherits"],
                        )

                        if len(out_edges) > 0:
                            used_methods_count += 1
                        else:
                            # Fallback: névegyezés alapú azonosítás
                            i_method_names = [
                                m["name"] for m in i_methods if "name" in m.attributes()
                            ]
                            if c_m.attributes().get("name") in i_method_names:
                                used_methods_count += 1

                # UR (Usage Ratio) kiszámítása
                ur = used_methods_count / m_exp_i_len
                if ur < theta_ur:
                    violations.add(i_node.index)
                    break  # Elég egy sértő kliens ahhoz, hogy az Interface elbukjon a szabályon [cite: 241]

        return list(violations)


class LoDRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def _get_class_of(self, node_index: int):
        in_edges = self.graph.es.select(_target=node_index, label="contains")
        for e in in_edges:
            parent = self.graph.vs[e.source]
            if parent["type"] in ["class", "abstractclass", "interface"]:
                return parent.index
        return None

    def _get_sigma_c(self, class_index: int) -> set[int]:
        sigma = {class_index}
        out_edges = self.graph.es.select(_source=class_index, label="contains")
        for e in out_edges:
            sigma.add(e.target)
        return sigma

    def get_violations(self) -> list[int]:
        violations = set()
        classes = self.graph.vs.select(type="class")

        for c_node in classes:
            c_idx = c_node.index
            sigma_c = self._get_sigma_c(c_idx)

            # Barátok (Friends) halmazának felépítése
            friends = set()
            for node_idx in sigma_c:
                # Lekérjük a csúcshoz tartozó összes él ID-ját (kimenőt és bemenőt is)
                incident_edge_ids = self.graph.incident(node_idx, mode="all")

                for e_id in incident_edge_ids:
                    e = self.graph.es[
                        e_id
                    ]  # Kinyerjük magát az él objektumot az ID alapján

                    # Kihagyjuk a calls és contains éleket
                    if e["label"] not in ["calls", "contains"]:
                        # Megkeressük az él másik végét
                        other_idx = e.target if e.source == node_idx else e.source
                        if other_idx not in sigma_c:
                            # Visszakeressük a másik végpont osztályát
                            other_v = self.graph.vs[other_idx]
                            other_class_idx = (
                                self._get_class_of(other_idx)
                                if other_v["type"]
                                not in ["class", "abstractclass", "interface"]
                                else other_idx
                            )

                            if other_class_idx is not None:
                                friends.add(other_class_idx)

            # A metódusok (m) hívásainak (m') ellenőrzése
            c_methods = [v for v in sigma_c if self.graph.vs[v]["type"] == "method"]
            for m_idx in c_methods:
                calls_edges = self.graph.es.select(_source=m_idx, label="calls")
                for e in calls_edges:
                    m_prime_idx = e.target
                    c_prime_idx = self._get_class_of(m_prime_idx)

                    # Ha a hívott metódus osztálya nem saját maga, és nincs benne a barátok halmazában
                    if (
                        c_prime_idx is not None
                        and c_prime_idx != c_idx
                        and c_prime_idx not in friends
                    ):
                        violations.add(c_idx)
                        break

                if c_idx in violations:
                    break

        return list(violations)
