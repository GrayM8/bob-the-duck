"""The ways of the cables through the hips, with a loose loop at every joint. The left ones; the right ones are their mirror image.

    uv run hip_cables.py                    finds all of them again and writes hip_cables.json. Takes some minutes
    uv run hip_cables.py "tie to knee"      only this one

Run it after a change to the body cover, the hip carrier, the hip bracket or the thigh plates. wire_check.py then says
whether they are clear of everything. The guesses below only say on which side of a part a cable goes by.
"""

import json
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from core import Loop

FILE = Path(__file__).with_suffix(".json")
SOFT = 6.3  # mm, the tightest bend asked for. 6 is the least for a servo cable
ROOM = 2.5  # mm from the middle of the cable to anything solid: half its width and a little more, because loose wires may lie any way round
APART = 2.4  # mm between the middles of two cables
INSIDE = 1.9  # mm: the wires are straight for this long inside a plug's housing
TURNS = (-20.1, -13.0, -6.0, 0.0, 6.0, 13.0, 20.1)  # degrees, for turning and leaning
SWINGS = tuple(range(-70, 11, 5)) + (12,)
TURN, LEAN, SWING = "left_hip_yaw", "left_hip_roll", "left_hip_pitch"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)  # ways a flat cable's thin side faces
ROUND, SLOPE = (0, 0.7, 0.7), (-0.7, 0.7, 0)  # flat on the wall it goes over, on top and behind; and flat on the slope at the fin's edge

# Where cables are tied down, and which way they run there
LEAN_TIE = (-65.7, 37.3, 52), (0, 0, -1)  # on the trunk: flat on the front of the back cage's fin
KNEE_TIE = (-71.7, 39.7, 50.5), (0.25, 0.25, -0.935)  # on the trunk: flat on the slope at the fin's outer edge
ROOF = ((-39, 83, 20.0), (0.545, 0.839, 0)), ((-28, 101.7, 20.0), (0, 1, 0))  # on the hip bracket
THIGH = (-33, 117.4, -42), (0.5, 0, -0.866)  # on the outer thigh plate
# Just inside the plugs' housings
LEAN_IN, LEAN_OUT = ((-41 + INSIDE, 30.05, 13.23), (1, 0, 0)), ((-41 + INSIDE, 39.95, 13.23), (-1, 0, 0))
SWING_IN = (-21.76, 69.1 + INSIDE, 4.88), (0, 1, 0)


class Slot:
    """The slot in the bracket's wall, from side to side. A flat cable lies in it, so its edges need room and not only its middle."""

    LOW, HIGH = -24.5, -16.8  # x of its sides
    FRONT, TOP = 54.3, 19.8  # it begins behind this y and ends below this z

    def at(self, points: np.ndarray) -> np.ndarray:
        x, y, z = points.T
        return np.minimum(x - self.LOW, self.HIGH - x) + 6 * np.maximum(self.FRONT - y, 0) + 6 * np.maximum(z - self.TOP, 0)

    def slope(self, points: np.ndarray) -> np.ndarray:
        x, y, z = points.T
        return np.column_stack([np.where(x < (self.LOW + self.HIGH) / 2, 1.0, -1.0), -6.0 * (y < self.FRONT), 6.0 * (z > self.TOP)])


@dataclass(frozen=True)
class Loose:
    """A loose bit of a cable between two places that hold it."""

    joints: tuple[str, ...]
    angles: tuple[tuple[float, ...], ...]
    on: str  # the body its points are told on
    start: tuple  # body, place, the cable's way there
    end: tuple
    long: float  # mm
    near: tuple  # what it keeps clear of: (body, other bodies that move past it or () for the body itself, mm more room)
    guess: tuple
    box: tuple = ((-115, -5, -25), (15, 95, 118))
    step: float = 1.0  # mm, how finely to look at the parts, and
    piece: float = 3.0  # at the cable
    room: float | tuple = ROOM  # or how much where: (share of its length, mm) pairs
    beside: tuple = ()  # other bits it goes round: a name, or a name and how far apart, in mm from middle to middle
    apart: float = APART
    ends: float = 0.5  # the room at both ends, where it is held
    count: int = 24  # poses of what moves past it
    rooms: tuple[str, ...] = ()  # parts whose plugs' rooms count as solid
    soft: float = SOFT
    flat: tuple | None = None  # where a flat cable lies flat: from which share of its length to which, the way its thin side faces, and mm from its middle to its outer wires. With True after that, those count on the rest of the way too
    upright: tuple | None = None  # where it stands on edge: from which share of its length to which, mm from its middle to its outer wires, and how it lies there (see lead_wire.py)
    slot: tuple | None = None  # a slot or a groove it goes through: the body, a Slot, and mm more room than `room` from the cable's middle to its sides


@dataclass(frozen=True)
class Lead:
    """A way that stays on one body, between two places. At a socket the way out there is None: it is the socket's own."""

    on: str
    start: str | tuple
    out: tuple | None
    end: str | tuple
    into: tuple | None  # out of the end, like `out`
    box: tuple = ((-115, -5, 5), (0, 75, 118))
    moving: tuple[str, ...] = ("neck_lower", "left_hip", "left_bracket", "left_thigh")
    every: float = 3.0  # mm between its points
    d: float = 1.5
    wide: float | None = None  # mm, for a flat cable that may lie any way round
    count: int = 16  # poses of what moves past it
    rooms: tuple[float, ...] = (3.0, 2.5, 2.0, 1.6, 1.3, 1.0)  # mm from its middle to anything solid: what to try, one after the other
    flat: tuple | None = None  # for a flat cable in a tight place: a guess where to begin, its length, mm from its middle to its outer wires, and the way its thin side faces at the start
    beside: tuple[str, ...] = ()  # other leads it goes round


LOOPS = {
    "turn to lean": Loose(
        (TURN,), (TURNS,), "trunk", ("trunk", *LEAN_TIE), ("left_hip", *LEAN_IN), 54 + INSIDE,
        (("trunk", (), 0), ("left_hip", (), 0.3), ("trunk", ("left_bracket",), 0.5)),
        ((-65.7, 37.3, 52), (-65, 37.5, 43), (-57, 37.5, 37), (-52, 36, 30), (-48.5, 32, 22), (-46.5, 30, 14), LEAN_IN[0]), piece=2.2),
    "lean to swing": Loose(
        (LEAN,), (TURNS,), "left_hip", ("left_hip", *LEAN_OUT), ("left_bracket", *SWING_IN), 72 + 2 * INSIDE,
        (("left_hip", (), 1.0), ("left_bracket", (), 0), ("left_hip", ("trunk",), 1.2), ("left_bracket", ("left_thigh", "left_shin"), 1.0)),
        (LEAN_OUT[0], (-46, 44, 16), (-43, 48, 20), (-36, 53, 21), (-26, 55, 18), (-21.5, 58, 16.2), (-21, 62.4, 10), SWING_IN[0]),
        box=((-62, 18, -16), (-8, 88, 42)), step=0.5, piece=INSIDE, room=1.0, slot=("left_bracket", Slot(), 1.75)),
    "knee at the hip": Loose(
        (TURN, LEAN), (TURNS, TURNS), "trunk", ("trunk", *KNEE_TIE), ("left_bracket", *ROOF[0]), 100,
        (("trunk", (), 0.4), ("left_hip", (), 0.4), ("left_bracket", (), 0.8), ("left_bracket", ("left_thigh", "left_shin"), 0.6)),
        ((-71.7, 39.7, 50.5), (-68, 45, 38), (-61, 49, 28), (-57, 55, 21), (-53, 64, 20), (-47, 75, 22), (-39, 83, 20)), beside=("turn to lean", "lean to swing")),
    "knee at the thigh": Loose(
        (SWING,), (SWINGS,), "left_thigh", ("left_bracket", *ROOF[1]), ("left_thigh", *THIGH), 95,
        (("left_bracket", (), 0), ("left_thigh", (), 0), ("left_thigh", ("left_shin",), 0)),
        ((-28, 101.7, 20), (-30, 110, 20), (-37, 116, 18), (-45, 118.5, 15), (-52, 119, 9), (-55, 119, 0), (-55, 118.5, -9), (-51, 118, -17), (-46, 118, -25), (-40, 117.5, -32), (-33, 117.4, -42)),
        box=((-110, 50, -90), (30, 135, 60))),
}  # fmt: skip

LEADS = {
    # Along a tie the way out is along the cable
    "turn to tie": Lead("trunk", "left_hip_yaw_servo.b", None, LEAN_TIE[0], tuple(-way for way in LEAN_TIE[1])),
    "tie to knee": Lead("left_thigh", *THIGH, "left_knee_servo.b", None, ((-75, 95, -80), (-5, 130, -30)), ("left_shin",), 2.0),
}


# ---------------------------------------------------------------- finding them
@lru_cache
def whole():
    from robot import robot

    return robot()


@lru_cache(maxsize=None)
def field(body: str, low, high, step: float, moving=(), poses=None, count=24, rooms=()):
    """What a wire on this body has to keep clear of: the body's own parts, or those of the moving bodies wherever they get to."""
    from lead_wire import Field

    own = {item.id for item in whole().items if item.on == body}
    return Field(whole(), body, low, high, step=step, count=count if moving else 2, moving=moving, skip=own if moving else (), poses=poses, rooms=rooms)


def lying(one: Loose, points: int) -> tuple[int, int]:
    """The first point of a loose bit that lies flat, and the first after them that doesn't."""
    return round(one.flat[0] * points), round(one.flat[1] * points)


def solve(name: str, one: Loose, known: dict) -> dict:
    """One loose bit, as it goes into the file. known: the bits found so far."""
    import joints
    from check import between, length
    from lead_wire import loop, spread
    from wire_shape import places

    near = [(body, field(body, *one.box, one.step, moving, count=one.count, rooms=one.rooms), more) for body, moving, more in one.near]
    near += [one.slot] if one.slot else []
    points = round(one.long / one.piece) + 1
    room = np.interp(np.linspace(0, 1, points), *zip(*one.room)) if isinstance(one.room, tuple) else one.room

    def others(at) -> list:
        """The bits it goes round, as they lie at these angles."""
        pose = dict(zip(one.joints, at))
        moved, found = joints.pose(pose), []
        for other in one.beside:
            other, apart = (other, one.apart) if isinstance(other, str) else other
            shape = known[other]
            turn, shift = between(moved[one.on], moved[shape["on"]])
            line = np.array(shape["points"][shape["angles"][0].index(pose[shape["joints"][0]]) if "joints" in shape else 0])
            found.append((spread(line, int(length(line)) + 2) @ turn.T + shift, apart))
        return found

    flat = None
    if one.flat:
        (a, b), (thin, half) = lying(one, points), one.flat[2:4]
        flat = np.arange(a, b), thin if callable(thin) else np.array(thin, float), half
        if one.flat[4:]:  # its outer wires count all along. Where it isn't told how it lies, it just goes along without twisting
            told = [(n, np.array(thin, float)) for n in range(a, b)]
            flat = np.arange(2, points - 2), lambda line, told=told: places(line, told)[0][np.minimum(np.arange(points), points - 2), :, 1], half

    shapes, told = loop(one.joints, one.angles, one.on, one.start, one.end, one.long, room, near, spread(np.array(one.guess, float), points), soft=one.soft, others=others, ends=one.ends,
                        flat=flat,
                        upright=(np.arange(round(one.upright[0] * points), round(one.upright[1] * points)), *one.upright[2:]) if one.upright else None)  # fmt: skip
    (bend, a), (room, b) = min((t[1], t[0]) for t in told), min((t[2], t[0]) for t in told)
    print(f"{name}: tightest bend {bend:.1f} mm at {tidy(a)}, least room {room:.1f} mm at {tidy(b)}, length off by {max(abs(t[3] - one.long) for t in told):.1f} mm", flush=True)
    return {"joints": one.joints, "on": one.on, "angles": one.angles, "points": [shapes[at].round(2).tolist() for at in sorted(shapes)]}  # sorted: the first joint's angles rise slowest


def solve_lead(name: str, one: Lead, known: dict) -> dict:
    from check import length
    from core import turned
    from lead_wire import Field, flat_lead, lead, spread, tightest

    def port(at, way):
        if way is not None:
            return np.array(at), way, None
        item, _, port = at.partition(".")
        item = next(one for one in whole().items if one.id == item)
        port, turn = next(one for one in item.part.ports if one.name == port), turned(item.turn)
        return turn @ port.at + item.at, turn @ port.out, turn @ np.cross(port.out, port.row) if port.row else None

    (start, out, _), (end, into, side) = port(one.start, one.out), port(one.end, one.into)
    room = Field(whole(), one.on, *one.box, step=0.5, count=one.count, moving=one.moving)
    others = [(np.vstack([spread(np.array(shape), 200) for shape in known[other]["points"]]), APART) for other in one.beside]
    if one.flat:
        guess, long, half, first = one.flat
        line, thin, least = flat_lead(room, start, out, end, into, guess, long, half, (first, side), others)
    else:
        line, least = lead(room, start, out, end, into, one.d, others=others, every=one.every, wide=one.wide, rooms=one.rooms)
    print(f"{name}: tightest bend {tightest(line):.1f} mm, least room {least:.1f} mm, {length(line):.0f} mm long", flush=True)
    return {"on": one.on, "points": [line.round(2).tolist()]} | ({"thin": thin.round(3).tolist()} if one.flat else {})


def tidy(values) -> tuple[float, ...]:
    return tuple(round(float(value), 1) + 0.0 for value in values)


# ---------------------------------------------------------------- handing them to the robot
def read(file: Path = FILE) -> dict:
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def write(known: dict, file: Path = FILE):
    text = json.dumps(known, sort_keys=True, separators=(",", ":"))
    file.write_text(text.replace("],[[", "],\n[[").replace('},"', '},\n"') + "\n", encoding="utf-8", newline="\n")


def get(name: str, side: str, first=0, last=0, thin=None, on=None) -> tuple:
    """One of the ways, for a wire's `via`, from point `first` on and without the `last` ones.

    thin: the way a flat cable's thin side faces, on the left. on: tell it on this body instead of its own.
    The right hip's joints count the other way, so its angles change their sign and their order."""
    one, right = read()[name], side == "right"
    shapes = [np.array(shape)[first : len(shape) - last] for shape in one["points"]]
    if on:
        import joints
        from check import between

        for number, angle in enumerate(one["angles"][0]):
            moved = joints.pose({one["joints"][0]: angle})
            turn, shift = between(moved[on], moved[one["on"]])
            shapes[number] = shapes[number] @ turn.T + shift
    flip = np.array([1, -1 if right else 1, 1])
    shapes = [tuple(tuple(round(float(value), 2) for value in point) for point in shape * flip) for shape in shapes]
    on, thin = (on or one["on"]).replace("left", side), tuple(float(way) for way in flip * thin) if thin else None
    if "joints" not in one:
        return tuple((on, point, thin) if thin else (on, point) for point in shapes[0])
    names = tuple(name.replace("left", side) for name in one["joints"])
    angles = tuple(tuple(0.0 - angle for angle in reversed(row)) if right else tuple(row) for row in one["angles"])
    return (Loop(names, on, angles, tuple(reversed(shapes) if right else shapes), thin),)


def tie(side: str, on: str, at: tuple, thin=None) -> list[tuple]:
    """The cable is straight for 3 mm on both sides of a tie, and flat on what it is tied to."""
    found, flip = [], -1 if side == "right" else 1
    for far in (-3, 0, 3):
        x, y, z = (float(value) for value in np.array(at[0]) + far * np.array(at[1]) / np.linalg.norm(at[1]))
        found.append((f"{side}_{on}" if on != "trunk" else on, (round(x, 2), round(flip * y, 2), round(z, 2)), *([(thin[0], flip * thin[1], thin[2])] if thin else [])))
    return found


def to_the_knee(side: str) -> tuple:
    """From the fin on the back cage over the hip bracket's roof and down the outside of the thigh, under its cover."""
    first, second = ROOF
    return (*tie(side, "trunk", KNEE_TIE, SLOPE), *get("knee at the hip", side, 2, 2), *tie(side, "bracket", first, Z), *tie(side, "bracket", second, Z),
            *get("knee at the thigh", side, 2, 2), *tie(side, "thigh", THIGH, Y), *get("tie to knee", side, 1, 1))  # fmt: skip


def short(servo: str) -> tuple | None:
    """The way of the cable that ends in one of the hip's servos, from the servo before it. None for other servos."""
    side, _, name = servo.partition("_")
    if name == "hip_roll_servo":
        return (*get("turn to tie", side, 1, 1), *tie(side, "trunk", LEAN_TIE, X), *get("turn to lean", side, 2))
    if name == "hip_pitch_servo":  # it lies flat in the slot of the bracket's wall. Behind it the three wires twist into the plug
        rest = np.array(read()["lean to swing"]["points"][TURNS.index(0.0)])
        wall = np.flatnonzero((rest[:, 1] > 55) & (rest[:, 2] > 9) & (rest[:, 0] > -30))
        a, b, count = wall[0], wall[-1] + 1, len(rest)
        return (*get("lean to swing", side, 0, count - a), *get("lean to swing", side, a, count - b, ROUND, "left_bracket"), *get("lean to swing", side, b, 0, None, "left_bracket"))
    return None


def main():
    wanted = [name for name in [*LOOPS, *LEADS] if name in sys.argv[1:]] or [*LOOPS, *LEADS]
    for name in wanted:  # one after the other: the knee's cable goes round the short ones
        known = read()
        write(known | {name: solve(name, LOOPS[name], known) if name in LOOPS else solve_lead(name, LEADS[name], known)})


if __name__ == "__main__":
    main()
