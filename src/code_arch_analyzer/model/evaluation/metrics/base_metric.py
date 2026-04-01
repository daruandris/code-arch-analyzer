from abc import ABC, abstractmethod
import igraph as ig


class NodeMetric(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    @abstractmethod
    def calculate(self, vertex_id: int) -> float:
        pass


class GlobalMetric(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    @abstractmethod
    def calculate(self) -> float:
        pass
