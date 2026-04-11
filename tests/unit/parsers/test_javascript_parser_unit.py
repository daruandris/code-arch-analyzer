def test_get_node_name_and_export_detection(js_parser, raw_js_parser):
    class_tree = raw_js_parser.parse(b"class MyAwesomeClass {}")
    assert js_parser._get_node_name(class_tree.root_node.child(0)) == "MyAwesomeClass"

    exported_tree = raw_js_parser.parse(b"export class ExportedClass {}")
    export_stmt = exported_tree.root_node.child(0)
    class_node = export_stmt.child(1)
    assert js_parser._is_exported(class_node) is True

    hidden_tree = raw_js_parser.parse(b"class HiddenClass {}")
    assert js_parser._is_exported(hidden_tree.root_node.child(0)) is False


def test_js_extract_imports_and_require(js_parser, raw_js_parser):
    import_tree = raw_js_parser.parse(b"import { Foo, Bar } from './my-module.js';")
    result = js_parser._extract_es6_import(import_tree.root_node.child(0))
    assert result is not None
    assert result["type"] == "import"
    assert result["import_source"] == "./my-module.js"
    assert "Foo" in result["imported_names"] and "Bar" in result["imported_names"]

    req_tree = raw_js_parser.parse(b"const legacyLib = require('old-school-lib');")
    req = js_parser._extract_require(req_tree.root_node.child(0).child(1))
    assert req is not None
    assert req["import_source"] == "old-school-lib"


def test_js_helper_node_names_and_details(js_parser, raw_js_parser):
    member_tree = raw_js_parser.parse(b"obj.myMethod();")
    member_expr_node = (
        member_tree.root_node.child(0).child(0).child_by_field_name("function")
    )
    assert js_parser._get_node_name(member_expr_node) == "myMethod"

    field_tree = raw_js_parser.parse(b"class A { myField = 42; }")
    field_node = field_tree.root_node.child(0).child(2).child(1)
    assert js_parser._get_node_name(field_node) == "myField"

    details = js_parser._create_node_details(
        tag="decl.method", node=None, name="calculateSum"
    )
    assert details["name"] == "calculateSum"
    assert details["type"] == "method"
