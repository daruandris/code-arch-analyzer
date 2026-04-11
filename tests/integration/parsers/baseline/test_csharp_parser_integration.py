from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_csharp_raw_parser_file_scoped_namespace_and_class_kinds(
    cs_parser, read_fixture_file
):
    nodes, _ = normalize_raw_result(
        cs_parser.analyze_file(
            "Models.cs", read_fixture_file("legacy_equivalent", "csharp", "Models.cs")
        )
    )
    assert (
        find_node(nodes, id_contains="module_MyCompany.Models", node_type="module")
        is not None
    )

    processor_nodes, _ = normalize_raw_result(
        cs_parser.analyze_file(
            "Processor.cs",
            read_fixture_file("legacy_equivalent", "csharp", "Processor.cs"),
        )
    )
    assert (
        find_node(processor_nodes, name="DataProcessor", node_type="class") is not None
    )
    assert (
        find_node(processor_nodes, name="BaseProcessor", node_type="abstractclass")
        is not None
    )


def test_csharp_project_inheritance_using_overload_and_property_resolution(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("legacy_equivalent", "csharp")
    )
    graph.assert_edge(
        "inherits",
        src={"name": "DataProcessor", "node_type": "class"},
        trg={"name": "BaseProcessor", "node_type": "abstractclass"},
    )
    graph.assert_edge(
        "implements",
        src={"name": "DataProcessor", "node_type": "class"},
        trg={"name": "IEntity", "node_type": "interface"},
    )
    graph.assert_edge(
        "imports",
        src={"id_contains": "module_MyCompany.Services", "node_type": "module"},
        trg={"id_contains": "module_MyCompany.Models", "node_type": "module"},
    )
    graph.assert_edge(
        "calls",
        src={
            "id_contains": "class_MyCompany.Services.DataProcessor@method_Process_0args",
            "node_type": "method",
        },
        trg={
            "id_contains": "class_MyCompany.Services.DataProcessor@method_Process_1args",
            "node_type": "method",
        },
    )
    graph.assert_edge(
        "references",
        src={
            "id_contains": "class_MyCompany.Services.DataProcessor@method_Process_0args",
            "node_type": "method",
        },
        trg={
            "id_contains": "class_MyCompany.Services.DataProcessor@attribute_Id",
            "node_type": "attribute",
        },
    )

    assert not graph.find_nodes(id_contains="module_root")
    assert not graph.find_nodes(id_contains="module_Global")
    assert len(graph.find_nodes(id_contains="module_MyCompany.Models")) == 1
