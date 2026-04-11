from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project as analyze_fixture_project


PROJECT = (
    Path(__file__).resolve().parents[3]
    / "test_data"
    / "parsers"
    / "contracts"
    / "typescript_case"
)


def test_typescript_parser_emits_expected_nodes_and_edges(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_node(node_type="interface", name="Named")
    graph.assert_node(node_type="abstractclass", name="BaseWorker")
    graph.assert_node(node_type="class", name="Worker")
    graph.assert_node(node_type="function", name="helper")
    graph.assert_node(node_type="attribute", name="SHARED")
    graph.assert_node(node_type="attribute", name="count")
    graph.assert_node(node_type="attribute", name="name")

    graph.assert_edge(
        "inherits",
        src={"node_type": "class", "name": "Worker"},
        trg={"node_type": "abstractclass", "name": "BaseWorker"},
    )
    graph.assert_edge(
        "implements",
        src={"node_type": "class", "name": "Worker"},
        trg={"node_type": "interface", "name": "Named"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "core.ts"},
        trg={"node_type": "function", "name": "helper"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "function", "name": "helper"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "attribute", "name": "count"},
    )


def test_typescript_module_passthrough_collapse(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_no_node(node_type="module", name="src")
    graph.assert_no_node(node_type="module", name="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/feature")
