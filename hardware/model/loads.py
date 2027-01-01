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
    hardest: float | None = None  # if given, `needs` counts for 99 of 100 events, and this for the hardest one of all
    often: bool = False  # millions of times, so the plastic tires
    normal: bool = True  # False: good to have, but not needed for normal use, because nobody is going to drop him


CASES = {
    "steps": Case("an ordinary hard step, walking and turning at every speed, 7,200 times an hour", 1.3, often=True),
    "walk": Case("the hardest moments of standing, looking around, walking and shoves it survives", 2.0),
    "getup": Case("getting up after a fall", 2.0),
    "stall": Case("a servo pushing its hardest on a full battery while something blocks it", 1.5),
    "fall": Case("knocked over from a stand or a walk, up to 1.6 m/s, or the power goes", 1.5, hardest=1.2),
    "drop10": Case("dropped 10 cm onto its feet", 1.5, normal=False),
    "drop20": Case("dropped 20 cm onto its feet: may bend, must not break", 1.0, normal=False),
}

# The hardest of 900 falls is a lottery: every new recording has another one, up to 30% harder or softer
MAY_MISS = 0.01  # so this share of the events may be below `needs` if a case has `hardest`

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
    # What hangs on the trunk counts like a joint: its own weight, shaken in a fall, and the floor's hits on it.
    # payload: the battery, its cradle, the jack and the switch. The rest are the body covers
    "trunk": (
        *((joint, "parent") for joint in ("left_hip_yaw", "right_hip_yaw", "neck_pitch")),
        *((group, "parent") for group in ("payload", "tail", "rear_belly", "front_belly", "top_covers")),
    ),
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
# Where the trunk's covers push on the frame when the floor hits them, in N for each N of the hit, with tail, middle and rear belly as one
# piece that leans on a stiff frame. cover: {place: (a point on the robot's left, the push there if the hit is on the left too, the push there
# if it's on the right)}. A screw has only one place. They come from cover_break.py, with large bends and at 0.7 to 1 times the force of the
# hardest falls. The tail's lower edge leans on the belly's lip, and it doesn't touch the battery cradle.
# - "tail" and "rear_belly" are hits straight from behind.
# - "tail edge" and "rear_belly edge" are hits at 22 degrees from the side, and "tail corner" one at 38. What is between two of them gets a
#   share of both.
# - If tail and belly are hit at the same moment, both count. "both edges" comes on top, for each N of the weaker one, when that's on their
#   edges: together they pull harder at the hooks than one after the other.
# - "rear_belly up" and "rear_belly edge up" are for each N upward beyond UP, and "steep" beyond STEEP. Most hits on the belly point up by
#   about a third. The hooks slope, so it pushes them forward too and takes load off the hip carrier.
# - "rear_belly side" is for what a hit on the belly has sideways beyond its edge's 22 degrees. This one is still a linear calculation.
# "carrier" are the belly's two feet on the hip carrier's back: half of their sum at each. See FEET.
SHARES = {
    "tail": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.217, 0, 0), (0.217, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.119, 0, 0.119), (0.119, 0, 0.119)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.081), (0, 0, -0.081)),
        "carrier": ((-43, 9.2, -20), (0.161, 0, 0), (0.161, 0, 0)),
        "cradle's back": ((-145.1, -15, 44), (0, 0, 0)),  # see TOUCHES
    },
    "tail edge": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.324, 0, 0), (0.27, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.159, 0, 0.159), (0.022, 0, 0.022)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.035), (0, 0, 0)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.027), (0, 0, -0.019)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.176, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.127, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.072, 0, 0), (0.072, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.056, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.039, -0.101, 0.054)),
    },
    "tail corner": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.178, 0, 0), (0.235, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.037, 0, 0.037), (0.146, 0, 0.146)),
        "front hook": ((-17.25, 48.7, 77.2), (-0.018, 0, 0.018), (0, 0, 0)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.026), (0, 0, -0.135)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.039), (0, 0, -0.019)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.241, 0), (0, 0, 0)),
        "tower": ((-109.5, 21.35, 71.7), (0, 0, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.185, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.114, 0, 0), (0.114, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.101, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.062, -0.185, 0.019)),
    },
    "both edges": {
        "roof edge": ((-59.1, 41.3, 83.6), (-0.135, 0, 0), (-0.071, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.154, 0, 0.154), (0.071, 0, 0.071)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.12), (0, 0, -0.084)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, 0.027), (0, 0, 0.017)),
        "roof side": ((-49.7, 49.8, 83.5), (0, 0.015, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (-0.0355, 0, 0), (-0.0355, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.01, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.042, -0.017, -0.047)),
    },
    "rear_belly": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.123, 0, 0), (0.123, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.038, 0, 0.038), (0.038, 0, 0.038)),
        "carrier": ((-43, 9.2, -20), (0.338, 0, 0), (0.338, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0, 0, -0.023)),
    },
    "rear_belly edge": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.17, 0, 0), (0.1, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.052, 0, 0.052), (0, 0, 0)),
        "front hook": ((-17.25, 48.7, 77.2), (-0.018, 0, 0.018), (0, 0, 0)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, 0), (0, 0, -0.009)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.073, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.028, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.272, 0, 0), (0.272, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.075, -0.274, 0)),
    },
    "rear_belly up": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.053, 0, 0), (0.053, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.43, 0, 0.43), (0.43, 0, 0.43)),
        "carrier": ((-43, 9.2, -20), (-0.453, 0, 0), (-0.453, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0, 0, 0.089)),
    },
    "rear_belly edge up": {
        "roof edge": ((-59.1, 41.3, 83.6), (-0.013, 0, 0), (0.222, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.697, 0, 0.697), (0.147, 0, 0.147)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.07, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.134, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (-0.438, 0, 0), (-0.438, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.101, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (-0.082, 0.17, 0.124)),
    },
    "rear_belly edge steep": {
        "roof edge": ((-59.1, 41.3, 83.6), (-0.169, 0, 0), (0.093, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (1.142, 0, 1.142), (0.045, 0, 0.045)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.291), (0, 0, 0)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.335, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.012, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.0345, 0, 0), (0.0345, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.075, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (-1.008, 0.292, 0.139)),
    },
    "rear_belly side": {
        "front hook": ((-17.25, 48.7, 77.2), (-0.746, 0, 0.746), (0, 0, 0)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.781), (0, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0, 0, 0), (0.419, 0, 0.419)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.242), (0, 0, -0.158)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.263, 0), (0, 0, 0)),
        "roof edge": ((-59.1, 41.3, 83.6), (0, 0, 0), (0.362, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.18, 0, 0), (0.18, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.251, 0), (0, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.023, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (-0.162, -0.486, 0.017)),
    },
    "front_belly": {
        "foot": ((12.8, 0, -22.8), (-1.98, 0, 0)),
        "front belly screw": ((9, 0, -26.9), (0.98, 0, -1.16)),
    },
    "top_covers": {"front hook": ((-17.25, 48.7, 77.2), (-0.5, 0, 0), (-0.5, 0, 0))},
}
# In the recording a cover is as stiff from every side. But the rear belly gives 2.5 times as much sideways as forward, 180 N/mm instead of 460,
# so the sideways part of a hit is only as hard as the root of that
SIDE = {"rear_belly": 0.63}
EDGE, CORNER = 0.415, 0.787  # sideways part of a hit on the tail's edge and corner, for each N forward. The belly's edge has the same as the tail's
UP, STEEP = 0.06, 0.324  # N upward for each N forward: the hits behind SHARES have the first in them, "edge up" is worked out for the second
# The belly's two feet are only 18 mm apart. When the hit isn't in the middle, one of them gets up to this much of what both push, and a
# small change decides which one. So for the hip carrier every hit counts both ways
FEET = 0.85
# Between the feet and the hip carrier's back there are 0 to 0.7 mm of air, depending on how the belly is screwed on. SHARES have 0.1 mm.
# With 0.6 mm this much of what presses on the back stays there, goes to the belly's screw, and to the roof's edges
LOOSE = {"carrier": 0.18, "belly screw": 0.79, "roof edge": 0.06}
TOUCHES = ("tail", "cradle's back", 600, 0.18)  # above 600 N the tail's wall bends in until it touches there, and passes on 18% of the rest
HIT_FROM = {"tail": -150, "rear_belly": -150, "front_belly": 60, "top_covers": 60}  # x of the cover's outside
HANGS_ON = {  # what holds a cover that isn't pushed from there
    "tail": ("tail screw",),
    "rear_belly": ("belly screw",),
    "front_belly": ("front belly screw",),
    "top_covers": ("front hook left", "front hook right"),
}
BEARING = ("left_hip_yaw", "right_hip_yaw", "head_roll")  # their second support is a ball bearing
LEGS = ("hip", "bracket", "thigh", "shin", "foot")
OTHER = {"left": "right", "right": "left"}
SIX = np.array([1, 1, 1, 1000, 1000, 1000])  # N and N*m to N and N*mm


@dataclass(frozen=True)
class On:
    """One joint's load on a part. side: which side of the joint the part is on. end: the drive horn, the second support, or both. For a
    cover, the place where it leans on the frame, see SHARES: "roof edge left", "tail screw"."""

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


def other_side(place: str) -> str:
    return " ".join(OTHER.get(word, word) for word in place.split())


def place_of(name: str) -> np.ndarray:
    """The point of "roof edge left" or "tail screw"."""
    bare = name.removesuffix(" left").removesuffix(" right")
    at = next(places[bare][0] for places in SHARES.values() if bare in places)
    return np.array(at, float) * ([1, -1, 1] if name.endswith(" right") else 1)


PLACES = {}  # cover: every place it can lean on or hang from
for _cover in HANGS_ON:
    _all = {place: at for hit, places in SHARES.items() if hit.startswith(_cover) for place, at in places.items()}
    PLACES[_cover] = [name for place, (_, *pushes) in _all.items() for name in ((f"{place} left", f"{place} right") if len(pushes) == 2 else (place,))]


def hit_at(w, cover: str) -> np.ndarray:
    """Where the line of a push passes a cover's outside."""
    force, moment = np.asarray(w[:3], float), np.asarray(w[3:], float)
    outside = np.array([HIT_FROM[cover], 0, 0])
    return outside + np.cross(force, moment - np.cross(outside, force)) / (force @ force)


def on_edge(w, cover: str) -> float:
    """How many N of a push from behind count as a hit on the edge. The rest is a hit straight from behind, on the corner or from the side."""
    if w is None or w[0] <= 0:
        return 0.0
    slant, most = abs(w[1]) / w[0] / EDGE, CORNER / EDGE
    if cover == "tail":
        return float(np.linalg.norm(w[:3]) * np.interp(slant, (0, 1, most), (0, 1, 0)))
    return float(np.linalg.norm([w[0], min(abs(w[1]), EDGE * w[0]), UP * w[0]]) * min(slant, 1))


def leaning(w, cover: str, other=None, feet="near") -> dict:
    """What a hit on a cover does at every place where it leans on the frame: {"roof edge left": six numbers, ...}. See SHARES. other: for
    the tail the push on the rear belly at the same moment. feet: which of the belly's feet pushes harder on the hip carrier, the one
    "near" the hit or the "far" one, see FEET. Or "loose": there's air, see LOOSE."""
    force = np.asarray(w[:3], float)
    pushes = {name: np.zeros(3) for name in PLACES[cover]}
    if force[0] * HIT_FROM[cover] >= 0:  # nothing pushes it onto the frame
        for name in HANGS_ON[cover]:
            pushes[name] += force / len(HANGS_ON[cover])
    else:
        size, on_left = np.linalg.norm(force), hit_at(w, cover)[1] >= 0
        slant = min(abs(force[1] / force[0]) / EDGE, 1)
        if cover == "tail":
            corner = size - on_edge(w, cover) if abs(force[1]) > EDGE * force[0] else 0.0
            hits = [("tail", size - on_edge(w, cover) - corner, on_left), ("tail corner", corner, on_left), ("tail edge", on_edge(w, cover), on_left)]
            if other is not None and (hit_at(other, "rear_belly")[1] >= 0) == on_left:
                hits += [("both edges", min(on_edge(w, cover), on_edge(other, "rear_belly")), on_left)]
        elif cover == "rear_belly":
            aside = max(abs(force[1]) - EDGE * force[0], 0) * SIDE[cover]
            steep = max(force[2] - STEEP * force[0], 0)
            up = max(force[2] - steep - UP * force[0], 0)
            hits = [(cover, force[0] * np.hypot(1, UP) * (1 - slant), on_left), ("rear_belly edge", on_edge(w, cover), on_left)]
            hits += [("rear_belly up", (up + steep) * (1 - slant), on_left), ("rear_belly edge up", up * slant, on_left), ("rear_belly edge steep", steep * slant, on_left)]
            hits += [("rear_belly side", aside, force[1] < 0)]  # pushed to the right: hit from the left
        else:
            hits = [(cover, size, on_left)]
        for shares, much, on_left in hits:
            for place, (_, *near_and_far) in SHARES[shares].items():
                names = (f"{place} left", f"{place} right") if len(near_and_far) == 2 else (place,)
                for name, share in zip(names, near_and_far):
                    pushes[name if on_left else other_side(name)] += np.array(share) * ([1, 1, 1] if on_left else [1, -1, 1]) * much
        touched, place, air, share = TOUCHES
        if touched == cover:
            pushes[place][0] = share * max(hits[0][1] - air, 0)
            less = min(force[2] - sum(push[2] for push in pushes.values()), 0)  # the tail was worked out with a push that points up a bit
            for roof, much in (("roof left", 0.7), ("roof right", 0.3)):
                pushes[roof if on_left else other_side(roof)][2] += much * less
        if "carrier left" in pushes:
            both = max(pushes["carrier left"][0] + pushes["carrier right"][0], 0)  # they can't pull
            near = 0.5 + (FEET - 0.5) * min(2 * slant, 1) * {"near": 1, "far": -1, "loose": 0}[feet]
            for side, much in (("left", near * both), ("right", (1 - near) * both)):
                pushes[f"carrier {side if hit_at(w, cover)[1] >= 0 else OTHER[side]}"][0] = much * (LOOSE["carrier"] if feet == "loose" else 1)
                if feet == "loose":
                    pushes["belly screw"][0] += much * LOOSE["belly screw"]
                    pushes[f"roof edge {side}"][0] += much * LOOSE["roof edge"]
    return {name: np.r_[push, np.cross(place_of(name), push)] for name, push in pushes.items()}


def split(w, joint: str, moment: dict = {}, feet="near") -> dict:
    """A joint's load, shared between its two ends. moment: the loads of all joints at that time. feet: see leaning()."""
    if joint in HANGS_ON:
        return {"both": w, **leaning(w, joint, moment.get("rear_belly") if joint == "tail" else None, feet)}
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
    mirrored to the left. measure_loads.py writes them into _out, for they are too large for the repo. None if they aren't there.
    All recordings of the same robot count together. So copy an older single_events.json into _out/earlier, as `the night.json`, and its
    events come in as "fall 12 of the night"."""
    file = HERE / "_out" / "single_events.json"
    found = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if found.get("recording") != recording():
        return None
    for older in earlier():
        for section, events in json.loads(older.read_text(encoding="utf-8"))["sections"].items():
            wide = {len(rows[0]) for rows in (*events.values(), *found["sections"][section].values())}
            assert len(wide) == 1, f"{older.name} has other joints in `{section}`, so it's from another robot"
            found["sections"][section] |= {f"{event} of {older.stem}": rows for event, rows in events.items()}
    return found["sections"]


def earlier() -> list[Path]:
    """Older recordings of the same robot that count too."""
    return sorted((HERE / "_out" / "earlier").glob("*.json"))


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


def shared(loads: dict, moment: dict, feet="near") -> dict:
    """{connection: On(...) or [On, On] or REST} and a moment of its section turned into {connection: six numbers}. REST is left out."""
    wants = {k: v if isinstance(v, list) else [v] for k, v in loads.items() if v != REST}
    ends = {joint: split(moment[joint], joint, moment, feet) for joint in {o.joint for v in wants.values() for o in v}}
    return {k: sum((ends[o.joint][o.end] for o in v), np.zeros(6)) for k, v in wants.items()}  # an empty list: nothing pushes on it


def ways(loads: dict) -> tuple:
    """Every moment counts two or three times for a part that the belly's feet or screw push on, or the roof's edges, see FEET and LOOSE. The
    hardest one decides."""
    ends = [o.end for v in loads.values() if v != REST for o in (v if isinstance(v, list) else [v])]
    return ("near", "far", "loose") if any(e.startswith("carrier") for e in ends) else ("near", "loose") if any(e.startswith(tuple(LOOSE)) for e in ends) else ("near",)


def on_part(loads: dict, case: str) -> list[dict]:
    """The hardest moments of a case, each as {connection: six numbers}. In the body, neck and head also their mirror images: he may
    fall to either side, and those parts aren't the same on both. For a leg, loads.json has the moments of both legs."""
    name = section_of(loads)
    rows = data()["sections"][side_of(name)[1]][case]
    found = moments(name, rows) + ([] if side_of(name)[0] else moments(name, rows, other_way=True))
    return [shared(loads, moment, feet) for moment in found for feet in ways(loads)]


def events_on(loads: dict, case: str) -> dict[tuple[str, str], list[dict]]:
    """Every single event of a case as this part gets it, {("fall 12", "as it was"): [{connection: six numbers}, ...], ...}, and in the
    mirror image. For a leg that is what the other leg got."""
    name, events = section_of(loads), single_events()
    leg = side_of(name)[0]
    either = {"as it was": (name, False), "mirrored": (turned(name), False) if leg else (name, True)}
    return {
        (event, way): [shared(loads, moment, feet) for moment in moments(name, rows, other_way=turn) for feet in ways(loads)]
        for way, (where, turn) in either.items()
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
