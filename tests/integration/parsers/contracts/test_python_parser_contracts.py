from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project as analyze_fixture_project


PROJECT = (
    Path(__file__).resolve().parents[3]
    / "test_data"
    / "parsers"
    / "contracts"
    / "python_case"
)


def test_python_parser_emits_expected_nodes_and_edges(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_node(node_type="module", name_contains="core.py")
    graph.assert_node(node_type="module", name_contains="extra.py")
    graph.assert_node(node_type="interface", name="WorkerContract")
    graph.assert_node(node_type="abstractclass", name="AbstractWorker")
    graph.assert_node(node_type="class", name="Worker")
    graph.assert_node(node_type="function", name="extra_func")
    graph.assert_node(node_type="function", name="audit")
    graph.assert_node(node_type="attribute", name="GLOBAL_VALUE")
    graph.assert_node(node_type="attribute", name="EXTRA_VALUE")
    graph.assert_node(node_type="attribute", name="state")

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
        src={"node_type": "module", "name_contains": "core.py"},
        trg={"node_type": "function", "name": "extra_func"},
    )
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "core.py"},
        trg={"node_type": "attribute", "name": "EXTRA_VALUE"},
    )

    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "render"},
        trg={"node_type": "function", "name": "extra_func"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "method", "name": "call_self"},
        trg={"node_type": "method", "name": "render"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "function", "name": "extra_func"},
        trg={"node_type": "function", "name": "audit"},
    )

    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "render"},
        trg={"node_type": "attribute", "name": "state"},
    )
    graph.assert_edge(
        "references",
        src={"node_type": "method", "name": "render"},
        trg={"node_type": "attribute", "name": "GLOBAL_VALUE"},
    )


def test_python_module_passthrough_collapse(analyzer_cls):
    graph = analyze_fixture_project(analyzer_cls, PROJECT)

    graph.assert_no_node(node_type="module", name="src")
    graph.assert_no_node(node_type="module", name="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/feature")
