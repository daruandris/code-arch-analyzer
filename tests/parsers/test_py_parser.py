import pytest
from tree_sitter import Language, Parser
import tree_sitter_python as tspython
from code_arch_analyzer.model.parsers.py_parser import PYParser

# --- Fixtures ---

@pytest.fixture
def analyzer_parser():
    return PYParser()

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

# --- Unit Tests ---

def test_extract_import_simple(analyzer_parser, raw_py_parser):
    code = b"import os, sys"
    tree = raw_py_parser.parse(code)
    import_node = find_node_by_type(tree.root_node, "import_statement")

    result = analyzer_parser._extract_import(import_node)

    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "os"
    assert "os" in result["imported_names"]
    assert "sys" in result["imported_names"]

def test_extract_import_from(analyzer_parser, raw_py_parser):
    code = b"from typing import List, Dict as D"
    tree = raw_py_parser.parse(code)
    import_node = find_node_by_type(tree.root_node, "import_from_statement")

    result = analyzer_parser._extract_import(import_node)

    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "typing"
    assert "List" in result["imported_names"]
    assert "Dict" in result["imported_names"]

def test_extract_heritage(analyzer_parser, raw_py_parser):
    code = b"class MyClass(Base1, Base2):\n    pass"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")

    heritage = analyzer_parser._extract_heritage(class_node)

    assert len(heritage) == 2
    assert heritage[0] == ("inherits", "Base1")
    assert heritage[1] == ("inherits", "Base2")

def test_determine_class_type_interface_protocol(analyzer_parser, raw_py_parser):
    code = b"class MyInterface(Protocol):\n    def do_something(self):\n        pass"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")
    
    heritage = [("inherits", "Protocol")]
    
    class_type = analyzer_parser._determine_class_type(class_node, heritage)
    assert class_type == "interface", "A Protocol-ból öröklő osztálynak interface-nek kell lennie!"

def test_determine_class_type_abstract_abc(analyzer_parser, raw_py_parser):
    code = b"class MyABC(ABC):\n    def regular_method(self):\n        print('Hello')"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")
    
    heritage = [("inherits", "ABC")]
    
    class_type = analyzer_parser._determine_class_type(class_node, heritage)
    assert class_type == "abstractclass", "Az ABC-ből öröklő (nem teljesen üres) osztály absztrakt!"

def test_determine_class_type_interface_all_empty(analyzer_parser, raw_py_parser):
    code = b"class ImplicitInterface:\n    def a(self):\n        pass\n    def b(self):\n        raise NotImplementedError\n    def c(self):\n        ..."
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")
    
    heritage = []
    
    class_type = analyzer_parser._determine_class_type(class_node, heritage)
    assert class_type == "interface", "Ha minden metódus üres/NotImplemented, akkor az interface!"

def test_determine_class_type_normal_class(analyzer_parser, raw_py_parser):
    code = b"class NormalClass:\n    def a(self):\n        return 1"
    tree = raw_py_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_definition")
    
    heritage = []
    
    class_type = analyzer_parser._determine_class_type(class_node, heritage)
    assert class_type == "class", "Sima osztálynak class-nak kell maradnia!"