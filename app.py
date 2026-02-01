from __future__ import annotations

from context import Context

prefix = 'TARGET'

pvdb = {
    'DISPATCH:PIPELINE': { 'type': 'str', 'value': '' },
    'DISPATCH:EXPOSURE_TIME': { 'type': 'float', 'value': -1.0 },
    'DISPATCH:FRAME_RATE': { 'type': 'float', 'value': -1.0 },
    'DISPATCH:GAIN': { 'type': 'float', 'value': -1.0 },
    'DISPATCH:GAMMA': { 'type': 'float', 'value': -1.0 },
    'DISPATCH:CONFIG': { 'type': 'enum', 'enums': ['AUTO', 'NO_CONFIG', 'USE_CONFIG'] },
    'DISPATCH:RUNNING': { 'type': 'int', 'value': -1 },
    'DISPATCH:RELOAD_CONFIG': { 'type': 'int', 'value': -1 },
    'DISPATCH:STATUS': { 'type': 'str', 'value': 'IDLE' },

    'CONFIG:WIDTH': { 'type': 'int', 'value': 1000 },
    'CONFIG:HEIGHT': { 'type': 'int', 'value': 800 },
    'CONFIG:OFFSET_X': { 'type': 'int', 'value': 0 },
    'CONFIG:OFFSET_Y': { 'type': 'int', 'value': 0 },
    'CONFIG:FRAME_RATE': { 'type': 'int', 'value': 270 },
    'CONFIG:EXPOSURE_TIME': { 'type': 'int', 'value': 3000 },
    'CONFIG:ADC_BIT_DEPTH': { 'type': 'enum', 'enums': ['8bit', '10bit', '12bit'] },
    'CONFIG:GAIN': { 'type': 'float', 'value': 0.0 },
    'CONFIG:GAMMA': { 'type': 'float', 'value': 0.0 }
}


class App:
    def __init__(self, context: Context, connected: list[str]):
        self._context = context
        self._connected = connected

    @classmethod
    def init(cls) -> App:
        context = Context.create()()
        connected = context.get_connected()
        return cls(context, connected)
        
    def search_connected(self, read_config: bool = True) -> None:
        self._context.search_cams(read_config)
        self._connected = self._context.get_connected()

    def run(self) -> None:
        self.search_connected(read_config=True)
        
    def quit(self) -> None:
        self._context.release()