"""What the printed parts have to carry, as data. LOADS.md explains the numbers and says how far to trust them.

    python loads.py                   the tables: every joint, every shell part
    python loads.py shin              every joint of one moving section, case by case
    python loads.py short             one line for each joint, as in LOADS.md
    python loads.py short old.json    and how much harder each joint bends than with other loads

    import loads
    loads.CASES["fall"].needs                                       the margin a part needs in a fall
    loads.sections("left_shin", "fall")                             [{"left_knee": six numbers, "left_ankle": ...}, ...]
    loads.on_part({"horn": On("left_knee", "child", "drive"), "servo": REST}, "fall")
    loads.pushes("head_hood", "getup")                              where the floor hits a shell part, and how hard

Plain Python and numpy. Millimeters, newtons, N*mm. Robot coordinates: x forward, y to the robot's left, z up, straight-legged.
Six numbers are a force and a moment about the robot's base point: Fx, Fy, Fz, Mx, My, Mz, pushing on the part.
The simulated loads are in loads.json as they came out, without any safety factor. The factor is `needs`.
training/measure_loads.py writes loads.json.
"""

import hashlib
import json
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent


@dataclass(frozen=True)
class Case:
    what: str
    needs: float  # strength over stress must be at least this
    often: bool = False  # millions of times, so the plastic tires
    normal: bool = True  # False: good to have, but not needed for normal use, because nobody is going to drop him


CASES = {
    "steps": Case("an ordinary hard step, walking and turning at every speed, 7,200 times an hour", 1.3, often=True),
    "walk": Case("the hardest moments of standing, looking around, walking and shoves it survives", 2.0),
    "getup": Case("getting up after a fall", 2.0),
    "stall": Case("a servo pushing its hardest on a full battery while something blocks it", 1.5),
    "fall": Case("knocked over from a stand or a walk, up to 1.6 m/s, or the power goes", 1.5),
    "drop10": Case("dropped 10 cm onto its feet", 1.5, normal=False),
    "drop20": Case("dropped 20 cm onto its feet: may bend, must not break", 1.0, normal=False),
}

ONE_BY_ONE = "walk", "getup", "fall"  # what normal use brings, again and again: here every single event counts

STALL = 3.09  # N*m, STS3215-C018: 30 kg*cm at 12 V, on a full 12.6 V battery

# joint: (drive horn, second support), where the two ends of the joint are held. The drive horn takes the torque. Force across
# the axis and sideways bending are shared like a shaft in two bearings. The push along the axis is shared evenly where both
# ends are horns; a ball bearing takes none of it.
JOINT_ENDS = {
    "left_hip_yaw": ((-19, 35, 48.5), (-19, 35, -16.9)), "right_hip_yaw": ((-19, -35, 48.5), (-19, -35, -16.9)),  # horn, bearing in trunk_bottom
    "left_hip_roll": ((-2.5, 35, 0), (-35.2, 35, 0)), "right_hip_roll": ((-2.5, -35, 0), (-35.2, -35, 0)),
    "left_hip_pitch": ((-35.1, 106.6, 0), (-35.1, 73.8, 0)), "right_hip_pitch": ((-35.1, -106.6, 0), (-35.1, -73.8, 0)),
    "left_knee": ((-35.1, 106.5, -78.7), (-35.1, 73.7, -78.7)), "right_knee": ((-35.1, -74.7, -78.7), (-35.1, -107.4, -78.7)),
    "left_ankle": ((-35.1, 106.4, -157.4), (-35.1, 73.6, -157.4)), "right_ankle": ((-35.1, -74.8, -157.4), (-35.1, -107.5, -157.4)),
    "neck_pitch": ((1, 16.6, 90), (1, -16.1, 90)), "head_pitch": ((1, 16.6, 156), (1, -16.1, 156)),
    "head_yaw": ((1, .1, 210.5), (1, .1, 177.7)), "head_roll": ((44.5, .1, 193.9), (-42.1, .1, 193.9)),  # horn, bearing in bearing_mount
}

# moving section: the joints that pull on it, and whether the section is on the joint's parent or child side
SECTIONS = {
    # payload: the battery, its cradle, the jack and the switch, shaken by the trunk they hang on
    "trunk": (("left_hip_yaw", "parent"), ("right_hip_yaw", "parent"), ("neck_pitch", "parent"), ("payload", "parent")),
    "hip": (("hip_yaw", "child"), ("hip_roll", "parent")),
    "bracket": (("hip_roll", "child"), ("hip_pitch", "parent")),
    "thigh": (("hip_pitch", "child"), ("knee", "parent")),
    "shin": (("knee", "child"), ("ankle", "parent")),
    "foot": (("ankle", "child"),),
    "neck_lower": (("neck_pitch", "child"), ("head_pitch", "parent")),
    "neck_upper": (("head_pitch", "child"), ("head_yaw", "parent")),
    "neck_yaw": (("head_yaw", "child"), ("head_roll", "parent")),
    "head": (("head_roll", "child"),),
}
BEARING = ("left_hip_yaw", "right_hip_yaw", "head_roll")  # their second support is a ball bearing
LEGS = ("hip", "bracket", "thigh", "shin", "foot")
OTHER = {"left": "right", "right": "left"}
SIX = np.array([1, 1, 1, 1000, 1000, 1000])  # N and N*m to N and N*mm


@dataclass(frozen=True)
class On:
    """One joint's load on a part. side: which side of the joint the part is on. end: the drive horn, the second support, or both."""

    joint: str
    side: str = "child"
    end: str = "both"


REST = "rest"  # this connection takes whatever is left over


@cache
def data() -> dict:
    return json.loads((HERE / "loads.json").read_text(encoding="utf-8"))


def mirror(w):
    """The same load on the other side of the robot."""
    return np.asarray(w, float) * [1, -1, 1, -1, 1, -1]


def split(w, joint: str) -> dict:
    """A joint's load, shared between its two ends."""
    if joint not in JOINT_ENDS:
        return {"both": w}
    p, q = (np.array(x, float) for x in JOINT_ENDS[joint])
    d = q - p
    a = d / np.linalg.norm(d)
    force, moment = w[:3], w[3:] - np.cross(p, w[:3])
    twist = (moment @ a) * a
    second = np.cross(moment - twist, d) / (d @ d)
    if joint not in BEARING:
        second = second + (force @ a) / 2 * a
    first = force - second
    return {"drive": np.r_[first, np.cross(p, first) + twist], "second": np.r_[second, np.cross(q, second)], "both": w}


def recording() -> str:
    """Names the recording loads.json came from, so that nobody takes the single events of another one."""
    return hashlib.sha256(json.dumps(data()["sections"]).encode()).hexdigest()[:12]


@cache
def single_events() -> dict | None:
    """Every single walk, get-up and fall of that recording: {"trunk": {"fall 12": rows, ...}, "left_shin": ...}. The right leg's rows are
    mirrored to the left. measure_loads.py writes them into _out, for they are too large for the repo. None if they aren't there."""
    file = HERE / "_out" / "single_events.json"
    found = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    return found["sections"] if found.get("recording") == recording() else None


def side_of(name: str) -> tuple[str, str]:
    """"left_shin" is "left" and "shin", "trunk" is "" and "trunk"."""
    side, _, rest = name.partition("_")
    return (side, rest) if side in OTHER else ("", name)


def turned(name: str) -> str:
    """The same joint or section on the other side of the robot."""
    side, rest = side_of(name)
    return f"{OTHER[side]}_{rest}" if side else name


def moments(name: str, rows: list, other_way=False) -> list[dict]:
    """Rows of a moving section as {joint: six numbers}. All joints of a row happen at the same time. other_way: in the mirror image."""
    side, key = side_of(name)
    joints = [f"{side}_{j}" if side else j for j, _ in SECTIONS[key]]
    if other_way:
        joints = [turned(j) for j in joints]
    flip = mirror if (side == "right") != other_way else np.asarray
    return [{j: flip(w) for j, w in zip(joints, np.array(row, float).reshape(-1, 6) * SIX)} for row in rows]


def sections(name: str, case: str) -> list[dict]:
    """Every moment kept in loads.json for one moving section: {joint: six numbers}."""
    return moments(name, data()["sections"][side_of(name)[1]][case])


def section_of(loads: dict) -> str:
    """The moving section that has all the joints which load a part."""
    need = {(o.joint, o.side) for v in loads.values() if v != REST for o in (v if isinstance(v, list) else [v])}
    for key, joints in SECTIONS.items():
        for side in ("left_", "right_") if key in LEGS else ("",):
            if need <= {(side + j, s) for j, s in joints}:
                return side + key
    raise ValueError(f"no moving section has all of {sorted(need)}")


def shared(loads: dict, moment: dict) -> dict:
    """{connection: On(...) or [On, On] or REST} and a moment of its section turned into {connection: six numbers}. REST is left out."""
    wants = {k: v if isinstance(v, list) else [v] for k, v in loads.items() if v != REST}
    return {k: sum(split(moment[o.joint], o.joint)[o.end] for o in v) for k, v in wants.items()}


def on_part(loads: dict, case: str) -> list[dict]:
    """The hardest moments of a case, each as {connection: six numbers}. In the body, neck and head also their mirror images: he may
    fall to either side, and those parts aren't the same on both. For a leg, loads.json has the moments of both legs."""
    name = section_of(loads)
    rows = data()["sections"][side_of(name)[1]][case]
    found = moments(name, rows) + ([] if side_of(name)[0] else moments(name, rows, other_way=True))
    return [shared(loads, moment) for moment in found]


def events_on(loads: dict, case: str) -> dict[tuple[str, str], list[dict]]:
    """Every single event of a case as this part gets it, {("fall 12", "as it was"): [{connection: six numbers}, ...], ...}, and in the
    mirror image. For a leg that is what the other leg got."""
    name, events = section_of(loads), single_events()
    leg = side_of(name)[0]
    ways = {"as it was": (name, False), "mirrored": (turned(name), False) if leg else (name, True)}
    return {
        (event, way): [shared(loads, moment) for moment in moments(name, rows, other_way=turn)]
        for way, (where, turn) in ways.items()
        for event, rows in events[where].items()
        if event.split()[0] == case
    }


def pushes(part: str, case: str) -> list[tuple]:
    """Where the floor hits a shell part in one case: [(force, place), ...], hardest first. Empty if it never does."""
    return [(np.array(r[:3], float), np.array(r[3:], float)) for r in data()["shell"].get(part, {}).get(case, [])]


def tables(only: str = "") -> str:
    """The joints and shell parts, for reading. Every number is the middle event / 99% / the worst."""
    d, out = data()["summary"], []
    three = lambda v: " / ".join(f"{x:.3g}" for x in v)
    joints = [j for j in next(iter(d.values())) if j not in ("events", "floor", "shell")]
    if only:
        joints = [j for j in joints if j in {j.removeprefix("left_") for j, _ in SECTIONS[only]}]
    out += ["| Joint | Case | Force, N | Moment, N·m | Lasts, ms |", "|---|---|---|---|---|"]
    out += [f"| {j.replace('_', ' ')} | {c} | {three(d[c][j]['N'])} | {three(d[c][j]['Nm'])} | {d[c][j]['ms']:.0f} |" for j in joints for c in d]
    if not only:
        out += ["", "| Shell part | Case | Hit in | Push, N | Lasts, ms |", "|---|---|---|---|---|"]
        names = sorted({p for c in d for p in d[c]["shell"]}, key=lambda p: -max(d[c]["shell"].get(p, {"N": [0]})["N"][-1] for c in d))
        out += [f"| {p} | {c} | {s['share']:.0%} | {three(s['N'])} | {s['ms']:.0f} |" for p in names for c in d if (s := d[c]["shell"].get(p))]
    return "\n".join(out)


def short(other: str = "") -> str:
    """Force in N, then bending and twisting in N·m: the middle of all ordinary walks, and 99 of 100 of everything else."""
    d, cases = data()["summary"], [c for c in CASES if c in data()["summary"]]
    which = lambda c: 0 if c == "steps" else 1
    joints = [j for j in d["steps"] if j not in ("events", "floor", "shell")]
    name = lambda j: j.replace("_", " ").capitalize()
    out = ["| Joint | " + " | ".join(cases) + " |", "|---" * (len(cases) + 1) + "|"]
    out += [f"| {name(j)} | " + " | ".join(f"{d[c][j]['N'][which(c)]:.0f}, {d[c][j]['Nm'][which(c)]:.1f}" for c in cases) + " |" for j in joints]
    out += ["", "How many: " + ", ".join(f"{d[c]['events']} {c}" for c in cases)]
    if other:
        old = json.loads(Path(other).read_text(encoding="utf-8"))["summary"]
        out += ["", f"Bending against {other}:", *out[:2]]
        out += [f"| {name(j)} | " + " | ".join(f"{d[c][j]['Nm'][which(c)] / old[c][j]['Nm'][which(c)]:.2f}" for c in cases) + " |" for j in joints]
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(short(*sys.argv[2:]) if sys.argv[1:2] == ["short"] else tables(*sys.argv[1:]))
