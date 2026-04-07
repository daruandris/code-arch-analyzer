from tests.helpers.graph import normalize_raw_result, find_node


def test_python_attribute_parent_and_module_lambda(py_parser):
    code = """class A:
    def __init__(self):
        self.my_attr = 1
"""
    nodes, edges = normalize_raw_result(py_parser.analyze_file("test_mod.py", code))
    class_node = next(
        (n for n in nodes if n.get("type") == "class" and n.get("name") == "A"), None
    )
    attr_node = next(
        (
            n
            for n in nodes
            if n.get("type") == "attribute" and n.get("name") == "my_attr"
        ),
        None,
    )
    assert class_node is not None and attr_node is not None
    assert any(
        e["source"] == class_node["id"]
        and e["target"] == attr_node["id"]
        and e["label"] == "contains"
        for e in edges
    )

    nodes, _ = normalize_raw_result(
        py_parser.analyze_file("mod.py", "GLOBAL_FN_AS_LAMBDA = lambda value: value")
    )
    assert (
        find_node(nodes, name="GLOBAL_FN_AS_LAMBDA", node_type="function") is not None
    )
    assert find_node(nodes, name="GLOBAL_FN_AS_LAMBDA", node_type="attribute") is None
