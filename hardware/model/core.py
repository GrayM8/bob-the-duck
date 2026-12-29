"""What a part, its place in the robot and a wire are. Everything else in hardware/model/ builds on this.

Millimeters, grams, degrees. Robot frame: x forward, y to the robot's left, z up, from the robot's base
point, standing straight-legged and looking ahead (as in training/our_robot.toml).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

Vec = tuple[float, float, float]
Kind = Literal["printed", "bought", "wire", "screw"]
Layer = Literal["shell", "frame", "servo", "electronics", "wire", "screw"]
Truth = Literal["maker file", "maker drawing", "measured", "estimated", "placeholder"]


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
    solid: object  # a build123d shape in the part's own frame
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
    turn: Vec = (0, 0, 0)  # about x, then y, then z
    pull: Vec = (0, 0, 1)  # the way it comes off
    order: int = 0  # taken off in this order within its area: lower first
    held_by: tuple[str, ...] = ()  # ids of the screws, clips or parts that hold it
    may_touch: tuple[str, ...] = ()  # ids it is meant to touch
    decided: bool = True  # False while its place is only an idea


@dataclass(frozen=True)
class Wire:
    """A cable from one port to another, bending with the joints."""

    id: str
    name: str
    start: str  # "item id.port name"
    end: str
    via: tuple[tuple[str, Vec], ...] = ()  # points along the way: the moving body each is fixed to, in the robot frame
    d: float = 1.5  # outside diameter; flat cables use `flat`
    flat: tuple[float, float] | None = None  # width and thickness
    color: str = "#222222"
    carries: str = ""  # such as "11.1 V", "5 V", "servo data and power"
    gauge: str = ""  # such as "18 AWG"
    part: Part | None = None  # the bought cable, if it is one


@dataclass(frozen=True)
class Step:
    """One step of putting the robot together."""

    title: str
    text: str
    adds: tuple[str, ...]  # item and wire ids
    tool: str = ""


@dataclass
class Robot:
    items: list[Item] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
