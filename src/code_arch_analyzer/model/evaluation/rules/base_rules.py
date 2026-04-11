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

    def get_violation_details(self) -> list[dict]:
        return [
            {
                "node_ids": [node_id],
                "edge_specs": [],
                "include_edges_between_nodes": False,
            }
            for node_id in (self.get_violations() or [])
        ]
