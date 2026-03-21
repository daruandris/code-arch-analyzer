import os
from code_arch_analyzer.model.analyzer_service import AnalyzerService


def get_test_file_content(filename):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "ts", filename)
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


def test_analyze_main_ts_single_file(ts_parser):
    code = get_test_file_content("main.ts")
    rel_path = "main.ts"

    result = ts_parser.analyze_file(rel_path, code)
    assert (
        result is not None
    ), "A parser None-t adott vissza! Biztosan mentetted a fájltartalmat?"
    nodes = result["nodes"]
    edges = result["edges"]

    dog_class = next(
        (n for n in nodes if n.get("name") == "Dog" and n.get("type") == "class"), None
    )
    assert dog_class is not None, "Nem találta meg a 'Dog' osztályt!"

    calc_func = next(
        (
            n
            for n in nodes
            if n.get("name") == "calculateDogYears" and n.get("type") == "function"
        ),
        None,
    )
    assert calc_func is not None, "Nem találta meg a 'calculateDogYears' nyílfüggvényt!"

    status_attr = next(
        (
            n
            for n in nodes
            if n.get("name") == "status" and n.get("type") == "attribute"
        ),
        None,
    )
    assert status_attr is not None, "Nem találta meg a 'status' attribútumot!"

    make_sound_method = next(
        (
            n
            for n in nodes
            if n.get("name") == "makeSound" and n.get("type") == "method"
        ),
        None,
    )
    assert make_sound_method is not None, "Nem találta meg a 'makeSound' metódust!"

    breathe_method = next(
        (n for n in nodes if n.get("name") == "breathe" and n.get("type") == "method"),
        None,
    )

    ref_edge = next(
        (e for e in edges if e[2] == "references" and "UNRESOLVED_ATTR:status" in e[1]),
        None,
    )
    assert (
        ref_edge is not None
    ), "Hiányzik a 'references' él a this.status hivatkozásnál!"

    call_edge = next(
        (e for e in edges if e[2] == "calls" and e[1] == breathe_method["id"]), None
    )
    assert call_edge is not None, "Hiányzik a 'calls' él a this.breathe() hívásnál!"


def test_analyze_ts_project_integration():
    base_dir = os.path.dirname(os.path.dirname(__file__))
    test_data_path = os.path.join(base_dir, "test_data", "ts")

    service = AnalyzerService()
    result = service.analyze_project(test_data_path)

    assert result is not None
    assert "elements" in result
    elements = result["elements"]

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]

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

    assert dog_class is not None
    assert ianimal_interface is not None
    assert abs_creature is not None
    assert fs_module is not None

    main_module_id = dog_class["id"].split("@")[0]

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
    assert (
        resolved_func_call is not None
    ), "A 'calculateDogYears' függvény hívása nem lett feloldva a gráfban!"
