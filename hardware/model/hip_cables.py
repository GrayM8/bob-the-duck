"""The ways of the cables through the hips, with a loose loop at every joint. The left ones; the right ones are their mirror image.

    uv run hip_cables.py            finds all of them again and writes hip_cables.json. Takes some minutes
    uv run hip_cables.py knee       only this one

Run it after a change to the body cover, the hip bracket or the thigh plates. wire_check.py then says whether they are
clear of everything. The guesses below only say on which side of a part a cable goes by.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from core import Loop

FILE = Path(__file__).with_suffix(".json")
SOFT = 6.3  # mm, the tightest bend asked for. 6 is the least for a servo cable
TURNS = (-20.1, -13.0, -6.0, 0.0, 6.0, 13.0, 20.1)  # degrees, for turning and leaning
SWINGS = tuple(range(-70, 11, 5)) + (12,)
ROOM = 2.5  # mm from the middle of the cable to anything solid: half its width and a little more, because loose wires may lie any way round
INSIDE = 1.9  # mm: the wires are straight for this long inside a plug's housing


def fields(which: str):
    """How much room there is, as the body, the leg's upper bracket or the thigh sees it."""
    from lead_wire import Field
    from robot import robot

    whole = robot("new")
    low, high = (-115, -5, -25), (15, 95, 118)
    if which == "swing":
        low, high = (-110, 50, -90), (30, 135, 60)
    made = {
        "trunk": lambda: Field(whole, "trunk", low, high, step=1.0, count=16, moving=("neck_lower",)),
        "left_hip": lambda: Field(whole, "left_hip", low, high, step=1.0, count=2, moving=()),
        "left_bracket": lambda: Field(whole, "left_bracket", low, high, step=1.0, count=2, moving=()),
        "left_thigh": lambda: Field(whole, "left_thigh", low, high, step=1.0, count=16, moving=("left_shin",)),
        "thigh passing": lambda: Field(whole, "left_bracket", low, high, step=1.0, count=16, moving=("left_thigh", "left_shin"), skip={i.id for i in whole.items if i.on == "left_bracket"}),
    }
    return {name: make() for name, make in made.items() if name in {"knee": ("trunk", "left_hip", "left_bracket", "thigh passing"), "swing": ("left_bracket", "left_thigh")}[which]}


# ---------------------------------------------------------------- the ways, left leg
Z, Y = (0, 0, 1), (0, 1, 0)
TIE = (-66, 41, 50), (0.7, 0.2, -0.68)  # on the trunk, before the cable to the knee goes into its loop at the hip
ROOF = ((-39, 83, 20.0), (0.545, 0.839, 0)), ((-28, 101.7, 20.0), (0, 1, 0))  # the hip bracket's two ties
THIGH = (-33, 117.4, -42), (0.5, 0, -0.866)  # the outer thigh plate's tie
LOOPS = {
    # name: joints, the body it is told on, start, end, length in mm, room, fields with extra room, a first idea of its way
    "knee": (("left_hip_yaw", "left_hip_roll"), (TURNS, TURNS), "trunk", ("trunk", *TIE), ("left_bracket", *ROOF[0]), 100, ROOM,
             (("trunk", 0.6), ("left_hip", 0.6), ("left_bracket", 0.5), ("thigh passing", 0.6)),
             [(-66, 41, 50), (-59, 43, 43), (-54, 48, 36), (-51, 56, 32), (-49, 67, 28), (-46, 77, 25), (-39, 83, 19.9)]),
    "swing": (("left_hip_pitch",), (SWINGS,), "left_thigh", ("left_bracket", *ROOF[1]), ("left_thigh", *THIGH), 95, ROOM,
              (("left_bracket", 0), ("left_thigh", 0)),
              [(-28, 101.7, 19.9), (-30, 110, 20), (-37, 116, 18), (-45, 118.5, 15), (-52, 119, 9), (-55, 119, 0), (-55, 118.5, -9), (-51, 118, -17), (-46, 118, -25), (-40, 117.5, -32), (-33, 117.3, -42)]),
}  # fmt: skip

LEADS = {
    # name: the body it lies on, start, the way out there, end, the way out there. A plug's own way out, or along the cable at a tie
    "board to turn": ("trunk", "power_board.left hip", None, "left_hip_yaw_servo.a", None),
    "board to tie": ("trunk", "power_board.left knee", None, TIE[0], tuple(-way for way in TIE[1])),
    "tie to knee": ("left_thigh", *THIGH, "left_knee_servo.b", None),
}


def solve(name: str) -> tuple[str, dict]:
    from lead_wire import loop, spread

    if name in LEADS:
        return solve_lead(name)
    names, angles, on, start, end, long, room, near, guess = LOOPS[name]
    known = fields("swing" if name == "swing" else "knee")
    shapes, told = loop(names, angles, on, start, end, long, room, [(which.replace("thigh passing", "left_bracket"), known[which], more) for which, more in near],
                        spread(np.array(guess, float), round(long / 3) + 1), soft=SOFT)  # fmt: skip
    worst = min(told, key=lambda one: one[1]), min(told, key=lambda one: one[2])
    print(f"{name}: tightest bend {worst[0][1]:.1f} mm at {tidy(worst[0][0])}, least room {worst[1][2]:.1f} mm at {tidy(worst[1][0])}, length off by {max(abs(one[3] - long) for one in told):.1f} mm", flush=True)
    rows = [shapes[at].round(1).tolist() for at in sorted(shapes)]  # sorted: the first joint's angles rise slowest
    return name, {"joints": names, "on": on, "angles": angles, "points": rows}


def solve_lead(name: str) -> tuple[str, dict]:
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
    return name, {"on": on, "points": [line.round(1).tolist()]}


def tidy(values) -> tuple[float, ...]:
    return tuple(round(float(value), 1) + 0.0 for value in values)


def get(name: str, side: str, thin=None) -> tuple:
    """One of the ways, for a wire's `via`, without the last 3 mm at each end: those are ties or plugs. The right hip's joints count the other way, so its angles change their sign and their order."""
    one, right = json.loads(FILE.read_text(encoding="utf-8"))[name], side == "right"
    on = one["on"].replace("left", side)
    cut = 2 if "joints" in one else 1
    shapes = [tuple((x, -y if right else y, z) for x, y, z in shape[cut:-cut]) for shape in one["points"]]
    if "joints" not in one:
        return tuple((on, point, thin) if thin else (on, point) for point in shapes[0])
    names = tuple(name.replace("left", side) for name in one["joints"])
    angles = tuple(tuple(0.0 - angle for angle in reversed(row)) if right else tuple(row) for row in one["angles"])
    return (Loop(names, on, angles, tuple(reversed(shapes) if right else shapes), thin),)


def to_the_knee(side: str) -> tuple:
    """From the power board over the hip bracket's roof and down the outside of the thigh, under its cover."""

    def tie(on, at, thin=None):
        """The cable is straight for 3 mm on both sides of a tie, and flat on what it is tied to."""
        found = []
        for far in (-3, 0, 3):
            x, y, z = (float(value) for value in np.array(at[0]) + far * np.array(at[1]) / np.linalg.norm(at[1]))
            found.append((f"{side}_{on}" if on != "trunk" else on, (round(x, 2), round(-y if side == "right" else y, 2), round(z, 2)), *([thin] if thin else [])))
        return found

    first, second = ROOF
    return (*get("board to tie", side), *tie("trunk", TIE), *get("knee", side), *tie("bracket", first, Z), *tie("bracket", second, Z), *get("swing", side), *tie("thigh", THIGH, Y), *get("tie to knee", side))


def main():
    known = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    wanted = [name for name in [*LOOPS, *LEADS] if name in sys.argv[1:]] or [*LOOPS, *LEADS]
    with ProcessPoolExecutor(2) as pool:
        known |= dict(pool.map(solve, wanted))
    text = json.dumps(known, sort_keys=True, separators=(",", ":"))
    FILE.write_text(text.replace("],[[", "],\n[[").replace('},"', '},\n"') + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
