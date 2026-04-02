from abc import ABC, abstractmethod
import igraph as ig


class NodeMetric(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    @abstractmethod
    def calculate(self, vertex_id: int) -> float:
        pass


class NodeMetricWithInheritance(NodeMetric):
    def _get_all_attributes(self, class_id: int) -> set[int]:
        attributes = set()
        queue = [class_id]
        visited = {class_id}

        while queue:
            curr = queue.pop(0)
            # Begyűjtjük az adott osztály saját attribútumait
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if (
                    e["label"] == "contains"
                    and self.graph.vs[e.target]["type"] == "attribute"
                ):
                    attributes.add(e.target)

            # Felfelé megyünk az öröklési fán
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "inherits":
                    parent_id = e.target
                    if parent_id not in visited:
                        visited.add(parent_id)
                        queue.append(parent_id)
        return attributes


class GlobalMetric(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    @abstractmethod
    def calculate(self) -> float:
        pass
