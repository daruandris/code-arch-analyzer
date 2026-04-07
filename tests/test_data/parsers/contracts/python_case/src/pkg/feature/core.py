import abc
from typing import Protocol
from .extra import extra_func, EXTRA_VALUE

GLOBAL_VALUE = 7
lambda_alias = lambda x: x + 1


class WorkerContract(Protocol):
    def render(self):
        ...


class AbstractWorker(abc.ABC):
    shared = 1

    @abc.abstractmethod
    def render(self):
        raise NotImplementedError


class Worker(AbstractWorker, WorkerContract):
    state = EXTRA_VALUE

    def __init__(self):
        self.internal = self.state

    def render(self):
        return extra_func() + self.state + GLOBAL_VALUE

    def call_self(self):
        return self.render()
