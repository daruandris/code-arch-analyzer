from tests.test_data.parsers.legacy_equivalent.python.types_and_bases import IProcessor, BaseDevice, track_execution

def global_init():
    return None

class SmartEngine(BaseDevice, IProcessor):
    def __init__(self):
        self.power_status = 'off'
    def turn_on(self):
        self.power_status = 'on'
    @track_execution
    def process(self):
        global_init()
        self.diagnostic()
        self.power_status = 'ready'
