def test_analyze_jsx_file(js_parser, read_test_file):
    code = read_test_file("jsx", "App.jsx")

    result = js_parser.analyze_file("App.jsx", code)

    assert result is not None, "A parser elhasalt a JSX fájlon!"
    nodes = result["nodes"]
    edges = result["edges"]

    app_func = next(
        (n for n in nodes if n.get("name") == "App" and n.get("type") == "function"),
        None,
    )
    assert app_func is not None, "Nem találta meg az 'App' függvényt a JSX-ben!"

    handle_click = next(
        (
            n
            for n in nodes
            if n.get("name") == "handleClick" and n.get("type") == "function"
        ),
        None,
    )
    assert handle_click is not None, "Nem találta meg a 'handleClick' nyílfüggvényt!"

    react_import = next(
        (
            n
            for n in nodes
            if n.get("type") == "import" and n.get("import_source") == "react"
        ),
        None,
    )
    assert react_import is not None, "Nem találta meg a 'react' importot!"

    legacy_call = next(
        (e for e in edges if e[2] == "calls" and "UNRESOLVED_FUNC:legacyFunc" in e[1]),
        None,
    )
    assert (
        legacy_call is not None
    ), "Nem találta meg a 'legacyFunc' hívást a JSX fájlban!"
