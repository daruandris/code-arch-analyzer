from typing import Protocol
from abc import ABC, abstractmethod

GLOBAL_CONST = 5
GLOBAL_FN_AS_LAMBDA = lambda x: x + GLOBAL_CONST


def track_execution(func):
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper


def global_helper():
    return GLOBAL_CONST


class WorkerProto(Protocol):
    def run(self) -> None:
        ...


class BaseDevice(ABC):
    @abstractmethod
    def turn_on(self):
        raise NotImplementedError

    def diagnostic(self):
        pass
