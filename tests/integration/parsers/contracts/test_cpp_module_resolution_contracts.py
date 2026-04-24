from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project


def write_file(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def test_cpp_namespace_only_file_creates_namespace_module_not_file_module(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path,
        "only_namespace.cpp",
        """
        namespace Alpha {
        int inside() {
            return 1;
        }
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", name_contains="Alpha")
    graph.assert_no_node(node_type="module", name="only_namespace.cpp")
    graph.assert_node(node_type="function", name="Alpha::inside")


def test_cpp_file_without_namespace_creates_file_module(analyzer_cls, tmp_path):
    write_file(
        tmp_path,
        "plain.cpp",
        """
        int helper() {
            return 1;
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", name_contains="plain")
    graph.assert_node(node_type="function", name="helper")


def test_cpp_file_with_namespace_and_global_code_creates_both_modules(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path,
        "mixed.cpp",
        """
        namespace Beta {
        int inside() {
            return 1;
        }
        }

        int outside() {
            return Beta::inside();
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", name_contains="Beta")
    graph.assert_node(node_type="module", name_contains="mixed")
    graph.assert_node(node_type="function", name="Beta::inside")
    graph.assert_node(node_type="function", name="outside")


def test_cpp_same_namespace_across_two_files_is_one_module(analyzer_cls, tmp_path):
    write_file(
        tmp_path,
        "a.cpp",
        """
        namespace Shared {
        int one() {
            return 1;
        }
        }
        """,
    )
    write_file(
        tmp_path,
        "b.cpp",
        """
        namespace Shared {
        int two() {
            return one();
        }
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    shared_modules = graph.find_nodes(node_type="module", name_contains="Shared")
    assert len(shared_modules) == 1

    graph.assert_node(node_type="function", name="Shared::one")
    graph.assert_node(node_type="function", name="Shared::two")
    graph.assert_edge(
        "calls",
        src={"node_type": "function", "name": "Shared::two"},
        trg={"node_type": "function", "name": "Shared::one"},
    )
