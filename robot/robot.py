"""The lowest layer: what the rest of the code may ask of a robot, real or simulated.

simulated.py is the only one so far. The real one will talk to the servos (servos.py has
their driver), the motion sensor and the camera, and run the same walking policies.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from nearby import Sight


@dataclass(frozen=True)
class State:
    doing: str  # "standing", "walking", "fallen" or "getting up"
    speed: float  # m/s over the ground
    tilt: float  # rad from upright
    battery: float  # percent
    hottest: str  # joint
    celsius: float
    where: tuple = (0.0, 0.0, 0.0)  # m, m and rad: where it thinks it is, by its own steps
    going: tuple | None = None  # m/s ahead and left, by its own steps, if it can tell
    lifted: bool = False  # nothing presses on its feet, so somebody carries it
    problem: str = ""  # with its servos, in words for whoever drives
    warning: str = ""  # the same, but it needn't stop for it
    stay: bool = False  # because of that it may stand, but not walk

    @property
    def down(self) -> bool:
        return self.doing in ("fallen", "getting up")


class Robot(Protocol):
    SIMULATED: bool
    VIEW: float  # how wide the camera sees, in degrees
    ENCODER: tuple[str, dict]  # ffmpeg's name for the H.264 encoder to use, and its options
    DEPTH: bool  # whether it has a depth camera

    # One thread calls these, over and over, about 50 times a second.

    def tick(self) -> None:
        """Walk, balance or get up for one more tick, and wait until the next is due."""

    def read(self) -> State: ...

    def sights(self) -> list[Sight]:
        """The pictures from the depth camera that have arrived since the last time."""

    def drive(self, forward: float, left: float, turn_left: float) -> None:
        """Walk this fast from now on, in m/s and rad/s. All 0 is standing. It gets up by
        itself if it falls."""

    def look(self, up: float, left: float) -> None:
        """Point the head, in rad from straight ahead."""

    def stop(self) -> None:
        """Hold still until the next drive(): stand, or lie there if it is down."""

    # Another thread calls this one, and only while somebody is watching.

    def picture(self) -> np.ndarray:
        """Wait for the next camera picture, as rows of RGB pixels."""

    def camera_off(self) -> None: ...
