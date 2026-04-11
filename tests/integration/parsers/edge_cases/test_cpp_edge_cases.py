from tests.helpers.graph import (
    analyze_project,
    normalize_raw_result,
    find_node,
    edge_exists,
)


def test_cpp_raw_parser_namespace_nested_class_and_overload_ids(
    cpp_parser, read_fixture_file
):
    hpp_code = read_fixture_file("edge_cases", "cpp_edge_cases", "devices.hpp")
    nested_code = read_fixture_file("edge_cases", "cpp_edge_cases", "nested.hpp")

    hpp_nodes, _ = normalize_raw_result(
        cpp_parser.analyze_file("devices.hpp", hpp_code)
    )
    nested_nodes, _ = normalize_raw_result(
        cpp_parser.analyze_file("nested.hpp", nested_code)
    )

    assert (
        find_node(hpp_nodes, id_contains="IProcessor", node_type="interface")
        is not None
    )
    assert (
        find_node(hpp_nodes, id_contains="BaseDevice", node_type="abstractclass")
        is not None
    )
    assert find_node(hpp_nodes, id_contains="Controller", node_type="class") is not None
    assert (
        find_node(
            nested_nodes, name="Architecture::SmartCache::CacheNode", node_type="class"
        )
        is not None
    )
    overloaded = [
        n for n in hpp_nodes if n.get("type") == "method" and n.get("name") == "process"
    ]
    assert len(overloaded) >= 2
    assert any(
        "0args" in str(n.get("id")) or "1args" in str(n.get("id")) for n in overloaded
    )


def test_cpp_project_namespace_file_module_merge_and_resolution(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "cpp_edge_cases")
    )

    controller = graph.assert_node(node_type="class", id_contains="Controller")
    base_device = graph.assert_node(node_type="abstractclass", id_contains="BaseDevice")
    iprocessor = graph.assert_node(node_type="interface", id_contains="IProcessor")
    process_0 = graph.assert_node(
        node_type="method", id_contains="method_process_0args"
    )
    process_1 = graph.assert_node(
        node_type="method", id_contains="method_process_1args"
    )
    state_attr = graph.assert_node(node_type="attribute", name="state")

    assert edge_exists(
        graph.edges, label="inherits", source=controller["id"], target=base_device["id"]
    )
    assert edge_exists(
        graph.edges,
        label="implements",
        source=controller["id"],
        target=iprocessor["id"],
    )
    assert edge_exists(
        graph.edges, label="calls", source=process_0["id"], target=process_1["id"]
    )
    assert edge_exists(
        graph.edges, label="references", source=process_1["id"], target=state_attr["id"]
    )


def test_cpp_project_header_source_logical_module_and_top_level_function(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(
        analyzer_cls, get_fixture_dir("edge_cases", "cpp_edge_cases")
    )
    module_names = {
        n.get("name") for n in graph.nodes.values() if n.get("type") == "module"
    }
    assert any("devices" in str(name) for name in module_names)
    graph.assert_node(node_type="function", name="free_helper")
