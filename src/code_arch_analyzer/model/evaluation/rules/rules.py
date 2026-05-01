from collections import deque

from code_arch_analyzer.model.evaluation.config import CONFIG
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index
from code_arch_analyzer.model.evaluation.rules.base_rules import BaseRule
import igraph as ig


def _frontend_id(graph: ig.Graph, vertex_id: int):
    return graph.vs[vertex_id].attributes().get("id", vertex_id)


def _edge_deatils(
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
        "source_frontend_id": _frontend_id(graph, source_id),
        "target_frontend_id": _frontend_id(graph, target_id),
        "label": label,
        "directed": directed,
    }


def _merge_details(graph: ig.Graph, details: list[dict]) -> list[dict]:
    deduped = []
    seen = set()

    for d in details:
        node_ids = tuple(
            sorted(
                {
                    n
                    for n in d.get("node_ids", [])
                    if isinstance(n, int)
                }
            )
        )
        primary_node_ids = tuple(
            sorted(
                {
                    n
                    for n in d.get("primary_node_ids", [])
                    if isinstance(n, int)
                }
            )
        )
        # extract and sort edge informations
        edge_specs = []
        for spec in d.get("edge_specs", []):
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
            d.get("include_edges_between_nodes", False)
        )
        #create unque key
        key = (
            d.get("kind"),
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
                "kind": d.get("kind"),
                "node_ids": list(node_ids),
                "primary_node_ids": list(primary_node_ids),
                "edge_specs": [
                    {
                        "source_vertex_index": src,
                        "target_vertex_index": tgt,
                        "source_frontend_id": _frontend_id(graph, src),
                        "target_frontend_id": _frontend_id(graph, tgt),
                        "label": label,
                        "directed": directed,
                    }
                    for src, tgt, label, directed in edge_specs
                ],
                "include_edges_between_nodes": include_edges_between_nodes,
            }
        )

    return deduped


class ADPRule(BaseRule):
    # depedency graph must not contain circles
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        violating_nodes = set()
        for detail in self.get_violation_details():
            violating_nodes.update(detail.get("node_ids", []))
        return sorted(violating_nodes)

    def get_violation_details(self) -> list[dict]:
        index = get_graph_index(self.graph)
        modules = index.vertices_by_type.get("module", [])
        if len(modules) <= 1:
            return []

        #create mapping between global and this local graph
        #graph contains only modules and imports
        module_to_local = {module_id: i for i, module_id in enumerate(modules)}
        local_to_module = {i: module_id for module_id, i in module_to_local.items()}
        module_graph = ig.Graph(directed=True)
        module_graph.add_vertices(len(modules))

        import_edges = []
        for e in index.edge_ids_by_label.get("imports", ()):
            source = index.edge_sources[e]
            target = index.edge_targets[e]
            if (
                index.vertex_types[source] == "module"
                and index.vertex_types[target] == "module"
            ):
                import_edges.append((source, target))

        if import_edges:
            module_graph.add_edges(
                [
                    (module_to_local[s], module_to_local[t])
                    for s, t in import_edges
                ]
            )

        #find sccs
        details = []
        for component in module_graph.components(mode="STRONG"):
            component = list(component)
            if not component:
                continue
            
            # check for self imports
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
                _edge_deatils(self.graph, src, tgt, "imports")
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

        return _merge_details(self.graph, details)


class SDPRule(BaseRule):
    #modules must depend on another, that is more stable
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def _get_violating_edges(self) -> list[tuple[int, int]]:
        index = get_graph_index(self.graph)
        violating_edges: list[tuple[int, int]] = []

        for e in index.edge_ids_by_label.get("imports", ()):
            src = index.edge_sources[e]
            tgt = index.edge_targets[e]
            if (
                index.vertex_types[src] != "module"
                or index.vertex_types[tgt] != "module"
            ):
                continue
            i_u, i_v = self.graph.vs[src].attributes().get("I"), self.graph.vs[tgt].attributes().get("I")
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
                    "edge_specs": [_edge_deatils(self.graph, src, tgt, "imports")],
                    "include_edges_between_nodes": False,
                }
            )
        return _merge_details(self.graph, details)


class DIPRule(BaseRule):
    # 1. abstractions should not depend on concrete classes
    # 2. high-level modules should depend on abstractions, not directly on concrete classes in other modules
    def check(self) -> bool:
        return len(self.get_violations()) == 0

    def get_violations(self) -> list[int]:
        violations = set()
        for d in self.get_violation_details():
            violations.update(d.get("primary_node_ids", []))
        return sorted(violations)

    def get_violation_details(self) -> list[dict]:
        details = []

        for label in ("calls", "references"):
            for e in get_graph_index(self.graph).edge_ids_by_label.get(label, ()):
                details.extend(self._check_violations(e))

        return _merge_details(self.graph, details)

    def _check_violations(self, edge_id: int) -> list[dict]:
        index = get_graph_index(self.graph)
        src = index.edge_sources[edge_id]
        tgt = index.edge_targets[edge_id]

        src_id = index.get_enclosing_class(src)
        target_id = index.get_enclosing_class(tgt)

        if src_id is None or target_id is None or src_id == target_id:
            return []
        #classes of sourec and target
        c_u = self.graph.vs[src_id]
        c_v = self.graph.vs[target_id]
        details = []

        edge_label = index.edge_labels[edge_id]
        # abstractions should not depend on concrete details
        if c_u["type"] in ("interface", "abstractclass") and c_v["type"] == "class":
            details.append(
                {
                    "kind": "abstraction_depends_on_detail",
                    "node_ids": [src_id, target_id],
                    "primary_node_ids": [src_id],
                    "edge_specs": [
                        _edge_deatils(self.graph, src_id, target_id, edge_label)
                    ],
                    "include_edges_between_nodes": False,
                }
            )

        modu_id = index.get_enclosing_module(src_id)
        modv_id = index.get_enclosing_module(target_id)

        # modules should communicate through abstractions.
        if (
            modu_id is not None
            and modv_id is not None
            and modu_id != modv_id
            and c_v["type"] == "class"
            and self._is_active_class(target_id)
        ):
            path = self._find_module_import_path(modu_id, modv_id)
            path_nodes = path if path else [modu_id, modv_id]
            path_edges = self._build_path_edge_deatils(path)

            details.append(
                {
                    "kind": "module_depends_on_detail",
                    "node_ids": path_nodes,
                    "primary_node_ids": [modu_id],
                    "edge_specs": path_edges,
                    "include_edges_between_nodes": False,
                }
            )

        return details

    def _is_active_class(self, class_index: int) -> bool:
        index = get_graph_index(self.graph)
        return any(
            index.vertex_types[child_id] == "method"
            and (self.graph.vs[child_id].attributes().get("FO", 0) or 0) > 0
            for child_id in index.contains_children[class_index]
        )

    def _find_module_import_path(
        self, source: int, target: int
    ) -> list[int]:
        # bfs for finding the shortest import path
        index = get_graph_index(self.graph)
        if source == target:
            return [source]

        queue = deque([(source, [source])])
        visited = {source}

        while queue:
            current, path = queue.popleft()
            for v in index.get_out_neighbors(current, "imports"):
                if index.vertex_types[v] != "module":
                    continue
                if v == target:
                    return [*path, v]
                if v in visited:
                    continue
                visited.add(v)
                queue.append((v, [*path, v]))

        if index.has_directed_labeled_edge(
            source, target, "imports"
        ):
            return [source, target]
        return []

    def _build_path_edge_deatils(self, path: list[int]) -> list[dict]:
        if len(path) < 2:
            return []
        return [
            _edge_deatils(self.graph, path[id], path[id + 1], "imports")
            for id in range(len(path) - 1)
        ]


class ISPRule(BaseRule):
    # validates that interfaces are not "too fat"
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._computed = False
        self._violations: list[int] = []
        self._details: list[dict] = []

    def _compute(self):
        index = get_graph_index(self.graph)
        nom_max = CONFIG["thresholds"]["NOM_max"]
        ca_max = CONFIG["thresholds"]["SwissArmyKnife_Ca_max"]
        # calculates ISP violations only once
        if self._computed:
            return
        self._computed = True

        interfaces = index.get_vertices_of_types(("interface", "abstractclass"))
        for interface_id in interfaces:
            i_node = self.graph.vs[interface_id]
            nom = i_node.attributes().get("NOM", 0) or 0
            #ignore small interfaces
            if nom < 3:
                continue
            # risk1 - size
            s1_size = min(1.0, nom / nom_max) if nom_max > 0 else 0.0

            # find all classes that implement or inherit from this interface
            implementors = []
            for label in ("implements", "inherits"):
                for src_id in index.get_in_neighbors(interface_id, label):
                    if index.vertex_types[src_id] == "class":
                        implementors.append((src_id, label))
            # get methods defined in the interface
            i_methods = [
                c
                for c in index.contains_children[interface_id]
                if index.vertex_types[c] == "method"
            ]
            ur_sum = 0.0
            impl_count = len(implementors)
            edge_specs = []
            # calculate utilization ratio
            if len(i_methods) > 0 and impl_count > 0:
                for class_id, edge_label in implementors:
                    c_methods = [
                        c
                        for c in index.contains_children[class_id]
                        if index.vertex_types[c] == "method"
                    ]
                    used_count = self._count_used_methods(c_methods, i_methods)
                    ur_sum += used_count / len(i_methods)
                    edge_specs.append(
                        _edge_deatils(self.graph, class_id, interface_id, edge_label)
                    )
            #risk2 -fragmentation
            s2_fragmentation = 1.0 - (ur_sum / impl_count) if impl_count > 0 else 0.0
            #risk3 - fan in
            s3_in_degree = min(1.0, len(index.in_edge_ids[interface_id]) / ca_max) if ca_max > 0 else 0.0

            #less confidence, if less implementors
            if impl_count == 0:
                confidence = 0.4
            elif impl_count == 1:
                confidence = 0.7
            else:
                confidence = 1.0

            risk = (
                0.4 * s1_size + 0.4 * s2_fragmentation + 0.2 * s3_in_degree
            ) * confidence

            if risk >= 0.7:
                self._violations.append(interface_id)
                self._details.append(
                    {
                        "node_ids": [interface_id] + [c_id for c_id, _ in implementors],
                        "primary_node_ids": [interface_id],
                        "edge_specs": edge_specs,
                        "include_edges_between_nodes": False,
                        "metrics_details": {
                            "risk": risk,
                            "nom": nom,
                            "impl_count": impl_count,
                            "ur_avg": (ur_sum / impl_count) if impl_count > 0 else 0.0,
                            "confidence": confidence,
                        },
                    }
                )

    def check(self) -> bool:
        self._compute()
        return len(self._violations) == 0

    def get_violations(self) -> list[int]:
        self._compute()
        return self._violations

    def get_violation_details(self) -> list[dict]:
        self._compute()
        return _merge_details(self.graph, self._details)

    def _count_used_methods(self, c_methods: list[int], i_methods: list[int]) -> int:
        index = get_graph_index(self.graph)
        used_count = 0
        i_method_indices = set(i_methods)
        #interface method names
        i_method_names = {
            self.graph.vs[method_id].attributes().get("name")
            for method_id in i_methods
            if self.graph.vs[method_id].attributes().get("name")
        }

        for m in c_methods:
            # gather all outgoing call and reference edges from the class method
            active_edges = index.out_edge_ids_by_label[m].get("calls", [])
            if not active_edges:
                active_edges = index.out_edge_ids_by_label[m].get(
                    "references", []
                )
            else:
                active_edges = active_edges + index.out_edge_ids_by_label[m].get(
                    "references", []
                )

            if not active_edges:
                continue
            
            #cCheck if method is directly implementing/inheriting the interface method
            direct_resolution = False
            for label in ("implements", "inherits"):
                for t in index.get_out_neighbors(m, label):
                    if t in i_method_indices:
                        direct_resolution = True
                        break
                if direct_resolution:
                    break

            if (
                direct_resolution
                or self.graph.vs[m].attributes().get("name") in i_method_names
            ):
                used_count += 1

        return used_count
