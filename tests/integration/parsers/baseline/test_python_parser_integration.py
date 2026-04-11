from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_python_raw_parser_class_attr_and_reference(py_parser, read_fixture_file):
    nodes, edges = normalize_raw_result(
        py_parser.analyze_file(
            "main_app.py",
            read_fixture_file("legacy_equivalent", "python", "main_app.py"),
        )
    )
    assert find_node(nodes, name="SmartEngine", node_type="class") is not None
    assert find_node(nodes, name="power_status", node_type="attribute") is not None
    assert [
        e
        for e in edges
        if e.get("label") == "references" and "power_status" in str(e.get("target"))
    ]


def test_python_project_protocol_abc_decorator_global_and_inherited_calls(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("legacy_equivalent", "python")
    )
    graph.assert_node(node_type="interface", label="IProcessor")
    graph.assert_node(node_type="abstractclass", label="BaseDevice")
    graph.assert_edge(
        "inherits",
        src={"name": "SmartEngine", "node_type": "class"},
        trg={"name": "BaseDevice", "node_type": "abstractclass"},
    )
    # Depending on resolver this can stay inherits or become implements.
    try:
        graph.assert_edge(
            "implements",
            src={"name": "SmartEngine", "node_type": "class"},
            trg={"name": "IProcessor", "node_type": "interface"},
        )
    except AssertionError:
        graph.assert_edge(
            "inherits",
            src={"name": "SmartEngine", "node_type": "class"},
            trg={"name": "IProcessor", "node_type": "interface"},
        )
    graph.assert_edge(
        "calls",
        src={"name": "process", "node_type": "method"},
        trg={"name": "track_execution", "node_type": "function"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "process", "node_type": "method"},
        trg={"name": "global_init", "node_type": "function"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "process", "node_type": "method"},
        trg={"name": "diagnostic", "node_type": "method"},
    )
