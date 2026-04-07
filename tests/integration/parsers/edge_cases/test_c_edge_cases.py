from tests.helpers.graph import (
    analyze_project,
    normalize_raw_result,
    find_node,
    edge_exists,
)


def test_c_raw_parser_struct_globals_and_locals(c_parser, read_fixture_file):
    header_code = read_fixture_file("edge_cases", "c_edge_cases", "math_utils.h")
    main_code = read_fixture_file("edge_cases", "c_edge_cases", "app_main.c")

    header_nodes, _ = normalize_raw_result(
        c_parser.analyze_file("math_utils.h", header_code)
    )
    main_nodes, _ = normalize_raw_result(c_parser.analyze_file("app_main.c", main_code))

    assert find_node(header_nodes, name="Point", node_type="class") is not None
    assert find_node(main_nodes, name="global_value", node_type="attribute") is not None
    assert find_node(main_nodes, name="p", node_type="attribute") is None


def test_c_project_imports_calls_and_global_reference(analyzer_cls, get_fixture_dir):
    graph = analyze_project(analyzer_cls, get_fixture_dir("edge_cases", "c_edge_cases"))
    global_value = graph.assert_node(node_type="attribute", name="global_value")
    main_fn = graph.assert_node(node_type="function", name="main")
    add_fn = graph.assert_node(node_type="function", name="add")
    log_fn = graph.assert_node(node_type="function", name="log_operation")

    assert edge_exists(
        graph.edges, label="calls", source=main_fn["id"], target=add_fn["id"]
    )
    assert edge_exists(
        graph.edges, label="calls", source=main_fn["id"], target=log_fn["id"]
    )
    assert edge_exists(
        graph.edges,
        label="references",
        source_contains="helper_local",
        target=global_value["id"],
    )
