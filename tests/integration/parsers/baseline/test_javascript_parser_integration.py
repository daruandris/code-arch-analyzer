from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_javascript_raw_parser_exports_require_and_unresolved_attr_ref(
    js_parser, read_fixture_file
):
    nodes, edges = normalize_raw_result(
        js_parser.analyze_file(
            "foo.js", read_fixture_file("legacy_equivalent", "javascript", "foo.js")
        )
    )
    foo_class = find_node(nodes, name="Foo", node_type="class")
    assert foo_class is not None and foo_class.get("is_exported") is True
    assert find_node(nodes, name="doSomething", node_type="method") is not None
    assert find_node(nodes, name="status", node_type="attribute") is not None
    assert (
        find_node(nodes, node_type="import", label="old-school-lib") is not None
        or find_node(nodes, node_type="import", name="old-school-lib>") is not None
    )
    unresolved_refs = [
        e
        for e in edges
        if e.get("label") == "references"
        and "UNRESOLVED_ATTR:status" in str(e.get("target"))
    ]
    assert unresolved_refs


def test_javascript_project_inheritance_super_and_external_module(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("legacy_equivalent", "javascript")
    )
    graph.assert_edge(
        "inherits",
        src={"name": "A", "node_type": "class"},
        trg={"name": "Foo", "node_type": "class"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "helloWorld", "node_type": "method"},
        trg={"name": "doSomething", "node_type": "method"},
    )
    graph.assert_node(node_type="function", label="arrowFunc")
    graph.assert_node(node_type="extmodule", label="some-external-lib")
