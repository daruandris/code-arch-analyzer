from abc import ABC, abstractmethod


class BaseParser(ABC):
    @abstractmethod
    def analyze_file(self, path: str, code: str) -> dict:
        """
        Minden nyelv-specifikus parser ezt valósítja meg.
        Visszatérési érték formátuma: {"nodes": [...], "edges": [...]}
        """
        pass
