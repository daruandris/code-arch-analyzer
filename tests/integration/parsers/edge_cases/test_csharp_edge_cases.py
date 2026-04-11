from tests.helpers.graph import analyze_project, find_node, edge_exists


def test_csharp_project_namespace_merge_and_no_ghost_root(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "csharp_edge_cases")
    )
    models_modules = [
        n for n in graph.nodes.values() if n.get("id") == "module_MyCompany.Models"
    ]
    assert len(models_modules) == 1
    assert (
        find_node(list(graph.nodes.values()), name="module_root", node_type="module")
        is None
    )
    assert (
        find_node(list(graph.nodes.values()), name="module_Global", node_type="module")
        is None
    )


def test_csharp_project_using_fallback_module_and_attributes(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "csharp_edge_cases")
    )
    assert edge_exists(
        graph.edges,
        label="imports",
        source="module_MyCompany.Services",
        target="module_MyCompany.Models",
    )
    graph.assert_node(node_type="attribute", name="Id")
    graph.assert_node(node_type="attribute", name="_location")
    # Event members should currently be modeled as attribute-like members.
    graph.assert_node(node_type="attribute", name="Changed")
    assert (
        find_node(list(graph.nodes.values()), name="fallback", node_type="module")
        is not None
        or find_node(
            list(graph.nodes.values()), id_contains="fallback", node_type="module"
        )
        is not None
    )


def test_csharp_project_overload_local_function_and_ctor_presence(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "csharp_edge_cases")
    )
    process_0 = graph.assert_node(
        node_type="method",
        id_contains="class_MyCompany.Services.DataProcessor@method_Process_0args",
    )
    process_1 = graph.assert_node(
        node_type="method",
        id_contains="class_MyCompany.Services.DataProcessor@method_Process_1args",
    )
    graph.assert_node(node_type="function", name="HelperLocal")
    graph.assert_node(node_type="method", name="<init>")
    loose_type = graph.assert_node(node_type="class", name="LooseType")
    assert edge_exists(
        graph.edges, label="calls", source=process_0["id"], target=process_1["id"]
    )
    implicit_ctor = [
        n
        for n in graph.nodes.values()
        if n.get("type") == "method"
        and n.get("name") == "<init>"
        and str(loose_type["id"]) in str(n.get("id"))
    ]
    assert implicit_ctor == []


def test_csharp_project_inheritance_and_reference_resolution(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "csharp_edge_cases")
    )
    data_processor = graph.assert_node(node_type="class", name="DataProcessor")
    base_processor = graph.assert_node(node_type="abstractclass", name="BaseProcessor")
    ientity = graph.assert_node(node_type="interface", name="IEntity")
    process_0 = graph.assert_node(
        node_type="method",
        id_contains="class_MyCompany.Services.DataProcessor@method_Process_0args",
    )
    id_attr = graph.assert_node(
        node_type="attribute",
        id_contains="class_MyCompany.Services.DataProcessor@attribute_Id",
    )
    assert edge_exists(
        graph.edges,
        label="inherits",
        source=data_processor["id"],
        target=base_processor["id"],
    )
    assert edge_exists(
        graph.edges,
        label="implements",
        source=data_processor["id"],
        target=ientity["id"],
    )
    assert edge_exists(
        graph.edges, label="references", source=process_0["id"], target=id_attr["id"]
    )
