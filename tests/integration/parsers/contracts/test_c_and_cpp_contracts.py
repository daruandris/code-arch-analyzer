from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project as analyze_fixture_project


ROOT = Path(__file__).resolve().parents[3] / "test_data" / "parsers" / "contracts"
CPP_PROJECT = ROOT / "cpp_case"
C_PROJECT = ROOT / "c_case"


def test_cpp_parser_emits_expected_nodes_edges_and_header_source_merge(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, CPP_PROJECT)

    graph.assert_node(node_type="module", name_contains="src/engine/math")
    graph.assert_no_node(node_type="module", name="src/engine/math.hpp")
    graph.assert_no_node(node_type="module", name="src/engine/math.cpp")

    graph.assert_node(node_type="interface", name_contains="IWorker")
    graph.assert_node(node_type="abstractclass", name_contains="BaseWorker")
    graph.assert_node(node_type="class", name_contains="Worker")
    graph.assert_node(node_type="function", name="demo::util")
    graph.assert_node(node_type="attribute", name="state")
    graph.assert_node(node_type="attribute", name="shared")
    graph.assert_node(node_type="attribute", name="global_value")

    graph.assert_edge(
        "inherits",
        src={"node_type": "class", "name_contains": "Worker"},
        trg={"node_type": "abstractclass", "name_contains": "BaseWorker"},
    )
    graph.assert_edge(
        "implements",
        src={"node_type": "class", "name_contains": "Worker"},
        trg={"node_type": "interface", "name_contains": "IWorker"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "math"},
        trg={"node_type": "module", "name_contains": "utils"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "method", "name": "helper"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "function", "name": "demo::util"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "attribute", "name": "state"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "attribute", "name": "shared"},
    )


def test_c_parser_path_through_cpp_parser_emits_expected_graph(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, C_PROJECT)

    graph.assert_node(node_type="module", name_contains="src/plain/main")
    graph.assert_no_node(node_type="module", name="src/plain/main.h")
    graph.assert_no_node(node_type="module", name="src/plain/main.c")

    graph.assert_node(node_type="class", name="Payload")
    graph.assert_node(node_type="function", name="helper")
    graph.assert_node(node_type="function", name="call_helper")
    graph.assert_node(node_type="attribute", name="value")
    graph.assert_node(node_type="attribute", name="global_value")

    graph.assert_edge(
        "calls",
        src={"node_type": "function", "name": "call_helper"},
        trg={"node_type": "function", "name": "helper"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "function", "name": "helper"},
        trg={"node_type": "attribute", "name": "global_value"},
    )
