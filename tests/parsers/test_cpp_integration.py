import os
import pytest
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser


def get_test_file_content(filename):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    file_path = os.path.join(base_dir, "test_data", "cpp", filename)
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def parser():
    return CPPParser()


def test_analyze_standard_cpp_foo_module(parser):
    hpp_code = get_test_file_content("foo.hpp")
    res_hpp = parser.analyze_file("foo.hpp", hpp_code)
    nodes, edges = res_hpp["nodes"], res_hpp["edges"]

    base_dev = next(n for n in nodes if n["name"] == "Tech::BaseDevice")
    i_proc = next(n for n in nodes if n["name"] == "Tech::IProcessor")
    core_eng = next(n for n in nodes if n["name"] == "CoreEngine")

    assert (
        base_dev["type"] == "abstractclass"
    ), "A BaseDevice-nek abstractclass-nak kell lennie!"
    assert i_proc["type"] == "interface", "Az IProcessor-nak interface-nek kell lennie!"
    assert core_eng["type"] == "class"
    assert any(
        e[0] == core_eng["id"] and e[1] == i_proc["id"] and e[2] == "implements"
        for e in edges
    ), "Az IProcessor-t implementálni kell, nem örökölni!"

    cpp_code = get_test_file_content("foo.cpp")
    res_cpp = parser.analyze_file("foo.cpp", cpp_code)
    c_nodes, c_edges = res_cpp["nodes"], res_cpp["edges"]

    process_id = next(
        n["id"] for n in c_nodes if "class_CoreEngine@method_process" in n["id"]
    )
    history_attr_id = "class_CoreEngine@attribute_history"

    ref_edge = next(
        (e for e in c_edges if e[0] == process_id and e[2] == "references"), None
    )
    assert ref_edge is not None
    assert (
        ref_edge[1] == history_attr_id
    ), "A history referenciának pontosan a CoreEngine attribútumára kell mutatnia!"


def test_analyze_advanced_cpp_features(parser):
    hpp_code = get_test_file_content("advanced_features.hpp")
    res_hpp = parser.analyze_file("advanced_features.hpp", hpp_code)
    nodes, edges = res_hpp["nodes"], res_hpp["edges"]

    smart_cache = next(n for n in nodes if n["name"] == "Architecture::SmartCache")
    repo = next(n for n in nodes if n["name"] == "Architecture::Storage::Repository")

    inheritance_edges = [
        e
        for e in edges
        if e[0] == smart_cache["id"] and e[2] in ("inherits", "implements")
    ]
    assert len(inheritance_edges) >= 3, "A többszörös öröklődési élek hiányoznak!"

    assert any(e[1] == repo["id"] and e[2] == "inherits" for e in inheritance_edges)
    assert any("ILogger" in e[1] and e[2] == "implements" for e in inheritance_edges)
    assert any("IDeletable" in e[1] and e[2] == "implements" for e in inheritance_edges)

    cpp_code = get_test_file_content("advanced_features.cpp")
    res_cpp = parser.analyze_file("advanced_features.cpp", cpp_code)
    cpp_nodes = res_cpp["nodes"]

    save_methods = [
        n
        for n in cpp_nodes
        if n["id"].startswith("class_Architecture::SmartCache@method_save")
    ]

    assert len(save_methods) == 2, "Nem találta meg mindkét túlterhelt save metódust!"
    assert (
        save_methods[0]["id"] != save_methods[1]["id"]
    ), "A túlterhelt metódusok ID-ja nem lehet azonos!"
