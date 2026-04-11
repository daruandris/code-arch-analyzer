from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_python_raw_parser_global_lambda_vs_attribute_and_local_variable_filter(
    py_parser, read_fixture_file
):
    base_nodes, _ = normalize_raw_result(
        py_parser.analyze_file(
            "base_defs.py",
            read_fixture_file("edge_cases", "python_edge_cases", "base_defs.py"),
        )
    )
    main_nodes, _ = normalize_raw_result(
        py_parser.analyze_file(
            "main_app.py",
            read_fixture_file("edge_cases", "python_edge_cases", "main_app.py"),
        )
    )
    assert (
        find_node(base_nodes, name="GLOBAL_FN_AS_LAMBDA", node_type="function")
        is not None
    )
    assert (
        find_node(base_nodes, name="GLOBAL_FN_AS_LAMBDA", node_type="attribute") is None
    )
    assert find_node(main_nodes, name="local_var", node_type="attribute") is None


def test_python_project_decorators_super_builtin_property_and_missing_init(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "python_edge_cases")
    )
    graph.assert_node(node_type="class", name="Engine")
    graph.assert_edge(
        "inherits",
        src={"name": "Engine", "node_type": "class"},
        trg={"name": "BaseDevice", "node_type": "abstractclass"},
    )
    graph.assert_edge(
        "implements",
        src={"name": "Engine", "node_type": "class"},
        trg={"name": "WorkerProto", "node_type": "interface"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "track_execution", "node_type": "function"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "global_helper", "node_type": "function"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "diagnostic", "node_type": "method"},
    )
    graph.assert_edge(
        "calls",
        src={"name": "run", "node_type": "method"},
        trg={"name": "turn_on", "node_type": "method"},
    )
    graph.assert_edge(
        "references",
        src={"name": "run", "node_type": "method"},
        trg={"name": "power", "node_type": "attribute"},
    )

    no_ctor = graph.assert_node(node_type="class", name="NoCtor")
    assert not any(
        edge.get("label") == "contains"
        and edge.get("source") == no_ctor["id"]
        and graph.nodes.get(edge.get("target"), {}).get("type") == "method"
        and graph.nodes.get(edge.get("target"), {}).get("name") == "__init__"
        for edge in graph.edges
    )
