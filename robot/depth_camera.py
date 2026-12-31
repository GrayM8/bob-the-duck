"""The depth camera in his head, a RealSense D421 over USB 2: how far away everything ahead is, 15 times a second.

    uv run depth_camera.py              # shows what it sees as a small picture of letters, and how old it is
    uv run depth_camera.py --pretend    # the same without a camera

It measures 480 x 270 spots. For the map they become blocks of 4 x 4, like the simulated one in training/sensors.py. A
block counts when at least half of it got an answer, and then its middle value does. The pictures are taken by its left
lens, so beams start there.

**Nobody has tried it on a real one yet, and its maker doesn't say whether it works over USB 2.** If it signs off or shows
nothing, it needs the other cable: hardware/power-board/review/head-5v.md, plan B. On the robot's computer it needs once
the file 99-realsense-libusb.rules from its maker's SDK in /etc/udev/rules.d, or only root may talk to it.
"""

import argparse
import math
import time
from dataclasses import dataclass

import numpy as np

PIXELS, BLOCK, RATE = (480, 270), 4, 15
BASELINE = 0.05  # m between its two lenses
WAIT = 1000  # ms for a picture, then it counts as silent
ON_ITS_WAY = 0.05  # s from the picture until it is here, if the camera doesn't say when it took it. A guess
WIDE, TALL = math.radians(75), math.radians(50)  # by its data sheet. The real one says it exactly


class CameraTrouble(Exception):
    """In words for the log."""


@dataclass(frozen=True)
class Lens:
    """How a picture's spots lie: how many pixels a tangent of 1 is, and where straight ahead is."""

    fx: float = PIXELS[0] / 2 / math.tan(WIDE / 2)
    fy: float = PIXELS[1] / 2 / math.tan(TALL / 2)
    x: float = PIXELS[0] / 2
    y: float = PIXELS[1] / 2


@dataclass
class Small:
    """One picture in blocks, row by row from the top left."""

    taken: float  # by time.monotonic()
    reach: np.ndarray  # m along each beam, nan where nothing came back
    beams: np.ndarray  # a unit vector for each: ahead, left, up, seen from the camera
    shape: tuple[int, int]
    sure: np.ndarray  # its right lens never sees what is close at the left edge, so nothing there means nothing


class Blocks:
    """Makes the pictures small."""

    def __init__(self, lens: Lens = Lens()):
        self.shape = down, across = PIXELS[1] // BLOCK, PIXELS[0] // BLOCK
        column, row = np.meshgrid((np.arange(across) + 0.5) * BLOCK, (np.arange(down) + 0.5) * BLOCK)
        ways = np.stack([np.ones(column.size), (lens.x - column.ravel()) / lens.fx, (lens.y - row.ravel()) / lens.fy], axis=1)
        self.beams = ways / np.linalg.norm(ways, axis=1, keepdims=True)
        self.sure = column.ravel() > lens.fx * BASELINE / 0.25

    def __call__(self, depth: np.ndarray, unit: float, taken: float) -> Small:
        """depth: whole numbers, 0 is empty. unit: how many m each step is."""
        down, across = self.shape
        blocks = depth[: down * BLOCK, : across * BLOCK].reshape(down, BLOCK, across, BLOCK).swapaxes(1, 2).reshape(-1, BLOCK**2)
        blocks = np.sort(blocks, axis=1)  # the empty ones come first
        many = np.count_nonzero(blocks, axis=1)
        middle = blocks[np.arange(len(blocks)), BLOCK**2 - 1 - many // 2]
        ahead = np.where(many >= BLOCK**2 / 2, middle * unit, np.nan)
        return Small(taken, ahead / self.beams[:, 0], self.beams, self.shape, self.sure)


class D421:
    """The real one, with its maker's program."""

    def __init__(self):
        try:
            import pyrealsense2 as rs
        except ImportError:
            raise CameraTrouble("its maker's program, pyrealsense2, isn't installed. It exists for Python 3.12 on the Raspberry Pi")
        self.rs, self.pipe, wanted = rs, rs.pipeline(), rs.config()
        wanted.enable_stream(rs.stream.depth, *PIXELS, rs.format.z16, RATE)
        try:
            started = self.pipe.start(wanted)
            sensor = self.sensor = started.get_device().first_depth_sensor()
            self.unit = sensor.get_depth_scale()
            for option, value in ((rs.option.emitter_enabled, 1), (rs.option.global_time_enabled, 1), (rs.option.frames_queue_size, 1)):
                if sensor.supports(option):
                    sensor.set_option(option, value)
            seen = started.get_stream(rs.stream.depth).as_video_stream_profile().get_intrinsics()
        except RuntimeError as error:
            raise CameraTrouble(f"it doesn't start: {error}")
        self.blocks = Blocks(Lens(seen.fx, seen.fy, seen.ppx, seen.ppy))
        self.number = None

    def read(self) -> Small:
        try:
            frame = self.pipe.wait_for_frames(WAIT).get_depth_frame()
        except RuntimeError as error:
            self.stop()
            raise CameraTrouble(f"no picture for a second: {error}")
        if not frame or frame.get_frame_number() == self.number:
            self.stop()
            raise CameraTrouble("it sends the same picture again")
        self.number = frame.get_frame_number()
        return self.blocks(np.asanyarray(frame.get_data()), self.unit, self.taken(frame))

    def taken(self, frame) -> float:
        """It counts ms since 1970, like the computer. When it doesn't know the computer's clock, that's when the picture arrived."""
        now = time.monotonic()
        if frame.get_frame_timestamp_domain() != self.rs.timestamp_domain.global_time:
            return now - ON_ITS_WAY
        return now - min(max(time.time() - frame.get_timestamp() / 1000, 0.0), 1.0)

    def project(self, on: bool):
        """The pattern of infrared dots it throws ahead. Without it, it sees little of a plain floor or wall."""
        try:
            if self.sensor.supports(self.rs.option.emitter_enabled):
                self.sensor.set_option(self.rs.option.emitter_enabled, int(on))
        except RuntimeError as error:
            self.stop()
            raise CameraTrouble(f"its dots don't switch: {error}")

    def stop(self):
        try:
            self.pipe.stop()
        except RuntimeError:
            pass


class Wall:
    """A pretend camera that looks at the floor from 40 cm, for trying the program without a real one."""

    def __init__(self):
        self.blocks, self.next = Blocks(), time.monotonic()
        self.reach = np.where(self.blocks.beams[:, 2] < -0.12, 0.4 / np.maximum(-self.blocks.beams[:, 2], 0.12), 3.0)

    def read(self) -> Small:
        self.next += 1 / RATE
        time.sleep(max(0.0, self.next - time.monotonic()))
        ahead = (self.reach * self.blocks.beams[:, 0]).reshape(self.blocks.shape)
        picture = np.zeros((PIXELS[1], PIXELS[0]), np.uint16)
        picture[: self.blocks.shape[0] * BLOCK] = np.kron(ahead * 1000, np.ones((BLOCK, BLOCK)))
        return self.blocks(picture, 0.001, time.monotonic() - 0.05)

    def project(self, on: bool):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pretend", action="store_true")
    args = parser.parse_args()
    try:
        camera, count, start = (Wall if args.pretend else D421)(), 0, time.monotonic()
        while True:
            small, count = camera.read(), count + 1
            if count % RATE:
                continue
            picture = small.reach.reshape(small.shape)[::4, ::2]
            print("\n".join("".join(" " if math.isnan(m) else "#*+=-:."[min(int(m * 2), 6)] for m in row) for row in picture))
            print(
                f"{count / (time.monotonic() - start):.1f} pictures a second, {1000 * (time.monotonic() - small.taken):.0f} ms old, "
                f"{np.isnan(small.reach).mean():.0%} empty, straight ahead {picture[len(picture) // 2, picture.shape[1] // 2]:.2f} m. Ctrl+C stops it."
            )
    except CameraTrouble as trouble:
        raise SystemExit(f"The depth camera: {trouble}")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
