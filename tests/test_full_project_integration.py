import os
from code_arch_analyzer.model.analyzer_service import AnalyzerService


def test_analyze_full_project_cross_language_and_folders(get_test_data_dir):
    py_dir = get_test_data_dir("py")
    test_data_root = os.path.dirname(py_dir)

    service = AnalyzerService()
    result_stream = service.analyze_project(test_data_root)

    assert result_stream is not None, "Az analízis nem adott vissza eredményt!"

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]

    module_ids = {n["id"] for n in nodes if n.get("type") == "module"}

    expected_modules = ["js/ssrc", "js/ssrc/main", "py", "c", "ts", "cpp", "java"]

    for exp in expected_modules:
        assert exp in module_ids, f"A mappa alapú modul nem jött létre: {exp}"

    parent_map = {}
    for e in edges:
        if e["label"] == "contains":
            parent_map[e["target"]] = e["source"]

    def get_language_domain(node_id):
        node_str = str(node_id)
        if (
            node_str.startswith("ext_")
            or node_str.startswith("import_")
            or node_str.startswith("UNRESOLVED_")
        ):
            return "external_or_unresolved"

        curr = node_str
        visited = set()

        while curr in parent_map and curr not in visited:
            visited.add(curr)
            curr = parent_map[curr]

        if curr.startswith("c/") or curr == "c":
            return "c"
        if curr.startswith("cpp/") or curr == "cpp":
            return "cpp"
        if curr.startswith("cs/") or curr == "cs" or "MyCompany" in curr:
            return "csharp"
        if curr.startswith("java/") or curr == "java" or "module_com" in curr:
            return "java"
        if curr.startswith("js/") or curr == "js":
            return "javascript"
        if curr.startswith("py/") or curr == "py":
            return "python"
        if curr.startswith("ts/") or curr == "ts":
            return "typescript"

        return "unknown"

    cross_language_edges = []
    valid_domains = ["c", "cpp", "csharp", "java", "javascript", "python", "typescript"]

    for e in edges:
        if e["label"] == "contains":
            continue

        src, trg = e["source"], e["target"]
        src_domain = get_language_domain(src)
        trg_domain = get_language_domain(trg)

        if (
            src_domain in valid_domains
            and trg_domain in valid_domains
            and src_domain != trg_domain
        ):
            cross_language_edges.append(
                {
                    "source": src,
                    "target": trg,
                    "label": e["label"],
                    "source_lang": src_domain,
                    "target_lang": trg_domain,
                }
            )

    assert len(cross_language_edges) == 0, (
        f"Nyelveken átívelő illegális éleket találtam: {cross_language_edges}"
    )
