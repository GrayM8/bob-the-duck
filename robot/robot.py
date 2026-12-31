"""The lowest layer: what the rest of the code may ask of a robot, real or simulated.

simulated.py has the simulated one, hardware.py the real one. Both think with mind.py.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from nearby import Sight


X264 = (  # ffmpeg's encoder for the video, and its options. A Pi 5 has no hardware for it either
    "libx264",
    {"preset": "veryfast", "tune": "zerolatency", "threads": "2", "level": "31", "maxrate": "2500k", "bufsize": "500k"},
)


@dataclass(frozen=True)
class State:
    doing: str  # "standing", "walking", "sitting", "fallen" or "getting up"
    speed: float  # m/s over the ground
    tilt: float  # rad from upright
    battery: float  # percent
    hottest: str  # joint
    celsius: float
    where: tuple = (0.0, 0.0, 0.0)  # m, m and rad: where it thinks it is, by its own steps
    going: tuple | None = None  # m/s ahead and left, by its own steps, if it can tell
    nose: float = 0.0  # rad that he leans ahead, his nose down
    lifted: bool = False  # nothing presses on its feet, so somebody carries it
    problem: str = ""  # with its servos, in words for whoever drives
    warning: str = ""  # the same, but it needn't stop for it
    stay: bool = False  # because of that it may stand, but not walk
    lamp: bool = False  # its headlamp is on
    online: bool = True  # it has a network, so somebody could reach it
    sees: bool = True  # its depth camera sends pictures. Without them nothing keeps it from walking off an edge
    rests: bool = False  # that camera rests or is just waking up, so it may not walk yet
    asks: bool = False  # the problem is a question, and it waits until somebody presses Carry on

    @property
    def down(self) -> bool:
        """Not on its feet and ready to walk."""
        return self.doing in ("sitting", "fallen", "getting up")


@dataclass(frozen=True)
class Reading:
    """What one servo says about itself."""

    angle: float  # rad, of the joint
    speed: float  # rad/s
    load: float  # share of the voltage its motor gets, 0 to 1
    volts: float
    celsius: float
    amps: float  # through its motor
    trouble: tuple = ()  # what it complains about, such as "too hot" or "let go"

    @property
    def from_battery(self) -> float:
        """A. A motor at half the voltage takes half its current from the battery. Nobody has checked it."""
        return self.amps * self.load


@dataclass(frozen=True)
class Said:
    """What all servos said in the last tick, by joint."""

    readings: dict[str, Reading | None] = field(default_factory=dict)  # None: no answer, or a garbled one
    asked: dict[str, int] = field(default_factory=dict)  # how often, since the program started
    bad: dict[str, int] = field(default_factory=dict)  # how many of these answers were missing or garbled
    forgot: dict[str, int] = field(default_factory=dict)  # how often it had lost its settings, so its volts had dipped


class Robot(Protocol):
    SIMULATED: bool
    VIEW: float  # how wide the camera sees, in degrees
    ENCODER: tuple[str, dict] | None  # ffmpeg's name for the H.264 encoder to use, and its options. None: see encoded()
    DEPTH: bool  # whether it has a depth camera

    # One thread calls these, over and over, about 50 times a second.

    def tick(self) -> None:
        """Walk, balance or get up for one more tick, and wait until the next is due."""

    def read(self) -> State: ...

    def said(self) -> Said: ...

    def sights(self) -> list[Sight]:
        """The pictures from the depth camera that have arrived since the last time."""

    def drive(self, forward: float, left: float, turn_left: float) -> None:
        """Walk this fast from now on, in m/s and rad/s. All 0 is standing. It gets up by
        itself if it falls."""

    def look(self, up: float, left: float) -> None:
        """Point the head, in rad from straight ahead."""

    def stop(self) -> None:
        """Hold still until the next drive(): stand, or lie there if it is down."""

    def sit(self) -> None:
        """Stand still, then crouch and rest, until the next drive()."""

    def let_go(self) -> None:
        """Take the power from all servos at once, until the next drive(). It sinks down."""

    def light(self, on: bool) -> None:
        """Its headlamp."""

    def rest_camera(self, on: bool) -> None:
        """Its depth camera may rest, because nobody wants to walk."""

    def switch_off(self) -> bool:
        """The battery is empty. Whether the program should end now, so that the computer can switch itself off."""

    def close(self) -> None:
        """The program ends. Nothing may move after that."""

    # Another thread calls this one, and only while somebody is watching.

    def picture(self) -> np.ndarray:
        """Wait for the next camera picture, as rows of RGB pixels."""

    def camera_off(self) -> None: ...

    # Instead of these two, when ENCODER is None
    def encoded(self, bit_rate: Callable[[], float], watched: Callable[[], bool]) -> Iterator:
        """Pictures that are H.264 already, for as long as watched() says so: Encoded in color_camera.py."""
