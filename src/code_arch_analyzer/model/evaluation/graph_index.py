from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import DefaultDict

import igraph as ig


@dataclass(slots=True)
class _GraphSignature:
    vcount: int
    ecount: int


class GraphIndex:
    """
    Shared, cache-heavy read-only index for evaluator metrics.

    The index assumes the graph topology (vertices + edges) is stable while the
    evaluator runs. Vertex/graph attributes may still change freely.
    """

    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.signature = _GraphSignature(graph.vcount(), graph.ecount())
        self.vertex_count = graph.vcount()
        self.edge_count = graph.ecount()

        self.vertex_types: list[str | None] = [
            v.attributes().get("type") for v in graph.vs
        ]
        self.vertices_by_type: DefaultDict[str, list[int]] = defaultdict(list)

        self.edge_sources: list[int] = [0] * self.edge_count
        self.edge_targets: list[int] = [0] * self.edge_count
        self.edge_labels: list[str | None] = [None] * self.edge_count

        self.out_edge_ids: list[list[int]] = [[] for _ in range(self.vertex_count)]
        self.in_edge_ids: list[list[int]] = [[] for _ in range(self.vertex_count)]
        self.all_edge_ids: list[list[int]] = [[] for _ in range(self.vertex_count)]

        self.out_edge_ids_by_label: list[DefaultDict[str, list[int]]] = [
            defaultdict(list) for _ in range(self.vertex_count)
        ]
        self.in_edge_ids_by_label: list[DefaultDict[str, list[int]]] = [
            defaultdict(list) for _ in range(self.vertex_count)
        ]
        self.all_edge_ids_by_label: list[DefaultDict[str, list[int]]] = [
            defaultdict(list) for _ in range(self.vertex_count)
        ]
        self.edge_ids_by_label: DefaultDict[str, list[int]] = defaultdict(list)

        self.out_neighbors_by_label: list[DefaultDict[str, list[int]]] = [
            defaultdict(list) for _ in range(self.vertex_count)
        ]
        self.in_neighbors_by_label: list[DefaultDict[str, list[int]]] = [
            defaultdict(list) for _ in range(self.vertex_count)
        ]
        self.all_neighbors_by_label: list[DefaultDict[str, list[int]]] = [
            defaultdict(list) for _ in range(self.vertex_count)
        ]
        self.out_neighbor_sets_by_label: list[DefaultDict[str, set[int]]] = [
            defaultdict(set) for _ in range(self.vertex_count)
        ]
        self.in_neighbor_sets_by_label: list[DefaultDict[str, set[int]]] = [
            defaultdict(set) for _ in range(self.vertex_count)
        ]
        self.all_neighbor_sets_by_label: list[DefaultDict[str, set[int]]] = [
            defaultdict(set) for _ in range(self.vertex_count)
        ]

        self.contains_children: list[list[int]] = [[] for _ in range(self.vertex_count)]
        self.contains_parent: list[int | None] = [
            None for _ in range(self.vertex_count)
        ]

        self._regular_method_cache: dict[int, bool] = {}
        self._module_category_cache: dict[int, str] = {}
        self._enclosing_class_cache: dict[int, int | None] = {}
        self._enclosing_module_cache: dict[int, int | None] = {}
        self._logical_unit_cache: dict[int, int | None] = {}
        self._module_nodes_cache: dict[int, set[int]] = {}
        self._module_classes_cache: dict[int, set[int]] = {}
        self._vertices_of_types_cache: dict[tuple[str, ...], list[int]] = {}

        self._build()

    def _build(self) -> None:
        for vertex_id, vertex_type in enumerate(self.vertex_types):
            if vertex_type is not None:
                self.vertices_by_type[vertex_type].append(vertex_id)

        for edge_id, edge in enumerate(self.graph.es):
            src = edge.source
            tgt = edge.target
            label = edge.attributes().get("label")

            self.edge_sources[edge_id] = src
            self.edge_targets[edge_id] = tgt
            self.edge_labels[edge_id] = label

            self.out_edge_ids[src].append(edge_id)
            self.in_edge_ids[tgt].append(edge_id)
            self.all_edge_ids[src].append(edge_id)
            self.all_edge_ids[tgt].append(edge_id)

            if label is not None:
                self.edge_ids_by_label[label].append(edge_id)
                self.out_edge_ids_by_label[src][label].append(edge_id)
                self.in_edge_ids_by_label[tgt][label].append(edge_id)
                self.all_edge_ids_by_label[src][label].append(edge_id)
                self.all_edge_ids_by_label[tgt][label].append(edge_id)

                self.out_neighbors_by_label[src][label].append(tgt)
                self.in_neighbors_by_label[tgt][label].append(src)
                self.all_neighbors_by_label[src][label].append(tgt)
                self.all_neighbors_by_label[tgt][label].append(src)

                self.out_neighbor_sets_by_label[src][label].add(tgt)
                self.in_neighbor_sets_by_label[tgt][label].add(src)
                self.all_neighbor_sets_by_label[src][label].add(tgt)
                self.all_neighbor_sets_by_label[tgt][label].add(src)

            if label == "contains":
                self.contains_children[src].append(tgt)
                if self.contains_parent[tgt] is None:
                    self.contains_parent[tgt] = src

    def is_compatible_with(self, graph: ig.Graph) -> bool:
        return (
            self.graph is graph
            and self.signature.vcount == graph.vcount()
            and self.signature.ecount == graph.ecount()
        )

    def get_vertices_of_types(
        self, types: set[str] | list[str] | tuple[str, ...]
    ) -> list[int]:
        key = tuple(sorted(types))
        cached = self._vertices_of_types_cache.get(key)
        if cached is not None:
            return cached

        result: list[int] = []
        for vertex_type in key:
            result.extend(self.vertices_by_type.get(vertex_type, ()))
        result.sort()

        self._vertices_of_types_cache[key] = result
        return result

    def get_other_endpoint(self, edge_id: int, node_id: int) -> int:
        src = self.edge_sources[edge_id]
        return self.edge_targets[edge_id] if src == node_id else src

    def get_out_neighbors(self, node_id: int, label: str) -> list[int]:
        return self.out_neighbors_by_label[node_id].get(label, [])

    def get_in_neighbors(self, node_id: int, label: str) -> list[int]:
        return self.in_neighbors_by_label[node_id].get(label, [])

    def get_all_neighbors(self, node_id: int, label: str) -> list[int]:
        return self.all_neighbors_by_label[node_id].get(label, [])

    def has_directed_labeled_edge(self, src: int, tgt: int, label: str) -> bool:
        return tgt in self.out_neighbor_sets_by_label[src].get(label, ())

    def has_labeled_edge_between(self, u: int, v: int, label: str) -> bool:
        return v in self.all_neighbor_sets_by_label[u].get(label, ())

    def is_regular_method(self, vertex_id: int) -> bool:
        cached = self._regular_method_cache.get(vertex_id)
        if cached is not None:
            return cached

        vertex = self.graph.vs[vertex_id]
        name = str(vertex.attributes().get("name", "")).lower()
        if not name:
            result = True
        else:
            short_name = name.split(":")[-1].split(".")[-1]
            result = not (
                short_name.startswith(("get", "set"))
                or short_name
                in {
                    "__init__",
                    "<init>",
                    "new",
                    "constructor",
                    "clinit",
                    "<clinit>",
                }
            )

        self._regular_method_cache[vertex_id] = result
        return result

    def get_module_category(self, module_id: int) -> str:
        cached = self._module_category_cache.get(module_id)
        if cached is not None:
            return cached

        submodules_count = 0
        code_elements_count = 0

        for child_id in self.contains_children[module_id]:
            child_type = self.vertex_types[child_id]
            if child_type == "module":
                submodules_count += 1
            elif child_type in {
                "class",
                "abstractclass",
                "interface",
                "function",
                "method",
                "attribute",
            }:
                code_elements_count += 1

        if code_elements_count > 0:
            category = "code_bearing"
        elif submodules_count == 1:
            category = "passthrough"
        elif submodules_count > 1:
            category = "parent"
        else:
            category = "empty"

        self._module_category_cache[module_id] = category
        return category

    def get_enclosing_class(self, node_id: int) -> int | None:
        if node_id in self._enclosing_class_cache:
            return self._enclosing_class_cache[node_id]

        current = node_id
        result = None
        while current is not None:
            current_type = self.vertex_types[current]
            if current_type in {"class", "abstractclass", "interface", "extclass"}:
                result = current
                break
            current = self.contains_parent[current]

        self._enclosing_class_cache[node_id] = result
        return result

    def get_enclosing_module(self, node_id: int) -> int | None:
        if node_id in self._enclosing_module_cache:
            return self._enclosing_module_cache[node_id]

        current = node_id
        result = None
        while current is not None:
            if self.vertex_types[current] == "module":
                result = current
                break
            current = self.contains_parent[current]

        self._enclosing_module_cache[node_id] = result
        return result

    def get_logical_unit(self, node_id: int) -> int | None:
        if node_id in self._logical_unit_cache:
            return self._logical_unit_cache[node_id]

        current = node_id
        result = None
        while current is not None:
            current_type = self.vertex_types[current]
            if current_type in {"class", "abstractclass", "function"}:
                result = current
                break
            current = self.contains_parent[current]

        self._logical_unit_cache[node_id] = result
        return result

    def get_module_nodes(self, module_id: int) -> set[int]:
        cached = self._module_nodes_cache.get(module_id)
        if cached is not None:
            return cached

        nodes = {module_id}
        stack = [module_id]
        while stack:
            current = stack.pop()
            for child_id in self.contains_children[current]:
                if child_id not in nodes:
                    nodes.add(child_id)
                    stack.append(child_id)

        self._module_nodes_cache[module_id] = nodes
        return nodes

    def get_module_classes(self, module_id: int) -> set[int]:
        cached = self._module_classes_cache.get(module_id)
        if cached is not None:
            return cached

        classes = {
            node_id
            for node_id in self.get_module_nodes(module_id)
            if self.vertex_types[node_id] in {"class", "abstractclass", "interface"}
        }
        self._module_classes_cache[module_id] = classes
        return classes


_GRAPH_INDEX_CACHE: dict[int, GraphIndex] = {}


def get_graph_index(graph: ig.Graph) -> GraphIndex:
    graph_id = id(graph)
    cached = _GRAPH_INDEX_CACHE.get(graph_id)
    if cached is not None and cached.is_compatible_with(graph):
        return cached

    fresh = GraphIndex(graph)
    _GRAPH_INDEX_CACHE[graph_id] = fresh
    return fresh
