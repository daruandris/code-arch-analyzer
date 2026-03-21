import os
from code_arch_analyzer.model.parsers.js_parser import JSParser


def test_analyze_jsx_file():
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "jsx", "App.jsx")

    with open(file_path, "r", encoding="utf-8") as f:
        code = f.read()

    parser = JSParser()
    result = parser.analyze_file("App.jsx", code)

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
