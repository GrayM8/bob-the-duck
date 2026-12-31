"""What the depth camera sees, for the edge guard and the wandering, without ever holding up the robot's round.

The camera and the map live in a process of their own, with a lower priority. A picture takes this way:

1. The process gets it, makes it small, and says when it was taken.
2. In his next round the robot looks up where his camera was at that moment, and hands that over with the map.
3. The process puts the picture into the map (nearby.py) and gives it back, a round or two later.

So the round itself only copies the map, 15 times a second. When the camera is silent, or the process dies, it is started
again, and meanwhile fresh() says no: then he stops, and doesn't wander.

Lengths are in m, angles in rad, times by time.monotonic().
"""

import logging
import math
import multiprocessing
import os
import time
from collections import Counter, deque
from dataclasses import dataclass

import numpy as np

from depth_camera import CameraTrouble, Small
from nearby import Nearby, Sight, feet_of_gaps, wide_gaps
from own_core import elsewhere
from steps import sole

log = logging.getLogger("seeing")

SILENT = 0.5  # s without a new picture. At his top speed he walks 15 cm in that time
OLDEST = 0.4  # s. A picture older than this is no use any more: he has moved on
AGAIN = 5.0  # s between two tries to start the process

# From the body to the camera, all joints at 0: where each joint of the neck is, and which axis it turns around, seen
# from the body's middle. test_seeing.py compares them with the 3D model.
NECK = [
    ((0.0010, 0.01915, 0.0900), (0, -1, 0)), ((0.0010, 0.01915, 0.1560), (0, -1, 0)),
    ((0.0010, 0.0001, 0.2130), (0, 0, 1)), ((0.04195, 0.0001, 0.19385), (-1, 0, 0)),
]  # fmt: skip
CAMERA = np.array([0.1025, 0.025, 0.217])  # its left lens
LOOKS_DOWN = math.radians(15)


def turned(axis, angle: float) -> np.ndarray:
    """A turn around one of the axes, given like in NECK."""
    way, sign = next((i, part) for i, part in enumerate(axis) if part)
    c, s = math.cos(angle), sign * math.sin(angle)
    turn = np.eye(3)
    a, b = (way + 1) % 3, (way + 2) % 3
    turn[a, a] = turn[b, b] = c
    turn[a, b], turn[b, a] = -s, s
    return turn


def camera_at(neck) -> tuple[np.ndarray, np.ndarray]:
    """Where the camera is, and how it is turned, both seen from the body. neck: its four joints from the body up."""
    place, turn = CAMERA, turned((0, 1, 0), LOOKS_DOWN)
    for (at, axis), angle in zip(reversed(NECK), reversed(neck)):
        here = turned(axis, angle)
        place, turn = at + here @ (place - at), here @ turn
    return place, turn


@dataclass(frozen=True)
class Pose:
    """How he stood at one moment, by his servos and his motion sensor."""

    when: float
    neck: np.ndarray
    legs: np.ndarray  # in the order of steps.LEGS
    down: np.ndarray
    at: np.ndarray  # x, y and facing, by his own steps

    def between(self, other: "Pose", when: float) -> "Pose":
        share = (when - self.when) / max(other.when - self.when, 1e-9)
        mix = lambda one, two: one + share * (two - one)  # noqa: E731
        return Pose(when, mix(self.neck, other.neck), mix(self.legs, other.legs), mix(self.down, other.down), mix(self.at, other.at))

    def camera(self) -> tuple[np.ndarray, np.ndarray]:
        """Where the camera is, measured from the floor under him, and how it is turned: ahead, left and up."""
        up = -self.down / np.linalg.norm(self.down)
        ahead = np.array([1.0, 0.0, 0.0]) - up[0] * up
        ahead /= np.linalg.norm(ahead)
        level = np.array([ahead, np.cross(up, ahead), up])
        legs = self.legs.tolist()
        lowest = min(up @ corner for corner in [*sole(legs[:5], 1), *sole(legs[5:], -1)])
        place, turn = camera_at(self.neck.tolist())
        return level @ place - [0.0, 0.0, lowest], level @ turn


@dataclass
class Glance:
    """A picture that waits in the process, and where the camera was when it was taken. Edges.see() takes it."""

    start: np.ndarray
    turn: np.ndarray
    at: np.ndarray
    seeing: "Seeing"

    def add_to(self, nearby: Nearby):
        self.seeing.ask(nearby, self)


@dataclass
class Mapped:
    """The map with that picture in it, back from the process."""

    layers: np.ndarray
    rest: dict
    mark: object

    def add_to(self, nearby: Nearby):
        if nearby.mark is not self.mark:
            return  # he fell or was carried since, and forgot everything
        here, now = nearby.middle, nearby.now
        nearby.load(self.layers, self.rest)
        nearby.now = now
        if here is not None:
            nearby.recenter(here)  # he has walked on, so what came into reach meanwhile is empty


class Seeing:
    """The robot's side. Call remember() in every round, and give what new() returns to Edges.see()."""

    def __init__(self, camera, clock=time.monotonic, apart: bool = True):
        """camera: makes one, in the process. apart=False does everything right here, for tests."""
        self.camera, self.clock, self.apart = camera, clock, apart
        self.poses = deque(maxlen=round(OLDEST / 0.02) + 5)
        self.taken = -math.inf  # when the last picture was taken
        self.offered = False  # whether a Glance is out that nobody has taken yet
        self.asked = None  # the mark of the map that is over there
        self.trouble = ""  # what the camera said last
        self.count = Counter()  # for the log
        self.process, self.tried = None, -math.inf
        self.start()

    def start(self):
        self.tried, self.asked, self.offered = self.clock(), None, False
        shape = Nearby.LAYERS_SHAPE
        if not self.apart:
            self.there = np.zeros(shape)
            self.line = Inline(self.camera, self.there)
            return
        many = multiprocessing.get_context("spawn")
        memory = many.RawArray("d", math.prod(shape))
        self.there = np.frombuffer(memory).reshape(shape)
        self.line, far = many.Pipe()
        self.process = many.Process(target=work, args=(far, memory, self.camera), name="seeing", daemon=True)
        with elsewhere():  # when it has to start again, the round does it
            self.process.start()
        far.close()  # so that it shows when the process ends

    def close(self):
        if self.process:
            self.process.terminate()
            self.process.join(1)

    def fresh(self) -> bool:
        return self.clock() - self.taken < SILENT

    def remember(self, neck, legs, down, at):
        self.poses.append(Pose(self.clock(), np.array(neck), np.array(legs), np.array(down), np.array(at)))

    def pose(self, when: float) -> Pose | None:
        """How he stood then. None: too long ago."""
        after = None
        for before in reversed(self.poses):
            if before.when <= when:
                return before.between(after, when) if after else before
            after = before
        return None

    def new(self) -> list[Glance | Mapped]:
        found = []
        if self.offered:  # he is down, so nobody wanted it
            self.answer(None)
        try:
            while self.line.poll():
                kind, *what = self.line.recv()
                if one := getattr(self, kind)(*what):
                    found.append(one)
        except (EOFError, OSError):  # the process is gone
            if self.clock() - self.tried > AGAIN:
                log.warning("The depth camera's program ended, so it starts again.")
                self.count["started again"] += 1
                self.start()
        return found

    # --- What the process says

    def picture(self, taken: float):
        self.taken, self.trouble = max(self.taken, taken), ""
        self.count["pictures"] += 1
        if pose := self.pose(taken):
            self.offered = True
            return Glance(*pose.camera(), pose.at, self)
        self.count["too late"] += 1
        self.answer(None)

    def mapped(self, rest: dict):
        mark, self.asked = self.asked, None
        return Mapped(self.there.copy(), rest, mark)

    def silent(self, why: str):
        if why != self.trouble:
            log.warning("The depth camera: %s", why)
        self.trouble = why

    # --- What it gets back

    def ask(self, nearby: Nearby, glance: Glance):
        self.asked = nearby.mark
        self.answer((glance.start, glance.turn, glance.at, nearby.save(self.there)))

    def answer(self, what):
        self.offered = False
        try:
            self.line.send(what)
        except OSError:
            pass  # new() notices it


# --- In the process


class Mapmaker:
    """Has the last picture, and puts it into a map."""

    def __init__(self, there: np.ndarray):
        self.there, self.nearby = there, Nearby()

    def add(self, small: Small, start, turn, at, rest: dict) -> dict:
        nearby = self.nearby
        nearby.load(self.there, rest)
        empty = np.isnan(small.reach).reshape(small.shape)
        Sight(
            start, small.beams @ turn.T, small.reach, at,
            gaps=feet_of_gaps(empty).ravel() & small.sure, blank=wide_gaps(empty).ravel() & small.sure,
        ).add_to(nearby)  # fmt: skip
        return nearby.save(self.there)


def work(line, memory, camera):
    """The process: runs until the robot's program ends."""
    if hasattr(os, "nice"):
        os.nice(10)
    mapmaker = Mapmaker(np.frombuffer(memory).reshape(Nearby.LAYERS_SHAPE))
    try:
        while True:
            try:
                eye = camera()
                while True:
                    small = eye.read()
                    line.send(("picture", small.taken))
                    if asked := line.recv():
                        line.send(("mapped", mapmaker.add(small, *asked)))
            except CameraTrouble as trouble:
                line.send(("silent", str(trouble)))
                time.sleep(1)
    except (EOFError, OSError, KeyboardInterrupt):
        pass  # the robot's program has ended


class Inline:
    """Looks like the line to the process, but does its work right here."""

    def __init__(self, camera, there: np.ndarray):
        self.eye, self.mapmaker, self.coming, self.small = camera(), Mapmaker(there), deque(), None
        self.trouble = ""

    def poll(self) -> bool:
        if not self.coming and not self.small:
            try:
                if small := self.eye.read():
                    self.small, self.trouble = small, ""
                    self.coming.append(("picture", small.taken))
            except CameraTrouble as trouble:
                if str(trouble) != self.trouble:
                    self.trouble = str(trouble)
                    self.coming.append(("silent", self.trouble))
        return bool(self.coming)

    def recv(self) -> tuple:
        return self.coming.popleft()

    def send(self, asked):
        small, self.small = self.small, None
        if asked:
            self.coming.append(("mapped", self.mapmaker.add(small, *asked)))
