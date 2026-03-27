def test_analyze_tsx_file(tsx_parser, read_test_file):
    code = read_test_file("tsx", "App.tsx")

    result = tsx_parser.analyze_file("App.tsx", code)

    assert result is not None, "A TSX parser elhasalt a fájlon!"
    nodes = result["nodes"]
    edges = result["edges"]

    app_func = next(
        (n for n in nodes if n.get("name") == "App" and n.get("type") == "function"),
        None,
    )
    assert app_func is not None, "Nem találta meg az 'App' függvényt a TSX-ben!"

    react_import = next(
        (
            n
            for n in nodes
            if n.get("type") == "import" and n.get("import_source") == "react"
        ),
        None,
    )
    assert react_import is not None, "Nem találta meg a 'react' importot!"

    make_sound_call = next(
        (e for e in edges if e[2] == "calls" and "UNRESOLVED_METHOD:makeSound" in e[1]),
        None,
    )
    assert (
        make_sound_call is not None
    ), "Nem találta meg a 'makeSound' hívást a TSX fájlban!"
