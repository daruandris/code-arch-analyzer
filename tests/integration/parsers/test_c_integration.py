import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService


@pytest.fixture(scope="module")
def c_project_result(get_test_data_dir):
    test_data_path = get_test_data_dir("c")
    service = AnalyzerService(max_workers=1)
    result_stream = service.analyze_project(test_data_path)

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    return nodes, edges


def test_analyze_c_header_structs(c_parser, read_test_file):
    code = read_test_file("c", "math_utils.h")
    result = c_parser.analyze_file("math_utils.h", code)
    nodes = result["nodes"]

    point_struct = next(
        (n for n in nodes if n["name"] == "Point" and n["type"] == "class"), None
    )
    assert point_struct is not None, (
        "A Point struktúrának szerepelnie kell a math_utils.h-ban."
    )


def test_analyze_c_main_calls(c_parser, read_test_file):
    code = read_test_file("c", "app_main.c")
    result = c_parser.analyze_file("app_main.c", code)
    nodes = result["nodes"]

    main_func = next(
        (n for n in nodes if n["name"] == "main" and n["type"] == "function"), None
    )
    log_func = next(
        (n for n in nodes if n["name"] == "log_operation" and n["type"] == "function"),
        None,
    )

    assert main_func is not None, "A main függvény nem található a csomópontok között."
    assert log_func is not None, (
        "A log_operation függvény nem található a csomópontok között."
    )

    point_in_main = next(
        (n for n in nodes if n["name"] == "Point" and n["type"] == "class"), None
    )
    assert point_in_main is None, (
        "Az app_main.c nem deklarálhatja a Point osztályt, csak példányosítja!"
    )


def test_c_project_no_unknown_nodes(c_project_result):
    nodes, _ = c_project_result

    unknown_nodes = [n for n in nodes if n.get("type") == "unknown"]
    assert len(unknown_nodes) == 0, (
        f"Nem maradhatnak 'unknown' csúcsok a teljes elemzés után! Találtak: {unknown_nodes}"
    )
