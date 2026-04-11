from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class GraphSnapshot:
    nodes: dict[str, dict]
    edges: list[dict]

    @classmethod
    def from_stream(cls, stream: Iterable[dict]) -> "GraphSnapshot":
        nodes: dict[str, dict] = {}
        edges: list[dict] = []
        for chunk in stream:
            for element in chunk.get("elements", []):
                data = element["data"]
                if "source" in data and "target" in data:
                    edges.append(data)
                else:
                    nodes[data["id"]] = data
        return cls(nodes=nodes, edges=edges)

    def find_nodes(
        self,
        *,
        node_type=None,
        name=None,
        label=None,
        name_contains=None,
        id_contains=None,
    ):
        result = []
        for node in self.nodes.values():
            if node_type is not None and node.get("type") != node_type:
                continue
            if name is not None and node.get("name") != name:
                continue
            if label is not None and node.get("label") != label:
                continue
            if name_contains is not None and name_contains not in str(
                node.get("name", "")
            ):
                continue
            if id_contains is not None and id_contains not in str(node.get("id", "")):
                continue
            result.append(node)
        return result

    def assert_node(self, **filters) -> dict:
        matches = self.find_nodes(**filters)
        assert matches, f"Node not found: {filters!r}"
        return matches[0]

    def assert_no_node(self, **filters) -> None:
        matches = self.find_nodes(**filters)
        assert not matches, f"Unexpected node(s) for {filters!r}: {matches!r}"

    def assert_edge(
        self, label: str, *, src: dict | None = None, trg: dict | None = None
    ) -> dict:
        src_ids = {n["id"] for n in self.find_nodes(**src)} if src else set(self.nodes)
        trg_ids = {n["id"] for n in self.find_nodes(**trg)} if trg else set(self.nodes)
        for edge in self.edges:
            if (
                edge.get("label") == label
                and edge.get("source") in src_ids
                and edge.get("target") in trg_ids
            ):
                return edge
        raise AssertionError(
            f"Edge not found: label={label!r}, src={src!r}, trg={trg!r}"
        )

    def assert_no_edge(
        self, label: str, *, src: dict | None = None, trg: dict | None = None
    ) -> None:
        src_ids = {n["id"] for n in self.find_nodes(**src)} if src else set(self.nodes)
        trg_ids = {n["id"] for n in self.find_nodes(**trg)} if trg else set(self.nodes)
        for edge in self.edges:
            if (
                edge.get("label") == label
                and edge.get("source") in src_ids
                and edge.get("target") in trg_ids
            ):
                raise AssertionError(f"Unexpected edge found: {edge!r}")


def analyze_project(analyzer_cls, project_root: str | Path) -> GraphSnapshot:
    analyzer = analyzer_cls(max_workers=1)
    stream = analyzer.analyze_project(
        path=str(project_root), source_type="local", use_ai=False
    )
    return GraphSnapshot.from_stream(stream)


def normalize_raw_result(result: dict) -> tuple[list[dict], list[dict]]:
    nodes = result["nodes"]
    edges = []
    for edge in result["edges"]:
        if isinstance(edge, dict):
            edges.append(edge)
        else:
            source, target, label = edge
            edges.append({"source": source, "target": target, "label": label})
    return nodes, edges


def find_node(
    nodes: list[dict], *, name=None, node_type=None, label=None, id_contains=None
):
    for node in nodes:
        if name is not None and node.get("name") != name:
            continue
        if node_type is not None and node.get("type") != node_type:
            continue
        if label is not None and node.get("label") != label:
            continue
        if id_contains is not None and id_contains not in str(node.get("id", "")):
            continue
        return node
    return None


def find_nodes(
    nodes: list[dict], *, name=None, node_type=None, label=None, id_contains=None
):
    return [
        node
        for node in nodes
        if (name is None or node.get("name") == name)
        and (node_type is None or node.get("type") == node_type)
        and (label is None or node.get("label") == label)
        and (id_contains is None or id_contains in str(node.get("id", "")))
    ]


def edge_exists(
    edges: Iterable[dict],
    *,
    label: str,
    source: str | None = None,
    target: str | None = None,
    source_contains: str | None = None,
    target_contains: str | None = None,
) -> bool:
    for edge in edges:
        if edge.get("label") != label:
            continue
        src = str(edge.get("source"))
        trg = str(edge.get("target"))
        if source is not None and src != source:
            continue
        if target is not None and trg != target:
            continue
        if source_contains is not None and source_contains not in src:
            continue
        if target_contains is not None and target_contains not in trg:
            continue
        return True
    return False


def count_edges(
    edges: Iterable[dict],
    *,
    label: str,
    source: str | None = None,
    target: str | None = None,
    source_contains: str | None = None,
    target_contains: str | None = None,
) -> int:
    count = 0
    for edge in edges:
        if edge.get("label") != label:
            continue
        src = str(edge.get("source"))
        trg = str(edge.get("target"))
        if source is not None and src != source:
            continue
        if target is not None and trg != target:
            continue
        if source_contains is not None and source_contains not in src:
            continue
        if target_contains is not None and target_contains not in trg:
            continue
        count += 1
    return count
