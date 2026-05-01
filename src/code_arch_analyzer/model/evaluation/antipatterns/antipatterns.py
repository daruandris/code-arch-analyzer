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
    #find big classes, with poor neighbouring classes
    def _get_details(self) -> list[dict]:
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return getattr(self, "_occurrence_details", [])

    def detect(self) -> list[int]:
        violations = []
        self._occurrence_details = []
        nom_max = CONFIG["thresholds"]["NOM_max"]
        cbo_max = CONFIG["thresholds"]["CBO_max"]
        nom_critical = 22
        index = self.graph_index

        for v_id in index.vertices_by_type.get("class", ()):
            v = self.graph.vs[v_id]
            nom = v.attributes().get("NOM", 0) or 0
            cbo = v.attributes().get("CBO", 0) or 0

            tcc = v.attributes().get("TCC", 1.0)
            if tcc is None:
                tcc = 1.0

            #risk1 - size
            s_size = (
                min(1.0, max(0.0, (nom - nom_max) / nom_max)) if nom_max > 0 else 0.0
            )
            #risk2 -coupling
            s_coup = (
                min(1.0, max(0.0, (cbo - cbo_max) / cbo_max)) if cbo_max > 0 else 0.0
            )
            #risk3-cohesion
            s_coh = 1.0 - tcc

            coupled_classes = {
                index.get_other_endpoint(edge_id, v_id)
                for edge_id in index.all_edge_ids[v_id]
                if index.vertex_types[index.get_other_endpoint(edge_id, v_id)]
                == "class"
            }
            coupled_classes.discard(v_id)

            # calculate average NOM of coupled classes
            mu_n = 0.0
            if coupled_classes:
                mu_n = sum(
                    (self.graph.vs[n].attributes().get("NOM", 0) or 0)
                    for n in coupled_classes
                ) / len(coupled_classes)
            #risk 4 - surrounding is degragated
            s_surr = max(0.0, 1.0 - (2 * mu_n) / nom_max) if nom_max > 0 else 0.0

            # set weights based on the size of the class
            if nom >= nom_critical:
                w_size, w_coup, w_coh, w_surr = 0.50, 0.25, 0.15, 0.10
            elif nom >= nom_max:
                w_size, w_coup, w_coh, w_surr = 0.30, 0.25, 0.15, 0.30
            else:
                w_size, w_coup, w_coh, w_surr = 0.40, 0.30, 0.15, 0.15

            r = w_size * s_size + w_coup * s_coup + w_coh * s_coh + w_surr * s_surr

            v["AntiPattern_TheBlob_Risk"] = r
            if r >= 0.75:
                violations.append(v_id)

                self._occurrence_details.append(
                    {
                        "node_ids": [v_id],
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
    # find dead code
    def _get_details(self) -> list[dict]:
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
        use_edges = {
            "calls",
            "references",
            "internal_api_call",
            "interop_call",
            "process_spawn",
            "message_exchange",
            "inherits",
            "implements",
        }
        # identify safe nodes (entrypoints)
        safe_nodes = set()
        q = deque()
        ai_edge_labels = {"internal_api_call", "interop_call"}
        for v in self.graph.vs:
            if v.attributes().get("is_entry_point", False):
                q.append(v.index)
            else:
                in_edges = self.graph.incident(v.index, mode="in")
                for e_idx in in_edges:
                    if self.graph.es[e_idx]["label"] in ai_edge_labels:
                        q.append(v.index)
                        break
        #bfs to propagate safety to children
        while q:
            curr = q.popleft()
            if curr in safe_nodes:
                continue
            safe_nodes.add(curr)
            for child_id in index.contains_children[curr]:
                if child_id not in safe_nodes:
                    q.append(child_id)

        # map classes to their methods
        class_methods: dict[int, set[str]] = {}
        for cls_id in index.get_vertices_of_types(
            ("class", "abstractclass", "interface")
        ):
            methods = set()
            for c in index.contains_children[cls_id]:
                if index.vertex_types[c] in ("method", "function"):
                    m_name = self.graph.vs[c].attributes().get("name")
                    if m_name:
                        methods.add(m_name)
            class_methods[cls_id] = methods

        #calculate how many times target is used
        use_in_degree: dict[int, int] = {
            n: sum(
                1
                for e in index.in_edge_ids[n]
                if index.edge_labels[e] in use_edges
            )
            for n in targets
        }

        for v_id in targets:
            v = self.graph.vs[v_id]
            in_deg_use = use_in_degree[v_id]
            is_entry = v_id in safe_nodes
            v_name = v.attributes().get("name")
            is_polymorphic = False
            # overriding counts as using
            if index.vertex_types[v_id] in ("method", "function") and v_name:
                for e in index.in_edge_ids_by_label[v_id].get(
                    "contains", ()
                ):
                    parent_cls_idx = index.edge_sources[e]
                    aq = deque([parent_cls_idx])
                    visited_anc = {parent_cls_idx}
                    # go up in inharitance tree, to see overrides
                    while aq and not is_polymorphic:
                        curr_anc = aq.popleft()
                        for f in index.out_edge_ids[curr_anc]:
                            if index.edge_labels[f] not in (
                                "inherits",
                                "implements",
                            ):
                                continue
                            ancestor_id = index.edge_targets[f]
                            if ancestor_id in visited_anc:
                                continue
                            visited_anc.add(ancestor_id)
                            aq.append(ancestor_id)
                            if (
                                ancestor_id in class_methods
                                and v_name in class_methods[ancestor_id]
                            ):
                                is_polymorphic = True
                                break
                    if is_polymorphic:
                        break

            if (
                in_deg_use == 0
                and not is_entry
                and not is_polymorphic
            ):
                v["AntiPattern_LavaFlow_Risk"] = 1.0
            else:
                v["AntiPattern_LavaFlow_Risk"] = 0.0

        #spread useness
        for _ in range(CONFIG["thresholds"]["LavaFlow_iterations"]):
            changed = False
            new_risks = {}

            for vid in targets:
                in_deg_use = use_in_degree[vid]
                if in_deg_use == 0:
                    continue

                risk_sum = 0.0
                for label in use_edges:
                    for e in index.in_edge_ids_by_label[vid].get(label, ()):
                        source_id = index.edge_sources[e]
                        source_v = self.graph.vs[source_id]
                        risk_sum += (
                            source_v.attributes().get("AntiPattern_LavaFlow_Risk", 0.0)
                            or 0.0
                        )
                # average risks
                new_risk = min(1.0, risk_sum / in_deg_use)
                current_risk = (
                    self.graph.vs[vid]
                    .attributes()
                    .get("AntiPattern_LavaFlow_Risk", 0.0)
                    or 0.0
                )

                if abs(new_risk - current_risk) > 1e-5:
                    new_risks[vid] = new_risk
                    changed = True

            for i, risk in new_risks.items():
                self.graph.vs[i]["AntiPattern_LavaFlow_Risk"] = risk

            if not changed:
                break
        # get violations
        violations = set()
        for v in targets:
            if (
                self.graph.vs[v]
                .attributes()
                .get("AntiPattern_LavaFlow_Risk", 0.0)
                or 0.0
            ) >= 0.7:
                violations.add(v)
        # check parent classes arent detected, if they contains used methods
        for v in list(violations):
            if index.vertex_types[v] in ("class", "abstractclass", "interface"):
                has_used_method = False

                for c in index.contains_children[v]:
                    if (
                        index.vertex_types[c] in ("method", "function")
                        and c not in violations
                    ):
                        has_used_method = True
                        break

                if has_used_method:
                    violations.remove(v)
                    self.graph.vs[v]["AntiPattern_LavaFlow_Risk"] = 0.0

        return list(violations)


class FunctionalDecompositionAntiPattern(BaseAntiPattern):
    def _get_details(self) -> list[dict]:
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return list(self._occurrence_details)

    def detect(self) -> list[int]:
        config = CONFIG["antipatterns"]["FunctionalDecomp"]
        index = self.graph_index

        risk_threshold = float(config.get("risk_threshold"))
        candidate_types = set(config.get("candidate_types"))
        self._occurrence_details = []

        #data classes
        dcs = {
            class_id
            for class_id in index.get_vertices_of_types(
                config.get("data_class_types", ("class",))
            )
            if self._is_structural_data_class(class_id)
        }
        #mapping from child to dataclass
        data_member_to_class: dict[int, int] = {}
        for dc in dcs:
            for c in index.contains_children[dc]:
                data_member_to_class[c] = dc

        violations: list[int] = []

        # some typical procedural keywords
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
        #check if its fd
        for c in index.get_vertices_of_types(candidate_types):
            vertex = self.graph.vs[c]
            attrs = vertex.attributes()
            name = str(attrs.get("name") or "")

            methods = self._class_methods(c)
            nom = self._to_float(attrs.get("NOM"), default=float(len(methods)))
            #skip dataclasses
            if c in dcs or nom < 2:
                continue
            has_project_local_inheritance = self._has_project_local_inheritance(
                c
            )

            attributes = [
                child
                for child in index.contains_children[c]
                if index.vertex_types[child] == "attribute"
            ]
            noa = len(attributes)

            used_data_class_ids = self._collect_used_data_classes(
                owner_class_id=c,
                method_ids=methods,
                data_class_ids=dcs,
                data_member_to_class=data_member_to_class,
            )
            #check for procedural names
            is_procedural_name = any(
                name.lower().replace("_", "").replace("-", "").endswith(kw) for kw in procedural_keywords
            )
            #high nom, low noa
            risk1 = 0.0
            if noa <= 2 and nom >= 5:
                risk1 = min(1.0, nom / 15.0)
                if is_procedural_name:
                    risk1 = min(1.0, risk1 + 0.3)
            # uses lot of dc, low noa
            risk2 = 0.0
            if len(used_data_class_ids) >= 3 and noa <= 3:
                risk2 = min(1.0, len(used_data_class_ids) / 6.0)
                if is_procedural_name:
                    risk2 = min(1.0, risk2 + 0.2)
            # procedrual name, and high nom
            risk3 = 0.0
            if is_procedural_name and nom >= 4:
                risk3 = 0.7 + min(0.3, nom / 20.0)
                if noa > 5:
                    risk3 -= 0.3
            #high nom, no inheritance, low noa
            risk4 = 0.0
            if nom >= 15 and not has_project_local_inheritance and noa <= 2:
                risk4 = min(1.0, nom / 20.0)

            max_risk = max(risk1, risk2, risk3, risk4)

            if max_risk >= risk_threshold:
                #explanation for ai
                reasons = []
                if risk1 >= risk_threshold:
                    reasons.append(
                        f"High method count ({nom}) with low attribute count ({noa})"
                    )
                if risk2 >= risk_threshold:
                    reasons.append(
                        f"Strong coupling to external data structures ({len(used_data_class_ids)} data classes used) with low internal state"
                    )
                if risk3 >= risk_threshold:
                    reasons.append(
                        f"Name indicates procedural subroutine ('{name}') combined with behavior"
                    )
                if risk4 >= risk_threshold:
                    reasons.append(
                        f"High method count ({nom}) without project-level abstraction and very low state"
                    )

                violations.append(c)
                self._occurrence_details.append(
                    {
                        "node_ids": [c],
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
        index = self.graph_index
        children = index.contains_children[class_id]

        attributes = [c for c in children if index.vertex_types[c] == "attribute"]
        methods = [c for c in children if index.vertex_types[c] == "method"]

        if len(attributes) == 0:
            return False

        #count how many methods have real logic(not getters, setters)
        complex_methods = 0
        for m in methods:
            external_calls = 0
            for e in index.out_edge_ids_by_label[m].get("calls", []):
                target_id = index.edge_targets[e]
                target_owner = index.get_enclosing_class(target_id)
                if target_owner != class_id:
                    external_calls += 1

            if external_calls > 1:
                complex_methods += 1
        return complex_methods <= max(2, int(len(methods) * 0.2))

    def _class_methods(self, class_id: int) -> list[int]:
        return [
            c
            for c in self.graph_index.contains_children[class_id]
            if self.graph_index.vertex_types[c] == "method"
        ]

    def _has_project_local_inheritance(self, class_id: int) -> bool:
        # checks if a class participates in not external inheritance
        index = self.graph_index
        vcount = self.graph.vcount()
        
        for e in index.out_edge_ids[class_id]:
            if (
                index.edge_labels[e]
                not in CONFIG["antipatterns"]["FunctionalDecomp"][
                    "local_inheritance_edge_labels"
                ]
            ):
                continue
                
            target_id = index.edge_targets[e]
            
            # checks if node is internal
            if not (0 <= target_id < vcount):
                continue
            if (
                index.vertex_types[target_id]
                not in CONFIG["antipatterns"]["FunctionalDecomp"]["project_local_types"]
            ):
                continue
            attrs = self.graph.vs[target_id].attributes()
            if attrs.get("is_external") or attrs.get("external"):
                continue
            return True
        return False

    def _is_project_local_type(self, id: int) -> bool:
        #checks if node is internal
        if not (0 <= id < self.graph.vcount()):
            return False
        index = self.graph_index
        if (
            index.vertex_types[id]
            not in CONFIG["antipatterns"]["FunctionalDecomp"]["project_local_types"]
        ):
            return False
        attrs = self.graph.vs[id].attributes()
        if attrs.get("is_external") or attrs.get("external"):
            return False
        return index.get_enclosing_module(id) is not None

    def _collect_used_data_classes(
        self,
        *,
        owner: int,
        methods: list[int],
        dcs: set[int],
        data_member_to_class: dict[int, int],
    ) -> set[int]:
        index = self.graph_index
        used_data_class_ids: set[int] = set()
        source_ids = [owner, *methods]

        for source_id in source_ids:
            allow_member_resolution = (source_id != owner)
            
            for edge_id in index.out_edge_ids[source_id]:
                if (
                    index.edge_labels[edge_id]
                    not in CONFIG["antipatterns"]["FunctionalDecomp"]["use_edges"]
                ):
                    continue
                
                target_id = index.edge_targets[edge_id]
                data_class_id = None
                if target_id in dcs:
                    data_class_id = target_id
                elif allow_member_resolution:
                    direct_owner = data_member_to_class.get(target_id)
                    if direct_owner in dcs:
                        data_class_id = direct_owner
                    else:
                        enclosing_class = self.graph_index.get_enclosing_class(target_id)
                        if enclosing_class in dcs:
                            data_class_id = enclosing_class
                if data_class_id is None or data_class_id == owner:
                    continue
                
                used_data_class_ids.add(data_class_id)
                
        return used_data_class_ids

    @staticmethod
    def _to_float(value, *, default: float = 0.0) -> float:
        try:
            if value is None:
                return default
            return float(value)
        except (TypeError, ValueError):
            return default


class SpaghettiCodeAntiPattern(BaseAntiPattern):
    def _get_details(self) -> list[dict]:
        if not hasattr(self, "_occurrence_details"):
            self.detect()
        return getattr(self, "_occurrence_details", [])

    def detect(self) -> list[int]:
        config = CONFIG["antipatterns"]["Spaghetti"]
        threshold = config.get("risk_threshold", 0.7)
        index = self.graph_index

        modules = index.vertices_by_type.get("module", [])
        module_results = {}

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
        self._occurrence_details = []

        for module_id in modules:
            res = module_results[module_id]
            risk = res["risk"]

            if risk < threshold:
                continue

            child_modules = [
                child_id
                for child_id in index.contains_children[module_id]
                if index.vertex_types[child_id] == "module"
            ]

            is_emergent_spaghetti = False

            if not child_modules:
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
                self._occurrence_details.append(
                    {
                        "node_ids": [module_id],
                        "edge_specs": [],
                        "include_edges_between_nodes": False,
                        "risk": risk,
                        "metrics_details": res["details"],
                    }
                )

        return violations

    def _evaluate_graph(self, graph: ig.Graph) -> dict:
        config = CONFIG["antipatterns"]["Spaghetti"]
        index = get_graph_index(graph)

        func_ids = index.get_vertices_of_types(("function", "method"))
        func_count = len(func_ids)

        min_funcs = 10
        size_factor = min(1.0, func_count / min_funcs) if func_count > 0 else 0.0

        if func_count == 0:
            return {"risk": 0.0, "details": {}}

        pc = PCMetric(graph).calculate() or 0.0
        clust_cost = ClustCostMetric(graph).calculate() or 0.0
        cc_ratio = self._calculate_clustcost_ratio(graph)
        s_macro = 0.5 * pc + 0.5 * cc_ratio

        fo_cutoff = config.get("fo_absolute_max", 15)
        high_fo_count = sum(
            1
            for f in func_ids
            if (graph.vs[f].attributes().get("FO", 0) or 0) >= fo_cutoff
        )
        high_fo_ratio = high_fo_count / func_count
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

        abs_cc_risk = min(1.0, high_cc_count / 5.0)
        rel_cc_risk = min(1.0, high_cc_ratio / config.get("cc_density_critical", 0.05))
        high_cc_risk = max(abs_cc_risk, rel_cc_risk)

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
    def _get_details(self) -> list[dict]:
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

            if nom < nom_max:
                v["AntiPattern_SwissArmyKnife_Risk"] = 0.0
                continue

            s_size = min(1.0, max(0.0, (nom - nom_max) / nom_max))

            implements_edges = index.out_edge_ids_by_label[vertex_id].get(
                "implements", []
            )
            interface_count = len(implements_edges)
            s_interfaces = min(1.0, interface_count / 2.0)
            methods = [
                child
                for child in index.contains_children[vertex_id]
                if index.vertex_types[child] == "method"
            ]
            total_calls = 0
            for m_id in methods:
                total_calls += len(index.out_edge_ids_by_label[m_id].get("calls", []))

            avg_calls = total_calls / len(methods) if methods else 0.0
            s_processing = min(1.0, avg_calls / 2.5)

            tcc = v.attributes().get("TCC", 1.0)
            if tcc is None:
                tcc = 1.0
            s_coh = 1.0 - tcc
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
