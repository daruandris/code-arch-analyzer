from code_arch_analyzer.model.analyzer_service import AnalyzerService


def test_analyze_cs_models_file(cs_parser, read_test_file):
    code = read_test_file("cs", "Models.cs")
    result = cs_parser.analyze_file("Models.cs", code)

    assert result is not None, "A parser elhasalt a Models.cs fájlon!"
    nodes = result["nodes"]

    # 1. File-scoped névtér modul
    module = next((n for n in nodes if n["type"] == "module"), None)
    assert module is not None
    assert (
        module["id"] == "module_MyCompany.Models"
    ), "A file-scoped névteret nem jól ismerte fel!"

    # 2. Speciális típusok: Interface, Record, Struct, Delegate
    i_entity = next(
        (
            n
            for n in nodes
            if n.get("name") == "IEntity" and n.get("type") == "interface"
        ),
        None,
    )
    user_record = next(
        (n for n in nodes if n.get("name") == "User" and n.get("type") == "class"), None
    )
    point_struct = next(
        (n for n in nodes if n.get("name") == "Point" and n.get("type") == "class"),
        None,
    )
    log_delegate = next(
        (
            n
            for n in nodes
            if n.get("name") == "LogHandler" and n.get("type") == "class"
        ),
        None,
    )

    assert i_entity is not None, "Nem találta meg az IEntity interfészt!"
    assert user_record is not None, "Nem ismerte fel a User record-ot class-ként!"
    assert point_struct is not None, "Nem ismerte fel a Point struct-ot class-ként!"
    assert (
        log_delegate is not None
    ), "Nem ismerte fel a LogHandler delegate-et class-ként!"


def test_analyze_cs_processor_file(cs_parser, read_test_file):
    code = read_test_file("cs", "Processor.cs")
    result = cs_parser.analyze_file("Processor.cs", code)

    nodes = result["nodes"]
    edges = result["edges"]

    # 1. Osztály és Absztrakt osztály
    data_proc = next(
        (
            n
            for n in nodes
            if n.get("name") == "DataProcessor" and n.get("type") == "class"
        ),
        None,
    )
    base_proc = next(
        (
            n
            for n in nodes
            if n.get("name") == "BaseProcessor" and n.get("type") == "abstractclass"
        ),
        None,
    )

    assert data_proc is not None, "Nem találta meg a DataProcessor osztályt!"
    assert base_proc is not None, "Nem találta meg a BaseProcessor absztrakt osztályt!"

    # 2. Property és Field attribútumok
    id_prop = next(
        (n for n in nodes if n.get("name") == "Id" and n.get("type") == "attribute"),
        None,
    )
    loc_field = next(
        (
            n
            for n in nodes
            if n.get("name") == "_location" and n.get("type") == "attribute"
        ),
        None,
    )

    assert id_prop is not None, "Nem ismerte fel a C# Property-t attribútumként!"
    assert loc_field is not None, "Nem ismerte fel a mezőt attribútumként!"

    # 3. Metódus túlterhelés azonosítása
    process_methods = [
        n
        for n in nodes
        if n.get("name") == "Process"
        and n.get("type") == "method"
        and "DataProcessor" in n.get("id")
    ]
    assert (
        len(process_methods) == 2
    ), "Nem találta meg mindkét (túlterhelt) Process metódust!"
    assert (
        process_methods[0]["id"] != process_methods[1]["id"]
    ), "A túlterhelt metódusok ID-ja nem lehet azonos!"

    # 4. Élek (calls, references)
    ref_edges = [e for e in edges if e[2] == "references"]
    call_edges = [e for e in edges if e[2] == "calls"]

    assert any(
        e[1] == id_prop["id"] for e in ref_edges
    ), "Hiányzik az Id property hivatkozás (references) él!"
    assert len(call_edges) > 0, "Hiányzik a belső this.Process(1) hívás (calls) él!"


def test_analyze_cs_project_integration(get_test_data_dir):
    test_data_path = get_test_data_dir("cs")
    service = AnalyzerService()
    result = service.analyze_project(test_data_path)

    assert result is not None
    elements = result["elements"]
    edges = [el["data"] for el in elements if "source" in el["data"]]

    # Fájlokon átívelő függőségek
    inherits_edge = next(
        (
            e
            for e in edges
            if "DataProcessor" in e.get("source")
            and "BaseProcessor" in e.get("target")
            and e.get("label") == "inherits"
        ),
        None,
    )
    implements_edge = next(
        (
            e
            for e in edges
            if "DataProcessor" in e.get("source")
            and "IEntity" in e.get("target")
            and e.get("label") == "implements"
        ),
        None,
    )
    using_edge = next(
        (
            e
            for e in edges
            if "module_MyCompany.Services" in e.get("source")
            and "module_MyCompany.Models" in e.get("target")
            and e.get("label") == "imports"
        ),
        None,
    )

    assert (
        inherits_edge is not None
    ), "Hiányzik az inherits él a DataProcessor -> BaseProcessor között!"
    assert (
        implements_edge is not None
    ), "Hiányzik az implements él a DataProcessor -> IEntity között!"
    assert (
        using_edge is not None
    ), "Hiányzik a fájlokon átívelő imports él a névterek között (using MyCompany.Models)!"
