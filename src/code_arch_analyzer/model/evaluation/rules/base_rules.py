from abc import ABC, abstractmethod
import igraph as ig


class BaseRule(ABC):
    def __init__(self, graph: ig.Graph):
        self.graph = graph

    @abstractmethod
    def check(self) -> bool:
        pass

    @abstractmethod
    def get_violations(self) -> list[int]:
        pass
