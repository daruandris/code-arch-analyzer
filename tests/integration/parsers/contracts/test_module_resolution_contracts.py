from __future__ import annotations

from pathlib import Path

from tests.helpers.graph import analyze_project


def write_file(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def test_python_passthrough_module_is_collapsed_but_real_parent_is_kept(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path, "src/pkg/feature/core.py", "VALUE = 1\n\ndef run(): return VALUE"
    )
    write_file(tmp_path, "src/pkg/other/extra.py", "EXTRA = 2")

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", label="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/feature")
    graph.assert_node(node_type="module", name_contains="src/pkg/other")
    graph.assert_no_node(node_type="module", name="src")
    graph.assert_node(node_type="attribute", name="VALUE")
    graph.assert_node(node_type="function", name="run")


def test_javascript_passthrough_module_is_collapsed_and_import_edge_survives(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path, "src/pkg/feature/helper.js", "export function helper() { return 1; }"
    )
    write_file(
        tmp_path,
        "src/pkg/feature/core.js",
        "import { helper } from './helper.js';\nexport function run() { return helper(); }",
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_no_node(node_type="module", name="src")
    graph.assert_no_node(node_type="module", name="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/feature")
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "core.js"},
        trg={"node_type": "function", "name": "helper"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "function", "name": "run"},
        trg={"node_type": "function", "name": "helper"},
    )


def test_typescript_real_parent_module_with_two_children_is_not_collapsed(
    analyzer_cls, tmp_path
):
    write_file(tmp_path, "src/pkg/a/core.ts", "export const A = 1;")
    write_file(tmp_path, "src/pkg/b/core.ts", "export const B = 2;")

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", label="src/pkg")
    graph.assert_node(node_type="module", name_contains="src/pkg/a")
    graph.assert_node(node_type="module", name_contains="src/pkg/b")
    graph.assert_no_node(node_type="module", name="src")


def test_cpp_namespace_only_uses_namespace_module_and_merges_same_namespace(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path,
        "a.cpp",
        """
        namespace Shared {
        int one() { return 1; }
        }
        """,
    )
    write_file(
        tmp_path,
        "b.cpp",
        """
        namespace Shared {
        int two() { return one(); }
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    assert len(graph.find_nodes(node_type="module", name_contains="Shared")) == 1
    graph.assert_node(node_type="function", name="Shared::one")
    graph.assert_node(node_type="function", name="Shared::two")
    graph.assert_edge(
        "calls",
        src={"node_type": "function", "name": "Shared::two"},
        trg={"node_type": "function", "name": "Shared::one"},
    )


def test_cpp_file_with_namespace_and_global_code_keeps_global_file_module(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path,
        "mixed.cpp",
        """
        namespace N {
        int inside() { return 1; }
        }

        int outside() {
            return N::inside();
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", name_contains="N")
    graph.assert_node(node_type="module", name_contains="mixed")
    graph.assert_node(node_type="function", name="N::inside")
    graph.assert_node(node_type="function", name="outside")


def test_cpp_header_source_logical_module_and_include_import_edge(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path,
        "src/lib/math.hpp",
        """
        #pragma once
        int add(int a, int b);
        """,
    )
    write_file(
        tmp_path,
        "src/lib/math.cpp",
        """
        #include "math.hpp"
        int add(int a, int b) { return a + b; }
        """,
    )
    write_file(
        tmp_path,
        "src/app/main.cpp",
        """
        #include "../lib/math.hpp"
        int main() { return add(1, 2); }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", name_contains="src/lib/math")
    graph.assert_no_node(node_type="module", name_contains="math.hpp")
    graph.assert_no_node(node_type="module", name_contains="math.cpp")
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "main"},
        trg={"node_type": "module", "name_contains": "math"},
    )
    graph.assert_edge(
        "calls",
        src={"node_type": "function", "name": "main"},
        trg={"node_type": "function", "name": "add"},
    )


def test_java_package_modules_and_import_edge(analyzer_cls, tmp_path):
    write_file(
        tmp_path,
        "src/com/acme/support/Support.java",
        """
        package com.acme.support;
        public class Support {
            public static void touch() {}
        }
        """,
    )
    write_file(
        tmp_path,
        "src/com/acme/core/Core.java",
        """
        package com.acme.core;
        import com.acme.support.Support;

        public class Core {
            public void run() {
                Support.touch();
            }
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    graph.assert_node(node_type="module", name_contains="com.acme.core")
    graph.assert_node(node_type="module", name_contains="com.acme.support")
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "com.acme.core"},
        trg={"node_type": "class", "name": "Support"},
    )


def test_csharp_same_namespace_is_one_module_and_using_import_edge_survives(
    analyzer_cls, tmp_path
):
    write_file(
        tmp_path,
        "Support/A.cs",
        """
        namespace Acme.Support;
        public class A {
            public static void Ping() {}
        }
        """,
    )
    write_file(
        tmp_path,
        "Support/B.cs",
        """
        namespace Acme.Support;
        public class B {}
        """,
    )
    write_file(
        tmp_path,
        "Core/Core.cs",
        """
        using Acme.Support;

        namespace Acme.Core;
        public class Core {
            public void Run() {
                A.Ping();
            }
        }
        """,
    )

    graph = analyze_project(analyzer_cls, tmp_path)

    assert len(graph.find_nodes(node_type="module", name_contains="Acme.Support")) == 1
    graph.assert_node(node_type="module", name_contains="Acme.Core")
    graph.assert_edge(
        "imports",
        src={"node_type": "module", "name_contains": "Acme.Core"},
        trg={"node_type": "module", "name_contains": "Acme.Support"},
    )
