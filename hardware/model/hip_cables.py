"""The ways of the cables through the hips, with a loose loop at every joint. The left ones; the right ones are their mirror image.

    uv run hip_cables.py                    finds all of them again and writes hip_cables.json. Takes some minutes
    uv run hip_cables.py "tie to knee"      only this one

Run it after a change to the body cover, the hip carrier, the hip bracket or the thigh plates. wire_check.py then says
whether they are clear of everything. The guesses below only say on which side of a part a cable goes by.
"""

import json
import sys
from dataclasses import dataclass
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
Z, Y, ROUND = (0, 0, 1), (0, 1, 0), (0, 0.7, 0.7)  # ways a flat cable's thin side faces. ROUND: flat on the wall it goes over, on top and behind

# Where cables are tied down, and which way they run there
LEAN_TIE = (-64, 39, 52), (0, 0, -1)  # on the trunk
KNEE_TIE = (-70, 44, 48), (0.365, 0.183, -0.913)  # on the trunk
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
    room: float = ROOM
    beside: tuple[str, ...] = ()  # other loose bits it goes round
    slot: bool = False  # whether it goes through the slot in the bracket's wall


LOOPS = {
    "turn to lean": Loose(
        (TURN,), (TURNS,), "trunk", ("trunk", *LEAN_TIE), ("left_hip", *LEAN_IN), 54 + INSIDE,
        (("trunk", (), 0), ("left_hip", (), 0.3), ("trunk", ("left_bracket",), 0.5)),
        ((-64, 39, 52), (-64, 39, 43), (-57, 37.5, 37), (-52, 36, 30), (-48.5, 32, 22), (-46.5, 30, 14), LEAN_IN[0]), piece=2.2),
    "lean to swing": Loose(
        (LEAN,), (TURNS,), "left_hip", ("left_hip", *LEAN_OUT), ("left_bracket", *SWING_IN), 72 + 2 * INSIDE,
        (("left_hip", (), 1.0), ("left_bracket", (), 0), ("left_hip", ("trunk",), 1.2), ("left_bracket", ("left_thigh", "left_shin"), 1.0)),
        (LEAN_OUT[0], (-46, 44, 16), (-43, 48, 20), (-36, 53, 21), (-26, 55, 18), (-21.5, 58, 16.2), (-21, 62.4, 10), SWING_IN[0]),
        box=((-62, 18, -16), (-8, 88, 42)), step=0.5, piece=INSIDE, room=1.0, slot=True),
    "knee at the hip": Loose(
        (TURN, LEAN), (TURNS, TURNS), "trunk", ("trunk", *KNEE_TIE), ("left_bracket", *ROOF[0]), 100,
        (("trunk", (), 0.4), ("left_hip", (), 0.4), ("left_bracket", (), 0.8), ("left_bracket", ("left_thigh", "left_shin"), 0.6)),
        ((-70, 44, 48), (-66, 46, 38), (-61, 49, 28), (-57, 55, 21), (-53, 64, 20), (-47, 75, 22), (-39, 83, 20)), beside=("turn to lean", "lean to swing")),
    "knee at the thigh": Loose(
        (SWING,), (SWINGS,), "left_thigh", ("left_bracket", *ROOF[1]), ("left_thigh", *THIGH), 95,
        (("left_bracket", (), 0), ("left_thigh", (), 0), ("left_thigh", ("left_shin",), 0)),
        ((-28, 101.7, 20), (-30, 110, 20), (-37, 116, 18), (-45, 118.5, 15), (-52, 119, 9), (-55, 119, 0), (-55, 118.5, -9), (-51, 118, -17), (-46, 118, -25), (-40, 117.5, -32), (-33, 117.4, -42)),
        box=((-110, 50, -90), (30, 135, 60))),
}  # fmt: skip

LEADS = {
    # name: the body it lies on, start, the way out there, end, the way out there. A plug's own way out, or along the cable at a tie
    "board to turn": ("trunk", "power_board.left hip", None, "left_hip_yaw_servo.a", None),
    "turn to tie": ("trunk", "left_hip_yaw_servo.b", None, LEAN_TIE[0], tuple(-way for way in LEAN_TIE[1])),
    "board to tie": ("trunk", "power_board.left knee", None, KNEE_TIE[0], tuple(-way for way in KNEE_TIE[1])),
    "tie to knee": ("left_thigh", *THIGH, "left_knee_servo.b", None),
}


# ---------------------------------------------------------------- finding them
def solve(name: str) -> dict:
    """One loose bit, as it goes into the file."""
    import joints
    from check import between, length
    from lead_wire import Field, loop, spread
    from robot import robot

    one, whole = LOOPS[name], robot("new")
    near = [(body, Field(whole, body, *one.box, step=one.step, count=24 if moving else 2, moving=moving, skip={i.id for i in whole.items if i.on == body} if moving else ()), more)
            for body, moving, more in one.near]  # fmt: skip
    near += [("left_bracket", Slot(), 2.75 - one.room)] if one.slot else []
    known = read()

    def others(at) -> list:
        """The bits it goes round, as they lie at these angles."""
        pose = dict(zip(one.joints, at))
        moved, found = joints.pose(pose), []
        for other in one.beside:
            shape = known[other]
            turn, shift = between(moved[one.on], moved[shape["on"]])
            line = np.array(shape["points"][shape["angles"][0].index(pose[shape["joints"][0]])])
            found.append((spread(line, int(length(line)) + 2) @ turn.T + shift, APART))
        return found

    shapes, told = loop(one.joints, one.angles, one.on, one.start, one.end, one.long, one.room, near, spread(np.array(one.guess, float), round(one.long / one.piece) + 1), soft=SOFT, others=others)
    (bend, a), (room, b) = min((t[1], t[0]) for t in told), min((t[2], t[0]) for t in told)
    print(f"{name}: tightest bend {bend:.1f} mm at {tidy(a)}, least room {room:.1f} mm at {tidy(b)}, length off by {max(abs(t[3] - one.long) for t in told):.1f} mm", flush=True)
    return {"joints": one.joints, "on": one.on, "angles": one.angles, "points": [shapes[at].round(2).tolist() for at in sorted(shapes)]}  # sorted: the first joint's angles rise slowest


def solve_lead(name: str) -> dict:
    from check import length
    from core import turned
    from lead_wire import Field, lead, tightest
    from robot import robot

    whole = robot("new")
    on, start, out, end, into = LEADS[name]

    def port(at, way):
        if way is not None:
            return at, way
        item, _, port = at.partition(".")
        item = next(one for one in whole.items if one.id == item)
        port, turn = next(one for one in item.part.ports if one.name == port), turned(item.turn)
        return turn @ port.at + item.at, turn @ port.out

    low, high, moving = ((-115, -5, 5), (0, 75, 118), ("neck_lower", "left_hip", "left_bracket", "left_thigh")) if on == "trunk" else ((-75, 95, -80), (-5, 130, -30), ("left_shin",))
    field = Field(whole, on, low, high, step=0.5, count=16, moving=moving)
    line, room = lead(field, *port(start, out), *port(end, into), 1.5, every=2.0 if on == "left_thigh" else 3.0)
    print(f"{name}: tightest bend {tightest(line):.1f} mm, least room {room:.1f} mm, {length(line):.0f} mm long", flush=True)
    return {"on": on, "points": [line.round(2).tolist()]}


def tidy(values) -> tuple[float, ...]:
    return tuple(round(float(value), 1) + 0.0 for value in values)


# ---------------------------------------------------------------- handing them to the robot
def read() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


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
    found = []
    for far in (-3, 0, 3):
        x, y, z = (float(value) for value in np.array(at[0]) + far * np.array(at[1]) / np.linalg.norm(at[1]))
        found.append((f"{side}_{on}" if on != "trunk" else on, (round(x, 2), round(-y if side == "right" else y, 2), round(z, 2)), *([thin] if thin else [])))
    return found


def to_the_knee(side: str) -> tuple:
    """From the power board over the hip bracket's roof and down the outside of the thigh, under its cover."""
    first, second = ROOF
    return (*get("board to tie", side, 1, 1), *tie(side, "trunk", KNEE_TIE), *get("knee at the hip", side, 2, 2), *tie(side, "bracket", first, Z), *tie(side, "bracket", second, Z),
            *get("knee at the thigh", side, 2, 2), *tie(side, "thigh", THIGH, Y), *get("tie to knee", side, 1, 1))  # fmt: skip


def short(servo: str) -> tuple | None:
    """The way of the cable that ends in one of the hip's servos, from the servo before it. None for other servos."""
    side, _, name = servo.partition("_")
    if name == "hip_roll_servo":
        return (*get("turn to tie", side, 1, 1), *tie(side, "trunk", LEAN_TIE), *get("turn to lean", side, 2))
    if name == "hip_pitch_servo":  # it lies flat in the slot of the bracket's wall. Behind it the three wires twist into the plug
        rest = np.array(read()["lean to swing"]["points"][TURNS.index(0.0)])
        wall = np.flatnonzero((rest[:, 1] > 55) & (rest[:, 2] > 9) & (rest[:, 0] > -30))
        a, b, count = wall[0], wall[-1] + 1, len(rest)
        return (*get("lean to swing", side, 0, count - a), *get("lean to swing", side, a, count - b, ROUND, "left_bracket"), *get("lean to swing", side, b, 0, None, "left_bracket"))
    return None


def main():
    wanted = [name for name in [*LOOPS, *LEADS] if name in sys.argv[1:]] or [*LOOPS, *LEADS]
    for name in wanted:  # one after the other: the knee's cable goes round the short ones
        known = read() | {name: solve(name) if name in LOOPS else solve_lead(name)}
        text = json.dumps(known, sort_keys=True, separators=(",", ":"))
        FILE.write_text(text.replace("],[[", "],\n[[").replace('},"', '},\n"') + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
