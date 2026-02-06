from __future__ import annotations

import ioc
from ioc import CameraDriver

from pcaspy import SimpleServer
import json

class App:
    def __init__(self, cam_names: list[str]):
        self._server = SimpleServer()
        self._drivers = map[str, CameraDriver]
        for cam_name in cam_names:
            self._server.createPV(f"{cam_name}:", ioc.pvdb)
            self._drivers[cam_name] = CameraDriver(cam_name)

    @classmethod
    def init(cls) -> App:
        with open("./config/camera_map.json", "r") as file:
            cam_names = json.load(file).keys()
        return cls(cam_names)

    def run(self) -> None:
        while True:
            self._server.process(0.5)