from code_arch_analyzer.model.analyzer_service import AnalyzerService


def test_analyze_java_single_file(java_parser, read_test_file):
    code = read_test_file("java", "com", "cc", "MainApp.java")
    result = java_parser.analyze_file("com/cc/MainApp.java", code)

    assert result is not None, "A Java parser elhasalt a MainApp.java fájlon!"
    nodes, edges = result["nodes"], result["edges"]

    # 1. Modul ellenőrzése
    target_module_id = "module_com.cc"
    module = next((n for n in nodes if n["id"] == target_module_id), None)
    assert module is not None
    assert (
        module["id"] == "module_com.cc"
    ), "A package alapján kellett volna modulnevet generálni!"

    # 2. Osztályok, Enumok, Recordok
    main_class = next(
        (n for n in nodes if n.get("name") == "MainApp" and n.get("type") == "class"),
        None,
    )
    record_node = next(
        (n for n in nodes if n.get("name") == "Config" and n.get("type") == "class"),
        None,
    )
    enum_node = next(
        (n for n in nodes if n.get("name") == "Status" and n.get("type") == "class"),
        None,
    )

    assert main_class is not None, "Nem találta meg a MainApp osztályt!"
    assert record_node is not None, "A Java 14+ record-ot nem osztályként dolgozta fel!"

    assert (
        enum_node is None
    ), "Az enum-nak nem szabad osztályként szerepelnie a gráfban!"

    # 3. Élek: Hivatkozás attribútumra és túlterhelt metódus hívása
    call_edges = [e for e in edges if e[2] == "calls"]
    ref_edges = [e for e in edges if e[2] == "references"]

    assert any(
        "attribute_instanceCount" in e[1] for e in ref_edges
    ), "A statikus attribútum hivatkozás hiányzik!"

    
    unresolved_call_target = (
        "UNRESOLVED_THIS:process:class_com.cc.MainApp@method_process_0args:1"
    )
    assert any(
        e[1] == unresolved_call_target for e in call_edges
    ), f"Hiányzik vagy hibás a belső this.process(1) nyers hívási él! Elvárt cél: {unresolved_call_target}"


def test_analyze_java_project_integration(get_test_data_dir):
    test_data_path = get_test_data_dir("java")
    service = AnalyzerService()
    result_stream = service.analyze_project(test_data_path)
    assert result_stream is not None
    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])
    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]

    abs_machine = next((n for n in nodes if n.get("name") == "AbstractMachine"), None)
    base_interface = next((n for n in nodes if n.get("name") == "Base"), None)

    assert abs_machine is not None
    assert base_interface is not None

    # Öröklődés
    inherits_edge = next(
        (
            e
            for e in edges
            if "MainApp" in e.get("source")
            and e.get("target") == abs_machine["id"]
            and e.get("label") == "inherits"
        ),
        None,
    )
    implements_edge = next(
        (
            e
            for e in edges
            if e.get("source") == abs_machine["id"]
            and e.get("target") == base_interface["id"]
            and e.get("label") == "implements"
        ),
        None,
    )

    assert (
        inherits_edge is not None
    ), "A MainApp -> AbstractMachine inherits él hiányzik!"
    assert (
        implements_edge is not None
    ), "Az AbstractMachine -> Base implements él hiányzik!"

    process_0args_id = "class_com.cc.MainApp@method_process_0args"
    process_1args_id = "class_com.cc.MainApp@method_process_1args"

    call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_0args_id and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        call_edge is not None
    ), "A calls él hiányzik a process() metódusból a teljes elemzés után!"
    assert (
        call_edge.get("target") == process_1args_id
    ), f"A process(1) hívás rossz célpontra mutat: {call_edge.get('target')}. Elvárt: {process_1args_id}"

    # Extmodule és Extclass ellenőrzése
    ext_mod_util = next(
        (
            n
            for n in nodes
            if n.get("label") == "java.util" and n.get("type") == "extmodule"
        ),
        None,
    )
    ext_mod_concurrent = next(
        (
            n
            for n in nodes
            if n.get("label") == "java.util.concurrent" and n.get("type") == "extmodule"
        ),
        None,
    )
    ext_class_list = next(
        (n for n in nodes if n.get("label") == "List" and n.get("type") == "extclass"),
        None,
    )

    assert ext_mod_util is not None, "A java.util (implicit) extmodule hiányzik!"
    assert (
        ext_mod_concurrent is not None
    ), "A java.util.concurrent (wildcard) extmodule hiányzik!"
    assert (
        ext_class_list is not None
    ), "A java.util.List explicit import extclass hiányzik!"

    import_edge = next(
        (
            e
            for e in edges
            if e.get("source") == "module_com.cc"
            and e.get("target") == ext_class_list["id"]
            and e.get("label") == "imports"
        ),
        None,
    )
    assert import_edge is not None, "A csomag -> List extclass import él hiányzik!"

    anon_class = next(
        (n for n in nodes if n.get("type") == "class" and "AnonClass" in n.get("name")),
        None,
    )
    assert anon_class is not None, "Nem találta meg az anonim osztályt a gráfban!"

    anon_process_method = next(
        (
            n
            for n in nodes
            if n.get("type") == "method"
            and n.get("name") == "process"
            and anon_class["id"] in n.get("id")
        ),
        None,
    )
    assert (
        anon_process_method is not None
    ), "Nem találta meg az anonim osztály process() metódusát!"

    anon_call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_1args_id
            and e.get("target") == anon_process_method["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        anon_call_edge is not None
    ), "Hiba az EdgeResolver-ben: Az anon.process() hívás nem a lokális anonim osztályra lett feloldva!"
