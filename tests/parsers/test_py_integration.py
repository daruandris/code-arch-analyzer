from code_arch_analyzer.model.analyzer_service import AnalyzerService


def test_analyze_main_app_single_file(py_parser, read_test_file):
    code = read_test_file("py", "main_app.py")
    result = py_parser.analyze_file("main_app.py", code)

    assert result is not None, "A parser elhasalt a main_app.py fájlon!"
    nodes, edges = result["nodes"], result["edges"]

    smart_engine = next(
        (
            n
            for n in nodes
            if n.get("name") == "SmartEngine" and n.get("type") == "class"
        ),
        None,
    )
    assert smart_engine is not None, "Nem találta meg a 'SmartEngine' osztályt!"

    global_init = next(
        (
            n
            for n in nodes
            if n.get("name") == "global_init" and n.get("type") == "function"
        ),
        None,
    )
    assert global_init is not None, "Nem találta meg a 'global_init' függvényt!"

    power_status = next(
        (
            n
            for n in nodes
            if n.get("name") == "power_status" and n.get("type") == "attribute"
        ),
        None,
    )
    assert (
        power_status is not None
    ), "Nem találta meg a 'power_status' példányváltozót (attribútumot)!"

    ref_edge = next(
        (e for e in edges if e[2] == "references" and "power_status" in e[1]), None
    )
    assert (
        ref_edge is not None
    ), "A 'references' él hiányzik a self.power_status módosításánál!"

    contains_power_status = next(
        (
            e
            for e in edges
            if e[0] == smart_engine["id"]
            and e[1] == power_status["id"]
            and e[2] == "contains"
        ),
        None,
    )
    assert (
        contains_power_status is not None
    ), "Hiba a struktúrában: a 'power_status' attribútum nem a SmartEngine osztály contains éle alá került!"


def test_analyze_py_project_integration(get_test_data_dir):
    test_data_path = get_test_data_dir("py")

    service = AnalyzerService()
    result_stream = service.analyze_project(test_data_path)
    assert result_stream is not None

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    assert len(nodes) > 0
    assert len(edges) > 0

    i_processor = next(
        (
            n
            for n in nodes
            if n.get("label") == "IProcessor" and n.get("type") == "interface"
        ),
        None,
    )
    base_device = next(
        (
            n
            for n in nodes
            if n.get("label") == "BaseDevice" and n.get("type") == "abstractclass"
        ),
        None,
    )
    smart_engine = next(
        (
            n
            for n in nodes
            if n.get("label") == "SmartEngine" and n.get("type") == "class"
        ),
        None,
    )
    track_exec = next(
        (
            n
            for n in nodes
            if n.get("label") == "track_execution" and n.get("type") == "function"
        ),
        None,
    )
    global_init = next((n for n in nodes if n.get("label") == "global_init"), None)

    process_candidates = [
        n for n in nodes if n.get("label") == "process" and n.get("type") == "method"
    ]
    process_method = next(
        (
            n
            for n in process_candidates
            if any(
                e.get("source") == smart_engine["id"]
                and e.get("target") == n["id"]
                and e.get("label") == "contains"
                for e in edges
            )
        ),
        None,
    )

    assert (
        i_processor is not None
    ), "Nem ismeri fel a Protocol alapú interfészt (IProcessor)!"
    assert (
        base_device is not None
    ), "Nem ismeri fel az ABC alapú absztrakt osztályt (BaseDevice)!"
    assert smart_engine is not None, "Nem ismeri fel a SmartEngine osztályt!"
    assert track_exec is not None, "Nem találta meg a dekorátor függvényt!"
    assert (
        process_method is not None
    ), "Nem találta meg a 'process' metódust a SmartEngine-ben!"

    inherits_edge = next(
        (
            e
            for e in edges
            if e.get("source") == smart_engine["id"]
            and e.get("target") == base_device["id"]
            and e.get("label") == "inherits"
        ),
        None,
    )
    assert (
        inherits_edge is not None
    ), "Hiányzik az öröklődési él a SmartEngine és a BaseDevice között!"

    implements_edge = next(
        (
            e
            for e in edges
            if e.get("source") == smart_engine["id"]
            and e.get("target") == i_processor["id"]
            and e.get("label") in ("implements", "inherits")
        ),
        None,
    )
    assert (
        implements_edge is not None
    ), "Hiányzik a megvalósítási él a SmartEngine és az IProcessor között!"

    dec_call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_method["id"]
            and e.get("target") == track_exec["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        dec_call_edge is not None
    ), "Hiányzik a 'calls' él a process metódus és a @track_execution dekorátor között!"

    global_call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_method["id"]
            and e.get("target") == global_init["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        global_call_edge is not None
    ), "Hiányzik a 'calls' él a process() és a global_init() között!"

    diagnostic_method = next(
        (
            n
            for n in nodes
            if n.get("name") == "diagnostic" and n.get("type") == "method"
        ),
        None,
    )
    assert (
        diagnostic_method is not None
    ), "Nem találta meg a 'diagnostic' metódust az ősosztályban!"

    diagnostic_call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_method["id"]
            and e.get("target") == diagnostic_method["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        diagnostic_call_edge is not None
    ), "Hiba az EdgeResolver-ben: A self.diagnostic() hívás nem lett feloldva az ősosztály metódusára!"
