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

    assert (
        attr_node is not None
    ), "A 'type' attribútumot nem találta meg a TypeScript public_field_definition alapján!"
