import igraph as ig

from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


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
