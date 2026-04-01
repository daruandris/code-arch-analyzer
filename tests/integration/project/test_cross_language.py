import os
import pytest
from code_arch_analyzer.model.analyzer_service import AnalyzerService


def _build_parent_map(edges: list[dict]) -> dict[str, str]:
    return {e["target"]: e["source"] for e in edges if e["label"] == "contains"}


def _get_language_domain(node_id: str, parent_map: dict[str, str]) -> str:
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

    domain_rules = {
        "c": ["c/", "c"],
        "cpp": ["cpp/", "cpp"],
        "csharp": ["cs/", "cs", "MyCompany"],
        "java": ["java/", "java", "module_com"],
        "javascript": ["js/", "js"],
        "python": ["py/", "py"],
        "typescript": ["ts/", "ts"],
    }

    for domain, signatures in domain_rules.items():
        if any(
            curr.startswith(sig) or curr == sig or sig in curr for sig in signatures
        ):
            return domain

    return "unknown"


@pytest.fixture(scope="module")
def cross_lang_project_result(get_test_data_dir):
    py_dir = get_test_data_dir("py")
    test_data_root = os.path.dirname(py_dir)

    service = AnalyzerService(max_workers=1)
    result_stream = service.analyze_project(test_data_root)

    elements = []
    for chunk in result_stream:
        elements.extend(chunk["elements"])

    nodes = [el["data"] for el in elements if "source" not in el["data"]]
    edges = [el["data"] for el in elements if "source" in el["data"]]
    return nodes, edges


def test_cross_language_modules_created(cross_lang_project_result):
    nodes, _ = cross_lang_project_result

    module_ids = {n["id"] for n in nodes if n.get("type") == "module"}
    expected_modules = ["js/ssrc", "js/ssrc/main", "py", "c", "ts", "cpp", "java"]

    for exp in expected_modules:
        assert any(exp in mod_id for mod_id in module_ids), (
            f"A mappa alapú modul nem jött létre: {exp}"
        )


def test_cross_language_no_illegal_edges(cross_lang_project_result):
    _, edges = cross_lang_project_result
    parent_map = _build_parent_map(edges)

    cross_language_edges = []
    valid_domains = {"c", "cpp", "csharp", "java", "javascript", "python", "typescript"}

    for e in edges:
        if e["label"] == "contains":
            continue

        src, trg = e["source"], e["target"]
        src_domain = _get_language_domain(src, parent_map)
        trg_domain = _get_language_domain(trg, parent_map)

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
