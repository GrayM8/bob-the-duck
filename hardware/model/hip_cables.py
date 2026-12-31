"""The ways of the cables through the hips, with a loose loop at every joint. The left ones; the right ones are their mirror image.

    uv run hip_cables.py                    finds all of them again and writes hip_cables.json. Takes some minutes
    uv run hip_cables.py "tie to knee"      only this one
    uv run hip_cables.py --worst            how long the loose ones last if a cable is cut 3 mm too short or too long, for
                                            springy and for soft ones. Takes an hour, or some minutes with --at-once 10

Run it after a change to the body cover, the hip carrier, the hip bracket or the thigh plates. wire_check.py then says
whether they are clear of everything. The guesses below only say on which side of a part a cable goes by.
"""

import argparse
import contextlib
import io
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np

from core import Loop

FILE = Path(__file__).with_suffix(".json")
SOFT = 6.3  # mm, the tightest bend asked for. 6 is the least for a servo cable
ROOM = 2.5  # mm from the middle of the cable to anything solid: half its width and a little more, because loose wires may lie any way round
HALF = 0.5  # how far a cable is thought to keep the shape it has at rest, see lead_wire.loop(). Nobody has measured it: `--worst` tries all of it, from 0 to 1
APART = 2.4  # mm between the middles of two cables
INSIDE = 1.9  # mm: the wires are straight for this long inside a plug's housing
TURNS = (-20.1, -13.0, -6.0, 0.0, 6.0, 13.0, 20.1)  # degrees, for turning and leaning
LEANS = tuple(sorted((*TURNS, -4.5, -3.0)))  # around there, with the leg turned out, the knee's cable passes the corner of the cover's opening
SWINGS = tuple(range(-70, 11, 5)) + (12,)
TURN, LEAN, SWING = "left_hip_yaw", "left_hip_roll", "left_hip_pitch"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)  # ways a flat cable's thin side faces
SLOPE = (-0.7, 0.7, 0)  # flat on the slope at the fin's edge
OVER, INTO = (0, 0.4, 0.92), (0.34, 0.94, 0)  # and of the hip swing servo's cable above the bracket's roof and in the opening there
PAST = (0, 0.7, 0.7)  # and of the knee's cable where it passes the cover's edge
UNDER = 25  # from this point on the knee's cable lies flat on the roof, or it wouldn't pass under the swing servo's cable

# Where cables are tied down, and which way they run there
LEAN_TIE = (-65.7, 37.3, 52), (0, 0, -1)  # on the trunk: flat on the front of the back cage's fin
KNEE_TIE = (-71.7, 39.7, 50.5), (0.25, 0.25, -0.935)  # on the trunk: flat on the slope at the fin's outer edge
LEAN_BED = (-46.0, 32.5, 22), (0, 0, -1)  # on the upper hip block's finger, right behind the plug: down, so that turning the hip twists the loop above it
SWING_BED = (-46.8, 41.5, 22), (0, 0.25, 0.97)  # on the same finger, for the cable that goes on from there
CLIP = (-23, 62.4, 12.5), (0, 0, -1)  # on the hip bracket, flat on the back of its wall
LEAN_PLUG, SWING_PLUG, CLIP_PLUG = (-41.5, 30.05, 13.23), (-41.5, 39.95, 13.23), (-21.76, 68.6, 4.88)  # the mouths of the plugs behind these three
ROOF = ((-39, 83, 20.0), (0.545, 0.839, 0)), ((-28, 101.7, 20.0), (0.766, 0.643, 0))  # on the hip bracket
THIGH = (-33, 117.4, -42), (0.5, 0, -0.866)  # on the outer thigh plate
COVER_BLOCK = (-66.4, 37.8, 80), (-54.5, 62, 88)  # where the middle cover pushes on the rear edge of the front deck's roof when he lands on his back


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
    limp: float = 0.0  # how far it keeps the shape it has at rest: see lead_wire.loop()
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
    shut: tuple = ()  # boxes it stays out of, told by two corners each


LOOPS = {
    "turn to lean": Loose(
        (TURN,), (TURNS,), "trunk", ("trunk", *LEAN_TIE), ("left_hip", *LEAN_BED), 51,
        (("trunk", (), 0), ("left_hip", (), 0.3), ("trunk", ("left_bracket",), 0.5)),
        ((-65.7, 37.3, 52), (-65, 37.6, 44), (-58, 37.5, 39), (-51.5, 35, 37), (-47.1, 33, 30), LEAN_BED[0]), piece=2.2, room=((0, 0.8), (0.25, ROOM), (0.72, ROOM), (1, 0.8)), limp=HALF),  # it lies on what holds it
    "lean to swing": Loose(
        (LEAN,), (LEANS,), "left_hip", ("left_hip", *SWING_BED), ("left_bracket", *CLIP), 86,
        (("left_hip", (), 1.0), ("left_bracket", (), 0), ("left_hip", ("trunk",), 1.2), ("left_bracket", ("left_thigh", "left_shin"), 1.0)),
        (SWING_BED[0], (-48, 44, 26), (-48.5, 48, 28.5), (-49, 54, 29.5), (-48, 60, 33), (-44, 67, 37), (-38, 72, 38), (-32, 73, 37), (-28, 71, 33), (-25, 66, 24), (-23.5, 63, 18), CLIP[0]),
        box=((-75, 18, -16), (-8, 92, 60)), step=0.5, piece=1.9, limp=HALF, soft=7.4, beside=(("knee at the hip", 1.9),),
        room=((0, -0.25), (0.15, 1.0), (0.28, 1.0), (0.34, 2.0), (0.42, 3.5), (0.64, 3.5), (0.70, 1.2), (0.77, 1.8), (0.88, 1.8), (0.94, 1.0), (1, 1.0))),  # it lies on the finger first. Above the roof the knee's cable passes under it, and in the opening its outer wires need room
    "knee at the hip": Loose(
        (TURN, LEAN), (TURNS, LEANS), "trunk", ("trunk", *KNEE_TIE), ("left_bracket", *ROOF[0]), 96,
        (("trunk", (), 0.4), ("left_hip", (), 0.4), ("left_bracket", (), 0.8), ("left_bracket", ("left_thigh", "left_shin"), 0.6)),
        ((-71.7, 39.7, 50.5), (-68, 45, 38), (-61, 49, 28), (-57, 55, 21), (-53, 64, 20), (-47, 75, 22), (-39, 83, 20)), beside=("turn to lean", ("lean to swing", 1.9)), limp=HALF,
        room=((0, 0.4), (0.15, ROOM), (0.86, ROOM), (1, 0.1))),
    "knee at the thigh": Loose(
        (SWING,), (SWINGS,), "left_thigh", ("left_bracket", *ROOF[1]), ("left_thigh", *THIGH), 104,
        (("left_bracket", (), 0), ("left_thigh", (), 0), ("left_thigh", ("left_shin",), 0)),
        ((-28, 101.7, 20), (-30, 110, 20), (-37, 116, 18), (-45, 118.5, 15), (-52, 119, 9), (-55, 119, 0), (-55, 118.5, -9), (-51, 118, -17), (-46, 118, -25), (-40, 117.5, -32), (-33, 117.4, -42)),
        box=((-110, 50, -90), (30, 135, 60)), limp=HALF),
}  # fmt: skip

LEADS = {
    # Along a tie the way out is along the cable
    "turn to tie": Lead("trunk", "left_hip_yaw_servo.b", None, LEAN_TIE[0], tuple(-way for way in LEAN_TIE[1]), rooms=(2.6, 2.0, 1.6, 1.3), wide=3.0, shut=(COVER_BLOCK,)),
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
        """The bits it goes round, as they lie at these angles. If one also moves with another joint: at all of that joint's angles."""
        pose, found = dict(zip(one.joints, at)), []
        for other in one.beside:
            other, apart = (other, one.apart) if isinstance(other, str) else other
            shape = known[other]
            for angles, line in zip(product(*shape.get("angles", ())), shape["points"]):
                there = dict(zip(shape.get("joints", ()), angles))
                if any(pose.get(joint, angle) != angle for joint, angle in there.items()):
                    continue
                moved, line = joints.pose(pose | there), np.array(line)
                turn, shift = between(moved[one.on], moved[shape["on"]])
                found.append((spread(line, int(length(line)) + 2) @ turn.T + shift, apart))
        return found

    flat = None
    if one.flat:
        (a, b), (thin, half) = lying(one, points), one.flat[2:4]
        flat = np.arange(a, b), thin if callable(thin) else np.array(thin, float), half
        if one.flat[4:]:  # its outer wires count all along. Where it isn't told how it lies, it just goes along without twisting
            told = [(n, np.array(thin, float)) for n in range(a, b)]
            flat = np.arange(2, points - 2), lambda line, told=told: places(line, told)[0][np.minimum(np.arange(points), points - 2), :, 1], half

    shapes, told = loop(one.joints, one.angles, one.on, one.start, one.end, one.long, room, near, spread(np.array(one.guess, float), points), soft=one.soft, others=others, ends=one.ends, limp=one.limp,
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
    for low, high in one.shut:
        room.shut(low, high)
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
TRIED: dict = {}  # bits to use instead of those in the file, for --worst


def read(file: Path = FILE) -> dict:
    known = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    return known | TRIED if file == FILE else known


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

        for number, at in enumerate(product(*one["angles"])):
            moved = joints.pose(dict(zip(one["joints"], at)))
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


def tie(side: str, on: str, at: tuple, thin=None, half: float = 3) -> list[tuple]:
    """The cable is straight for some mm on both sides of a tie, and flat on what it is tied to."""
    found, flip = [], -1 if side == "right" else 1
    for far in (-half, 0, half):
        x, y, z = (float(value) for value in np.array(at[0]) + far * np.array(at[1]) / np.linalg.norm(at[1]))
        found.append((f"{side}_{on}" if on != "trunk" else on, (round(x, 2), round(flip * y, 2), round(z, 2)), *([(thin[0], flip * thin[1], thin[2])] if thin else [])))
    return found


def corner(side: str, on: str, start, way, end) -> list[tuple]:
    """A quarter turn that never moves: from a holding point, where the cable runs this way, into a plug's mouth."""
    start, way, across = np.array(start, float), np.array(way, float) / np.linalg.norm(way), np.array(end, float) - start
    along, aside = across @ way, across - way * (across @ way)
    round_ = min(along, np.linalg.norm(aside))  # as wide as it gets
    ahead, flip = max(along - round_, 0), np.array([1, -1 if side == "right" else 1, 1])
    line = [start + way * (ahead + round_ * np.sin(t)) + aside * (1 - np.cos(t)) for t in np.radians((0, 30, 60, 90) if ahead > 1 else (30, 60, 90))]
    return [(f"{side}_{on}", tuple(float(x) for x in np.round(point * flip, 2))) for point in line]


def to_the_knee(side: str) -> tuple:
    """From the fin on the back cage over the hip bracket's roof and down the outside of the thigh, under its cover."""
    first, second = ROOF
    count = len(read()["knee at the hip"]["points"][0])
    return (*tie(side, "trunk", KNEE_TIE, SLOPE), *get("knee at the hip", side, 2, count - 10), *get("knee at the hip", side, 10, count - 14, PAST), *get("knee at the hip", side, 14, count - UNDER), *get("knee at the hip", side, UNDER, 2, Z, "left_bracket"), *tie(side, "bracket", first, Z), *tie(side, "bracket", second, Z),
            *get("knee at the thigh", side, 2, 2), *tie(side, "thigh", THIGH, Y), *get("tie to knee", side, 1, 1))  # fmt: skip


def short(servo: str) -> tuple | None:
    """The way of the cable that ends in one of the hip's servos, from the servo before it. None for other servos."""
    side, _, name = servo.partition("_")
    if name == "hip_roll_servo":
        return (*get("turn to tie", side, 1, 1), *tie(side, "trunk", LEAN_TIE, X, 2.2), *get("turn to lean", side, 2, 2), *tie(side, "hip", LEAN_BED, X, 2), *corner(side, "hip", (-46, 32.5, 20), LEAN_BED[1], LEAN_PLUG))
    if name == "hip_pitch_servo":
        name, count = "lean to swing", len(read()["lean to swing"]["points"][0])
        return (*reversed(corner(side, "hip", (-46.8, 41, 20), SWING_BED[1], SWING_PLUG)), *tie(side, "hip", SWING_BED, X, 2), *get(name, side, 2, count - 13),
                *get(name, side, 13, count - 22, OVER, "left_bracket"), *get(name, side, 22, 8), *get(name, side, count - 8, 5, INTO, "left_bracket"), *get(name, side, count - 5, 2),
                *tie(side, "bracket", CLIP, Y, 1.5), *corner(side, "bracket", (-23, 62.4, 11), CLIP[1], CLIP_PLUG))  # fmt: skip
    return None


CABLE = {"turn to lean": "left_hip_roll_servo_cable", "lean to swing": "left_hip_pitch_servo_cable", "knee at the hip": "left_knee_cable", "knee at the thigh": "left_knee_cable"}


def tried(task: tuple[str, float, float]) -> tuple:
    """One loose bit with another length and springiness: the hours its cable lasts, with thin and with ordinary strands.

    Nothing keeps it from bending sharply here, because nothing does so in the real one."""
    import wire_life
    from robot import robot

    name, more, limp = task
    one = LOOPS[name]
    TRIED.clear()
    with contextlib.redirect_stdout(io.StringIO()) as said:
        TRIED[name] = found = solve(name, replace(one, long=one.long + more, limp=limp, soft=0), read())
    longs = [np.linalg.norm(np.diff(shape, axis=0), axis=1).sum() for shape in np.array(found["points"])]
    if max(longs) - min(longs) > 1:  # it would have to stretch: too short, or no room for it
        return (*task, 0, 0, f"Doesn't reach: {min(longs):.1f} to {max(longs):.1f} mm long.")
    plan = robot()
    hours = []
    for strand in (wire_life.FINE, wire_life.ORDINARY):
        lasts = wire_life.lasts(plan, [wire for wire in plan.wires if wire.id == CABLE[name]], strand, ("straight", "curves"))
        hours.append(min((one[0] for wires in lasts.values() for one in wires.values()), default=float("inf")))
    return (*task, *hours, said.getvalue().strip().partition(": ")[2])


def worst(names: list[str], at_once: int):
    tasks = [(name, more, limp) for name in names for more in (-3, 0, 3) for limp in (0, HALF, 1)]
    with ProcessPoolExecutor(at_once) as pool:
        found = []
        for one in pool.map(tried, tasks):
            found.append(one)
            print("{}, {:+} mm, keeps {} of its shape: {:,.0f} hours with thin strands, {:,.0f} with ordinary ones. {}".format(*one), flush=True)
    for name in names:
        print(f"{name}: at least {min(one[3] for one in found if one[0] == name):,.0f} hours with thin strands, {min(one[4] for one in found if one[0] == name):,.0f} with ordinary ones")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="only these")
    parser.add_argument("--worst", action="store_true")
    parser.add_argument("--at-once", type=int, default=1)
    args = parser.parse_args()
    if args.worst:
        return worst([name for name in LOOPS if name in args.names] or [*LOOPS], args.at_once)
    wanted = [name for name in [*LOOPS, *LEADS] if name in args.names] or [*LOOPS, *LEADS]
    for name in wanted:  # one after the other: the knee's cable goes round the short ones
        known = read()
        write(known | {name: solve(name, LOOPS[name], known) if name in LOOPS else solve_lead(name, LEADS[name], known)})


if __name__ == "__main__":
    import hip_cables  # the one that robot.py uses too. This file run by itself would be a second one, and --worst would try nothing

    hip_cables.main()
