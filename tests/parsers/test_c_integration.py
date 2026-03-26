import os
import pytest
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser


def get_test_file_content(filename):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "c", filename)
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def c_parser():
    return CPPParser()


def test_analyze_c_header_structs(c_parser):
    code = get_test_file_content("math_utils.h")
    result = c_parser.analyze_file("math_utils.h", code)
    nodes = result["nodes"]

    point_struct = next(
        n for n in nodes if n["name"] == "Point" and n["type"] == "class"
    )
    assert point_struct is not None


def test_analyze_c_main_calls(c_parser):
    code = get_test_file_content("app_main.c")
    result = c_parser.analyze_file("app_main.c", code)
    nodes, edges = result["nodes"], result["edges"]

    main_func = next(
        (n for n in nodes if n["name"] == "main" and n["type"] == "function"), None
    )
    log_func = next(
        (n for n in nodes if n["name"] == "log_operation" and n["type"] == "function"),
        None,
    )

    assert main_func is not None, "A main függvény nem található a csomópontok között."
    assert (
        log_func is not None
    ), "A log_operation függvény nem található a csomópontok között."

    assert (
        main_func["id"],
        log_func["id"],
        "calls",
    ) in edges, "A main -> log_operation hívási él (calls) hiányzik."
