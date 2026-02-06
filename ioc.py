from __future__ import annotations
from typing import Any

from dispatch import Dispatch
from camera import CameraConfig, CameraSetup
from processor import FrameFilter, ProcessFilter

from pcaspy import Driver
import PySpin

class States:
    OFF = 0
    ON = 0
    IDLE = 0
    TRIGGER = 0
    NO_CONFIG = 0
    USE_CONFIG = 1
    AUTO = 2

prefix = 'TARGET'

pvdb = {
    'Dispatch:medianApply': { 'type': 'enum', 'enums': ['OFF', 'ON'] },
    'Dispatch:median': { 'type': 'int', 'value': 3 }, 
    'Dispatch:subtractApply': { 'type': 'enum', 'enums': ['OFF', 'ON'] }, 
    'Dispatch:thresholdApply': { 'type': 'enum', 'enums': ['OFF', 'ON'] }, 
    'Dispatch:threshold': { 'type': 'int', 'value': 10 },
    'Dispatch:cropApply': { 'type': 'enum', 'enums': ['OFF', 'ON'] }, 
    'Dispatch:exposureTime': { 'type': 'float', 'value': 0.0, 'prec': 1 },
    'Dispatch:frameRate': { 'type': 'float', 'value': 0.0, 'prec': 1 },
    'Dispatch:gain': { 'type': 'float', 'value': 0.0, 'prec': 1 },
    'Dispatch:gamma': { 'type': 'float', 'value': 0.0, 'prec': 1},
    'Dispatch:offsetX': { 'type': 'int', 'value': 0 },
    'Dispatch:offsetY': { 'type': 'int', 'value': 0 },
    'Dispatch:reloadConfig': { 'type': 'enum', 'enums': ['IDLE', 'TRIGGER'] },
    'Dispatch:saveSubImage': { 'type': 'enum', 'enums': ['IDLE', 'TRIGGER'] },
    'Dispatch:display': { 'type': 'int', 'value': 0 },
    'Dispatch:config': { 'type': 'enum', 'enums': ['NO_CONFIG', 'USE_CONFIG', 'AUTO'] },
    'Dispatch:running': { 'type': 'enum', 'enums': ['OFF', 'ON'] },
    'Dispatch:calculate': { 'type': 'enum', 'enums': ['OFF', 'ON'] },
    'Dispatch:record': { 'type': 'enum', 'enums': ['OFF', 'ON']},
    'Dispatch:show_calculation': { 'type': 'enum', 'enums': ['OFF', 'ON'] },
    'Dispatch:status': { 'type': 'str', 'value': 'IDLE', 'asg': 'READONLY' },

    'Config:width': { 'type': 'int', 'value': 720 },
    'Config:height': { 'type': 'int', 'value': 540 },
    'Config:offsetX': { 'type': 'int', 'value': 0 },
    'Config:offsetY': { 'type': 'int', 'value': 0 },
    'Config:frameRate': { 'type': 'float', 'value': 60.0, 'prec': 1 },
    'Config:exposureTime': { 'type': 'float', 'value': 15000.0, 'prec': 1 },
    'Config:adcBitDepth': { 'type': 'enum', 'enums': ['8bit', '10bit', '12bit']},
    'Config:gain': { 'type': 'float', 'value': 0.0, 'prec': 1 },
    'Config:gamma': { 'type': 'float', 'value': 0.25, 'prec': 1},
    'Config:reset': { 'type': 'enum', 'enums': ['IDLE', 'TRIGGER'] }
}

class CameraDriver(Driver):
    def __init__(self, cam_name: str):
        super(CameraDriver, self).__init__()

        self._cam_name = cam_name
        self._dispatch: Dispatch = None
        self._config = CameraConfig(
            width = 720,
            height = 540,
            offset_x = 0,
            offset_y = 0,
            frame_rate = 60,
            exposure_time = 15000,
            adc_bit_depth = PySpin.AdcBitDepth_Bit8,
            exposure_time = 15000,
            gain = 0,
            gamma = 0.25
        )
        self._actual_config = None
        self._substract: FrameFilter = None
        self._crop: FrameFilter = None
        self._median: FrameFilter = None
        self._threshold: FrameFilter = None

    @classmethod
    def create(cls, cam_name: str) -> CameraDriver:
        return cls(cam_name)
    
    def write(self, reason: Any, value: Any) -> None:
        [reason_prefix, pv] = reason.split(':')
        match reason_prefix:
            case 'Dispatch':
                self._write_dispatch(pv, value)
            case 'Config':
                self._write_config(pv, value)

    def _write_dispatch(self, pv: Any, value: Any) -> None:
        param = f"Dispatch:{pv}"
        match pv:
            case 'medianApply' | 'thresholdApply' | 'cropApply' | 'substractApply':
                self.setParam(param, value)
                if self._dispatch is not None:
                    filters: list[FrameFilter] = []
                    if self.getParam('Dispatch:substractApply') == States.ON:
                        try:
                            filters.append(ProcessFilter.SUBSTRACT(self._cam_name))
                        except:
                            self.setParam('Dispatch:status', f"No substraction image available for camera {self._cam_name}")
                    if self.getParam('Dispatch:cropApply') == States.ON:
                        filters.append(ProcessFilter.CROP(100, 100, 0, 0)) # Needs to be implemented properly
                    if self.getParam('Dispatch:medianApply') == States.ON:
                        ksize = self.getParam('Dispatch:median')
                        filters.append(ProcessFilter.MEDIAN(ksize))
                    if self.getParam('Dispatch:thresholdApply') == States.ON:
                        threshold = self.getParam('Dispatch:threshold')
                        filters.append(ProcessFilter.THRESHOLD(threshold))

                    self._dispatch.set_filters(*filters)
                else:
                    self.setParam('Dispatch:medianApply', States.OFF)
                    self.setParam('Dispatch:substractApply', States.OFF)
                    self.setParam('Dispatch:cropApply', States.OFF)
                    self.setParam('Dispatch:thresholdApply', States.OFF)
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")

            case 'median', 'threshold', 'display', 'config':
                self.setParam(param, value)
            case 'exposureTime':
                if self._dispatch is not None:
                    self._dispatch.set_camera_config(CameraConfig(exposure_time=value))
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
                
                self._sync_config()
                if self._actual_config is not None:
                    self.setParam(param, self._actual_config.exposure_time)
            case 'frameRate':
                if self._dispatch is not None:
                    self._dispatch.set_camera_config(CameraConfig(frame_rate=value))
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
                
                self._sync_config()
                if self._actual_config is not None:
                    self.setParam(param, self._actual_config.frame_rate)
            case 'gain':
                if self._dispatch is not None:
                    self._dispatch.set_camera_config(CameraConfig(gain=value))
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
                
                self._sync_config()
                if self._actual_config is not None:
                    self.setParam(param, self._actual_config.gain)
            case 'gamma':
                if self._dispatch is not None:
                    self._dispatch.set_camera_config(CameraConfig(gamma=value))
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
                self._sync_config()
                if self._actual_config is not None:
                    self.setParam(param, self._actual_config.gamma)
            case 'offsetX':
                if self._dispatch is not None:
                    self._dispatch.set_camera_config(CameraConfig(offset_x=value))
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
                
                self._sync_config()
                if self._actual_config is not None:
                    self.setParam(param, self._actual_config.offset_x)
            case 'offsetY':
                if self._dispatch is not None:
                    self._dispatch.set_camera_config(CameraConfig(offset_y=value))
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
                
                self._sync_config()
                if self._actual_config is not None:
                    self.setParam(param, self._actual_config.offset_y)
            case 'reloadConfig':
                self.setParam(param, States.IDLE)
                self.setParam('Dispatch:config', States.USE_CONFIG)
                if value == States.TRIGGER and self._dispatch is not None:
                    self._dispatch.terminate()
                    display = self.getParam('Dispatch:display')
                    self._dispatch = Dispatch.create(self._cam_name, CameraSetup.AUTO_OFF, display, self._config)
                    self._dispatch.start()
                    self._sync_config()
                    if self._actual_config is not None:
                        self.setParam('Dispatch:exposureTime', self._actual_config.exposure_time)
                        self.setParam('Dispatch:frameRate', self._actual_config.frame_rate)
                        self.setParam('Dispatch:gain', self._actual_config.gain)
                        self.setParam('Dispatch:gamma', self._actual_config.gamma)
                        self.setParam('Dispatch:offsetX', self._actual_config.offset_x)
                        self.setParam('Dispatch:offsetY', self._actual_config.offset_y)
                elif value == States.TRIGGER and self._dispatch is None:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
            case 'saveSubImage':
                self.setParam(param, States.IDLE)
                if value == States.TRIGGER and self._dispatch is not None:
                    self._dispatch.save_subimage()
                elif value == States.TRIGGER and self._dispatch is None:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
            case 'running':
                self.setParam(param, value)
                if value == States.OFF and self._dispatch is not None:
                    self._dispatch.terminate()
                    self._dispatch = None
                if value == States.ON and self._dispatch is None:
                    setup = CameraSetup.NO_CONFIG 
                    match self.getParam('Dispatch:config'):
                        case States.USE_CONFIG: setup = CameraSetup.AUTO_OFF
                        case States.AUTO: setup = CameraSetup.AUTO_ON
                    display = self.getParam('Dispatch:display')
                    config = self._config if self.getParam('Dispatch:config') == States.USE_CONFIG else None
                    self._dispatch = Dispatch.create(self._cam_name, setup, display, config)
                    self._dispatch.start()
                    self._sync_config()
                    if self._actual_config is not None:
                        self.setParam('Dispatch:exposureTime', self._actual_config.exposure_time)
                        self.setParam('Dispatch:frameRate', self._actual_config.frame_rate)
                        self.setParam('Dispatch:gain', self._actual_config.gain)
                        self.setParam('Dispatch:gamma', self._actual_config.gamma)
                        self.setParam('Dispatch:offsetX', self._actual_config.offset_x)
                        self.setParam('Dispatch:offsetY', self._actual_config.offset_y)
            case 'calculate':
                self.setParam(param, value)
                if self._dispatch is None:
                    match value:
                        case States.OFF: self._dispatch.stop_calculation()
                        case States.ON: self._dispatch.calculate()
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
            case 'record':
                self.setParam(param, value)
                if self._dispatch is not None:
                    try:
                        match value:
                            case States.OFF: self._dispatch.stop_recording()
                            case States.ON: self._dispatch.record()
                    except:
                        self.setParam('Dispatch:status', f"Start measurment with - caput {self._cam_name}:Dispatch:calculate - 1 before starting a recording")
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
            case 'showCalculation':
                self.setParam(param, value)
                if self._dispatch is not None:
                    match value:
                        case States.OFF: self._dispatch.stop_show_calulation()
                        case States.ON: self._dispatch.show_calculation()
                else:
                    self.setParam('Dispatch:status', f"Process for camera {self._cam_name} was not dispatched")
        self.updatePVs()

    def _write_config(self, pv: Any, value: Any) -> None:
        param = f"Config:{pv}"
        self.setParam(param, value)
        match pv:
            case 'width': self._config.width = value
            case 'height': self._config.height = value
            case 'offsetX': self._config.offset_x = value
            case 'offsetY': self._config.offset_x = value
            case 'frameRate': self._config.frame_rate = value
            case 'exposureTime': self._config.exposure_time = value
            case 'adcBitDepth': 
                match value:
                    case 0: self._config.adc_bit_depth = PySpin.AdcBitDepth_Bit8
                    case 1: self._config.adc_bit_depth = PySpin.AdcBitDepth_Bit10
                    case 2: self._config.adc_bit_depth = PySpin.AdcBitDepth_Bit12
            case 'gain': self._config.gain = value
            case 'gamma': self._config.gamma = value
            case 'reset':
                self.setParam(param, States.IDLE)
                if value == States.TRIGGER:
                    self._config = CameraConfig(
                        width = 720,
                        height = 540,
                        offset_x = 0,
                        offset_y = 0,
                        frame_rate = 60,
                        exposure_time = 15000,
                        adc_bit_depth = PySpin.AdcBitDepth_Bit8,
                        exposure_time = 15000,
                        gain = 0,
                        gamma = 0.25
                    )
                    self.setParam('Config:width', 720)
                    self.setParam('Config:height', 540)
                    self.setParam('Config:offsetX', 0)
                    self.setParam('Config:offsetY', 0)
                    self.setParam('Config:frameRate', 60.0)
                    self.setParam('Config:adcBitDepth', 0)
                    self.setParam('Config:gain', 0.0)
                    self.setParam('Config:gamma', 0.0)
        self.updatePVs()

    def read(self, reason: Any) -> Any:
        if reason == 'Dispatch:status':
            value = self.getParam(reason)
            if self._dispatch is not None and not self._dispatch.is_alive():
                exit_msg = self._dispatch.get_exit_msg()
                if not exit_msg.success:
                    value = f"{value}\nCamera dispatch crashed: {exit_msg.message}"
                    self._dispatch = None
            self.setParam(reason, 'IDLE')
            self.updatePVs()
            return value
        return self.getParam(reason)

    def _sync_config(self) -> None:
        if self._dispatch is not None:  
            self._actual_config = self._dispatch.get_camera_config()