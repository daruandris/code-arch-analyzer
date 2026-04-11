from tests.helpers.graph import (
    analyze_project,
    normalize_raw_result,
    find_node,
    count_edges,
)


def test_ts_raw_parser_import_fanout_type_filtering_and_no_implicit_ctor(
    ts_parser, read_fixture_file
):
    code = read_fixture_file(
        "edge_cases", "ts_edge_cases", "src", "pkg", "feature", "core.ts"
    )
    nodes, _ = normalize_raw_result(
        ts_parser.analyze_file("src/pkg/feature/core.ts", code)
    )
    assert find_node(nodes, name="arrowAssigned", node_type="function") is not None
    assert find_node(nodes, name="exprAssigned", node_type="function") is not None
    assert find_node(nodes, name="PLAIN_CONST", node_type="attribute") is not None
    assert find_node(nodes, name="EnergyAlias", node_type="class") is None
    assert find_node(nodes, name="Mode", node_type="class") is None
    derived = find_node(nodes, name="DerivedNoCtor", node_type="class")
    assert derived is not None
    assert [
        n
        for n in nodes
        if n.get("type") == "method"
        and n.get("name") == "constructor"
        and str(derived["id"]) in str(n.get("id"))
    ] == []


def test_ts_project_resolves_multi_imports_parameter_property_and_interface_contents(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "ts_edge_cases")
    )
    graph.assert_edge(
        "inherits",
        src={"name": "Worker", "node_type": "class"},
        trg={"name": "BaseWorker", "node_type": "abstractclass"},
    )
    graph.assert_edge(
        "implements",
        src={"name": "Worker", "node_type": "class"},
        trg={"name": "Named", "node_type": "interface"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "helper", "node_type": "function"},
    )
    graph.assert_edge(
        "references",
        src={"name": "run", "node_type": "method"},
        trg={"name": "count", "node_type": "attribute"},
    )
    assert count_edges(graph.edges, label="imports", source_contains="core.ts") >= 5
    graph.assert_node(node_type="interface", name="Box")
    graph.assert_node(node_type="attribute", name="contents")
    graph.assert_node(node_type="attribute", name="name")
