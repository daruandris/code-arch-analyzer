import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService


@pytest.fixture(scope="module")
def cpp_project_result(get_test_data_dir):
    test_data_path = get_test_data_dir("cpp")
    service = AnalyzerService(max_workers=1)
    result_stream = service.analyze_project(test_data_path)

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    return nodes, edges


def test_analyze_standard_cpp_foo_module(cpp_parser, read_test_file):
    hpp_code = read_test_file("cpp", "foo.hpp")
    res_hpp = cpp_parser.analyze_file("foo.hpp", hpp_code)
    nodes = res_hpp["nodes"]

    base_dev = next(n for n in nodes if n["name"] == "Tech::BaseDevice")
    i_proc = next(n for n in nodes if n["name"] == "Tech::IProcessor")
    core_eng = next(n for n in nodes if n["name"] == "CoreEngine")

    assert base_dev["type"] == "abstractclass", (
        "A BaseDevice-nek abstractclass-nak kell lennie!"
    )
    assert i_proc["type"] == "interface", "Az IProcessor-nak interface-nek kell lennie!"
    assert core_eng["type"] == "class"


def test_analyze_advanced_cpp_features(cpp_parser, read_test_file):
    hpp_code = read_test_file("cpp", "advanced_features.hpp")
    res_hpp = cpp_parser.analyze_file("advanced_features.hpp", hpp_code)
    nodes = res_hpp["nodes"]

    cache_node = next(
        (n for n in nodes if n["name"] == "Architecture::SmartCache::CacheNode"), None
    )
    assert cache_node is not None, (
        "A beágyazott CacheNode osztály FQN neve hibás, vagy hiányzik!"
    )


def test_cpp_project_no_unknown_nodes(cpp_project_result):
    nodes, _ = cpp_project_result

    unknown_nodes = [n for n in nodes if n.get("type") == "unknown"]
    assert len(unknown_nodes) == 0, (
        f"Nem maradhatnak 'unknown' csúcsok a teljes elemzés után! Találtak: {[n['id'] for n in unknown_nodes]}"
    )
