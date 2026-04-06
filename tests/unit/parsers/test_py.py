import pytest
from tree_sitter import Language, Parser
import tree_sitter_python as tspython


@pytest.fixture
def raw_py_parser():
    language = Language(tspython.language())
    parser = Parser(language)
    return parser


def find_node_by_type(node, target_type):
    if node.type == target_type:
        return node
    for child in node.children:
        result = find_node_by_type(child, target_type)
        if result:
            return result
    return None


def test_extract_import_simple(py_parser, raw_py_parser):
    code = b"import os, sys"
    tree = raw_py_parser.parse(code)
    import_node = find_node_by_type(tree.root_node, "import_statement")

    result = py_parser._extract_import(import_node)
    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "os"
    assert len(result["imported_names"]) == 0


def test_extract_import_from(py_parser, raw_py_parser):
    code = b"from typing import List, Dict as D"
    tree = raw_py_parser.parse(code)
    import_node = find_node_by_type(tree.root_node, "import_from_statement")

    result = py_parser._extract_import(import_node)
    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "typing"
    assert "List" in result["imported_names"]
    assert "Dict" in result["imported_names"]


def test_extract_heritage(py_parser, raw_py_parser):
    code = b"class MyClass(Base1, Base2):\n    pass"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")

    heritage = py_parser._extract_heritage(class_node)
    assert len(heritage) == 2
    assert heritage[0] == ("inherits", "Base1")
    assert heritage[1] == ("inherits", "Base2")


def test_determine_class_type_interface_protocol(py_parser, raw_py_parser):
    code = b"class MyInterface(Protocol):\n    def do_something(self):\n        pass"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")

    heritage = [("inherits", "Protocol")]
    class_type = py_parser._determine_class_type(class_node, heritage)
    assert class_type == "interface", (
        "A Protocol-ból öröklő osztálynak interface-nek kell lennie!"
    )


def test_determine_class_type_abstract_abc(py_parser, raw_py_parser):
    code = b"class MyABC(ABC):\n    def regular_method(self):\n        print('Hello')"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")

    heritage = [("inherits", "ABC")]
    class_type = py_parser._determine_class_type(class_node, heritage)
    assert class_type == "abstractclass", (
        "Az ABC-ből öröklő (nem teljesen üres) osztály absztrakt!"
    )


def test_determine_class_type_interface_all_empty(py_parser, raw_py_parser):
    code = b"class ImplicitInterface:\n    def a(self):\n        pass\n    def b(self):\n        raise NotImplementedError\n    def c(self):\n        ..."
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")

    heritage = []
    class_type = py_parser._determine_class_type(class_node, heritage)
    assert class_type == "interface", (
        "Ha minden metódus üres/NotImplemented, akkor az interface!"
    )


def test_determine_class_type_normal_class(py_parser, raw_py_parser):
    code = b"class NormalClass:\n    def a(self):\n        return 1"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")

    heritage = []
    class_type = py_parser._determine_class_type(class_node, heritage)
    assert class_type == "class", "Sima osztálynak class-nak kell maradnia!"


def test_build_edges_attribute_parent(py_parser, raw_py_parser):
    code = b"class A:\n    def __init__(self):\n        self.my_attr = 1"
    tree = raw_py_parser.parse(code)

    py_parser._module_name = "test_mod"
    py_parser._collected_nodes = []
    py_parser._graph_nodes = []
    py_parser._graph_edges = set()

    py_parser._extract_data(tree)

    nodes = py_parser._graph_nodes
    edges = py_parser._graph_edges

    class_node = next(
        (n for n in nodes if n["type"] == "class" and n["name"] == "A"), None
    )
    attr_node = next(
        (n for n in nodes if n["type"] == "attribute" and n["name"] == "my_attr"), None
    )

    assert class_node is not None, "A parser nem találta az osztályt!"
    assert attr_node is not None, (
        "A parser nem találta a példányváltozót (attribútumot)!"
    )

    contains_edge = next(
        (
            e
            for e in edges
            if e[0] == class_node["id"]
            and e[1] == attr_node["id"]
            and e[2] == "contains"
        ),
        None,
    )
    assert contains_edge is not None, (
        "Az attribútum nem az osztályhoz lett bekötve (hiányzó contains él)!"
    )
