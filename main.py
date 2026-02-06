from dispatch import Dispatch
from camera import CameraConfig, CameraSetup
from processor import ProcessFilter
# from app import App

import keyboard
import sys

def main() -> int:
    dispatch = Dispatch.create("I0T1", CameraSetup.NO_CONFIG, 1)
    dispatch.start()

    keyboard.wait('space')
    dispatch.terminate()

    ''' NOT TESTED YET!!!
    app = App.init()
    app.run()
    '''

    return 0

if __name__ == "__main__":
    sys.exit(main())