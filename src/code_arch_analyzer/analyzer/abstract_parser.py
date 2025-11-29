from abc import ABC, abstractmethod

class AbstractParser(ABC):
    def __init__(self):
        self._language = None
        self._parser = None
        self._module_name = None
        self._collected_nodes = []
        self._graph_nodes = []
        self._graph_edges = []
        self._handlers = {}

    @abstractmethod
    def _identify_node(self, node):
        pass

    @abstractmethod
    def _collect_nodes(self, cursor):
        pass

    @abstractmethod
    def _collect_edges(self):
        pass

    @abstractmethod
    def analyze_file(self, file_path, module_name):
        pass
    
        