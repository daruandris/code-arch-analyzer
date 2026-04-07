from typing import Protocol
from abc import ABC, abstractmethod

def track_execution(func):
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper

class IProcessor(Protocol):
    def process(self) -> None: ...

class BaseDevice(ABC):
    @abstractmethod
    def turn_on(self):
        raise NotImplementedError
    def diagnostic(self):
        return None
