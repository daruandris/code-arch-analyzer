from code_arch_analyzer.model.analyzer_service import AnalyzerService


def test_analyze_foo_js_integration(js_parser, read_test_file):
    code = read_test_file("js", "foo.js")
    rel_path = "foo.js"

    result = js_parser.analyze_file(rel_path, code)

    assert result is not None
    nodes = result["nodes"]
    edges = result["edges"]

    # --- CSOMÓPONTOK (Nodes) ELLENŐRZÉSE ---
    assert len(nodes) > 0, "A parser nem talált csomópontokat!"
    foo_class = next(
        (n for n in nodes if n.get("name") == "Foo" and n.get("type") == "class"), None
    )
    assert foo_class is not None, "Nem találta meg a 'Foo' osztályt!"
    assert foo_class["is_exported"] is True

    do_something = next(
        (
            n
            for n in nodes
            if n.get("name") == "doSomething" and n.get("type") == "method"
        ),
        None,
    )
    assert do_something is not None, "Nem találta meg a 'doSomething' metódust!"

    status_attr = next(
        (
            n
            for n in nodes
            if n.get("name") == "status" and n.get("type") == "attribute"
        ),
        None,
    )
    assert status_attr is not None, "Nem találta meg a 'status' attribútumot!"

    require_import = next(
        (
            n
            for n in nodes
            if n.get("type") == "import" and n.get("import_source") == "old-school-lib"
        ),
        None,
    )
    assert (
        require_import is not None
    ), "Nem találta meg a require('old-school-lib') importot!"

    # --- ÉLEK (Edges) ELLENŐRZÉSE ---
    assert len(edges) > 0, "A parser nem talált éleket!"
    contains_edge = next(
        (
            e
            for e in edges
            if e[0] == foo_class["id"]
            and e[1] == do_something["id"]
            and e[2] == "contains"
        ),
        None,
    )
    assert (
        contains_edge is not None
    ), "A 'contains' él hiányzik a Foo és a doSomething között!"

    calls_edge = next(
        (e for e in edges if e[2] == "calls" and e[1] == do_something["id"]), None
    )
    assert (
        calls_edge is not None
    ), "A 'calls' él hiányzik a doAnotherThing és a doSomething között!"

    ref_edge = next(
        (e for e in edges if e[2] == "references" and "UNRESOLVED_ATTR:status" in e[1]),
        None,
    )
    assert (
        ref_edge is not None
    ), "A 'references' él hiányzik a this.status attribútum hivatkozásnál!"


def test_analyze_project_integration(get_test_data_dir):
    test_data_path = get_test_data_dir("js")

    service = AnalyzerService()
    result = service.analyze_project(test_data_path)

    assert result is not None
    assert "elements" in result, "A végső gráfból hiányzik az 'elements' kulcs!"
    elements = result["elements"]

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]

    assert len(nodes) > 0
    assert len(edges) > 0

    # --- FÁJLOKON ÁTÍVELŐ KAPCSOLATOK ELLENŐRZÉSE ---
    foo_class = next(
        (n for n in nodes if n.get("label") == "Foo" and n.get("type") == "class"), None
    )
    a_class = next(
        (n for n in nodes if n.get("label") == "A" and n.get("type") == "class"), None
    )

    assert foo_class is not None, "Nem találta meg a 'Foo' osztályt a foo.js-ből!"
    assert a_class is not None, "Nem találta meg az 'A' osztályt a main.js-ből!"

    main_module_id = a_class["id"].split("@")[0]

    inherits_edge = next(
        (
            e
            for e in edges
            if e.get("source") == a_class["id"]
            and e.get("target") == foo_class["id"]
            and e.get("label") == "inherits"
        ),
        None,
    )
    assert (
        inherits_edge is not None
    ), "Hiányzik az öröklődési (inherits) él a 'Foo' és az 'A' között!"

    import_edge = next(
        (
            e
            for e in edges
            if e.get("source") == main_module_id
            and e.get("target") == foo_class["id"]
            and e.get("label") == "imports"
        ),
        None,
    )
    assert (
        import_edge is not None
    ), f"Hiányzik az imports él a '{main_module_id}' és a Foo osztály között!"

    hello_world_method = next(
        (
            n
            for n in nodes
            if n.get("name") == "helloWorld" and n.get("type") == "method"
        ),
        None,
    )
    assert hello_world_method is not None, "Nem találta meg a 'helloWorld' metódust!"

    contains_hw_edge = next(
        (
            e
            for e in edges
            if e.get("source") == a_class["id"]
            and e.get("target") == hello_world_method["id"]
            and e.get("label") == "contains"
        ),
        None,
    )
    assert (
        contains_hw_edge is not None
    ), "Az 'A' osztály nem tartalmazza a 'helloWorld' metódust (hiányzó contains él)!"

    foo_do_something = next(
        (
            n
            for n in nodes
            if n.get("name") == "doSomething" and n.get("type") == "method"
        ),
        None,
    )
    assert (
        foo_do_something is not None
    ), "Nem találta meg a 'doSomething' metódust a 'Foo' osztályban!"

    contains_ds_edge = next(
        (
            e
            for e in edges
            if e.get("source") == foo_class["id"]
            and e.get("target") == foo_do_something["id"]
            and e.get("label") == "contains"
        ),
        None,
    )
    assert (
        contains_ds_edge is not None
    ), "A 'Foo' osztály nem tartalmazza a 'doSomething' metódust (hiányzó contains él)!"

    super_call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == hello_world_method["id"]
            and e.get("target") == foo_do_something["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        super_call_edge is not None
    ), "Hiba az EdgeResolver-ben: A super.doSomething() hívás nem lett feloldva a Foo.doSomething() metódusra!"

    # --- TEST.JS SPECIFIKUS ELLENŐRZÉSEK ---
    vehicle_class = next(
        (n for n in nodes if n.get("label") == "Vehicle" and n.get("type") == "class"),
        None,
    )
    assert (
        vehicle_class is not None
    ), "Nem találta meg a 'Vehicle' osztályt a test.js-ből!"

    vehicle_inherits_edge = next(
        (
            e
            for e in edges
            if e.get("source") == vehicle_class["id"]
            and e.get("target") == foo_class["id"]
            and e.get("label") == "inherits"
        ),
        None,
    )
    assert (
        vehicle_inherits_edge is not None
    ), "Hiányzik az öröklődési (inherits) él a 'Foo' és a 'Vehicle' között!"

    arrow_func = next(
        (
            n
            for n in nodes
            if n.get("label") == "arrowFunc" and n.get("type") == "function"
        ),
        None,
    )
    expr_func = next(
        (
            n
            for n in nodes
            if n.get("label") == "expressionFunc" and n.get("type") == "function"
        ),
        None,
    )

    assert arrow_func is not None, "Nem találta meg az 'arrowFunc' nyílfüggvényt!"
    assert (
        expr_func is not None
    ), "Nem találta meg az 'expressionFunc' függvénykifejezést!"

    ext_module = next(
        (
            n
            for n in nodes
            if n.get("label") == "some-external-lib" and n.get("type") == "extmodule"
        ),
        None,
    )
    assert (
        ext_module is not None
    ), "A 'some-external-lib' nem jött létre külső modulként (extmodule)!"

    req_module = next(
        (
            n
            for n in nodes
            if n.get("label") == "runtime-loaded-lib" and n.get("type") == "extmodule"
        ),
        None,
    )
    assert (
        req_module is not None
    ), "A 'runtime-loaded-lib' nem jött létre külső modulként (extmodule)!"

    test_module_id = vehicle_class["id"].split("@")[0]

    call_arrow = next(
        (
            e
            for e in edges
            if e.get("source") == test_module_id
            and e.get("target") == arrow_func["id"]
            and e.get("label") == "calls"
        ),
        None,
    )
    assert (
        call_arrow is not None
    ), "Hiányzik a globális 'calls' él a test.js és az arrowFunc között!"
