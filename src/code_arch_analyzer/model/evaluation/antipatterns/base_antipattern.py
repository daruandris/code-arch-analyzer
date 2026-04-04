from abc import ABC, abstractmethod
import igraph as ig


class BaseAntiPattern(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    @abstractmethod
    def detect(self) -> list[int]:
        pass
