def _find_node_by_type(node, target_type):
    if node.type == target_type:
        return node
    for child in node.children:
        result = _find_node_by_type(child, target_type)
        if result:
            return result
    return None


def test_cpp_class_scope_with_namespaces(cpp_parser, raw_cpp_parser):
    tree = raw_cpp_parser.parse(
        b"namespace Tech { class Device { public: void run(); }; }"
    )
    class_node = _find_node_by_type(tree.root_node, "class_specifier")
    assert cpp_parser._get_class_scope(class_node) == "Tech"


def test_cpp_header_parser_detects_nested_type(cpp_parser, read_fixture_file):
    result = cpp_parser.analyze_file(
        "advanced_features.hpp",
        read_fixture_file("legacy_equivalent", "cpp", "advanced_features.hpp"),
    )
    assert (
        next(
            (
                n
                for n in result["nodes"]
                if n.get("name") == "Architecture::SmartCache::CacheNode"
            ),
            None,
        )
        is not None
    )
