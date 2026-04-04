import pytest
from tree_sitter import Language, Parser
import tree_sitter_c_sharp as tscs


@pytest.fixture
def raw_cs_parser():
    language = Language(tscs.language())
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


def test_get_modifiers(cs_parser, raw_cs_parser):
    code = b"public abstract class MyClass {}"
    tree = raw_cs_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_declaration")

    mods = cs_parser._get_modifiers(class_node)
    assert "public" in mods, "A 'public' módosítót nem találta meg!"
    assert "abstract" in mods, "Az 'abstract' módosítót nem találta meg!"


def test_get_method_signature(cs_parser, raw_cs_parser):
    code = b"class A { void MyMethod(int a, string b) {} }"
    tree = raw_cs_parser.parse(code)
    method_node = find_node_by_type(tree.root_node, "method_declaration")

    sig = cs_parser._get_method_signature(method_node)
    assert sig == "int,string", "A paraméterek típusait nem fűzte össze helyesen!"


def test_extract_heritage(cs_parser, raw_cs_parser):
    code = b"class MyClass : BaseClass, IInterface {}"
    tree = raw_cs_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_declaration")

    heritage = cs_parser._extract_heritage(class_node)
    assert len(heritage) == 2, "Nem találta meg mindkét őst!"
    # Kezdetben mindkettőt 'inherits'-ként veszi fel, amit az edges építésnél korrigál
    assert heritage[0] == ("inherits", "BaseClass")
    assert heritage[1] == ("inherits", "IInterface")


def test_create_node_details_for_method_with_param_count(cs_parser, raw_cs_parser):
    code = b"class A { void Calculate(int a, float b) {} }"
    tree = raw_cs_parser.parse(code)
    method_node = find_node_by_type(tree.root_node, "method_declaration")

    details = cs_parser._create_node_details("decl.method", method_node)
    assert details is not None
    assert details["name"] == "Calculate", "A név nem a bázisnév lett!"
    assert details["type"] == "method", "A típus nem 'method'!"
    assert details["param_count"] == 2, (
        "A paraméterek számát (2) nem jól határozta meg!"
    )


def test_create_node_details_for_property(cs_parser, raw_cs_parser):
    code = b"class A { public int Age { get; set; } }"
    tree = raw_cs_parser.parse(code)
    property_node = find_node_by_type(tree.root_node, "property_declaration")

    details = cs_parser._create_node_details("decl.attribute", property_node)
    assert details is not None
    assert details["name"] == "Age", "Nem találta meg a property nevét!"
    assert details["type"] == "attribute", (
        "A property-t nem 'attribute'-ként azonosította!"
    )


def test_create_node_details_for_abstract_class(cs_parser, raw_cs_parser):
    code = b"abstract class BaseHandler {}"
    tree = raw_cs_parser.parse(code)
    class_node = find_node_by_type(tree.root_node, "class_declaration")

    details = cs_parser._create_node_details("decl.class", class_node)
    assert details is not None
    assert details["name"] == "BaseHandler"
    assert details["type"] == "abstractclass", (
        "Nem ismerte fel az absztrakt osztályt az 'abstract' kulcsszó alapján!"
    )


def test_cs_parser_namespace_merging(cs_parser):
    res1 = cs_parser.analyze_file(
        "src/Models.cs", "namespace TestProj.Models { class A {} }"
    )
    res2 = cs_parser.analyze_file(
        "tests/Extra.cs", "namespace TestProj.Models { class B {} }"
    )

    mod1 = next((n for n in res1["nodes"] if n["id"] == "module_TestProj.Models"), None)
    mod2 = next((n for n in res2["nodes"] if n["id"] == "module_TestProj.Models"), None)

    assert mod1 is not None
    assert mod2 is not None
    assert mod1["id"] == "module_TestProj.Models"
    assert mod1["id"] == mod2["id"], "A parser eltérő ID-kat generált azonos névtérhez!"


def test_cs_parser_empty_root_module(cs_parser):
    res = cs_parser.analyze_file("Empty.cs", "using System;\nusing System.Linq;")

    modules = [n for n in res["nodes"] if n["type"] == "module"]
    assert len(modules) == 0, f"Fantom modulok jöttek létre egy üres fájlból: {modules}"
