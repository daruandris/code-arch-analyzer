import os
import pytest
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser

# --- Segédfüggvények a pontosabb kereséshez ---


def get_test_file_content(filename):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "cpp", filename)
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def parser():
    return CPPParser()


# --- Integrációs Tesztek ---


def test_analyze_standard_cpp_foo_module(parser):
    hpp_code = get_test_file_content("foo.hpp")
    res_hpp = parser.analyze_file("foo.hpp", hpp_code)
    nodes, edges = res_hpp["nodes"], res_hpp["edges"]

    base_dev = next(n for n in nodes if n["name"] == "BaseDevice")
    core_eng = next(n for n in nodes if n["name"] == "CoreEngine")
    assert base_dev["type"] == "class"

    power_attr = next(n for n in nodes if n["name"] == "powerStatus")
    assert (base_dev["id"], power_attr["id"], "contains") in edges

    assert any(e[0] == core_eng["id"] and e[2] == "inherits" for e in edges)

    cpp_code = get_test_file_content("foo.cpp")
    res_cpp = parser.analyze_file("foo.cpp", cpp_code)
    c_nodes, c_edges = res_cpp["nodes"], res_cpp["edges"]

    turn_on = next(n for n in c_nodes if "class_BaseDevice@method_turnOn" in n["id"])
    assert turn_on is not None

    assert any("powerStatus" in e[1] and e[2] == "references" for e in c_edges)

    proc_id = next(n["id"] for n in c_nodes if "method_process" in n["id"])
    diag_id = next(n["id"] for n in c_nodes if "method_diagnostic" in n["id"])
    assert (proc_id, diag_id, "calls") in c_edges


def test_analyze_advanced_cpp_features(parser):
    hpp_code = get_test_file_content("advanced_features.hpp")
    res_hpp = parser.analyze_file("advanced_features.hpp", hpp_code)
    nodes, edges = res_hpp["nodes"], res_hpp["edges"]
    smart_cache = next(n for n in nodes if n["name"] == "SmartCache")
    inheritance_edges = [
        e for e in edges if e[0] == smart_cache["id"] and e[2] == "inherits"
    ]
    assert len(inheritance_edges) >= 3, "A többszörös öröklődési élek hiányoznak!"

    cache_node = next(n for n in nodes if n["name"] == "CacheNode")
    assert (
        smart_cache["id"],
        cache_node["id"],
        "contains",
    ) in edges, "Beágyazott osztály hiányzik!"

    cpp_code = get_test_file_content("advanced_features.cpp")
    res_cpp = parser.analyze_file("advanced_features.cpp", cpp_code)


def test_global_to_class_interaction(parser):
    cpp_code = get_test_file_content("foo.cpp")
    res_cpp = parser.analyze_file("foo.cpp", cpp_code)
    nodes, edges = res_cpp["nodes"], res_cpp["edges"]

    shutdown_func = next(
        n for n in nodes if n["name"] == "globalShutdown" and n["type"] == "function"
    )

    assert any(
        e[0] == shutdown_func["id"] and "process" in e[1] and e[2] == "calls"
        for e in edges
    )
