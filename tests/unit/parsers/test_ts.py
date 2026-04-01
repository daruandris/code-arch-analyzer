def test_extract_interface_declaration(ts_parser, raw_ts_parser):
    code = b"export interface IAnimal { makeSound(): void; }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_types.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)

    nodes = ts_parser._collected_nodes
    interface_node = next((n for n in nodes if n.get("name") == "IAnimal"), None)

    assert interface_node is not None, "Az interfészt nem találta meg a parser!"
    assert interface_node["type"] == "interface", "A típus nem 'interface'!"
    assert interface_node["is_exported"] is True, "Az exportált flag hibás!"


def test_extract_abstract_class(ts_parser, raw_ts_parser):
    code = b"export abstract class AbstractCreature { abstract breathe(): void; }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_types.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)

    nodes = ts_parser._collected_nodes
    abs_class_node = next(
        (n for n in nodes if n.get("name") == "AbstractCreature"), None
    )

    assert abs_class_node is not None, "Az absztrakt osztályt nem találta meg a parser!"
    assert abs_class_node["type"] == "abstractclass", "A típus nem 'abstractclass'!"


def test_extract_public_field_attribute(ts_parser, raw_ts_parser):
    code = b"class Dog { type: AnimalType = AnimalType.MAMMAL; }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_main.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)

    nodes = ts_parser._collected_nodes
    attr_node = next(
        (n for n in nodes if n.get("name") == "type" and n.get("type") == "attribute"),
        None,
    )

    assert attr_node is not None, (
        "A 'type' attribútumot nem találta meg a TypeScript public_field_definition alapján!"
    )


def test_extract_interface_signatures(ts_parser, raw_ts_parser):
    code = b"interface Box { contents: string; copy(): Box; }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_main.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    nodes = ts_parser._collected_nodes

    contents_attr = next(
        (
            n
            for n in nodes
            if n.get("name") == "contents" and n.get("type") == "attribute"
        ),
        None,
    )
    copy_method = next(
        (n for n in nodes if n.get("name") == "copy" and n.get("type") == "method"),
        None,
    )

    assert contents_attr is not None, (
        "Nem találta meg az interfész property_signature-t!"
    )
    assert copy_method is not None, "Nem találta meg az interfész method_signature-t!"


def test_extract_abstract_method(ts_parser, raw_ts_parser):
    code = b"abstract class Base { abstract doWork(): void; }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_types.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    nodes = ts_parser._collected_nodes

    method_node = next(
        (n for n in nodes if n.get("name") == "doWork" and n.get("type") == "method"),
        None,
    )
    assert method_node is not None, (
        "Nem találta meg az absztrakt metódus (abstract_method_signature) csúcsot!"
    )


def test_extract_constructor_parameter_property(ts_parser, raw_ts_parser):
    code = b"class A { constructor(public name: string, private age: number) {} }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_main.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    nodes = ts_parser._collected_nodes

    name_attr = next(
        (n for n in nodes if n.get("name") == "name" and n.get("type") == "attribute"),
        None,
    )
    age_attr = next(
        (n for n in nodes if n.get("name") == "age" and n.get("type") == "attribute"),
        None,
    )

    assert name_attr is not None, (
        "A public konstruktor paramétert nem dolgozta fel attribútumként!"
    )
    assert age_attr is not None, (
        "A private konstruktor paramétert nem dolgozta fel attribútumként!"
    )
