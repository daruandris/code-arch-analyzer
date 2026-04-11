from tests.helpers.graph import (
    analyze_project,
    normalize_raw_result,
    find_node,
    count_edges,
)


def test_js_raw_parser_does_not_create_implicit_constructor(
    js_parser, read_fixture_file
):
    code = read_fixture_file(
        "edge_cases", "js_edge_cases", "src", "pkg", "feature", "feature.js"
    )
    nodes, _ = normalize_raw_result(
        js_parser.analyze_file("src/pkg/feature/feature.js", code)
    )
    no_ctor = find_node(nodes, name="NoCtor", node_type="class")
    assert no_ctor is not None
    assert [
        n
        for n in nodes
        if n.get("type") == "method"
        and n.get("name") == "constructor"
        and str(no_ctor["id"]) in str(n.get("id"))
    ] == []


def test_js_project_resolves_imports_calls_references_and_module_collapse(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "js_edge_cases")
    )
    graph.assert_edge(
        "inherits",
        src={"name": "Feature", "node_type": "class"},
        trg={"name": "Base", "node_type": "class"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "localCall", "node_type": "method"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "sharedHelper", "node_type": "function"},
    )
    graph.assert_edge(
        "references",
        src={"name": "run", "node_type": "method"},
        trg={"name": "state", "node_type": "attribute"},
    )
    graph.assert_edge(
        "references",
        src={"name": "run", "node_type": "method"},
        trg={"name": "TOP_LEVEL_VALUE", "node_type": "attribute"},
    )
    graph.assert_node(node_type="extmodule", name="fs")
    assert count_edges(graph.edges, label="imports", source_contains="feature.js") >= 4
    graph.assert_no_node(node_type="module", name="src")
    graph.assert_no_node(node_type="module", name="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/feature")
