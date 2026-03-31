from code_arch_analyzer.model.analyzer_service import AnalyzerService


def test_analyze_main_ts_single_file(ts_parser, read_test_file):
    code = read_test_file("ts", "main.ts")
    rel_path = "main.ts"

    result = ts_parser.analyze_file(rel_path, code)
    assert result is not None, (
        "A parser None-t adott vissza! Biztosan mentetted a fájltartalmat?"
    )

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

    name_attr = next(
        (n for n in nodes if n.get("name") == "name" and n.get("type") == "attribute"),
        None,
    )
    assert name_attr is not None, (
        "Nem találta meg a konstruktorban definiált 'name' attribútumot!"
    )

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
    assert ref_edge is not None, (
        "Hiányzik a 'references' él a this.status hivatkozásnál!"
    )

    call_edge = next(
        (e for e in edges if e[2] == "calls" and e[1] == breathe_method["id"]), None
    )
    assert call_edge is not None, "Hiányzik a 'calls' él a this.breathe() hívásnál!"


def test_analyze_ts_project_integration(get_test_data_dir):
    test_data_path = get_test_data_dir("ts")

    service = AnalyzerService()
    result_stream = service.analyze_project(test_data_path)
    assert result_stream is not None

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])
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
    assert resolved_func_call is not None, (
        "A 'calculateDogYears' függvény hívása nem lett feloldva a gráfban!"
    )

    # 1. new Dog() példányosítás ellenőrzése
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

    # 2. IAnimal interfész metódusainak ellenőrzése
    ianimal_contains_edges = [
        e
        for e in edges
        if e.get("source") == ianimal_interface["id"] and e.get("label") == "contains"
    ]
    assert len(ianimal_contains_edges) >= 2, (
        "Az IAnimal interfésznek tartalmaznia kell a makeSound és move metódusokat!"
    )

    # 3. AbstractCreature absztrakt metódusának ellenőrzése
    abs_contains_edges = [
        e
        for e in edges
        if e.get("source") == abs_creature["id"] and e.get("label") == "contains"
    ]
    assert len(abs_contains_edges) >= 2, (
        "Az AbstractCreature-nek tartalmaznia kell a breathe és sleep metódusokat!"
    )

    # 4. Box interfész contents attribútumának ellenőrzése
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
