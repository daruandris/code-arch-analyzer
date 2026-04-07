from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project as analyze_fixture_project


PROJECT = (
    Path(__file__).resolve().parents[3]
    / "test_data"
    / "parsers"
    / "contracts"
    / "javascript_case"
)


def test_javascript_parser_emits_expected_nodes_and_edges(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_node(node_type="class", name="Service")
    graph.assert_node(node_type="class", name="BaseService")
    graph.assert_node(node_type="function", name="helper")
    graph.assert_node(node_type="function", name="createService")
    graph.assert_node(node_type="function", name="makeValue")
    graph.assert_node(node_type="attribute", name="LOCAL_CONST")
    graph.assert_node(node_type="attribute", name="cache")
    graph.assert_node(node_type="extmodule", name="fs")
    graph.assert_node(node_type="extclass", name="join")

    graph.assert_edge(
        "inherits",
        src={"node_type": "class", "name": "Service"},
        trg={"node_type": "class", "name": "BaseService"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "core.js"},
        trg={"node_type": "function", "name": "helper"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "core.js"},
        trg={"node_type": "attribute", "name": "VALUE"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "core.js"},
        trg={"node_type": "extmodule", "name": "fs"},
    )

    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "function", "name": "helper"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "callSelf"},
        trg={"node_type": "method", "name": "run"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "attribute", "name": "cache"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "run"},
        trg={"node_type": "attribute", "name": "LOCAL_CONST"},
    )


def test_javascript_module_passthrough_collapse(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_no_node(node_type="module", name="src")
    graph.assert_no_node(node_type="module", name="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/feature")
