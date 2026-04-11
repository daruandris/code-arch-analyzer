from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project as analyze_fixture_project


PROJECT = (
    Path(__file__).resolve().parents[3]
    / "test_data"
    / "parsers"
    / "contracts"
    / "csharp_case"
)


def test_csharp_parser_emits_expected_nodes_and_edges(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_node(node_type="module", name_contains="Acme.Core")
    graph.assert_node(node_type="module", name_contains="Acme.Support")
    graph.assert_node(node_type="interface", name="IWorker")
    graph.assert_node(node_type="abstractclass", name="BaseWorker")
    graph.assert_node(node_type="class", name="Worker")
    graph.assert_node(node_type="class", name="Support")
    graph.assert_node(node_type="attribute", name="Count")
    graph.assert_node(node_type="attribute", name="Size")
    graph.assert_node(node_type="attribute", name="Value")

    graph.assert_edge(
        "inherits",
        src={"node_type": "class", "name": "Worker"},
        trg={"node_type": "abstractclass", "name": "BaseWorker"},
    )
    graph.assert_edge(
        "implements",
        src={"node_type": "class", "name": "Worker"},
        trg={"node_type": "interface", "name": "IWorker"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "Acme.Core"},
        trg={"node_type": "module", "name_contains": "Acme.Support"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "Run"},
        trg={"node_type": "method", "name": "Helper"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "Run"},
        trg={"node_type": "method", "name": "Touch"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "Run"},
        trg={"node_type": "attribute", "name": "Count"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "Run"},
        trg={"node_type": "attribute", "name": "Size"},
    )
