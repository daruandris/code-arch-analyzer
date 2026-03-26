import os
import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService
from code_arch_analyzer.model.parsers.java_parser import JAVAParser


def get_test_file_content(filename):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "java", "com", "example", filename)
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def java_parser():
    return JAVAParser()


def test_analyze_java_single_file(java_parser):
    code = get_test_file_content("MainApp.java")
    result = java_parser.analyze_file("com/example/MainApp.java", code)

    assert result is not None, "A Java parser elhasalt a MainApp.java fájlon!"
    nodes, edges = result["nodes"], result["edges"]

    # 1. Modul ellenőrzése
    module = next((n for n in nodes if n["type"] == "module"), None)
    assert module is not None
    assert (
        module["id"] == "module_com.example"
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
    assert record_node is not None, "Nem ismerte fel a record-ot osztályként!"
    assert enum_node is not None, "Nem ismerte fel az enum-ot osztályként!"

    # 3. Metódusok, Konstruktorok, Lambdák, Statikus blokkok
    constructor = next(
        (
            n
            for n in nodes
            if n.get("name") == "<init>(String)" and n.get("type") == "method"
        ),
        None,
    )
    clinit = next(
        (n for n in nodes if n.get("name") == "<clinit>" and n.get("type") == "method"),
        None,
    )
    lambda_node = next(
        (n for n in nodes if n.get("label") == "lambda" and n.get("type") == "method"),
        None,
    )
    anon_class = next(
        (
            n
            for n in nodes
            if n.get("label") == "AnonClass" and n.get("type") == "class"
        ),
        None,
    )

    assert constructor is not None, "Nem ismerte fel a konstruktort (<init>)!"
    assert clinit is not None, "Nem ismerte fel a statikus blokkot (<clinit>)!"
    assert lambda_node is not None, "Nem ismerte fel a lambdát!"
    assert anon_class is not None, "Nem ismerte fel az anonim belső osztályt!"

    # 4. Attribútumok és hivatkozások (References)
    attr_count = next(
        (
            n
            for n in nodes
            if n.get("name") == "instanceCount" and n.get("type") == "attribute"
        ),
        None,
    )
    assert attr_count is not None, "Nem találta meg az instanceCount attribútumot!"

    ref_edges = [e for e in edges if e[2] == "references"]
    assert any(
        e[1] == attr_count["id"] for e in ref_edges
    ), "Hiányzik az instanceCount-ra mutató references él!"
    assert any(
        "UNRESOLVED_ATTR:machineId" in e[1] for e in ref_edges
    ), "Hiányzik az ősosztályból jövő machineId hivatkozás!"

    # 5. Hívások (Calls)
    call_edges = [e for e in edges if e[2] == "calls"]
    assert any(
        "UNRESOLVED_METHOD:process" in e[1] for e in call_edges
    ), "Hiányzik a this.process(1) hívás!"
    assert any(
        "UNRESOLVED_METHOD:run:r" in e[1] for e in call_edges
    ), "Hiányzik az r.run() hívás!"


def test_analyze_java_project_integration():
    base_dir = os.path.dirname(os.path.dirname(__file__))
    test_data_path = os.path.join(base_dir, "test_data", "java")

    service = AnalyzerService()
    result = service.analyze_project(test_data_path)

    assert result is not None
    assert "elements" in result
    elements = result["elements"]

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]

    main_app = next((n for n in nodes if n.get("label") == "MainApp"), None)
    base_interface = next(
        (n for n in nodes if n.get("label") == "Base" and n.get("type") == "interface"),
        None,
    )
    abs_machine = next(
        (
            n
            for n in nodes
            if n.get("label") == "AbstractMachine" and n.get("type") == "abstractclass"
        ),
        None,
    )

    assert main_app is not None
    assert base_interface is not None
    assert abs_machine is not None

    # Öröklődési lánc ellenőrzése fájlokon átívelően
    inherits_edge = next(
        (
            e
            for e in edges
            if e.get("source") == main_app["id"]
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

    assert ext_mod_concurrent is not None, "A wildcard importból nem lett extmodule!"
    assert ext_mod_util is not None, "Az explicit importból nem lett extmodule!"
    assert (
        ext_class_list is not None
    ), "Az explicit import osztályából nem lett extclass!"
