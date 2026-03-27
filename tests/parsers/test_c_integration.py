def test_analyze_c_header_structs(c_parser, read_test_file):
    # A read_test_file automatikusan a tests/test_data/c/math_utils.h-t olvassa
    code = read_test_file("c", "math_utils.h")
    result = c_parser.analyze_file("math_utils.h", code)
    nodes = result["nodes"]

    point_struct = next(
        n for n in nodes if n["name"] == "Point" and n["type"] == "class"
    )
    assert point_struct is not None


def test_analyze_c_main_calls(c_parser, read_test_file):
    code = read_test_file("c", "app_main.c")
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
