import igraph as ig


def get_module_category(graph: ig.Graph, module_id: int) -> str:
    submodules_count = 0
    code_elements_count = 0

    for edge_id in graph.incident(module_id, mode="out"):
        e = graph.es[edge_id]
        if e["label"] == "contains":
            target_v = graph.vs[e.target]
            t_type = target_v["type"]

            if t_type == "module":
                submodules_count += 1
            elif t_type in [
                "class",
                "abstractclass",
                "interface",
                "function",
                "method",
                "attribute",
            ]:
                code_elements_count += 1

    if code_elements_count > 0:
        return "code_bearing"  # Valódi, implementációt tartalmazó modul
    elif submodules_count == 1:
        return "passthrough"  # Átfolyó modul (elvileg össze kéne lennie vonva)
    elif submodules_count > 1:
        return "parent"  # Valódi szülő modul (metrikákból kihagyandó)
    else:
        return "empty"  # Üres modul


def is_active_class(graph: ig.Graph, class_id: int) -> bool:
    for edge_id in graph.incident(class_id, mode="out"):
        e = graph.es[edge_id]
        if e["label"] == "contains":
            target_v = graph.vs[e.target]
            if target_v["type"] == "method":
                # Megnézzük, van-e a metódusnak kimenő 'calls' éle
                out_calls = [
                    call_e
                    for call_e in graph.es[graph.incident(e.target, mode="out")]
                    if call_e["label"] == "calls"
                ]
                if len(out_calls) > 0:
                    return True
    return False


def is_data_class(graph: ig.Graph, class_id: int) -> bool:
    for edge_id in graph.incident(class_id, mode="out"):
        e = graph.es[edge_id]
        if e["label"] == "contains":
            target_v = graph.vs[e.target]
            if target_v["type"] in ["method", "attribute"]:
                # Ha bármelyik belső elem hív valamit, akkor nem adatosztály
                out_calls = [
                    call_e
                    for call_e in graph.es[graph.incident(e.target, mode="out")]
                    if call_e["label"] == "calls"
                ]
                if len(out_calls) > 0:
                    return False
    return True
