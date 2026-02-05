import cv2
from processor import Processor, ProcessFilter
from utils import gauss_fit, project
import numpy
from matplotlib import pyplot as plt

def gauss_test() -> int:
    processor = Processor.create(ProcessFilter.MEDIAN(3), ProcessFilter.THRESHOLD(170))
    
    frame = cv2.imread('I0T1_stream.png', cv2.IMREAD_GRAYSCALE)
    processed_frame = processor.process(frame)

    horiz_dist, vert_dist = project(processed_frame)
    horiz_gaussian = gauss_fit(horiz_dist)
    vert_gaussian = gauss_fit(vert_dist)

    def gauss(x: float, amplitude: float, center: float, sigma: float, offset: float) -> float:
        return amplitude * numpy.exp(-0.5 * ((x - center)**2 / sigma**2))+ offset

    horiz_x = numpy.linspace(0, len(horiz_dist))
    horiz_y = gauss(horiz_x, horiz_gaussian.amplitude, horiz_gaussian.center, horiz_gaussian.sigma, horiz_gaussian.offset)

    vert_x = numpy.linspace(0, len(vert_dist))
    vert_y = gauss(vert_x, vert_gaussian.amplitude, vert_gaussian.center, vert_gaussian.sigma, vert_gaussian.offset)

    _, (horiz, vert) = plt.subplots(1, 2, figsize=(10, 4))

    horiz.plot(horiz_dist)
    horiz.plot(horiz_x, horiz_y)
    horiz.set_title('Horizontal distribution')

    vert.plot(vert_dist)
    vert.plot(vert_x, vert_y)
    vert.set_title('Vertical distribution')

    plt.legend()
    plt.show()

gauss_test()