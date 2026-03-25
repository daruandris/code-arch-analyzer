import os
from .types_and_bases import IProcessor, BaseDevice, track_execution

# Modul szintű globális függvény
def global_init():
    os.getenv("ENV_MODE")

# Konkrét osztály (örököl absztraktból és interface-ből)
class SmartEngine(BaseDevice, IProcessor):
    # Osztály szintű attribútum
    engine_version = "1.0"

    def __init__(self, name):
        # Példány attribútumok (self.x = y formátum)
        self.name = name
        self.power_status = 0

    @property # Beépített dekorátor (ezt a parser ignorálni fogja)
    def is_active(self):
        return self.power_status == 1

    @track_execution # Egyedi dekorátor (calls él)
    def process(self):
        self.diagnostic()      # calls (self)
        super().turn_on()      # calls (super)
        self.power_status = 1  # references (attribútum írás)
        global_init()          # calls (globális)

# Globális hívások a modulban
engine = SmartEngine("V8")
engine.process()