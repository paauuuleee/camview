from context import Context
from dispatch import Dispatch, DisplayMode
from camera import CameraConfig
from processor import ProcessFilter

import PySpin
import keyboard
import sys

def main() -> int:
    dispatch = Dispatch.create("I0T1", 1, CameraConfig(gamma=1.25))
    dispatch.start()
    
    keyboard.wait('space')
    dispatch.set_filters(ProcessFilter.THRESHOLD(100))

    keyboard.wait('space')
    dispatch.terminate()


    return 0

if __name__ == "__main__":
    sys.exit(main())