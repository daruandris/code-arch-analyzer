import os
from .base_defs import WorkerProto, BaseDevice, track_execution, global_helper, GLOBAL_CONST, GLOBAL_FN_AS_LAMBDA


class Engine(BaseDevice, WorkerProto):
    version = '1.0'

    def __init__(self, name):
        self.name = name
        self.power = 0

    @property
    def active(self):
        return self.power == 1

    @track_execution
    def run(self):
        self.diagnostic()
        super().turn_on()
        self.power = GLOBAL_CONST
        global_helper()
        GLOBAL_FN_AS_LAMBDA(1)
        return self.power


class NoCtor(BaseDevice):
    def turn_on(self):
        return None


def outer():
    local_var = 1
    return local_var


engine = Engine('V8')
engine.run()
os.getenv('ENV_MODE')
