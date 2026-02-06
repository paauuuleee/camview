from __future__ import annotations

from camera import Camera, CameraConfig, CameraSetup
from processor import Processor, FrameFilter
from context import Context
from channel import Channel, ExitMsg, except_process
import utils
from utils import Frame, FrameData, CaptureFormat, Capture, DisplayMode, DataRecord, except_continue, except_raise, Timer, HardwareTimer

from multiprocessing import Process
import pygame
import numpy
import csv

class Dispatch:
    def __init__(self, cam_name, process: Process, channel: Channel):
        self._cam_name = cam_name
        self._process = process
        self._channel = channel

    @classmethod
    def create(cls, cam_name: str, setup_auto: bool, display, config: CameraConfig | None = None, ):
        channel = Channel.create()
        process = Process(target=dispatch, args=(cam_name, channel, setup_auto, display, config))
        return cls(cam_name, process, channel)
    
    def start(self) -> None:
        self._process.start()
    
    def terminate(self) -> tuple[bool, str]:
        self._channel.terminate()
        self._process.join()
        return self._channel.exit_msg

    def set_filters(self, *filters: FrameFilter) -> None:
        self._channel.send_filters(filters)

    def set_camera_config(self, config: CameraConfig) -> None:
        self._channel.send_camera_config(config)

    def get_camera_config(self) -> CameraConfig:
        return self._channel.request_camera_config()
    
    def set_display_mode(self, display_mode: DisplayMode) -> None:
        self._channel.send_display_mode(display_mode)

    def calculate(self) -> None:
        self._channel.calculate()

    def record(self) -> None:
        self._channel.record()

    def stop_calculation(self) -> None:
        self._channel.stop_calculation()

    def stop_recording(self) -> None:
        self._channel.stop_recording()
    
    def save_subimage(self) -> None:
        self._channel.save_subimage()

    def show_calculation(self) -> None:
        self._channel.show_calculation()

    def stop_show_calulation(self) -> None:
        self._channel.stop

    def is_alive(self) -> bool:
        return self._process.is_alive()
    
    def get_exit_msg(self) -> ExitMsg:
        return self._channel.exit_msg
    
    @property
    def cam_name(self) -> str:
        return self._cam_name

def dispatch(cam_name: str, channel: Channel, setup: CameraSetup, display: int, config: CameraConfig | None) -> None:
    context = Context.create()
    pygame.init()
    pygame.font.init()
    
    try:
        with except_process(f"Device not found", channel):
            camera = context.get_camera(cam_name)
        
        with except_process(f"Cannot setup camera", channel):
            camera.setup(setup)

        if config is not None:
            camera.config = config

        font = pygame.font.SysFont('Arial', 14)
        pygame.display.set_caption(f"CamView")
        screen = pygame.display.set_mode((camera.config.width, camera.config.height), display=display)

        with except_process(f"Error during dispatch", channel):
            dispatch_run(screen, font, camera, channel)
        
    except Exception as ex:
        print(f"Exception as {ex}")
    finally:
        if camera:
            camera.deinit()
        pygame.quit()
        context.release()

def dispatch_run(screen: pygame.Surface, font: pygame.Font, camera: Camera, channel: Channel) -> None:
    file = None
    writer = None
    
    processor = Processor.create()
    display_mode = DisplayMode.RGB
    
    frame_rate = 0.0
    err_msg = ""

    timer = HardwareTimer.create(100)
    with except_raise():
        camera.begin()

    while not channel.should_terminate():
        new_display_mode = sync_updates(channel, camera, processor)
        if new_display_mode is not None: display_mode = new_display_mode

        try:
            frame_data, capture = capture_next_frame(camera, processor)
        except Exception as ex:
            err_msg = f"Capture Error: {ex}"
            continue

        if timer.frame(frame_data.timestamp):
            frame_rate = timer.frame_rate

        if channel.should_calculate():
            try:
                horiz_proj, vert_proj = utils.project(capture.processed)
                horiz_gaussian = utils.gauss_fit(horiz_proj)
                vert_gaussian = utils.gauss_fit(vert_proj)
                record = DataRecord.create(horiz_gaussian, vert_gaussian, frame_data)
                record_dict = record.asdict()
            
                if channel.should_record():
                    if file is None:
                        file = open(utils.get_filename(camera.name), "w", newline="")
                        writer = csv.DictWriter(file, fieldnames=record_dict.keys())
                        writer.writeheader()
                    writer.writerow(record_dict)
                    file.flush()
            except Exception as ex:
                err_msg = f"Gauss fit exceptuion: {ex}"
        
        display_frame = get_display_frame(capture, display_mode)
        display_frame = numpy.rot90(display_frame).copy()
        show_surface = pygame.surfarray.make_surface(display_frame)
        screen.blit(show_surface, (0, 0))

        fps_text = f"{frame_rate:.1f} FPS"
        fps_surface = font.render(fps_text, True, (255, 255, 255))
        err_msg_surface = font.render(err_msg, True, (255, 255, 255))
        screen.blit(fps_surface, (10, 10))
        screen.blit(err_msg_surface, (10, 30))

        if channel.should_show_calc():
            draw_hud(screen, horiz_gaussian, vert_gaussian, 2)
        pygame.display.flip()
        pygame.event.pump()

        if channel.should_save_subimage():
            utils.save_subimage(camera.name, capture.rgb)

        err_msg = ""

    camera.end()
    if file is not None:
        file.close()

def draw_hud(screen: pygame.Surface, horiz_gaussian: utils.Gaussian, vert_gaussian: utils.Gaussian, deviation_factor: float) -> None:
    color = (255, 0, 0)
    pygame.draw.circle(screen, color, (horiz_gaussian.center, vert_gaussian.center), 5)
    
    x = horiz_gaussian.center - deviation_factor * horiz_gaussian.sigma
    y = vert_gaussian.center - deviation_factor * vert_gaussian.sigma
    width = horiz_gaussian.sigma * deviation_factor * 2
    height = vert_gaussian.sigma * deviation_factor * 2
    pygame.draw.rect(screen, color, (x, y, width, height), 2)

def sync_updates(channel: Channel, camera: Camera, processor: Processor) -> DisplayMode | None:
    with except_continue():
        processor.updated_pipline(channel.recv_filters())

    with except_continue():
        camera.config = channel.recv_camera_config()

    channel.sync_camera_config(camera)

    with except_continue():
        return channel.recv_display_mode()    
    return None

def capture_next_frame(cam: Camera, processor: Processor) -> tuple[FrameData, Capture]:
    frame_data, frame = cam.acquire()

    rgb_frame: Frame
    mono_frame: Frame
    match frame_data.capture_format:
        case CaptureFormat.BAYER_RG8:
            rgb_frame = utils.convert_bayer_rgb(frame)
            mono_frame = utils.convert_bayer_mono(frame)
        case CaptureFormat.MONO8:
            rgb_frame = utils.expand_mono_rgb(frame)
            mono_frame = frame
        case CaptureFormat.RGB8:
            rgb_frame = frame
            mono_frame = utils.convert_rgb_mono(frame)

    processed_frame = processor.process(mono_frame)
    return frame_data, Capture(rgb_frame, mono_frame, processed_frame)

def get_display_frame(capture: Capture, display_mode: DisplayMode) -> Frame:
    match display_mode:
        case DisplayMode.RGB:
            return capture.rgb
        case DisplayMode.MONO:
            return utils.expand_mono_rgb(capture.mono)
        case DisplayMode.PROCESSED:
            return utils.expand_mono_rgb(capture.processed)