import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService


@pytest.fixture(scope="module")
def cs_project_result(get_test_data_dir):
    test_data_path = get_test_data_dir("cs")
    service = AnalyzerService(max_workers=1)
    result_stream = service.analyze_project(test_data_path)

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    return nodes, edges


def test_analyze_cs_models_file(cs_parser, read_test_file):
    code = read_test_file("cs", "Models.cs")
    result = cs_parser.analyze_file("Models.cs", code)
    assert result is not None, "A parser elhasalt a Models.cs fájlon!"

    nodes = result["nodes"]
    target_module_id = "module_MyCompany.Models"
    module = next((n for n in nodes if n["id"] == target_module_id), None)

    assert module is not None
    assert module["id"] == "module_MyCompany.Models", (
        "A file-scoped névteret nem jól ismerte fel!"
    )


def test_analyze_cs_processor_file(cs_parser, read_test_file):
    code = read_test_file("cs", "Processor.cs")
    result = cs_parser.analyze_file("Processor.cs", code)
    nodes = result["nodes"]

    data_proc = next(
        (
            n
            for n in nodes
            if n.get("name") == "DataProcessor" and n.get("type") == "class"
        ),
        None,
    )
    base_proc = next(
        (
            n
            for n in nodes
            if n.get("name") == "BaseProcessor" and n.get("type") == "abstractclass"
        ),
        None,
    )

    assert data_proc is not None, "Nem találta meg a DataProcessor osztályt!"
    assert base_proc is not None, "Nem találta meg a BaseProcessor absztrakt osztályt!"


def test_cs_project_inheritance_and_implements(cs_project_result):
    _, edges = cs_project_result

    inherits_edge = next(
        (
            e
            for e in edges
            if "DataProcessor" in e.get("source")
            and "BaseProcessor" in e.get("target")
            and e.get("label") == "inherits"
        ),
        None,
    )
    implements_edge = next(
        (
            e
            for e in edges
            if "DataProcessor" in e.get("source")
            and "IEntity" in e.get("target")
            and e.get("label") == "implements"
        ),
        None,
    )

    assert inherits_edge is not None, (
        "Hiányzik az inherits él a DataProcessor -> BaseProcessor között!"
    )
    assert implements_edge is not None, (
        "Hiányzik az implements él a DataProcessor -> IEntity között!"
    )


def test_cs_project_cross_file_using(cs_project_result):
    _, edges = cs_project_result

    using_edge = next(
        (
            e
            for e in edges
            if "module_MyCompany.Services" in e.get("source")
            and "module_MyCompany.Models" in e.get("target")
            and e.get("label") == "imports"
        ),
        None,
    )
    assert using_edge is not None, (
        "Hiányzik a fájlokon átívelő imports él a névterek között (using MyCompany.Models)!"
    )


def test_cs_project_method_calls(cs_project_result):
    _, edges = cs_project_result

    process_0args_id = "class_MyCompany.Services.DataProcessor@method_Process_0args"
    process_1args_id = "class_MyCompany.Services.DataProcessor@method_Process_1args"

    call_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_0args_id and e.get("label") == "calls"
        ),
        None,
    )

    assert call_edge is not None, (
        "A calls él hiányzik a Process() metódusból a teljes elemzés után!"
    )
    assert call_edge.get("target") == process_1args_id, (
        f"A Process(1) hívás rossz célpontra mutat: {call_edge.get('target')}. Elvárt: {process_1args_id}"
    )


def test_cs_project_property_references(cs_project_result):
    _, edges = cs_project_result

    process_0args_id = "class_MyCompany.Services.DataProcessor@method_Process_0args"
    attr_id = "class_MyCompany.Services.DataProcessor@attribute_Id"

    ref_edge = next(
        (
            e
            for e in edges
            if e.get("source") == process_0args_id and e.get("label") == "references"
        ),
        None,
    )

    assert ref_edge is not None, (
        "A references él hiányzik a propertyhez a teljes elemzés után!"
    )
    assert ref_edge.get("target") == attr_id, (
        "Az attribútum hivatkozás nem a DataProcessor Id property-jére mutat!"
    )


def test_cs_namespace_deduplication_and_empty_files(cs_project_result):
    nodes, edges = cs_project_result

    fantom_modules = [n for n in nodes if n["id"] in ("module_root", "module_Global")]
    assert len(fantom_modules) == 0, (
        "Létrejött egy fantom root/Global modul az üres fájl miatt!"
    )

    models_modules = [n for n in nodes if n["id"] == "module_MyCompany.Models"]
    assert len(models_modules) == 1, (
        f"Duplikáció a gráfban! {len(models_modules)} darab MyCompany.Models modul jött létre 1 helyett."
    )

    contains_edges = [
        e
        for e in edges
        if e["label"] == "contains" and e["source"] == "module_MyCompany.Models"
    ]
    contained_targets = [e["target"] for e in contains_edges]

    assert "class_MyCompany.Models.IEntity" in contained_targets, (
        "A Models.cs IEntity osztálya elveszett!"
    )
    assert "class_MyCompany.Models.ExtraModel" in contained_targets, (
        "Az Extra.cs ExtraModel osztálya elveszett!"
    )
