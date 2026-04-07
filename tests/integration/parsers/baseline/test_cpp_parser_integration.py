from tests.helpers.graph import analyze_project, normalize_raw_result, find_node


def test_cpp_raw_parser_class_kinds_and_nested_class(cpp_parser, read_fixture_file):
    nodes, _ = normalize_raw_result(
        cpp_parser.analyze_file(
            "foo.hpp", read_fixture_file("legacy_equivalent", "cpp", "foo.hpp")
        )
    )
    assert (
        find_node(nodes, name="Tech::BaseDevice", node_type="abstractclass") is not None
    )
    assert find_node(nodes, name="Tech::IProcessor", node_type="interface") is not None
    assert find_node(nodes, name="CoreEngine", node_type="class") is not None

    adv_nodes, _ = normalize_raw_result(
        cpp_parser.analyze_file(
            "advanced_features.hpp",
            read_fixture_file("legacy_equivalent", "cpp", "advanced_features.hpp"),
        )
    )
    assert (
        find_node(
            adv_nodes, name="Architecture::SmartCache::CacheNode", node_type="class"
        )
        is not None
    )


def test_cpp_project_has_no_unknown_nodes(analyzer_cls, get_fixture_dir):
    graph = analyze_project(analyzer_cls, get_fixture_dir("legacy_equivalent", "cpp"))
    assert not graph.find_nodes(node_type="unknown")
