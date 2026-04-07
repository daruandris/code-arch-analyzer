from tests.helpers.graph import analyze_project


def _language_bucket(node_id: str) -> str:
    text = str(node_id)
    if text.startswith(("ext_", "import_", "UNRESOLVED_")):
        return "external"
    if "/c/" in text or text.startswith("module_c/") or text.startswith("class_c/"):
        return "c"
    if "/cpp/" in text or "sample::Engine" in text:
        return "cpp"
    if "Mixed.CS" in text:
        return "csharp"
    if "module_com.example" in text or "class_com.example" in text:
        return "java"
    if "/js/" in text or text.startswith("module_js/"):
        return "javascript"
    if "/py/" in text or text.startswith("module_py/"):
        return "python"
    if "/ts/" in text or text.startswith("module_ts/"):
        return "typescript"
    return "unknown"


def test_static_parser_does_not_create_internal_cross_language_edges(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(analyzer_cls, get_fixture_dir("project", "mixed_workspace"))
    checked_labels = {"imports", "calls", "references", "inherits", "implements"}
    for edge in graph.edges:
        if edge.get("label") not in checked_labels:
            continue
        src_bucket = _language_bucket(edge.get("source"))
        trg_bucket = _language_bucket(edge.get("target"))
        if "external" in (src_bucket, trg_bucket) or "unknown" in (
            src_bucket,
            trg_bucket,
        ):
            continue
        assert src_bucket == trg_bucket, (
            f"Unexpected static cross-language edge: {edge!r}"
        )


def test_static_parser_does_not_create_internal_cross_language_heritage_edges(
    analyzer_cls, get_fixture_dir
):
    graph = analyze_project(analyzer_cls, get_fixture_dir("project", "mixed_workspace"))

    bad_edges = []
    for edge in graph.edges:
        if edge.get("label") not in (
            "contains",
            "imports",
            "implements",
            "inherits",
            "calls",
            "references",
        ):
            continue

        src = graph.nodes.get(edge.get("source"))
        trg = graph.nodes.get(edge.get("target"))
        if not src or not trg:
            continue

        if src.get("type") in ("extmodule", "extclass") or trg.get("type") in (
            "extmodule",
            "extclass",
        ):
            continue

        src_lang = src.get("language")
        trg_lang = trg.get("language")

        if (
            src_lang
            and trg_lang
            and trg_lang not in ("unknown", src_lang)
            and src_lang != "unknown"
        ):
            bad_edges.append(
                {
                    "source": edge.get("source"),
                    "target": edge.get("target"),
                    "label": edge.get("label"),
                    "source_lang": src_lang,
                    "target_lang": trg_lang,
                }
            )

    assert not bad_edges, (
        f"Static parser created internal cross-language edges: {bad_edges}"
    )
