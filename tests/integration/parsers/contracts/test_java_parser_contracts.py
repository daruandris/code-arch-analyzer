from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project as analyze_fixture_project


PROJECT = (
    Path(__file__).resolve().parents[3]
    / "test_data"
    / "parsers"
    / "contracts"
    / "java_case"
)


def test_java_parser_emits_expected_nodes_and_edges(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_node(node_type="module", name_contains="com.example.core")
    graph.assert_node(node_type="module", name_contains="com.example.support")
    graph.assert_node(node_type="interface", name="WorkerContract")
    graph.assert_node(node_type="abstractclass", name="AbstractWorker")
    graph.assert_node(node_type="class", name="Worker")
    graph.assert_node(node_type="class", name="Support")
    graph.assert_node(node_type="method", name="<clinit>")
    graph.assert_node(node_type="method", label="lambda")
    graph.assert_node(node_type="attribute", name="state")
    graph.assert_node(node_type="attribute", name="VALUE")

    graph.assert_edge(
        "inherits",
        src={"node_type": "class", "name": "Worker"},
        trg={"node_type": "abstractclass", "name": "AbstractWorker"},
    )
    graph.assert_edge(
        "implements",
        src={"node_type": "class", "name": "Worker"},
        trg={"node_type": "interface", "name": "WorkerContract"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "com.example.core"},
        trg={"node_type": "class", "name": "Support"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "method", "name": "helper"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "method", "name": "touch"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "attribute", "name": "state"},
    )
