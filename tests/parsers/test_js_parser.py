import pytest
from tree_sitter import Language, Parser
import tree_sitter_javascript as tsjavascript
from code_arch_analyzer.model.parsers.js_parser import JSParser

# --- Fixtures ---

@pytest.fixture
def analyzer_parser():
    return JSParser()

@pytest.fixture
def ts_parser():
    language = Language(tsjavascript.language())
    parser = Parser(language)
    return parser

# --- Unit Tests ---

def test_get_node_name_for_class(analyzer_parser, ts_parser):
    code = b"class MyAwesomeClass {}"
    tree = ts_parser.parse(code)
    class_node = tree.root_node.child(0) 
    name = analyzer_parser._get_node_name(class_node)

    assert name == "MyAwesomeClass"

def test_is_exported_true(analyzer_parser, ts_parser):
    code = b"export class ExportedClass {}"
    tree = ts_parser.parse(code)
    export_stmt = tree.root_node.child(0)
    class_node = export_stmt.child(1)

    assert analyzer_parser._is_exported(class_node) is True

def test_is_exported_false(analyzer_parser, ts_parser):
    code = b"class HiddenClass {}"
    tree = ts_parser.parse(code)
    class_node = tree.root_node.child(0)

    assert analyzer_parser._is_exported(class_node) is False

def test_create_node_details_for_method(analyzer_parser):    
    details = analyzer_parser._create_node_details(
        tag="decl.method", 
        node=None, 
        name="calculateSum"
    )
    
    assert details is not None
    assert details["name"] == "calculateSum"
    assert details["type"] == "method"

def test_get_node_name_member_expression(analyzer_parser, ts_parser):
    code = b"obj.myMethod();"
    tree = ts_parser.parse(code)
    # expression_statement -> call_expression -> member_expression
    member_expr_node = tree.root_node.child(0).child(0).child_by_field_name("function")
    
    name = analyzer_parser._get_node_name(member_expr_node)
    
    assert name == "myMethod"

def test_get_node_name_field_definition(analyzer_parser, ts_parser):
    code = b"class A { myField = 42; }"
    tree = ts_parser.parse(code)
    # class_declaration -> class_body -> field_definition
    field_node = tree.root_node.child(0).child(2).child(1)
    
    name = analyzer_parser._get_node_name(field_node)
    assert name == "myField"

def test_extract_es6_import_named(analyzer_parser, ts_parser):
    code = b"import { Foo, Bar } from './my-module.js';"
    tree = ts_parser.parse(code)
    import_stmt = tree.root_node.child(0)
    
    result = analyzer_parser._extract_es6_import(import_stmt)
    
    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "./my-module.js"
    assert "Foo" in result["imported_names"]
    assert "Bar" in result["imported_names"]
    assert result["name"] == "./my-module.js>Foo,Bar"

def test_extract_require_simple(analyzer_parser, ts_parser):
    code = b"const legacyLib = require('old-school-lib');"
    tree = ts_parser.parse(code)
    # lexical_declaration -> variable_declarator
    var_decl = tree.root_node.child(0).child(1)
    
    result = analyzer_parser._extract_require(var_decl)
    
    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "old-school-lib"
    assert result["imported_names"] == []
    assert result["name"] == "old-school-lib>"

def test_extract_require_with_property(analyzer_parser, ts_parser):
    code = b"const specificFunc = require('my-lib').doSomething;"
    tree = ts_parser.parse(code)
    # lexical_declaration -> variable_declarator
    var_decl = tree.root_node.child(0).child(1)
    
    result = analyzer_parser._extract_require(var_decl)
    
    assert result is not None
    assert result["import_source"] == "my-lib"
    assert "doSomething" in result["imported_names"]

def test_create_node_details_various_tags(analyzer_parser):
    # Class deklaráció 
    cls = analyzer_parser._create_node_details("decl.class", None, "MyClass")
    assert cls["type"] == "class"
    
    # Függvény deklaráció
    func = analyzer_parser._create_node_details("decl.function", None, "myFunc")
    assert func["type"] == "function"
    
    # Attribútum deklaráció
    attr = analyzer_parser._create_node_details("decl.attribute", None, "myAttr")
    assert attr["type"] == "attribute"