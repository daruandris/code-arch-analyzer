from collections import deque

from code_arch_analyzer.model.evaluation.antipatterns.base_antipattern import (
    BaseAntiPattern,
)
from code_arch_analyzer.model.evaluation.config import THRESHOLDS


class TheBlobAntiPattern(BaseAntiPattern):
    def detect(self) -> list[int]:
        violations = []
        nom_max = THRESHOLDS["NOM_max"]
        cbo_max = THRESHOLDS["CBO_max"]
        index = self.graph_index

        for vertex_id in index.vertices_by_type.get("class", ()):
            v = self.graph.vs[vertex_id]
            nom = v.attributes().get("NOM", 0) or 0
            cbo = v.attributes().get("CBO", 0) or 0
            tcc = v.attributes().get("TCC", 1) or 1

            s_size = min(1.0, max(0.0, (nom - nom_max) / nom_max)) if nom_max > 0 else 0
            s_coup = min(1.0, max(0.0, (cbo - cbo_max) / cbo_max)) if cbo_max > 0 else 0
            s_coh = 1.0 - tcc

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
            s_surr = max(0.0, 1.0 - (2 * mu_n) / nom_max) if nom_max > 0 else 0.0

            r = 0.4 * s_size + 0.3 * s_coup + 0.15 * s_coh + 0.15 * s_surr

            v["AntiPattern_TheBlob_Risk"] = r
            if r >= 0.7:
                violations.append(vertex_id)

        return violations


class LavaFlowAntiPattern(BaseAntiPattern):
    def detect(self) -> list[int]:
        violations = []
        index = self.graph_index
        targets = index.get_vertices_of_types(
            ("function", "method", "class", "abstractclass", "interface")
        )

        safe_nodes = set()
        queue = deque(
            v.index
            for v in self.graph.vs
            if v.attributes().get("is_entry_point", False)
        )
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

        max_iterations = THRESHOLDS.get("LavaFlow_iterations", 100)

        for _ in range(max_iterations):
            changed = False
            new_risks = {}

            for vertex_id in targets:
                in_deg_use = use_in_degree[vertex_id]
                if in_deg_use == 0:
                    continue

                risk_sum = 0.0
                for edge_id in index.in_edge_ids_by_label[vertex_id].get("calls", ()):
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

        for vertex_id in targets:
            if (
                self.graph.vs[vertex_id]
                .attributes()
                .get("AntiPattern_LavaFlow_Risk", 0.0)
                or 0.0
            ) >= 0.7:
                violations.append(vertex_id)

        return violations


class FunctionalDecompositionAntiPattern(BaseAntiPattern):
    def detect(self) -> dict:
        index = self.graph_index
        class_ids = index.get_vertices_of_types(("class", "abstractclass"))
        func_ids = index.get_vertices_of_types(("function", "method"))

        if len(class_ids) == 0 or len(func_ids) == 0:
            return {"violated": False, "risk": 0.0}

        v_poor = [
            class_id
            for class_id in class_ids
            if (self.graph.vs[class_id].attributes().get("DIT", 0) or 0) == 0
            and (self.graph.vs[class_id].attributes().get("NOC", 0) or 0) == 0
            and (self.graph.vs[class_id].attributes().get("NOM", 0) or 0) <= 2
        ]
        s_poor = len(v_poor) / len(class_ids)

        fo_values = [
            (self.graph.vs[func_id].attributes().get("FO", 0) or 0)
            for func_id in func_ids
        ]
        mu_fo = sum(fo_values) / len(func_ids)
        max_fo = max(fo_values) if fo_values else 0

        s_proc = min(1.0, max_fo / (mu_fo * 3)) if mu_fo > 0 else 0.0

        r_g = 0.7 * s_poor + 0.3 * s_proc
        self.graph["AntiPattern_FunctionalDecomp_Risk"] = r_g

        return {"violated": r_g >= 0.7, "risk": r_g}


class SpaghettiCodeAntiPattern(BaseAntiPattern):
    def detect(self) -> dict:
        index = self.graph_index
        class_ids = index.vertices_by_type.get("class", ())
        func_ids = index.get_vertices_of_types(("function", "method"))

        raw_pc = self.graph["PC"] if "PC" in self.graph.attributes() else 0.0
        pc = raw_pc if raw_pc is not None else 0.0
        raw_cc = (
            self.graph["ClustCost"] if "ClustCost" in self.graph.attributes() else 0.0
        )
        clust_cost = raw_cc if raw_cc is not None else 0.0

        unique_calls = len(
            {
                (index.edge_sources[eid], index.edge_targets[eid])
                for eid in index.edge_ids_by_label.get("calls", ())
            }
        )
        threshold_cc = unique_calls * THRESHOLDS.get("ClustCost_max_ratio", 0.3)

        cc_ratio = min(1.0, clust_cost / threshold_cc) if threshold_cc > 0 else 0
        s_macro = 0.5 * pc + 0.5 * cc_ratio

        lod_violations = sum(
            1
            for class_id in class_ids
            if "Rule_LoD"
            in (self.graph.vs[class_id].attributes().get("violations") or [])
        )
        s_micro = lod_violations / len(class_ids) if len(class_ids) > 0 else 0

        call_subgraph = self.graph.subgraph_edges(
            index.edge_ids_by_label.get("calls", ()), delete_vertices=False
        )
        components = call_subgraph.components(mode="STRONG")
        funcs_in_cycles = sum(
            len(component) for component in components if len(component) > 1
        )

        s_cycles = (
            min(1.0, funcs_in_cycles / (len(func_ids) * 0.1))
            if len(func_ids) > 0
            else 0
        )

        r_g = 0.4 * s_macro + 0.3 * s_micro + 0.3 * s_cycles
        self.graph["AntiPattern_Spaghetti_risk"] = r_g

        return {"violated": r_g >= 0.7, "risk": r_g}


class SwissArmyKnifeAntiPattern(BaseAntiPattern):
    def detect(self) -> list[int]:
        violations = []
        nom_max = THRESHOLDS["NOM_max"]
        ca_max = THRESHOLDS["SwissArmyKnife_Ca_max"]
        index = self.graph_index

        for vertex_id in index.get_vertices_of_types(("interface", "abstractclass")):
            i_node = self.graph.vs[vertex_id]
            nom = i_node.attributes().get("NOM", 0) or 0

            s1 = min(1.0, nom / nom_max) if nom_max > 0 else 0

            impl_class_ids = [
                index.edge_sources[edge_id]
                for edge_id in index.in_edge_ids_by_label[vertex_id].get(
                    "implements", ()
                )
            ]

            ur_sum = 0
            for class_id in impl_class_ids:
                ur_sum += self.graph.vs[class_id].attributes().get(f"UR_{vertex_id}", 0)

            s2 = 1.0 - (ur_sum / len(impl_class_ids)) if impl_class_ids else 0.0

            in_refs = len(index.in_edge_ids[vertex_id])
            s3 = min(1.0, in_refs / ca_max)

            r = 0.4 * s1 + 0.4 * s2 + 0.2 * s3
            i_node["AntiPattern_SwissArmyKnife_Risk"] = r

            if r >= 0.7:
                violations.append(vertex_id)

        return violations
