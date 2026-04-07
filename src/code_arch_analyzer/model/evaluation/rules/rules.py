from code_arch_analyzer.model.evaluation.config import THRESHOLDS
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index
from code_arch_analyzer.model.evaluation.rules.base_rules import BaseRule
import igraph as ig


# ==========================================
# UTILITIES
# ==========================================


def _get_class_of_node(graph: ig.Graph, node_index: int) -> int | None:
    """Finds the enclosing class, abstractclass, or interface of a given node."""
    return get_graph_index(graph).get_enclosing_class(node_index)


def _get_module_of_node(graph: ig.Graph, node_index: int) -> int | None:
    """Recursively walks up the 'contains' edges to find the enclosing module."""
    return get_graph_index(graph).get_enclosing_module(node_index)


# ==========================================
# RULES
# ==========================================


class ADPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Acyclic Dependencies Principle: No cyclic dependencies should exist between modules."""
        index = get_graph_index(self.graph)
        modules = index.vertices_by_type.get("module", [])
        if len(modules) <= 1:
            return []

        module_to_local = {module_id: i for i, module_id in enumerate(modules)}
        module_graph = ig.Graph(directed=True)
        module_graph.add_vertices(len(modules))

        import_edges = [
            (
                module_to_local[index.edge_sources[edge_id]],
                module_to_local[index.edge_targets[edge_id]],
            )
            for edge_id in index.edge_ids_by_label.get("imports", ())
            if index.vertex_types[index.edge_sources[edge_id]] == "module"
            and index.vertex_types[index.edge_targets[edge_id]] == "module"
        ]
        if import_edges:
            module_graph.add_edges(import_edges)

        if module_graph.is_dag():
            return []

        violating_nodes = set()
        for edge_id in module_graph.feedback_arc_set():
            edge = module_graph.es[edge_id]
            violating_nodes.add(modules[edge.source])
            violating_nodes.add(modules[edge.target])
        return list(violating_nodes)


class SDPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Stable Dependencies Principle: Depend in the direction of stability."""
        index = get_graph_index(self.graph)
        violations = set()

        for edge_id in index.edge_ids_by_label.get("imports", ()):
            src = index.edge_sources[edge_id]
            tgt = index.edge_targets[edge_id]
            if (
                index.vertex_types[src] != "module"
                or index.vertex_types[tgt] != "module"
            ):
                continue

            u = self.graph.vs[src]
            v = self.graph.vs[tgt]
            i_u, i_v = u.attributes().get("I"), v.attributes().get("I")
            if i_u is not None and i_v is not None and i_u < i_v:
                violations.add(src)

        return list(violations)


class DIPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Dependency Inversion Principle: High-level modules should not depend on low-level modules. Both should depend on abstractions."""
        index = get_graph_index(self.graph)
        violations = set()

        for label in ("calls", "references"):
            for edge_id in index.edge_ids_by_label.get(label, ()):
                violation_node = self._check_dip_violation(edge_id)
                if violation_node is not None:
                    violations.add(violation_node)

        return list(violations)

    def _check_dip_violation(self, edge_id: int) -> int | None:
        index = get_graph_index(self.graph)
        src = index.edge_sources[edge_id]
        tgt = index.edge_targets[edge_id]

        c_u_idx = index.get_enclosing_class(src)
        c_v_idx = index.get_enclosing_class(tgt)

        if c_u_idx is None or c_v_idx is None or c_u_idx == c_v_idx:
            return None

        c_u = self.graph.vs[c_u_idx]
        c_v = self.graph.vs[c_v_idx]

        if c_u["type"] in ("interface", "abstractclass") and c_v["type"] == "class":
            return c_u_idx

        mod_u_idx = index.get_enclosing_module(c_u_idx)
        mod_v_idx = index.get_enclosing_module(c_v_idx)

        if (
            mod_u_idx is not None
            and mod_v_idx is not None
            and mod_u_idx != mod_v_idx
            and c_v["type"] == "class"
            and self._is_active_class(c_v_idx)
        ):
            return c_u_idx

        return None

    def _is_active_class(self, class_index: int) -> bool:
        """False-positive filter: Identify DTOs. If it has at least one method with FO > 0, it's active."""
        index = get_graph_index(self.graph)
        return any(
            index.vertex_types[child_id] == "method"
            and (self.graph.vs[child_id].attributes().get("FO", 0) or 0) > 0
            for child_id in index.contains_children[class_index]
        )


class ISPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Interface Segregation Principle: Clients should not be forced to depend upon interfaces they do not use."""
        index = get_graph_index(self.graph)
        violations = set()
        theta_nom = THRESHOLDS.get("ISP_NOM_min", 2)
        theta_ur = THRESHOLDS.get("ISP_UR_min", 1 / 3)

        interfaces = index.get_vertices_of_types(("interface", "abstractclass"))
        for interface_id in interfaces:
            interface_v = self.graph.vs[interface_id]
            if (interface_v.attributes().get("NOM", 0) or 0) < theta_nom:
                continue

            if self._check_isp_for_interface(interface_id, theta_ur):
                violations.add(interface_id)

        return list(violations)

    def _check_isp_for_interface(self, interface_id: int, theta_ur: float) -> bool:
        index = get_graph_index(self.graph)
        implementors = [
            src_id
            for src_id in index.get_in_neighbors(interface_id, "implements")
            if index.vertex_types[src_id] == "class"
        ]
        for src_id in index.get_in_neighbors(interface_id, "inherits"):
            if index.vertex_types[src_id] == "class":
                implementors.append(src_id)

        i_methods = [
            child_id
            for child_id in index.contains_children[interface_id]
            if index.vertex_types[child_id] == "method"
        ]

        m_exp_i_len = len(i_methods)
        if m_exp_i_len == 0:
            return False

        for class_id in implementors:
            c_methods = [
                child_id
                for child_id in index.contains_children[class_id]
                if index.vertex_types[child_id] == "method"
            ]

            used_methods_count = self._count_used_methods(c_methods, i_methods)
            ur = used_methods_count / m_exp_i_len
            if ur < theta_ur:
                return True

        return False

    def _count_used_methods(self, c_methods: list[int], i_methods: list[int]) -> int:
        index = get_graph_index(self.graph)
        used_count = 0
        i_method_indices = set(i_methods)
        i_method_names = {
            self.graph.vs[method_id].attributes().get("name")
            for method_id in i_methods
            if self.graph.vs[method_id].attributes().get("name")
        }

        for c_m_idx in c_methods:
            active_edges = index.out_edge_ids_by_label[c_m_idx].get("calls", [])
            if not active_edges:
                active_edges = index.out_edge_ids_by_label[c_m_idx].get(
                    "references", []
                )
            else:
                active_edges = active_edges + index.out_edge_ids_by_label[c_m_idx].get(
                    "references", []
                )

            if not active_edges:
                continue

            direct_resolution = False
            for label in ("implements", "inherits"):
                for target_id in index.get_out_neighbors(c_m_idx, label):
                    if target_id in i_method_indices:
                        direct_resolution = True
                        break
                if direct_resolution:
                    break

            if (
                direct_resolution
                or self.graph.vs[c_m_idx].attributes().get("name") in i_method_names
            ):
                used_count += 1

        return used_count


class LoDRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Law of Demeter: A module should not know about the innards of the objects it manipulates."""
        index = get_graph_index(self.graph)
        violations = set()
        classes = index.vertices_by_type.get("class", [])

        for c_idx in classes:
            sigma_c = self._get_sigma_c(c_idx)
            friends = self._build_friends_set(sigma_c)
            if self._check_method_calls(c_idx, sigma_c, friends):
                violations.add(c_idx)

        return list(violations)

    def _get_sigma_c(self, class_index: int) -> set[int]:
        """Gets all direct child elements contained within the class."""
        index = get_graph_index(self.graph)
        sigma = {class_index}
        sigma.update(index.contains_children[class_index])
        return sigma

    def _build_friends_set(self, sigma_c: set[int]) -> set[int]:
        """Builds the set of 'friend' classes that are allowed to be communicated with."""
        index = get_graph_index(self.graph)
        friends = set()

        for node_idx in sigma_c:
            for edge_id in index.all_edge_ids[node_idx]:
                label = index.edge_labels[edge_id]
                if label in ("calls", "contains"):
                    continue

                other_idx = index.get_other_endpoint(edge_id, node_idx)
                if other_idx in sigma_c:
                    continue

                other_type = index.vertex_types[other_idx]
                other_class_idx = (
                    other_idx
                    if other_type in ("class", "abstractclass", "interface")
                    else index.get_enclosing_class(other_idx)
                )
                if other_class_idx is not None:
                    friends.add(other_class_idx)

        return friends

    def _check_method_calls(
        self, c_idx: int, sigma_c: set[int], friends: set[int]
    ) -> bool:
        """Checks if any method of the class calls a non-friend class."""
        index = get_graph_index(self.graph)
        c_methods = [
            node_id for node_id in sigma_c if index.vertex_types[node_id] == "method"
        ]

        for m_idx in c_methods:
            for target_id in index.get_out_neighbors(m_idx, "calls"):
                c_prime_idx = index.get_enclosing_class(target_id)
                if (
                    c_prime_idx is not None
                    and c_prime_idx != c_idx
                    and c_prime_idx not in friends
                ):
                    return True

        return False
