"""A pretend depth camera in a simulated room, behind the same class as the real one: seeing.py can't tell.

It follows light with training/sensors.py, from where the camera really is at that moment, and then hands out the whole
picture of 480 x 270 whole numbers, with single dots missing, as the real one does.
"""

import numpy as np

import senses  # noqa: F401  it knows where training/ is
from depth_camera import BLOCK, PIXELS, RATE, Blocks, CameraTrouble
from sensors import DepthCamera, World

UNIT = 0.001  # m for each step


class PretendCamera:
    def __init__(self, hardware, home):
        self.hardware, self.time, self.world = hardware, hardware.time, World(home)
        self.rng = np.random.default_rng(0)
        self.eye, self.blocks = DepthCamera(self.rng), Blocks()
        self.next, self.waiting = 0.0, []  # pictures on their way: when they arrive, when they were taken, and the picture
        self.late = 0.06  # s
        self.gone = False  # its plug is off
        self.sun = 0.0  # share of the picture where the sun drowns its pattern, in patches
        self.holes = 0.1  # share of single dots that are missing
        self.dots = True  # it throws its pattern of dots ahead

    def read(self):
        """A picture if one has arrived, and None if not. The real one waits instead."""
        now = self.time()
        if self.gone:
            self.waiting.clear()
            raise CameraTrouble("no picture for a second: pretend plug off")
        if now >= self.next:
            self.next = max(self.next + 1 / RATE, now)
            self.waiting.append((now + self.late, now, self.picture()))
        if self.waiting and self.waiting[0][0] <= now:
            _, taken, picture = self.waiting.pop(0)
            return self.blocks(picture, UNIT, taken)

    def project(self, on: bool):
        self.dots = on

    def picture(self) -> np.ndarray:
        self.hardware.go_on()
        site = self.hardware.body.data.site("depth camera")
        reach = self.eye.read(self.world, [(site.xpos.copy(), site.xmat.reshape(3, 3).copy())])
        ahead = np.nan_to_num(reach * self.eye.along).reshape(self.eye.shape)
        if self.sun:
            rows, columns = np.indices(ahead.shape)
            lit = np.zeros(ahead.shape, bool)
            while lit.mean() < self.sun:
                y, x, wide = self.rng.uniform((0, 0, 5), (*ahead.shape, 25))
                lit |= np.hypot(rows - y, columns - x) < wide
            ahead[lit & (self.rng.random(ahead.shape) < 0.95)] = 0
        whole = np.zeros((PIXELS[1], PIXELS[0]))
        whole[: len(ahead) * BLOCK] = np.kron(ahead, np.ones((BLOCK, BLOCK)))
        whole *= self.rng.normal(1, 0.002, whole.shape) * (self.rng.random(whole.shape) > (self.holes if self.dots else 0.8))
        return np.round(whole / UNIT).astype(np.uint16)
