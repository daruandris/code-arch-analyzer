from tests.helpers.graph import analyze_project, edge_exists


def test_java_project_package_and_directory_fallback_modules(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "java_edge_cases")
    )
    graph.assert_node(node_type="module", id_contains="module_com.acme")
    assert graph.find_nodes(node_type="module", name="plain") or graph.find_nodes(
        node_type="module", id_contains="plain"
    )


def test_java_project_records_enums_static_init_and_no_implicit_ctor(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "java_edge_cases")
    )
    graph.assert_node(node_type="class", name="Config")
    graph.assert_no_node(node_type="class", name="Status")
    graph.assert_node(node_type="method", name="<clinit>")
    no_ctor = graph.assert_node(node_type="class", name="NoCtor")
    explicit_ctor = [
        n
        for n in graph.nodes.values()
        if n.get("type") == "method"
        and n.get("name") == "<init>"
        and str(no_ctor["id"]) in str(n.get("id"))
    ]
    assert explicit_ctor == []


def test_java_project_overload_resolution_imports_and_anon_lambda(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "java_edge_cases")
    )
    main_app = graph.assert_node(node_type="class", name="MainApp")
    abstract_machine = graph.assert_node(
        node_type="abstractclass", name="AbstractMachine"
    )
    process_0 = graph.assert_node(
        node_type="method", id_contains="class_com.acme.MainApp@method_process_0args"
    )
    process_1 = graph.assert_node(
        node_type="method", id_contains="class_com.acme.MainApp@method_process_1args"
    )
    list_ext = graph.assert_node(node_type="extclass", label="List")
    graph.assert_node(node_type="extmodule", label="java.util")
    graph.assert_node(node_type="class", label="AnonClass")
    graph.assert_node(node_type="method", label="lambda")
    assert edge_exists(
        graph.edges,
        label="inherits",
        source=main_app["id"],
        target=abstract_machine["id"],
    )
    assert edge_exists(
        graph.edges, label="calls", source=process_0["id"], target=process_1["id"]
    )
    assert edge_exists(
        graph.edges, label="imports", source="module_com.acme", target=list_ext["id"]
    )


def test_java_project_interface_extends_interface(analyzer_cls, get_fixture_dir):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "java_edge_cases")
    )
    base = graph.assert_node(node_type="interface", name="Base")
    derived = graph.assert_node(node_type="interface", name="DerivedBase")
    assert edge_exists(
        graph.edges, label="inherits", source=derived["id"], target=base["id"]
    )
