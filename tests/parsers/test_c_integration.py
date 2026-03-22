import os
import pytest
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser

# --- Segédfüggvények ---


def get_test_file_content(filename):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "c", filename)
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def c_parser():
    return CPPParser()


# --- Integrációs Tesztek ---


def test_analyze_c_header_structs(c_parser):
    code = get_test_file_content("math_utils.h")
    result = c_parser.analyze_file("math_utils.h", code)
    nodes, edges = result["nodes"], result["edges"]

    point_struct = next(
        n for n in nodes if n["name"] == "Point" and n["type"] == "class"
    )
    assert point_struct is not None

    x_attr = next(n for n in nodes if n["name"] == "x" and n["type"] == "attribute")
    y_attr = next(n for n in nodes if n["name"] == "y" and n["type"] == "attribute")

    assert (point_struct["id"], x_attr["id"], "contains") in edges
    assert (point_struct["id"], y_attr["id"], "contains") in edges


def test_analyze_c_implementation_references(c_parser):
    code = get_test_file_content("math_utils.c")
    result = c_parser.analyze_file("math_utils.c", code)
    nodes, edges = result["nodes"], result["edges"]
    reset_func = next(
        n for n in nodes if n["name"] == "reset_point" and n["type"] == "function"
    )

    field_ref = next(
        (
            e
            for e in edges
            if e[0] == reset_func["id"] and "x" in e[1] and e[2] == "references"
        ),
        None,
    )
    assert field_ref is not None, "A p->x hivatkozás nem jött létre!"

    assert any("UNRESOLVED_FUNC:sqrt" in e[1] for e in edges if e[2] == "calls")


def test_analyze_c_main_globals_and_calls(c_parser):
    code = get_test_file_content("app_main.c")
    result = c_parser.analyze_file("app_main.c", code)
    nodes, edges = result["nodes"], result["edges"]

    call_count = next(
        n for n in nodes if n["name"] == "call_count" and n["type"] == "attribute"
    )
    log_func = next(
        n for n in nodes if n["name"] == "log_operation" and n["type"] == "function"
    )

    assert (log_func["id"], call_count["id"], "references") in edges

    stdio_import = next(
        n for n in nodes if n["type"] == "import" and "stdio.h" in n["name"]
    )
    assert stdio_import is not None

    main_func = next(n for n in nodes if n["name"] == "main")
    calc_call = next(
        (
            e
            for e in edges
            if e[0] == main_func["id"]
            and "calculate_distance" in e[1]
            and e[2] == "calls"
        ),
        None,
    )
    assert calc_call is not None
