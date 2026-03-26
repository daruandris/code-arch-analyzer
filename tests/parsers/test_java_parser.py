import pytest
from tree_sitter import Language, Parser
import tree_sitter_java as tsjava
from code_arch_analyzer.model.parsers.java_parser import JAVAParser


@pytest.fixture
def analyzer_parser():
    return JAVAParser()


@pytest.fixture
def raw_java_parser():
    language = Language(tsjava.language())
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


def test_get_method_signature(analyzer_parser, raw_java_parser):
    code = b"class A { void myMethod(int a, String b) {} }"
    tree = raw_java_parser.parse(code)
    method_node = find_node_by_type(tree.root_node, "method_declaration")

    sig = analyzer_parser._get_method_signature(method_node)
    assert sig == "int,String", "A paraméterek típusait nem fűzte össze helyesen!"


def test_extract_heritage(analyzer_parser, raw_java_parser):
    code = b"class MyClass extends BaseClass implements I1, I2<String> {}"
    tree = raw_java_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_declaration")

    heritage = analyzer_parser._extract_heritage(class_node)

    assert len(heritage) == 3
    assert heritage[0] == ("inherits", "BaseClass")
    assert heritage[1] == ("implements", "I1")
    assert heritage[2] == (
        "implements",
        "I2",
    ), "A generics <String> részt nem vágta le!"


def test_create_node_details_for_import(analyzer_parser, raw_java_parser):
    code1 = b"import java.util.*;"
    tree1 = raw_java_parser.parse(code1)
    import_node1 = find_node_by_type(tree1.root_node, "import_declaration")
    details1 = analyzer_parser._create_node_details("import.stmt", import_node1)

    assert details1["import_source"] == "java.util"
    assert len(details1["imported_names"]) == 0

    code2 = b"import java.util.List;"
    tree2 = raw_java_parser.parse(code2)
    import_node2 = find_node_by_type(tree2.root_node, "import_declaration")
    details2 = analyzer_parser._create_node_details("import.stmt", import_node2)

    assert details2["import_source"] == "java.util"
    assert details2["imported_names"] == ["List"]
