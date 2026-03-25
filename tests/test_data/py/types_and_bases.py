from typing import Protocol
from abc import ABC, abstractmethod

# Egyedi dekorátor (ezt a parser call-ként kell bekösse)
def track_execution(func):
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper

# Interface (Protocol alapján)
class IProcessor(Protocol):
    def process(self) -> None:
        ... # interface metódus (üres)

# Absztrakt osztály (ABC és @abstractmethod alapján)
class BaseDevice(ABC):
    @abstractmethod
    def turn_on(self):
        raise NotImplementedError

    def diagnostic(self):
        pass # konkrét metódus absztrakt osztályban