import pytest
from tree_sitter import Language, Parser
import tree_sitter_cpp as tscpp
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser

# --- Fixtures ---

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

# --- Unit Tests ---

def test_get_node_name_simple_class(analyzer_parser, raw_cpp_parser):
    code = b"class MyClass {};"
    tree = raw_cpp_parser.parse(code)
    class_node = tree.root_node.child(0)
    name = analyzer_parser._get_node_name(class_node)
    assert name == "MyClass"

def test_get_node_name_qualified_method(analyzer_parser, raw_cpp_parser):
    code = b"void MyClass::myMethod() {}"
    tree = raw_cpp_parser.parse(code)
    # function_definition -> function_declarator -> qualified_identifier
    func_node = tree.root_node.child(0)
    name = analyzer_parser._get_node_name(func_node)
    assert name == "myMethod"

def test_get_class_scope_inline(analyzer_parser, raw_cpp_parser):
    code = b"class Container { void innerFunc() {} };"
    tree = raw_cpp_parser.parse(code)
    # Eljutunk a belső függvényig: class_specifier -> field_declaration_list -> function_definition
    inner_func = tree.root_node.child(0).child(2).child(1)
    
    scope = analyzer_parser._get_class_scope(inner_func)
    assert scope == "Container"

def test_get_class_scope_qualified(analyzer_parser, raw_cpp_parser):
    code = b"void OutsideClass::doWork() {}"
    tree = raw_cpp_parser.parse(code)
    # Keressük meg a függvény definíciót típus alapján
    func_node = find_node_by_type(tree.root_node, "function_definition")
    
    assert func_node is not None
    scope = analyzer_parser._get_class_scope(func_node)
    assert scope == "OutsideClass"

def test_extract_cpp_heritage_multiple(analyzer_parser, raw_cpp_parser):
    code = b"class Derived : public Base1, private Base2 {};"
    tree = raw_cpp_parser.parse(code)
    class_node = tree.root_node.child(0)
    
    heritage = analyzer_parser._extract_cpp_heritage(class_node)
    # Várható: [('inherits', 'Base1'), ('inherits', 'Base2')]
    assert len(heritage) == 2
    assert heritage[0] == ("inherits", "Base1")
    assert heritage[1] == ("inherits", "Base2")

def test_create_node_details_mapping(analyzer_parser):
    # Class
    details = analyzer_parser._create_node_details("decl.class", None, "TestClass")
    assert details["type"] == "class"
    
    # Import
    # Megjegyzés: itt a node-ot is vizsgálná a kód a path kinyeréséhez, 
    # de a típus-leképezés a lényeg.
    details = analyzer_parser._create_node_details("decl.function", None, "testFunc")
    assert details["type"] == "function"

def test_is_actually_call_logic(analyzer_parser, raw_cpp_parser):
    code = b"void f() { calculate(); x++; }"
    tree = raw_cpp_parser.parse(code)
    
    # Keressük meg az azonosítókat
    # A calculate() hívásban lévő identifier
    call_expr = find_node_by_type(tree.root_node, "call_expression")
    call_id = call_expr.child_by_field_name("function")
    
    # Az x++ kifejezésben lévő identifier
    update_expr = find_node_by_type(tree.root_node, "update_expression")
    ref_id = update_expr.child(0) # x
    
    assert analyzer_parser._is_actually_call(call_id) is True
    assert analyzer_parser._is_actually_call(ref_id) is False