from collections import deque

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


def _frontend_node_id(graph: ig.Graph, vertex_id: int):
    return graph.vs[vertex_id].attributes().get("id", vertex_id)


def _edge_spec(
    graph: ig.Graph,
    source_id: int,
    target_id: int,
    label: str | None,
    *,
    directed: bool = True,
) -> dict:
    return {
        "source_vertex_index": source_id,
        "target_vertex_index": target_id,
        "source_frontend_id": _frontend_node_id(graph, source_id),
        "target_frontend_id": _frontend_node_id(graph, target_id),
        "label": label,
        "directed": directed,
    }


def _dedupe_details(graph: ig.Graph, details: list[dict]) -> list[dict]:
    deduped = []
    seen = set()

    for detail in details:
        node_ids = tuple(
            sorted(
                {
                    node_id
                    for node_id in detail.get("node_ids", [])
                    if isinstance(node_id, int)
                }
            )
        )
        primary_node_ids = tuple(
            sorted(
                {
                    node_id
                    for node_id in detail.get("primary_node_ids", [])
                    if isinstance(node_id, int)
                }
            )
        )

        edge_specs = []
        for spec in detail.get("edge_specs", []):
            src = spec.get("source_vertex_index")
            tgt = spec.get("target_vertex_index")
            if not isinstance(src, int) or not isinstance(tgt, int):
                continue
            edge_specs.append(
                (
                    src,
                    tgt,
                    spec.get("label"),
                    bool(spec.get("directed", True)),
                )
            )
        edge_specs = tuple(sorted(set(edge_specs)))

        include_edges_between_nodes = bool(
            detail.get("include_edges_between_nodes", False)
        )
        key = (
            detail.get("kind"),
            node_ids,
            primary_node_ids,
            edge_specs,
            include_edges_between_nodes,
        )
        if key in seen:
            continue
        seen.add(key)

        deduped.append(
            {
                "kind": detail.get("kind"),
                "node_ids": list(node_ids),
                "primary_node_ids": list(primary_node_ids),
                "edge_specs": [
                    {
                        "source_vertex_index": src,
                        "target_vertex_index": tgt,
                        "source_frontend_id": _frontend_node_id(graph, src),
                        "target_frontend_id": _frontend_node_id(graph, tgt),
                        "label": label,
                        "directed": directed,
                    }
                    for src, tgt, label, directed in edge_specs
                ],
                "include_edges_between_nodes": include_edges_between_nodes,
            }
        )

    return deduped


# ==========================================
# RULES
# ==========================================


class ADPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        violating_nodes = set()
        for detail in self.get_violation_details():
            violating_nodes.update(detail.get("node_ids", []))
        return sorted(violating_nodes)

    def get_violation_details(self) -> list[dict]:
        """Acyclic Dependencies Principle: highlight the full cyclic module subgraph."""
        index = get_graph_index(self.graph)
        modules = index.vertices_by_type.get("module", [])
        if len(modules) <= 1:
            return []

        module_to_local = {module_id: i for i, module_id in enumerate(modules)}
        local_to_module = {i: module_id for module_id, i in module_to_local.items()}
        module_graph = ig.Graph(directed=True)
        module_graph.add_vertices(len(modules))

        import_edges = []
        for edge_id in index.edge_ids_by_label.get("imports", ()):
            src = index.edge_sources[edge_id]
            tgt = index.edge_targets[edge_id]
            if (
                index.vertex_types[src] == "module"
                and index.vertex_types[tgt] == "module"
            ):
                import_edges.append((src, tgt))

        if import_edges:
            module_graph.add_edges(
                [
                    (module_to_local[src], module_to_local[tgt])
                    for src, tgt in import_edges
                ]
            )

        details = []
        for component in module_graph.components(mode="STRONG"):
            component = list(component)
            if not component:
                continue

            if len(component) == 1:
                local_id = component[0]
                module_id = local_to_module[local_id]
                has_self_loop = any(
                    src == module_id and tgt == module_id for src, tgt in import_edges
                )
                if not has_self_loop:
                    continue

            module_ids = {local_to_module[local_id] for local_id in component}
            edge_specs = [
                _edge_spec(self.graph, src, tgt, "imports")
                for src, tgt in import_edges
                if src in module_ids and tgt in module_ids
            ]
            details.append(
                {
                    "kind": "module_cycle",
                    "node_ids": sorted(module_ids),
                    "primary_node_ids": sorted(module_ids),
                    "edge_specs": edge_specs,
                    "include_edges_between_nodes": False,
                }
            )

        return _dedupe_details(self.graph, details)


class SDPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def _get_violating_edges(self) -> list[tuple[int, int]]:
        index = get_graph_index(self.graph)
        violating_edges: list[tuple[int, int]] = []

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
                violating_edges.append((src, tgt))

        return violating_edges

    def get_violations(self) -> list[int]:
        return sorted({src for src, _ in self._get_violating_edges()})

    def get_violation_details(self) -> list[dict]:
        details = []
        for src, tgt in self._get_violating_edges():
            details.append(
                {
                    "kind": "unstable_import",
                    "node_ids": [src, tgt],
                    "primary_node_ids": [src],
                    "edge_specs": [_edge_spec(self.graph, src, tgt, "imports")],
                    "include_edges_between_nodes": False,
                }
            )
        return _dedupe_details(self.graph, details)


class DIPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        violations = set()
        for detail in self.get_violation_details():
            violations.update(detail.get("primary_node_ids", []))
        return sorted(violations)

    def get_violation_details(self) -> list[dict]:
        """Dependency Inversion Principle with precise class/module highlight payloads."""
        index = get_graph_index(self.graph)
        details = []

        for label in ("calls", "references"):
            for edge_id in index.edge_ids_by_label.get(label, ()):
                details.extend(self._check_dip_violation(edge_id))

        return _dedupe_details(self.graph, details)

    def _check_dip_violation(self, edge_id: int) -> list[dict]:
        index = get_graph_index(self.graph)
        src = index.edge_sources[edge_id]
        tgt = index.edge_targets[edge_id]
        edge_label = index.edge_labels[edge_id]

        c_u_idx = index.get_enclosing_class(src)
        c_v_idx = index.get_enclosing_class(tgt)

        if c_u_idx is None or c_v_idx is None or c_u_idx == c_v_idx:
            return []

        c_u = self.graph.vs[c_u_idx]
        c_v = self.graph.vs[c_v_idx]
        details = []

        if c_u["type"] in ("interface", "abstractclass") and c_v["type"] == "class":
            details.append(
                {
                    "kind": "abstraction_depends_on_detail",
                    "node_ids": [c_u_idx, c_v_idx],
                    "primary_node_ids": [c_u_idx],
                    "edge_specs": [
                        _edge_spec(self.graph, c_u_idx, c_v_idx, edge_label)
                    ],
                    "include_edges_between_nodes": False,
                }
            )

        mod_u_idx = index.get_enclosing_module(c_u_idx)
        mod_v_idx = index.get_enclosing_module(c_v_idx)

        if (
            mod_u_idx is not None
            and mod_v_idx is not None
            and mod_u_idx != mod_v_idx
            and c_v["type"] == "class"
            and self._is_active_class(c_v_idx)
        ):
            path = self._find_module_import_path(mod_u_idx, mod_v_idx)
            path_nodes = path if path else [mod_u_idx, mod_v_idx]
            path_edges = self._build_path_edge_specs(path)

            details.append(
                {
                    "kind": "module_depends_on_detail",
                    "node_ids": path_nodes,
                    "primary_node_ids": [mod_u_idx],
                    "edge_specs": path_edges,
                    "include_edges_between_nodes": False,
                }
            )

        return details

    def _is_active_class(self, class_index: int) -> bool:
        """False-positive filter: Identify DTOs. If it has at least one method with FO > 0, it's active."""
        index = get_graph_index(self.graph)
        return any(
            index.vertex_types[child_id] == "method"
            and (self.graph.vs[child_id].attributes().get("FO", 0) or 0) > 0
            for child_id in index.contains_children[class_index]
        )

    def _find_module_import_path(
        self, source_module_id: int, target_module_id: int
    ) -> list[int]:
        index = get_graph_index(self.graph)
        if source_module_id == target_module_id:
            return [source_module_id]

        queue = deque([(source_module_id, [source_module_id])])
        visited = {source_module_id}

        while queue:
            current, path = queue.popleft()
            for neighbor in index.get_out_neighbors(current, "imports"):
                if index.vertex_types[neighbor] != "module":
                    continue
                if neighbor == target_module_id:
                    return path + [neighbor]
                if neighbor in visited:
                    continue
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))

        if index.has_directed_labeled_edge(
            source_module_id, target_module_id, "imports"
        ):
            return [source_module_id, target_module_id]
        return []

    def _build_path_edge_specs(self, path: list[int]) -> list[dict]:
        if len(path) < 2:
            return []
        return [
            _edge_spec(self.graph, path[idx], path[idx + 1], "imports")
            for idx in range(len(path) - 1)
        ]


class ISPRule(BaseRule):
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        return sorted(
            {interface_id for interface_id, _, _ in self._get_violating_pairs()}
        )

    def get_violation_details(self) -> list[dict]:
        details = []
        for interface_id, class_id, edge_label in self._get_violating_pairs():
            details.append(
                {
                    "kind": "oversized_interface_contract",
                    "node_ids": [interface_id, class_id],
                    "primary_node_ids": [interface_id],
                    "edge_specs": [
                        _edge_spec(self.graph, class_id, interface_id, edge_label)
                    ],
                    "include_edges_between_nodes": False,
                }
            )
        return _dedupe_details(self.graph, details)

    def _get_violating_pairs(self) -> list[tuple[int, int, str]]:
        """Interface Segregation Principle: Clients should not be forced to depend upon interfaces they do not use."""
        index = get_graph_index(self.graph)
        theta_nom = THRESHOLDS.get("ISP_NOM_min", 2)
        theta_ur = THRESHOLDS.get("ISP_UR_min", 1 / 3)
        violations: list[tuple[int, int, str]] = []

        interfaces = index.get_vertices_of_types(("interface", "abstractclass"))
        for interface_id in interfaces:
            interface_v = self.graph.vs[interface_id]
            if (interface_v.attributes().get("NOM", 0) or 0) < theta_nom:
                continue

            implementors: list[tuple[int, str]] = [
                (src_id, "implements")
                for src_id in index.get_in_neighbors(interface_id, "implements")
                if index.vertex_types[src_id] == "class"
            ]
            implementors.extend(
                (src_id, "inherits")
                for src_id in index.get_in_neighbors(interface_id, "inherits")
                if index.vertex_types[src_id] == "class"
            )

            i_methods = [
                child_id
                for child_id in index.contains_children[interface_id]
                if index.vertex_types[child_id] == "method"
            ]
            m_exp_i_len = len(i_methods)
            if m_exp_i_len == 0:
                continue

            for class_id, edge_label in implementors:
                c_methods = [
                    child_id
                    for child_id in index.contains_children[class_id]
                    if index.vertex_types[child_id] == "method"
                ]
                used_methods_count = self._count_used_methods(c_methods, i_methods)
                ur = used_methods_count / m_exp_i_len
                if ur < theta_ur:
                    violations.append((interface_id, class_id, edge_label))

        return violations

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

    def get_violation_details(self) -> list[dict]:
        return [
            {
                "kind": "demeter_violation",
                "node_ids": [node_id],
                "primary_node_ids": [node_id],
                "edge_specs": [],
                "include_edges_between_nodes": False,
            }
            for node_id in self.get_violations()
        ]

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
