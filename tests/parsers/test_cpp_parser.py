import pytest
from tree_sitter import Language, Parser
import tree_sitter_cpp as tscpp
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser


@pytest.fixture
def analyzer_parser():
    return CPPParser()


@pytest.fixture
def raw_cpp_parser():
    language = Language(tscpp.language())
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


def test_get_class_scope_with_namespaces(analyzer_parser, raw_cpp_parser):
    code = b"namespace Tech { namespace Backend { class Server { void start() {} }; } }"
    tree = raw_cpp_parser.parse(code)

    func_node = find_node_by_type(tree.root_node, "function_definition")

    scope = analyzer_parser._get_class_scope(func_node)
    assert (
        scope == "Tech::Backend::Server"
    ), "A scope-nak tartalmaznia kell a névtereket is!"


def test_get_class_scope_inline(analyzer_parser, raw_cpp_parser):
    code = b"class Container { void innerFunc() {} };"
    tree = raw_cpp_parser.parse(code)
    inner_func = find_node_by_type(tree.root_node, "function_definition")

    scope = analyzer_parser._get_class_scope(inner_func)
    assert scope == "Container"


def test_extract_cpp_heritage_multiple(analyzer_parser, raw_cpp_parser):
    code = b"class Derived : public Base1, private Base2 {};"
    tree = raw_cpp_parser.parse(code)
    class_node = tree.root_node.child(0)

    heritage = analyzer_parser._extract_cpp_heritage(class_node)
    assert len(heritage) == 2
    assert heritage[0][1] == "Base1"
    assert heritage[1][1] == "Base2"


def test_is_actually_call_logic(analyzer_parser, raw_cpp_parser):
    code = b"void f() { calculate(); x++; }"
    tree = raw_cpp_parser.parse(code)

    call_expr = find_node_by_type(tree.root_node, "call_expression")
    call_id = call_expr.child_by_field_name("function")

    update_expr = find_node_by_type(tree.root_node, "update_expression")
    ref_id = update_expr.child(0)  # x

    assert analyzer_parser._is_actually_call(call_id) is True
    assert analyzer_parser._is_actually_call(ref_id) is False
