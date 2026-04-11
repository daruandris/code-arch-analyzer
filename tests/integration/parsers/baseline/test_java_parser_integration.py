from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_java_raw_parser_package_record_enum_and_unresolved_overload(
    java_parser, read_fixture_file
):
    nodes, edges = normalize_raw_result(
        java_parser.analyze_file(
            "com/cc/MainApp.java",
            read_fixture_file("legacy_equivalent", "java", "com", "cc", "MainApp.java"),
        )
    )
    assert find_node(nodes, id_contains="module_com.cc", node_type="module") is not None
    assert find_node(nodes, name="MainApp", node_type="class") is not None
    assert find_node(nodes, name="Config", node_type="class") is not None
    assert find_node(nodes, name="Status", node_type="class") is None
    unresolved = [
        e
        for e in edges
        if e.get("label") == "calls"
        and "UNRESOLVED_THIS:process" in str(e.get("target"))
    ]
    assert unresolved
    refs = [
        e
        for e in edges
        if e.get("label") == "references"
        and "attribute_instanceCount" in str(e.get("target"))
    ]
    assert refs


def test_java_project_relationships_ext_imports_and_anonymous_class(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(analyzer_cls, get_fixture_dir("legacy_equivalent", "java"))
    graph.assert_edge(
        "inherits",
        src={"name": "MainApp", "node_type": "class"},
        trg={"name": "AbstractMachine"},
    )
    graph.assert_edge(
        "implements",
        src={"name": "AbstractMachine", "node_type": "abstractclass"},
        trg={"name": "Base", "node_type": "interface"},
    )
    graph.assert_edge(
        "calls",
        src={"id_contains": "@method_process_0args", "node_type": "method"},
        trg={"id_contains": "@method_process_1args", "node_type": "method"},
    )
    graph.assert_node(node_type="extmodule", label="java.util")
    graph.assert_node(node_type="extclass", label="List")
    graph.assert_edge(
        "imports",
        src={"id_contains": "module_com.cc", "node_type": "module"},
        trg={"label": "List", "node_type": "extclass"},
    )
    anon = graph.assert_node(node_type="class", name_contains="AnonClass")
    graph.assert_node(node_type="method", name="run", id_contains=anon["id"])
