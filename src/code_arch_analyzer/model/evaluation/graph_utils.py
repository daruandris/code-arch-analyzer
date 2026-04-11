import igraph as ig

from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


_CODE_ELEMENT_TYPES = {
    "class",
    "abstractclass",
    "interface",
    "function",
    "method",
    "attribute",
}


def get_module_category(graph: ig.Graph, module_id: int) -> str:
    return get_graph_index(graph).get_module_category(module_id)


def is_active_class(graph: ig.Graph, class_id: int) -> bool:
    index = get_graph_index(graph)
    for child_id in index.contains_children[class_id]:
        if index.vertex_types[child_id] == "method" and index.out_edge_ids_by_label[
            child_id
        ].get("calls"):
            return True
    return False


def is_data_class(graph: ig.Graph, class_id: int) -> bool:
    index = get_graph_index(graph)
    for child_id in index.contains_children[class_id]:
        if index.vertex_types[child_id] in {
            "method",
            "attribute",
        } and index.out_edge_ids_by_label[child_id].get("calls"):
            return False
    return True


def has_descendant_code_bearing_module(graph: ig.Graph, module_id: int) -> bool:
    index = get_graph_index(graph)
    for node_id in index.get_module_nodes(module_id):
        if node_id == module_id or index.vertex_types[node_id] != "module":
            continue
        if get_module_category(graph, node_id) == "code_bearing":
            return True
    return False


def get_top_level_meaningful_modules(graph: ig.Graph) -> list[int]:
    """
    Returns the highest modules whose category is not passthrough.

    This lets us treat a chain of passthrough modules as a single logical root.
    """
    index = get_graph_index(graph)
    modules = index.vertices_by_type.get("module", [])
    top_modules: list[int] = []

    for module_id in modules:
        category = get_module_category(graph, module_id)
        if category == "passthrough":
            continue

        parent = index.contains_parent[module_id]
        has_meaningful_ancestor = False
        while parent is not None:
            if index.vertex_types[parent] == "module":
                parent_category = get_module_category(graph, parent)
                if parent_category != "passthrough":
                    has_meaningful_ancestor = True
                    break
            parent = index.contains_parent[parent]

        if not has_meaningful_ancestor:
            top_modules.append(module_id)

    return top_modules


def get_subsystem_scope_modules(graph: ig.Graph) -> list[int]:
    """
    Returns subsystem roots for global antipattern evaluation.

    Rule:
    - if the top level already contains code-bearing modules, evaluate on the whole project
      (=> return empty list to signal project-level evaluation)
    - otherwise evaluate on the highest parent modules that do not directly contain code,
      but do contain code-bearing descendants.
    """
    top_modules = get_top_level_meaningful_modules(graph)

    if any(
        get_module_category(graph, module_id) == "code_bearing"
        for module_id in top_modules
    ):
        return []

    return [
        module_id
        for module_id in top_modules
        if get_module_category(graph, module_id) == "parent"
        and has_descendant_code_bearing_module(graph, module_id)
    ]


def build_module_scope_subgraph(graph: ig.Graph, module_id: int) -> ig.Graph:
    index = get_graph_index(graph)
    node_ids = sorted(index.get_module_nodes(module_id))
    subgraph = graph.subgraph(node_ids)
    subgraph.vs["__orig_index__"] = node_ids
    return subgraph
