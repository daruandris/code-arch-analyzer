from code_arch_analyzer.model.evaluation.rules.base_rules import BaseRule
from code_arch_analyzer.model.evaluation.config import THRESHOLDS
import igraph as ig

# ==========================================
# UTILITIES
# ==========================================


def _get_class_of_node(graph: ig.Graph, node_index: int) -> int | None:
    """Finds the enclosing class, abstractclass, or interface of a given node."""
    node = graph.vs[node_index]
    if node["type"] in ("class", "abstractclass", "interface"):
        return node_index

    # If it's a method or attribute, walk up the containment edge
    for e in graph.es.select(_target=node_index, label="contains"):
        parent = graph.vs[e.source]
        if parent["type"] in ("class", "abstractclass", "interface"):
            return parent.index
    return None


def _get_module_of_node(graph: ig.Graph, node_index: int) -> int | None:
    """Recursively walks up the 'contains' edges to find the enclosing module."""
    node = graph.vs[node_index]
    if node["type"] == "module":
        return node_index

    for e in graph.es.select(_target=node_index, label="contains"):
        return _get_module_of_node(graph, e.source)
    return None


# ==========================================
# RULES
# ==========================================


class ADPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Acyclic Dependencies Principle: No cyclic dependencies should exist between modules."""
        modules = self.graph.vs.select(type="module")
        subgraph = self.graph.subgraph_edges(
            self.graph.es.select(
                label="imports", _source_in=modules, _target_in=modules
            ),
            delete_vertices=False,
        )

        if not subgraph.is_dag():
            # Basic cycle detection: extracting nodes participating in the cycle
            # Note: iGraph's is_dag() doesn't return the cycle itself, but feedback_arc_set helps locate bad edges.
            feedback_arcs = subgraph.feedback_arc_set()
            violating_nodes = set()
            for edge_id in feedback_arcs:
                edge = subgraph.es[edge_id]
                violating_nodes.update((edge.source, edge.target))
            return list(violating_nodes)

        return []


class SDPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Stable Dependencies Principle: Depend in the direction of stability."""
        violations = set()
        imports_edges = self.graph.es.select(label="imports")

        for edge in imports_edges:
            u, v = self.graph.vs[edge.source], self.graph.vs[edge.target]

            if u["type"] == "module" and v["type"] == "module":
                i_u, i_v = u.attributes().get("I"), v.attributes().get("I")

                # If the source is more stable (lower I) than the target, it violates the rule
                if i_u is not None and i_v is not None and i_u < i_v:
                    violations.add(u.index)

        return list(violations)


class DIPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Dependency Inversion Principle: High-level modules should not depend on low-level modules. Both should depend on abstractions."""
        violations = set()
        dependency_edges = self.graph.es.select(label_in=("calls", "references"))

        for edge in dependency_edges:
            violation_node = self._check_dip_violation(edge)
            if violation_node is not None:
                violations.add(violation_node)

        return list(violations)

    def _check_dip_violation(self, edge: ig.Edge) -> int | None:
        c_u_idx = _get_class_of_node(self.graph, edge.source)
        c_v_idx = _get_class_of_node(self.graph, edge.target)

        # Skip if endpoints don't belong to a class or if it's an intra-class call
        if c_u_idx is None or c_v_idx is None or c_u_idx == c_v_idx:
            return None

        c_u, c_v = self.graph.vs[c_u_idx], self.graph.vs[c_v_idx]

        # Principle B: Abstractions should not depend on concrete implementations
        if c_u["type"] in ("interface", "abstractclass") and c_v["type"] == "class":
            return c_u_idx

        # Principle A: High level should not depend on concrete low level
        mod_u_idx = _get_module_of_node(self.graph, c_u_idx)
        mod_v_idx = _get_module_of_node(self.graph, c_v_idx)

        # If they cross module boundaries and depend on an active concrete class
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
        return any(
            self.graph.vs[e.target]["type"] == "method"
            and self.graph.vs[e.target].attributes().get("FO", 0) > 0
            for e in self.graph.es.select(_source=class_index, label="contains")
        )


class ISPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Interface Segregation Principle: Clients should not be forced to depend upon interfaces they do not use."""
        violations = set()
        theta_nom = THRESHOLDS.get("ISP_NOM_min", 2)
        theta_ur = THRESHOLDS.get("ISP_UR_min", 1 / 3)

        interfaces = self.graph.vs.select(type_in=("interface", "abstractclass"))

        for i_node in interfaces:
            if i_node.attributes().get("NOM", 0) < theta_nom:
                continue

            if self._check_isp_for_interface(i_node, theta_ur):
                violations.add(i_node.index)

        return list(violations)

    def _check_isp_for_interface(self, i_node: ig.Vertex, theta_ur: float) -> bool:
        implementors = [
            self.graph.vs[e.source]
            for e in self.graph.es.select(
                _target=i_node.index, label_in=("implements", "inherits")
            )
            if self.graph.vs[e.source]["type"] == "class"
        ]

        i_methods = [
            self.graph.vs[e.target]
            for e in self.graph.es.select(_source=i_node.index, label="contains")
            if self.graph.vs[e.target]["type"] == "method"
        ]

        m_exp_i_len = len(i_methods)
        if m_exp_i_len == 0:
            return False

        for c_node in implementors:
            c_methods = [
                self.graph.vs[e.target]
                for e in self.graph.es.select(_source=c_node.index, label="contains")
                if self.graph.vs[e.target]["type"] == "method"
            ]

            used_methods_count = self._count_used_methods(c_methods, i_methods)
            ur = used_methods_count / m_exp_i_len

            # A single non-compliant client is enough to fail the interface
            if ur < theta_ur:
                return True

        return False

    def _count_used_methods(self, c_methods: list, i_methods: list) -> int:
        used_count = 0
        i_method_indices = {m.index for m in i_methods}
        i_method_names = {
            m.attributes().get("name") for m in i_methods if m.attributes().get("name")
        }

        for c_m in c_methods:
            active_edges = self.graph.es.select(
                _source=c_m.index, label_in=("calls", "references")
            )

            # Only count meaningful implementations (FO > 0)
            if len(active_edges) > 0:
                out_edges = self.graph.es.select(
                    _source=c_m.index,
                    _target_in=i_method_indices,
                    label_in=("implements", "inherits"),
                )

                if len(out_edges) > 0:
                    used_count += 1
                elif (
                    c_m.attributes().get("name") in i_method_names
                ):  # Fallback: name-based resolution
                    used_count += 1

        return used_count


class LoDRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        """Law of Demeter: A module should not know about the innards of the objects it manipulates."""
        violations = set()
        classes = self.graph.vs.select(type="class")

        for c_node in classes:
            c_idx = c_node.index
            sigma_c = self._get_sigma_c(c_idx)

            friends = self._build_friends_set(sigma_c)

            if self._check_method_calls(c_idx, sigma_c, friends):
                violations.add(c_idx)

        return list(violations)

    def _get_sigma_c(self, class_index: int) -> set[int]:
        """Gets all direct child elements contained within the class."""
        sigma = {class_index}
        sigma.update(
            e.target
            for e in self.graph.es.select(_source=class_index, label="contains")
        )
        return sigma

    def _build_friends_set(self, sigma_c: set[int]) -> set[int]:
        """Builds the set of 'friend' classes that are allowed to be communicated with."""
        friends = set()

        for node_idx in sigma_c:
            for e_id in self.graph.incident(node_idx, mode="all"):
                e = self.graph.es[e_id]

                # Skip containment and explicit calls for friend discovery
                if e["label"] not in ("calls", "contains"):
                    other_idx = e.target if e.source == node_idx else e.source
                    if other_idx not in sigma_c:
                        other_v = self.graph.vs[other_idx]

                        other_class_idx = (
                            _get_class_of_node(self.graph, other_idx)
                            if other_v["type"]
                            not in ("class", "abstractclass", "interface")
                            else other_idx
                        )

                        if other_class_idx is not None:
                            friends.add(other_class_idx)

        return friends

    def _check_method_calls(
        self, c_idx: int, sigma_c: set[int], friends: set[int]
    ) -> bool:
        """Checks if any method of the class calls a non-friend class."""
        c_methods = [v for v in sigma_c if self.graph.vs[v]["type"] == "method"]

        for m_idx in c_methods:
            for e in self.graph.es.select(_source=m_idx, label="calls"):
                m_prime_idx = e.target
                c_prime_idx = _get_class_of_node(self.graph, m_prime_idx)

                # If the called method's class is not itself and not in the friends set
                if (
                    c_prime_idx is not None
                    and c_prime_idx != c_idx
                    and c_prime_idx not in friends
                ):
                    return True

        return False
