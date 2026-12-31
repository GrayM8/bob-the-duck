"""What a part, its place in the robot and a wire are. Everything else in hardware/model/ builds on this.

Millimeters, grams, degrees. Robot frame: x forward, y to the robot's left, z up, from the robot's base
point, standing straight-legged and looking ahead (as in training/our_robot.toml).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import asin, atan2, cos, degrees, hypot, radians, sin
from typing import Literal

import numpy as np

Vec = tuple[float, float, float]
Kind = Literal["printed", "bought", "wire", "screw"]
Layer = Literal["shell", "frame", "servo", "electronics", "wire", "screw"]
Truth = Literal["maker file", "maker drawing", "measured", "estimated", "placeholder"]


def turned(turn: Vec) -> np.ndarray:
    """The 3x3 matrix for a `turn` in degrees: first about the robot's fixed x axis, then about its
    fixed y axis, then about its fixed z axis. The axes stay put and don't turn along with the part.

    In build123d this is Location(at, turn, Extrinsic.XYZ). Rot(x, y, z) is something else: it turns
    about the part's own axes."""
    (cx, sx), (cy, sy), (cz, sz) = ((cos(radians(a)), sin(radians(a))) for a in turn)
    x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return z @ y @ x


def turn_for(x: Vec, y: Vec) -> Vec:
    """The `turn` that points a part's own x and y axes along these two directions."""
    x = np.array(x, float) / np.linalg.norm(x)
    y = np.array(y, float) - x * (x @ np.array(y, float))
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    flat = hypot(x[0], x[1])
    if flat < 1e-6:  # x points straight up or down, so turning about x or z does the same: use x
        return degrees(atan2(-z[1], y[1])), degrees(asin(np.clip(-x[2], -1, 1))), 0.0
    return degrees(atan2(y[2], z[2])), degrees(atan2(-x[2], flat)), degrees(atan2(x[1], x[0]))


@dataclass(frozen=True)
class Shape:
    """Where a part's shape comes from. Never call a guess anything but "estimated" or "placeholder"."""

    truth: Truth
    link: str = ""
    tolerance: float | None = None  # how far off the outside could be
    note: str = ""  # what is missing or guessed, such as "plug height not in the maker's file"


@dataclass(frozen=True)
class Body:
    """One visible piece of a part, such as a board, a chip or a plug."""

    name: str
    solid: object  # a build123d shape in the part's own frame, or (vertices, triangles)
    color: str
    finish: Literal["plastic", "metal", "glass", "rubber", "board", "glow"] = "plastic"


@dataclass(frozen=True)
class Port:
    """A place where a plug or wire goes in. `out` points the way the plug comes off."""

    name: str
    at: Vec
    out: Vec
    plug: str = ""  # such as "SH1.0 12-pin" or "solder hole 1 mm"
    pins: tuple[str, ...] = ()
    row: Vec | None = None  # along the row of pins, so a flat cable starts with its wide side that way


@dataclass(frozen=True)
class Hole:
    """A screw hole. `out` points toward the screw head."""

    at: Vec
    out: Vec
    d: float
    fits: str = ""  # such as "M2 clearance"


@dataclass(frozen=True)
class Room:
    """Space that must stay empty: a plug on its way in, a screwdriver, a camera's view, cooling air."""

    name: str
    solid: object


@dataclass(frozen=True)
class Part:
    """Something you can buy or print, in its own frame."""

    id: str
    name: str  # plain words, such as "Eye screen"
    kind: Kind
    layer: Layer
    purpose: str  # one plain sentence: what it does for the robot
    bodies: Callable[[], list[Body]]
    shape: Shape
    grams: float
    material: str = ""
    maker: str = ""  # maker and part number
    price: float | None = None  # US dollars each
    link: str = ""  # where to buy it
    ports: tuple[Port, ...] = ()
    holes: tuple[Hole, ...] = ()
    rooms: Callable[[], list[Room]] = list


@dataclass(frozen=True)
class Item:
    """One part in one place."""

    id: str  # such as "left_eye"
    part: Part
    on: str  # the moving body it sits on: a key of BODIES in hardware/body/design/kit.py
    area: str  # for the list: head, neck, body, left leg, right leg, antennas
    at: Vec = (0, 0, 0)
    turn: Vec = (0, 0, 0)  # about the robot's fixed x axis, then its fixed y, then its fixed z: see turned()
    pull: Vec = (0, 0, 1)  # the way it comes off
    order: int = 0  # taken off in this order within its area: lower first
    held_by: tuple[str, ...] = ()  # ids of the screws, clips or parts that hold it
    may_touch: tuple[str, ...] = ()  # ids it is meant to touch
    decided: bool = True  # False while its place is only an idea
    after: tuple[str, ...] = ()  # parts of other areas that have to come off before it
    rides: str = ""  # the part it leaves the robot with. Then it comes apart on the table, with only that part's other riders in the way


def left_behind(item: Item, items: list[Item]) -> set[str]:
    """What is not in the way of a part that rides on another one: the rest of the robot, and the riders that came off before it."""
    there = {other.id for other in items if item.rides in (other.id, other.rides)}
    return {other.id for other in items if other.id not in there or other.rides and other.order < item.order}


@dataclass(frozen=True)
class Loop:
    """A loose bit of a wire at one joint, or across two: it has another shape at each angle. Both of its ends are held."""

    joints: tuple[str, ...]  # such as ("left_knee",)
    on: str  # the moving body its points are fixed to, in the robot frame like those of a wire
    angles: tuple[tuple[float, ...], ...]  # for each joint, in degrees and rising
    shapes: tuple[tuple[Vec, ...], ...]  # the points at each angle. With two joints: all angles of the second for the first one's first angle, and so on
    thin: Vec | None = None  # the way a flat cable's thin side faces all along it


@dataclass(frozen=True)
class Wire:
    """A cable from one port to another, bending with the joints."""

    id: str
    name: str
    start: str  # "item id.port name"
    end: str
    # Points along the way: the moving body each is fixed to, and its place in the robot frame. A third entry says which
    # way a flat cable's thin side faces there. In between it twists evenly.
    via: tuple[tuple[str, Vec] | tuple[str, Vec, Vec] | Loop, ...] = ()
    d: float = 1.5  # outside diameter; flat cables use `flat`
    flat: tuple[float, float] | None = None  # width and thickness
    color: str = "#222222"
    carries: str = ""  # such as "11.1 V", "5 V", "servo data and power"
    gauge: str = ""  # such as "18 AWG"
    part: Part | None = None  # the bought cable, if it is one
    long: float | None = None  # mm from end to end, if it is bought in one length
    decided: bool = True  # False while its way is only an idea
    note: str = ""  # why it runs this way, or what to watch for


@dataclass(frozen=True)
class Step:
    """One step of putting the robot together."""

    title: str
    text: str
    adds: tuple[str, ...]  # item and wire ids
    tool: str = ""
    bench: str = ""  # a piece built on its own, such as "left leg". Without it, the step works on the robot itself
    aside: str = ""  # such a piece that is round the robot already, but not at its place yet, so no screwdriver meets it


@dataclass(frozen=True)
class Question:
    """Something we don't know until we hold the real part."""

    ask: str
    why: str
    slack: float = 0  # mm the part may sit off from where it is drawn


@dataclass
class Robot:
    items: list[Item] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    questions: dict[str, Question] = field(default_factory=dict)  # by the id of the part they are about
