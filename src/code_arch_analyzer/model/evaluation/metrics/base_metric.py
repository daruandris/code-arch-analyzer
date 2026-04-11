from abc import ABC, abstractmethod
from collections import deque

import igraph as ig

from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


class NodeMetric(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.graph_index = get_graph_index(graph)

    @abstractmethod
    def calculate(self, vertex_id: int) -> float:
        pass


class NodeMetricWithInheritance(NodeMetric):
    def _get_all_attributes(self, class_id: int) -> set[int]:
        attributes: set[int] = set()
        queue = deque([class_id])
        visited = {class_id}

        while queue:
            curr = queue.popleft()

            for child_id in self.graph_index.contains_children[curr]:
                if self.graph_index.vertex_types[child_id] == "attribute":
                    attributes.add(child_id)

            for edge_id in self.graph_index.out_edge_ids_by_label[curr].get(
                "inherits", []
            ):
                parent_id = self.graph.es[edge_id].target
                if parent_id not in visited:
                    visited.add(parent_id)
                    queue.append(parent_id)

        return attributes


class GlobalMetric(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.graph_index = get_graph_index(graph)

    @abstractmethod
    def calculate(self) -> float:
        pass
