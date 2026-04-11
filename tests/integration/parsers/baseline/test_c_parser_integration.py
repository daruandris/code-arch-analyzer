from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_c_raw_parser_retains_current_struct_behavior(c_parser, read_fixture_file):
    code = read_fixture_file("legacy_equivalent", "c", "math_utils.h")
    nodes, _ = normalize_raw_result(c_parser.analyze_file("math_utils.h", code))
    point_struct = find_node(nodes, name="Point", node_type="class")
    assert point_struct is not None


def test_c_raw_parser_does_not_create_struct_from_usage_site(
    c_parser, read_fixture_file
):
    code = read_fixture_file("legacy_equivalent", "c", "app_main.c")
    nodes, _ = normalize_raw_result(c_parser.analyze_file("app_main.c", code))
    assert find_node(nodes, name="main", node_type="function") is not None
    assert find_node(nodes, name="Point", node_type="class") is None


def test_c_project_resolves_imported_function_calls(analyzer_cls, get_fixture_dir):
    graph = analyze_project(analyzer_cls, get_fixture_dir("legacy_equivalent", "c"))
    graph.assert_edge(
        "calls",
        src={"name": "main", "node_type": "function"},
        trg={"name": "log_operation", "node_type": "function"},
    )


def test_c_project_has_no_unknown_nodes(analyzer_cls, get_fixture_dir):
    graph = analyze_project(analyzer_cls, get_fixture_dir("legacy_equivalent", "c"))
    assert not graph.find_nodes(node_type="unknown")
