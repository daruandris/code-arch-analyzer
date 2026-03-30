from code_arch_analyzer.model.graph_builder import GraphBuilder


def test_analyze_c_header_structs(c_parser, read_test_file):
    # A read_test_file automatikusan a tests/test_data/c/math_utils.h-t olvassa
    code = read_test_file("c", "math_utils.h")
    result = c_parser.analyze_file("math_utils.h", code)
    nodes = result["nodes"]

    point_struct = next(
        (n for n in nodes if n["name"] == "Point" and n["type"] == "class"), None
    )
    assert (
        point_struct is not None
    ), "A Point struktúrának szerepelnie kell a math_utils.h-ban."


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

    point_in_main = next(
        (n for n in nodes if n["name"] == "Point" and n["type"] == "class"), None
    )
    assert (
        point_in_main is None
    ), "Az app_main.c nem deklarálhatja a Point osztályt, csak példányosítja!"


def test_c_post_process_no_unknown_nodes(c_parser, read_test_file):
    gb = GraphBuilder()

    files = ["app_main.c", "math_utils.c", "math_utils.h"]
    for file_name in files:
        code = read_test_file("c", file_name)
        result = c_parser.analyze_file(file_name, code)

        for n in result["nodes"]:
            gb.add_node(n["id"], n["type"], **n)
        for src, trg, label in result["edges"]:
            gb.add_edge(src, trg, label)

    c_parser.post_process(gb)

    final_nodes = gb.get_nodes()
    unknown_nodes = [n for n in final_nodes if n["type"] == "unknown"]

    assert (
        len(unknown_nodes) == 0
    ), f"Nem maradhatnak 'unknown' csúcsok a post_process után! Találtak: {unknown_nodes}"
