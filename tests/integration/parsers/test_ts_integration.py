import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService


@pytest.fixture(scope="module")
def ts_project_result(get_test_data_dir):
    test_data_path = get_test_data_dir("ts")
    service = AnalyzerService(max_workers=1)
    result_stream = service.analyze_project(test_data_path)

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    return nodes, edges


def test_analyze_main_ts_single_file(ts_parser, read_test_file):
    code = read_test_file("ts", "main.ts")
    result = ts_parser.analyze_file("main.ts", code)
    assert result is not None

    nodes, edges = result["nodes"], result["edges"]

    dog_class = next(
        (n for n in nodes if n.get("name") == "Dog" and n.get("type") == "class"), None
    )
    assert dog_class is not None, "Nem találta meg a 'Dog' osztályt!"

    status_attr = next(
        (
            n
            for n in nodes
            if n.get("name") == "status" and n.get("type") == "attribute"
        ),
        None,
    )
    assert status_attr is not None, "Nem találta meg a 'status' attribútumot!"

    ref_edge = next(
        (e for e in edges if e[2] == "references" and "UNRESOLVED_ATTR:status" in e[1]),
        None,
    )
    assert ref_edge is not None, (
        "Hiányzik a 'references' él a this.status hivatkozásnál!"
    )


def test_ts_project_inheritance_and_implements(ts_project_result):
    nodes, edges = ts_project_result

    dog_class = next(
        (n for n in nodes if n.get("label") == "Dog" and n.get("type") == "class"), None
    )
    ianimal_interface = next(
        (
            n
            for n in nodes
            if n.get("label") == "IAnimal" and n.get("type") == "interface"
        ),
        None,
    )
    abs_creature = next(
        (
            n
            for n in nodes
            if n.get("label") == "AbstractCreature" and n.get("type") == "abstractclass"
        ),
        None,
    )

    assert dog_class is not None
    assert ianimal_interface is not None
    assert abs_creature is not None

    implements_edge = next(
        (
            e
            for e in edges
            if e.get("source") == dog_class["id"]
            and e.get("target") == ianimal_interface["id"]
            and e.get("label") == "implements"
        ),
        None,
    )
    assert implements_edge is not None, "Hiányzik a fájlokon átívelő 'implements' él!"

    inherits_edge = next(
        (
            e
            for e in edges
            if e.get("source") == dog_class["id"]
            and e.get("target") == abs_creature["id"]
            and e.get("label") == "inherits"
        ),
        None,
    )
    assert inherits_edge is not None, "Hiányzik a fájlokon átívelő 'inherits' él!"


def test_ts_project_imports_and_calls(ts_project_result):
    nodes, edges = ts_project_result

    dog_class = next(
        (n for n in nodes if n.get("label") == "Dog" and n.get("type") == "class"), None
    )
    fs_module = next(
        (n for n in nodes if n.get("label") == "fs" and n.get("type") == "extmodule"),
        None,
    )
    calc_func = next(
        (
            n
            for n in nodes
            if n.get("label") == "calculateDogYears" and n.get("type") == "function"
        ),
        None,
    )

    main_module_id = dog_class["id"].split("@")[0]

    fs_import_edge = next(
        (
            e
            for e in edges
            if e.get("source") == main_module_id
            and e.get("target") == fs_module["id"]
            and e.get("label") == "imports"
        ),
        None,
    )
    assert fs_import_edge is not None, "Hiányzik az 'imports' él az fs felé!"

    resolved_func_call = next(
        (
            e
            for e in edges
            if e.get("source") == main_module_id
            and e.get("target") == calc_func["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert resolved_func_call is not None, (
        "A 'calculateDogYears' függvény hívása nem lett feloldva a gráfban!"
    )


def test_ts_project_instantiation(ts_project_result):
    nodes, edges = ts_project_result

    dog_class = next(
        (n for n in nodes if n.get("label") == "Dog" and n.get("type") == "class"), None
    )
    main_module_id = dog_class["id"].split("@")[0]

    dog_constructor = next(
        (
            n
            for n in nodes
            if n.get("name") == "constructor" and n.get("type") == "method"
        ),
        None,
    )
    assert dog_constructor is not None, "Nem találta meg a Dog konstruktorát!"

    new_dog_call = next(
        (
            e
            for e in edges
            if e.get("source") == main_module_id
            and e.get("target") == dog_constructor["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert new_dog_call is not None, (
        "Hiányzik a 'new Dog()' példányosítás (calls) éle a főmodulból!"
    )


def test_ts_project_interface_contents(ts_project_result):
    nodes, edges = ts_project_result

    ianimal_interface = next(
        (
            n
            for n in nodes
            if n.get("label") == "IAnimal" and n.get("type") == "interface"
        ),
        None,
    )
    ianimal_contains_edges = [
        e
        for e in edges
        if e.get("source") == ianimal_interface["id"] and e.get("label") == "contains"
    ]
    assert len(ianimal_contains_edges) >= 2, (
        "Az IAnimal interfésznek tartalmaznia kell a makeSound és move metódusokat!"
    )

    box_interface = next(
        (n for n in nodes if n.get("label") == "Box" and n.get("type") == "interface"),
        None,
    )
    assert box_interface is not None, "Nem találta a Box interfészt!"
    box_contains_edges = [
        e
        for e in edges
        if e.get("source") == box_interface["id"] and e.get("label") == "contains"
    ]
    assert len(box_contains_edges) >= 1, (
        "A Box interfésznek tartalmaznia kell a 'contents' attribútumot!"
    )
