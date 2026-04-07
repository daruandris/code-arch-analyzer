def test_ts_extracts_interface_abstract_class_and_public_field(
    ts_parser, raw_ts_parser
):
    tree = raw_ts_parser.parse(b"export interface IAnimal { makeSound(): void; }")
    ts_parser._module_name = "test_types.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    interface_node = next(
        (n for n in ts_parser._collected_nodes if n.get("name") == "IAnimal"), None
    )
    assert interface_node is not None
    assert interface_node["type"] == "interface"
    assert interface_node["is_exported"] is True

    tree = raw_ts_parser.parse(
        b"export abstract class AbstractCreature { abstract breathe(): void; }"
    )
    ts_parser._module_name = "test_types.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    abs_class_node = next(
        (n for n in ts_parser._collected_nodes if n.get("name") == "AbstractCreature"),
        None,
    )
    assert abs_class_node is not None
    assert abs_class_node["type"] == "abstractclass"

    tree = raw_ts_parser.parse(b"class Dog { type: AnimalType = AnimalType.MAMMAL; }")
    ts_parser._module_name = "test_main.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    attr_node = next(
        (
            n
            for n in ts_parser._collected_nodes
            if n.get("name") == "type" and n.get("type") == "attribute"
        ),
        None,
    )
    assert attr_node is not None


def test_ts_extracts_interface_signatures(ts_parser, raw_ts_parser):
    tree = raw_ts_parser.parse(b"interface Box { contents: string; copy(): Box; }")
    ts_parser._module_name = "test_main.ts"
    ts_parser._collected_nodes = []
    ts_parser._process_nodes(tree)
    nodes = ts_parser._collected_nodes
    assert (
        next(
            (
                n
                for n in nodes
                if n.get("name") == "contents" and n.get("type") == "attribute"
            ),
            None,
        )
        is not None
    )
    assert (
        next(
            (n for n in nodes if n.get("name") == "copy" and n.get("type") == "method"),
            None,
        )
        is not None
    )


def test_extract_abstract_method_signature_from_abstract_class(
    ts_parser, raw_ts_parser
):
    code = b"abstract class Base { abstract doWork(): void; }"
    tree = raw_ts_parser.parse(code)

    ts_parser._module_name = "test_types.ts"
    ts_parser._collected_nodes = []
    ts_parser._graph_nodes = []
    ts_parser._graph_edges = set()
    ts_parser._nodes_by_id = {}
    ts_parser._nodes_by_name = {}
    ts_parser._ts_id_to_graph_id = {}

    ts_parser._process_nodes(tree)
    ts_parser._build_edges()

    nodes = ts_parser._collected_nodes
    base_node = next((n for n in nodes if n.get("name") == "Base"), None)
    method_node = next(
        (n for n in nodes if n.get("name") == "doWork" and n.get("type") == "method"),
        None,
    )

    assert base_node is not None, "The abstract class 'Base' was not detected."
    assert base_node["type"] == "abstractclass", (
        "The class type is not 'abstractclass'."
    )
    assert method_node is not None, (
        "The abstract method signature 'doWork' was not detected as a method."
    )

    contains_edges = list(ts_parser._graph_edges)
    assert any(
        src == base_node["id"] and trg == method_node["id"] and label == "contains"
        for src, trg, label in contains_edges
    ), "The abstract class should contain the abstract method node."
