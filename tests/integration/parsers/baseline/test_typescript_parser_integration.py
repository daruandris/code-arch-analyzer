from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_typescript_raw_parser_class_attribute_and_unresolved_ref(
    ts_parser, read_fixture_file
):
    nodes, edges = normalize_raw_result(
        ts_parser.analyze_file(
            "main.ts", read_fixture_file("legacy_equivalent", "typescript", "main.ts")
        )
    )
    assert find_node(nodes, name="Dog", node_type="class") is not None
    assert find_node(nodes, name="status", node_type="attribute") is not None
    assert [
        e
        for e in edges
        if e.get("label") == "references"
        and "UNRESOLVED_ATTR:status" in str(e.get("target"))
    ]


def test_typescript_project_relationships_imports_instantiation_and_interface_contents(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("legacy_equivalent", "typescript")
    )
    graph.assert_edge(
        "implements",
        src={"name": "Dog", "node_type": "class"},
        trg={"name": "IAnimal", "node_type": "interface"},
    )
    graph.assert_edge(
        "inherits",
        src={"name": "Dog", "node_type": "class"},
        trg={"name": "AbstractCreature", "node_type": "abstractclass"},
    )
    graph.assert_edge(
        "imports",
        src={"id_contains": "main.ts", "node_type": "module"},
        trg={"label": "fs", "node_type": "extmodule"},
    )
    graph.assert_edge(
        "calls",
        src={"id_contains": "main.ts", "node_type": "module"},
        trg={"name": "calculateDogYears", "node_type": "function"},
    )
    graph.assert_edge(
        "calls",
        src={"id_contains": "main.ts", "node_type": "module"},
        trg={"name": "constructor", "node_type": "method"},
    )
    graph.assert_node(node_type="interface", label="Box")
