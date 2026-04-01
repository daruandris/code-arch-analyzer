import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService


@pytest.fixture(scope="module")
def js_project_result(get_test_data_dir):
    test_data_path = get_test_data_dir("js")
    service = AnalyzerService(max_workers=1)
    result_stream = service.analyze_project(test_data_path)

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    return nodes, edges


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
    assert require_import is not None, (
        "Nem találta meg a require('old-school-lib') importot!"
    )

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
    assert contains_edge is not None, (
        "A 'contains' él hiányzik a Foo és a doSomething között!"
    )

    calls_edge = next(
        (e for e in edges if e[2] == "calls" and e[1] == do_something["id"]), None
    )
    assert calls_edge is not None, (
        "A 'calls' él hiányzik a doAnotherThing és a doSomething között!"
    )

    ref_edge = next(
        (e for e in edges if e[2] == "references" and "UNRESOLVED_ATTR:status" in e[1]),
        None,
    )
    assert ref_edge is not None, (
        "A 'references' él hiányzik a this.status attribútum hivatkozásnál!"
    )


def test_js_project_cross_file_inheritance(js_project_result):
    nodes, edges = js_project_result
    foo_class = next(
        (n for n in nodes if n.get("label") == "Foo" and n.get("type") == "class"), None
    )
    a_class = next(
        (n for n in nodes if n.get("label") == "A" and n.get("type") == "class"), None
    )

    assert foo_class is not None, "Nem találta meg a 'Foo' osztályt a foo.js-ből!"
    assert a_class is not None, "Nem találta meg az 'A' osztályt a main.js-ből!"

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
    assert inherits_edge is not None, (
        "Hiányzik az öröklődési (inherits) él a 'Foo' és az 'A' között!"
    )


def test_js_project_super_calls(js_project_result):
    nodes, edges = js_project_result
    hello_world_method = next(
        (
            n
            for n in nodes
            if n.get("name") == "helloWorld" and n.get("type") == "method"
        ),
        None,
    )
    foo_do_something = next(
        (
            n
            for n in nodes
            if n.get("name") == "doSomething" and n.get("type") == "method"
        ),
        None,
    )

    assert hello_world_method is not None
    assert foo_do_something is not None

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
    assert super_call_edge is not None, (
        "A super.doSomething() hívás nem lett feloldva a Foo.doSomething() metódusra!"
    )


def test_js_project_test_js_specifics(js_project_result):
    nodes, _ = js_project_result
    arrow_func = next(
        (
            n
            for n in nodes
            if n.get("label") == "arrowFunc" and n.get("type") == "function"
        ),
        None,
    )
    ext_module = next(
        (
            n
            for n in nodes
            if n.get("label") == "some-external-lib" and n.get("type") == "extmodule"
        ),
        None,
    )

    assert arrow_func is not None, "Nem találta meg az 'arrowFunc' nyílfüggvényt!"
    assert ext_module is not None, (
        "A 'some-external-lib' nem jött létre külső modulként (extmodule)!"
    )
