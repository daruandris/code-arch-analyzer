from abc import ABC, abstractmethod
import igraph as ig

from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


class BaseAntiPattern(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.graph_index = get_graph_index(graph)

    @abstractmethod
    def detect(self) -> list[int]:
        pass
