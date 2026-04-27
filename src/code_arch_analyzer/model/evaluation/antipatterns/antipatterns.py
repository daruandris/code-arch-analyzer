from __future__ import annotations
from collections import deque
import igraph as ig
from code_arch_analyzer.model.evaluation.antipatterns.base_antipattern import (
    BaseAntiPattern,
)
from code_arch_analyzer.model.evaluation.config import CONFIG
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index
from code_arch_analyzer.model.evaluation.graph_utils import (
    build_module_scope_subgraph,
)
from code_arch_analyzer.model.evaluation.metrics.global_metrics import (
    ClustCostMetric,
    PCMetric,
)


class TheBlobAntiPattern(BaseAntiPattern):
    def get_occurrence_details(self) -> list[dict]:
        # Ha még nem futott le a detektálás, lefuttatjuk
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return getattr(self, "_occurrence_details", [])

    def detect(self) -> list[int]:
        violations = []
        self._occurrence_details = []  # Itt tároljuk a JSON-be szánt részleteket
        nom_max = CONFIG["thresholds"]["NOM_max"]
        cbo_max = CONFIG["thresholds"]["CBO_max"]
        nom_critical = 22  # A nagyon magas Blob határ
        index = self.graph_index

        for vertex_id in index.vertices_by_type.get("class", ()):
            v = self.graph.vs[vertex_id]
            nom = v.attributes().get("NOM", 0) or 0
            cbo = v.attributes().get("CBO", 0) or 0

            # TCC (Kohézió): ha hiányzik, feltételezzük, hogy magas (1.0)
            tcc = v.attributes().get("TCC", 1.0)
            if tcc is None:
                tcc = 1.0

            s_size = (
                min(1.0, max(0.0, (nom - nom_max) / nom_max)) if nom_max > 0 else 0.0
            )
            s_coup = (
                min(1.0, max(0.0, (cbo - cbo_max) / cbo_max)) if cbo_max > 0 else 0.0
            )
            s_coh = 1.0 - tcc

            # Kapcsolódó osztályok kigyűjtése
            coupled_class_ids = {
                index.get_other_endpoint(edge_id, vertex_id)
                for edge_id in index.all_edge_ids[vertex_id]
                if index.vertex_types[index.get_other_endpoint(edge_id, vertex_id)]
                == "class"
            }
            coupled_class_ids.discard(vertex_id)

            mu_n = 0.0
            if coupled_class_ids:
                mu_n = sum(
                    (self.graph.vs[n].attributes().get("NOM", 0) or 0)
                    for n in coupled_class_ids
                ) / len(coupled_class_ids)

            # Környezet "butasága"
            s_surr = max(0.0, 1.0 - (2 * mu_n) / nom_max) if nom_max > 0 else 0.0

            # --- Dinamikus Súlyozás ---
            if nom >= nom_critical:
                w_size, w_coup, w_coh, w_surr = 0.50, 0.25, 0.15, 0.10
            elif nom >= nom_max:
                w_size, w_coup, w_coh, w_surr = 0.30, 0.25, 0.15, 0.30
            else:
                w_size, w_coup, w_coh, w_surr = 0.40, 0.30, 0.15, 0.15

            r = w_size * s_size + w_coup * s_coup + w_coh * s_coh + w_surr * s_surr

            v["AntiPattern_TheBlob_Risk"] = r
            if r >= 0.75:
                violations.append(vertex_id)

                # Részletek elmentése a debug JSON számára
                self._occurrence_details.append(
                    {
                        "node_ids": [vertex_id],
                        "edge_specs": [],
                        "include_edges_between_nodes": False,
                        "risk": r,
                        "metrics_details": {
                            "nom": nom,
                            "cbo": cbo,
                            "tcc": tcc,
                            "mu_n": mu_n,
                            "components": {
                                "s_size": s_size,
                                "s_coup": s_coup,
                                "s_coh": s_coh,
                                "s_surr": s_surr,
                            },
                            "applied_weights": {
                                "w_size": w_size,
                                "w_coup": w_coup,
                                "w_coh": w_coh,
                                "w_surr": w_surr,
                            },
                        },
                    }
                )

        return violations


class LavaFlowAntiPattern(BaseAntiPattern):
    def get_occurrence_details(self) -> list[dict]:
        node_ids = sorted(set(self.detect() or []))
        if not node_ids:
            return []
        return [
            {
                "node_ids": node_ids,
                "edge_specs": [],
                "include_edges_between_nodes": True,
            }
        ]

    def detect(self) -> list[int]:
        index = self.graph_index
        targets = index.get_vertices_of_types(
            ("function", "method", "class", "abstractclass", "interface")
        )

        safe_nodes = set()
        queue = deque()

        ai_edge_labels = {"internal_api_call", "interop_call"}
        for v in self.graph.vs:
            if v.attributes().get("is_entry_point", False):
                queue.append(v.index)
            else:
                # Ha jön bele AI által talált szemantikus él, tekintsük élőnek (gyökérnek)
                in_edges = self.graph.incident(v.index, mode="in")
                for e_idx in in_edges:
                    if self.graph.es[e_idx]["label"] in ai_edge_labels:
                        queue.append(v.index)
                        break
        while queue:
            curr = queue.popleft()
            if curr in safe_nodes:
                continue
            safe_nodes.add(curr)
            for child_id in index.contains_children[curr]:
                if child_id not in safe_nodes:
                    queue.append(child_id)

        use_edge_labels = {
            "calls",
            "references",
            "internal_api_call",
            "interop_call",
            "process_spawn",
            "message_exchange",
            "inherits",
            "implements",
        }

        framework_methods = {
            "__init__",
            "constructor",
            "main",
            "toString",
            "__str__",
            "render",
            "setup",
            "teardown",
        }

        class_methods: dict[int, set[str]] = {}
        for cls_id in index.get_vertices_of_types(
            ("class", "abstractclass", "interface")
        ):
            methods = set()
            for child_id in index.contains_children[cls_id]:
                if index.vertex_types[child_id] in ("method", "function"):
                    m_name = self.graph.vs[child_id].attributes().get("name")
                    if m_name:
                        methods.add(m_name)
            class_methods[cls_id] = methods

        use_in_degree: dict[int, int] = {
            node_id: sum(
                1
                for edge_id in index.in_edge_ids[node_id]
                if index.edge_labels[edge_id] in use_edge_labels
            )
            for node_id in targets
        }

        for vertex_id in targets:
            v = self.graph.vs[vertex_id]
            in_deg_use = use_in_degree[vertex_id]

            is_entry = vertex_id in safe_nodes
            v_name = v.attributes().get("name")
            is_framework_hook = v_name in framework_methods

            is_polymorphic = False
            if index.vertex_types[vertex_id] in ("method", "function") and v_name:
                for edge_id in index.in_edge_ids_by_label[vertex_id].get(
                    "contains", ()
                ):
                    parent_cls_idx = index.edge_sources[edge_id]
                    anc_queue = deque([parent_cls_idx])
                    visited_anc = {parent_cls_idx}

                    while anc_queue and not is_polymorphic:
                        curr_anc = anc_queue.popleft()
                        for p_edge_id in index.out_edge_ids[curr_anc]:
                            if index.edge_labels[p_edge_id] not in (
                                "inherits",
                                "implements",
                            ):
                                continue
                            ancestor_idx = index.edge_targets[p_edge_id]
                            if ancestor_idx in visited_anc:
                                continue
                            visited_anc.add(ancestor_idx)
                            anc_queue.append(ancestor_idx)
                            if (
                                ancestor_idx in class_methods
                                and v_name in class_methods[ancestor_idx]
                            ):
                                is_polymorphic = True
                                break
                    if is_polymorphic:
                        break

            if (
                in_deg_use == 0
                and not is_entry
                and not is_framework_hook
                and not is_polymorphic
            ):
                v["AntiPattern_LavaFlow_Risk"] = 1.0
            else:
                v["AntiPattern_LavaFlow_Risk"] = 0.0

        max_iterations = CONFIG["thresholds"]["LavaFlow_iterations"]

        for _ in range(max_iterations):
            changed = False
            new_risks = {}

            for vertex_id in targets:
                in_deg_use = use_in_degree[vertex_id]
                if in_deg_use == 0:
                    continue

                risk_sum = 0.0
                for label in use_edge_labels:
                    for edge_id in index.in_edge_ids_by_label[vertex_id].get(label, ()):
                        source_id = index.edge_sources[edge_id]
                        source_v = self.graph.vs[source_id]
                        risk_sum += (
                            source_v.attributes().get("AntiPattern_LavaFlow_Risk", 0.0)
                            or 0.0
                        )

                new_risk = min(1.0, risk_sum / in_deg_use)
                current_risk = (
                    self.graph.vs[vertex_id]
                    .attributes()
                    .get("AntiPattern_LavaFlow_Risk", 0.0)
                    or 0.0
                )

                if abs(new_risk - current_risk) > 1e-5:
                    new_risks[vertex_id] = new_risk
                    changed = True

            for idx, risk in new_risks.items():
                self.graph.vs[idx]["AntiPattern_LavaFlow_Risk"] = risk

            if not changed:
                break

        # 1. Kigyűjtjük az elsődleges gyanúsítottakat egy halmazba a gyors kereséshez
        raw_violations = set()
        for vertex_id in targets:
            if (
                self.graph.vs[vertex_id]
                .attributes()
                .get("AntiPattern_LavaFlow_Risk", 0.0)
                or 0.0
            ) >= 0.7:
                raw_violations.add(vertex_id)

        # 2. TISZTÍTÓ FÁZIS: Bottom-Up megmentés
        # Ha egy osztály/interfész gyanúsított, de van legalább egy élő metódusa,
        # akkor maga az osztály is él!
        for vertex_id in list(raw_violations):
            if index.vertex_types[vertex_id] in ("class", "abstractclass", "interface"):
                has_alive_method = False

                for child_id in index.contains_children[vertex_id]:
                    # Ha a gyerek egy metódus, és NINCS benne a halott listában
                    if (
                        index.vertex_types[child_id] in ("method", "function")
                        and child_id not in raw_violations
                    ):
                        has_alive_method = True
                        break

                # Ha találtunk élő metódust, levesszük az osztályról a Lava Flow bélyeget
                if has_alive_method:
                    raw_violations.remove(vertex_id)
                    self.graph.vs[vertex_id]["AntiPattern_LavaFlow_Risk"] = 0.0

        return list(raw_violations)


class FunctionalDecompositionAntiPattern(BaseAntiPattern):
    def get_occurrence_details(self) -> list[dict]:
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return list(self._occurrence_details)

    def detect(self) -> list[int]:
        config = CONFIG["antipatterns"]["FunctionalDecomp"]
        index = self.graph_index

        risk_threshold = float(config.get("risk_threshold", 0.5) or 0.5)
        candidate_types = set(config.get("candidate_types", ("class", "abstractclass")))

        self._occurrence_details = []

        data_class_ids = {
            class_id
            for class_id in index.get_vertices_of_types(
                config.get("data_class_types", ("class",))
            )
            if self._is_structural_data_class(class_id)
        }

        data_member_to_class: dict[int, int] = {}
        for data_class_id in data_class_ids:
            for child_id in index.contains_children[data_class_id]:
                data_member_to_class[child_id] = data_class_id

        violations: list[int] = []

        # Brown szerinti procedurális "cselekvő" nevek (Xerces és DECOR specifikus szavakkal is)
        procedural_keywords = (
            "handler",
            "processor",
            "resolver",
            "dispatcher",
            "calculator",
            "evaluator",
            "manager",
            "action",
            "routine",
            "utility",
            "checker",
            "detector",
            "traverser",
        )

        for class_id in index.get_vertices_of_types(candidate_types):
            vertex = self.graph.vs[class_id]
            attrs = vertex.attributes()
            name = str(attrs.get("name") or "")

            methods = self._class_methods(class_id)
            nom = self._to_float(attrs.get("NOM"), default=float(len(methods)))

            # Kizárjuk a Data Class-okat és az igazán pici osztályokat
            if class_id in data_class_ids or nom < 2:
                continue

            has_project_local_inheritance = self._has_project_local_inheritance(
                class_id
            )

            attributes = [
                child
                for child in index.contains_children[class_id]
                if index.vertex_types[child] == "attribute"
            ]
            noa = len(attributes)

            used_data_class_ids = self._collect_used_data_classes(
                owner_class_id=class_id,
                method_ids=methods,
                data_class_ids=data_class_ids,
                data_member_to_class=data_member_to_class,
            )
            normalized_name = name.lower().replace("_", "").replace("-", "")

            is_procedural_name = any(
                normalized_name.endswith(kw) for kw in procedural_keywords
            )

            # --- ESET 1: "A Stateless Processor" ---
            # Kevés az állapot (NOA <= 2), de sok a metódus.
            case1_risk = 0.0
            if noa <= 2 and nom >= 5:
                case1_risk = min(1.0, nom / 15.0)
                if is_procedural_name:
                    case1_risk = min(1.0, case1_risk + 0.3)

            # --- ESET 2: "A Data Manipulator" ---
            # Adatosztályokon operál, de NINCS sok saját állapota (ha lenne, Blob lenne).
            case2_risk = 0.0
            if len(used_data_class_ids) >= 3 and noa <= 3:
                case2_risk = min(1.0, len(used_data_class_ids) / 6.0)
                if is_procedural_name:
                    case2_risk = min(1.0, case2_risk + 0.2)

            # --- ESET 3: Name-driven procedurális heurisztika ---
            # Ha egyértelműen procedurális neve van és van benne viselkedés.
            case3_risk = 0.0
            if is_procedural_name and nom >= 4:
                case3_risk = 0.7 + min(0.3, nom / 20.0)
                if (
                    noa > 5
                ):  # Ha túl sok állapota van, az csorbítja a procedurális profilt
                    case3_risk -= 0.3

            # --- ESET 4: "Utility Szerű" ---
            case4_risk = 0.0
            if nom >= 15 and not has_project_local_inheritance and noa <= 2:
                case4_risk = min(1.0, nom / 20.0)

            # A végső rizikó a LEGMAGASABB érték a fenti esetekből
            max_risk = max(case1_risk, case2_risk, case3_risk, case4_risk)

            if max_risk >= risk_threshold:
                reasons = []
                if case1_risk >= risk_threshold:
                    reasons.append(
                        f"High method count ({nom}) with low attribute count ({noa})"
                    )
                if case2_risk >= risk_threshold:
                    reasons.append(
                        f"Strong coupling to external data structures ({len(used_data_class_ids)} data classes used) with low internal state"
                    )
                if case3_risk >= risk_threshold:
                    reasons.append(
                        f"Name indicates procedural subroutine ('{name}') combined with behavior"
                    )
                if case4_risk >= risk_threshold:
                    reasons.append(
                        f"High method count ({nom}) without project-level abstraction and very low state"
                    )

                violations.append(class_id)
                self._occurrence_details.append(
                    {
                        "node_ids": [class_id],
                        "edge_specs": [],
                        "include_edges_between_nodes": False,
                        "risk": max_risk,
                        "nom": nom,
                        "noa": noa,
                        "used_data_class_count": len(used_data_class_ids),
                        "suspect_reasons": reasons,
                    }
                )

        return violations

    def _is_structural_data_class(self, class_id: int) -> bool:
        """
        Tisztán strukturális Data Class detektálás a DECOR logikája alapján.
        Egy adatosztálynak van állapota (NOA > 0), a metódusai pedig jellemzően
        nem végeznek bonyolult külső hívásokat (alacsony Fan-Out/WOC).
        """
        index = self.graph_index
        children = index.contains_children[class_id]

        attributes = [c for c in children if index.vertex_types[c] == "attribute"]
        methods = [c for c in children if index.vertex_types[c] == "method"]

        # 1. Kell lennie állapotnak, különben csak Utility class lenne
        if len(attributes) == 0:
            return False

        # 2. Viselkedés vizsgálata: hány metódus végez komoly KÜLSŐ hívást?
        behavior_method_count = 0
        for method_id in methods:
            external_calls = 0
            for edge_id in index.out_edge_ids_by_label[method_id].get("calls", []):
                target_id = index.edge_targets[edge_id]
                target_owner = index.get_enclosing_class(target_id)
                # Ha a hívott metódus egy másik osztályhoz tartozik, az külső hívás
                if target_owner != class_id:
                    external_calls += 1

            # Megengedünk metódusonként legfeljebb 1 külső hívást (pl. Objects.equals(a, b))
            if external_calls > 1:
                behavior_method_count += 1

        # 3. Tolerancia: A metódusok egy kis százaléka (pl. 20%) lehet igazi viselkedés,
        # hogy robusztus maradjon a modell nagy rendszereken is.
        allowed_behavior_methods = max(2, int(len(methods) * 0.2))

        return behavior_method_count <= allowed_behavior_methods

    def _class_methods(self, class_id: int) -> list[int]:
        index = self.graph_index
        return [
            child_id
            for child_id in index.contains_children[class_id]
            if index.vertex_types[child_id] == "method"
        ]

    def _has_project_local_inheritance(self, class_id: int) -> bool:
        index = self.graph_index
        for edge_id in index.out_edge_ids[class_id]:
            if (
                index.edge_labels[edge_id]
                not in CONFIG["antipatterns"]["FunctionalDecomp"][
                    "local_inheritance_edge_labels"
                ]
            ):
                continue
            target_id = index.edge_targets[edge_id]
            if self._is_project_local_type(target_id):
                return True
        return False

    def _is_project_local_type(self, vertex_id: int) -> bool:
        if not (0 <= vertex_id < self.graph.vcount()):
            return False
        index = self.graph_index
        if (
            index.vertex_types[vertex_id]
            not in CONFIG["antipatterns"]["FunctionalDecomp"]["project_local_types"]
        ):
            return False
        attrs = self.graph.vs[vertex_id].attributes()
        if attrs.get("is_external") or attrs.get("external"):
            return False
        return index.get_enclosing_module(vertex_id) is not None

    def _collect_used_data_classes(
        self,
        *,
        owner_class_id: int,
        method_ids: list[int],
        data_class_ids: set[int],
        data_member_to_class: dict[int, int],
    ) -> set[int]:
        index = self.graph_index
        used_data_class_ids: set[int] = set()
        source_ids = [owner_class_id, *method_ids]

        for source_id in source_ids:
            for edge_id in index.out_edge_ids[source_id]:
                if (
                    index.edge_labels[edge_id]
                    not in CONFIG["antipatterns"]["FunctionalDecomp"]["use_edge_labels"]
                ):
                    continue
                target_id = index.edge_targets[edge_id]
                data_class_id = self._resolve_data_class_target(
                    target_id=target_id,
                    data_class_ids=data_class_ids,
                    data_member_to_class=data_member_to_class,
                    allow_member_resolution=(source_id != owner_class_id),
                )
                if data_class_id is None or data_class_id == owner_class_id:
                    continue
                used_data_class_ids.add(data_class_id)
        return used_data_class_ids

    def _resolve_data_class_target(
        self,
        *,
        target_id: int,
        data_class_ids: set[int],
        data_member_to_class: dict[int, int],
        allow_member_resolution: bool = True,
    ) -> int | None:
        if target_id in data_class_ids:
            return target_id
        if not allow_member_resolution:
            return None
        direct_owner = data_member_to_class.get(target_id)
        if direct_owner in data_class_ids:
            return direct_owner
        enclosing_class = self.graph_index.get_enclosing_class(target_id)
        if enclosing_class in data_class_ids:
            return enclosing_class
        return None

    @staticmethod
    def _to_float(value, *, default: float = 0.0) -> float:
        try:
            if value is None:
                return default
            return float(value)
        except (TypeError, ValueError):
            return default


class SpaghettiCodeAntiPattern(BaseAntiPattern):
    def get_occurrence_details(self) -> list[dict]:
        # Ha még nem futott le a detektálás, lefuttatjuk
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return getattr(self, "_occurrence_details", [])

    def detect(self) -> list[int]:
        config = CONFIG["antipatterns"]["Spaghetti"]
        threshold = config.get("risk_threshold", 0.7)
        index = self.graph_index

        modules = index.vertices_by_type.get("module", [])
        module_results = {}

        # 1. FÁZIS: Nyers adatok kiszámítása az összes modulra
        for module_id in modules:
            scoped_graph = build_module_scope_subgraph(self.graph, module_id)

            risk = 0.0
            details = {}
            if scoped_graph.vcount() > 0:
                result = self._evaluate_graph(scoped_graph)
                risk = result["risk"]
                details = result.get("details", {})

            module_results[module_id] = {"risk": risk, "details": details}
            self.graph.vs[module_id]["AntiPattern_Spaghetti_Risk"] = risk

        violations = []
        self._occurrence_details = []  # Itt tároljuk a JSON-be szánt extra infókat

        # 2. FÁZIS: Szűrés és a kimenet felépítése
        for module_id in modules:
            res = module_results[module_id]
            risk = res["risk"]

            if risk < threshold:
                continue

            # Közvetlen gyermek modulok lekérése
            child_modules = [
                child_id
                for child_id in index.contains_children[module_id]
                if index.vertex_types[child_id] == "module"
            ]

            is_emergent_spaghetti = False

            if not child_modules:
                # Ha nincs almodulja, és elérte a küszöböt, akkor ő maga a spagetti
                is_emergent_spaghetti = True
            else:
                max_child_risk = max(
                    [
                        module_results.get(c, {"risk": 0.0})["risk"]
                        for c in child_modules
                    ],
                    default=0.0,
                )
                max_child_scc = max(
                    [
                        module_results.get(c, {"details": {}})
                        .get("details", {})
                        .get("max_scc_size", 0)
                        for c in child_modules
                    ],
                    default=0,
                )

                parent_scc = res.get("details", {}).get("max_scc_size", 0)

                # Emergens logika
                if (
                    (max_child_risk < threshold and risk >= threshold)
                    or risk > max_child_risk + 0.05
                    or (
                        parent_scc > max_child_scc
                        and parent_scc >= config.get("scc_safe_size", 3)
                    )
                ):
                    is_emergent_spaghetti = True

            if is_emergent_spaghetti:
                violations.append(module_id)
                # ELMENTJÜK A RÉSZLETEKET, HOGY A JSON-BEN BENNE LEGYEN
                self._occurrence_details.append(
                    {
                        "node_ids": [module_id],
                        "edge_specs": [],
                        "include_edges_between_nodes": False,
                        "risk": risk,
                        "metrics_details": res[
                            "details"
                        ],  # Itt lesz benne a macro, micro, ciklus stb.
                    }
                )

        return violations

    def _evaluate_graph(self, graph: ig.Graph) -> dict:
        config = CONFIG["antipatterns"]["Spaghetti"]
        index = get_graph_index(graph)

        func_ids = index.get_vertices_of_types(("function", "method"))
        func_count = len(func_ids)

        # 1. MÉRET BÜNTETÉS (Size Penalty)
        # Ha nagyon kevés a függvény, nem lehet egy egész modulnyi spagettiről beszélni.
        min_funcs = 10
        size_factor = min(1.0, func_count / min_funcs) if func_count > 0 else 0.0

        if func_count == 0:
            return {"risk": 0.0, "details": {}}

        # --- MACRO SZINT ---
        pc = PCMetric(graph).calculate() or 0.0
        clust_cost = ClustCostMetric(graph).calculate() or 0.0
        cc_ratio = self._calculate_clustcost_ratio(graph)
        s_macro = 0.5 * pc + 0.5 * cc_ratio

        # --- MICRO SZINT: Függvény káosz ---
        fo_cutoff = config.get("fo_absolute_max", 15)
        high_fo_count = sum(
            1
            for f in func_ids
            if (graph.vs[f].attributes().get("FO", 0) or 0) >= fo_cutoff
        )
        high_fo_ratio = high_fo_count / func_count

        # ABSZOLÚT ÉS RELATÍV RIZIKÓ (Dilúció ellen!)
        # Ha van >5 brutális Fan-Out, az mindenképp max rizikó.
        abs_fo_risk = min(1.0, high_fo_count / 5.0)
        rel_fo_risk = min(1.0, high_fo_ratio / config.get("fo_density_critical", 0.05))
        high_fo_risk = max(abs_fo_risk, rel_fo_risk)

        cc_cutoff = config.get("cc_absolute_max", 15)
        high_cc_count = sum(
            1
            for f in func_ids
            if (graph.vs[f].attributes().get("CC", 0) or 0) >= cc_cutoff
        )
        high_cc_ratio = high_cc_count / func_count

        # Ha van >5 egekbe szökő komplexitású metódus, az mindenképp max rizikó.
        abs_cc_risk = min(1.0, high_cc_count / 5.0)
        rel_cc_risk = min(1.0, high_cc_ratio / config.get("cc_density_critical", 0.05))
        high_cc_risk = max(abs_cc_risk, rel_cc_risk)

        # Low Clust
        low_clust_candidates = [
            f for f in func_ids if (graph.vs[f].attributes().get("FO", 0) or 0) >= 2
        ]
        low_clust_count = sum(
            1
            for f in low_clust_candidates
            if (graph.vs[f].attributes().get("ClustCoef", 1.0) or 0.0)
            <= config.get("low_clust_threshold", 0.2)
        )
        low_clust_ratio = (
            low_clust_count / len(low_clust_candidates) if low_clust_candidates else 0.0
        )

        function_weights = config.get(
            "function_weights", {"high_fo": 0.3, "high_cc": 0.45, "low_clust": 0.25}
        )
        function_chaos = (
            function_weights["high_fo"] * high_fo_risk
            + function_weights.get("high_cc", 0.45) * high_cc_risk
            + function_weights["low_clust"] * low_clust_ratio
        )

        # Micro szint: Osztály káosz (Szűrés bevezetése)
        # Csak a valódi osztályokat nézzük, amiknek van legalább 3 metódusuk (Kizárjuk az adat-osztályokat és interfészeket)
        class_ids = [
            c
            for c in index.vertices_by_type.get("class", ())
            if (graph.vs[c].attributes().get("NOM", 0) or 0) >= 3
        ]
        class_chaos = 0.0
        if class_ids:
            chaotic_classes = sum(
                1
                for c in class_ids
                if (graph.vs[c].attributes().get("TCC", 1.0) or 0.0)
                < config.get("class_tcc_threshold", 0.33)
                or (graph.vs[c].attributes().get("LCOM4", 1.0) or 0.0)
                > config.get("class_lcom4_threshold", 2.0)
            )
            class_chaos = chaotic_classes / len(class_ids)

        paradigm = "oo" if len(class_ids) >= 3 else "procedural"

        if paradigm == "procedural":
            s_micro = function_chaos
        else:
            s_micro = max(function_chaos, class_chaos)

        # --- CIKLUSOK: Hívási körök (SCC) ---
        call_vertex_ids = func_ids
        local_map = {v: i for i, v in enumerate(call_vertex_ids)}
        call_graph = ig.Graph(directed=True)
        call_graph.add_vertices(len(call_vertex_ids))
        call_edges = [
            (local_map[index.edge_sources[e]], local_map[index.edge_targets[e]])
            for e in index.edge_ids_by_label.get("calls", ())
            if index.edge_sources[e] in local_map and index.edge_targets[e] in local_map
        ]
        if call_edges:
            call_graph.add_edges(call_edges)

        components = call_graph.components(mode="STRONG") if call_vertex_ids else []
        max_scc_size = max([len(c) for c in components], default=0)
        safe_size = config.get("scc_safe_size", 3)
        crit_size = config.get("scc_critical_size", 15)

        if max_scc_size <= safe_size:
            s_cycles = 0.0
        else:
            s_cycles = (
                min(1.0, (max_scc_size - safe_size) / (crit_size - safe_size))
                if crit_size > safe_size
                else 1.0
            )

        # --- Dinamikus súlyozás ---
        weights = config.get("weights", {"macro": 0.4, "micro": 0.3, "cycles": 0.3})
        w_macro = weights.get("macro", 0.4)
        w_micro = weights.get("micro", 0.3)
        w_cycles = weights.get("cycles", 0.3)

        if (s_micro >= 0.4 or high_cc_risk > 0.8) and s_cycles < 0.5:
            effective_micro = max(s_micro, high_cc_risk)
            micro_dominance = min(1.0, (effective_micro - 0.4) * 2.0)
            shift = micro_dominance * w_cycles * (1.0 - s_cycles)
            w_cycles -= shift
            w_micro += shift

        # VÉGSŐ RIZIKÓ KISZÁMÍTÁSA (Méret szorzóval)
        raw_risk = w_macro * s_macro + w_micro * s_micro + w_cycles * s_cycles
        risk = raw_risk * size_factor

        return {
            "risk": risk,
            "details": {
                "macro": s_macro,
                "micro": s_micro,
                "cycles": s_cycles,
                "pc": pc,
                "clustcost": clust_cost,
                "clustcost_ratio": cc_ratio,
                "high_fo_risk": high_fo_risk,
                "high_fo_ratio": high_fo_ratio,
                "high_cc_risk": high_cc_risk,
                "high_cc_ratio": high_cc_ratio,
                "low_clust_ratio": low_clust_ratio,
                "class_chaos": class_chaos,
                "max_scc_size": max_scc_size,
                "paradigm": paradigm,
                "size_factor": size_factor,
                "applied_weights": {
                    "macro": w_macro,
                    "micro": w_micro,
                    "cycles": w_cycles,
                },
            },
        }

    def _calculate_clustcost_ratio(self, graph: ig.Graph) -> float:
        index = get_graph_index(graph)
        clust_cost = ClustCostMetric(graph).calculate()
        if clust_cost is None:
            return 0.0

        v_func_total = len(index.get_vertices_of_types(("function", "method")))
        e_call_unique = len(
            {
                (index.edge_sources[edge_id], index.edge_targets[edge_id])
                for edge_id in index.edge_ids_by_label.get("calls", ())
                if index.vertex_types[index.edge_sources[edge_id]]
                in {"function", "method"}
                and index.vertex_types[index.edge_targets[edge_id]]
                in {"function", "method"}
            }
        )
        if e_call_unique == 0 or v_func_total == 0:
            return 0.0
        lam = CONFIG["params"]["lambda_cost"]
        max_possible_cost = e_call_unique * (v_func_total**lam)
        if max_possible_cost <= 0:
            return 0.0
        return min(1.0, clust_cost / float(max_possible_cost))


class SwissArmyKnifeAntiPattern(BaseAntiPattern):
    def get_occurrence_details(self) -> list[dict]:
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return getattr(self, "_occurrence_details", [])

    def detect(self) -> list[int]:
        violations = []
        self._occurrence_details = []
        nom_max = CONFIG["thresholds"]["NOM_max"]
        index = self.graph_index

        for vertex_id in index.vertices_by_type.get("class", ()):
            v = self.graph.vs[vertex_id]
            nom = v.attributes().get("NOM", 0) or 0

            # 1. Alapfeltétel: Egy svájci bicska hatalmas.
            if nom < nom_max:
                v["AntiPattern_SwissArmyKnife_Risk"] = 0.0
                continue

            s_size = min(1.0, max(0.0, (nom - nom_max) / nom_max))

            # 2. "Pengék" / Szolgáltatások száma (Interfészek)
            implements_edges = index.out_edge_ids_by_label[vertex_id].get(
                "implements", []
            )
            interface_count = len(implements_edges)
            # 2 vagy több interfész implementálása már nagyon gyanús
            s_interfaces = min(1.0, interface_count / 2.0)

            # 3. Feldolgozási komplexitás (A SAK dolgozik, nem csak adatot tárol)
            # Megszámoljuk az átlagos kimenő hívásokat metódusonként
            methods = [
                child
                for child in index.contains_children[vertex_id]
                if index.vertex_types[child] == "method"
            ]
            total_calls = 0
            for m_id in methods:
                total_calls += len(index.out_edge_ids_by_label[m_id].get("calls", []))

            avg_calls = total_calls / len(methods) if methods else 0.0
            # Ha egy metódus átlagosan legalább 2.5 másik metódust hív, az már komoly "motor"
            s_processing = min(1.0, avg_calls / 2.5)

            # 4. Kohézió hiánya (független funkciók egy osztályban)
            tcc = v.attributes().get("TCC", 1.0)
            if tcc is None:
                tcc = 1.0
            s_coh = 1.0 - tcc

            # Új elméleti súlyozás:
            # A SAK egy hatalmas (0.25), sokarcú (0.25), és KEMÉNYEN DOLGOZÓ (0.40) logikai osztály.
            r = 0.25 * s_size + 0.25 * s_interfaces + 0.40 * s_processing + 0.10 * s_coh
            v["AntiPattern_SwissArmyKnife_Risk"] = r

            if r >= 0.75:
                violations.append(vertex_id)

                self._occurrence_details.append(
                    {
                        "node_ids": [vertex_id],
                        "edge_specs": [],
                        "include_edges_between_nodes": False,
                        "risk": r,
                        "metrics_details": {
                            "nom": nom,
                            "interface_count": interface_count,
                            "avg_calls_per_method": avg_calls,
                            "tcc": tcc,
                            "components": {
                                "s_size": s_size,
                                "s_interfaces": s_interfaces,
                                "s_processing": s_processing,
                                "s_coh": s_coh,
                            },
                        },
                    }
                )

        return violations
