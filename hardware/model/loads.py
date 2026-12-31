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
# if it's on the right)}. A screw has only one place. They come from cover_break.py, with large bends and at the force of the hardest falls,
# 760 to 990 N. The tail doesn't touch the battery cradle there.
# - "tail" and "rear_belly" are hits straight from behind. Both at once simply add up.
# - "tail edge" and "rear_belly edge" are hits at 22 degrees from the side, and "tail corner" one at 38. What is between two of them gets a
#   share of both. On the edge tail and belly lean differently together than one after the other, so "some belly" and "more belly" have both
#   hits in them, see TOGETHER.
# - "rear_belly up" and "rear_belly edge up" are for each N upward beyond UP. Most hits on the belly point up by about a third. The hooks
#   slope, so it pushes them forward too and takes load off the hip carrier.
# - "rear_belly side" is for what a hit on the belly has sideways beyond its edge's 22 degrees. This one is still a linear calculation.
SHARES = {
    "tail": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.225, 0, 0), (0.224, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.137, 0, 0.137), (0.135, 0, 0.135)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.092), (0, 0, -0.088)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.013), (0, 0, -0.014)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.039, 0), (0, 0.039, 0)),
        "carrier": ((-43, 9.2, -20), (0.148, 0, 0), (0.146, 0, 0)),
        "cradle's back": ((-145.1, -15, 44), (0, 0, 0)),  # see TOUCHES
    },
    "tail edge": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.252, 0, 0), (0.196, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.167, 0, 0.167), (0.045, 0, 0.045)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.105), (0, 0, -0.037)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.028), (0, 0, -0.02)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.164, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.089, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.068, 0, 0), (0.189, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.033, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.042, -0.13, -0.001)),
    },
    "tail edge, some belly": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.274, 0, 0), (0.206, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.226, 0, 0.226), (0.069, 0, 0.069)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.15), (0, 0, -0.075)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.014), (0, 0, -0.012)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.186, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.097, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.11, 0, 0), (0.318, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.034, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.075, -0.23, -0.007)),
    },
    "tail edge, more belly": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.412, 0, 0), (0.329, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.382, 0, 0.382), (0.095, 0, 0.095)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.157), (0, 0, -0.078)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, 0), (0, 0, -0.012)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.269, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.15, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.194, 0, 0), (0.591, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.064, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.157, -0.47, -0.003)),
    },
    "tail corner": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.163, 0, 0), (0.226, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0, 0, 0), (0.131, 0, 0.131)),
        "front hook": ((-17.25, 48.7, 77.2), (-0.026, 0, 0.026), (0, 0, 0)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.022), (0, 0, -0.126)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.047), (0, 0, -0.014)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.23, 0), (0, 0, 0)),
        "tower": ((-109.5, 21.35, 71.7), (0, 0, 0), (0.049, -0.038, -0.004)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.162, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.005, 0, 0), (0.26, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.083, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.06, -0.188, -0.001)),
    },
    "rear_belly": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.132, 0, 0), (0.132, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.03, 0, 0.03), (0.03, 0, 0.03)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.015, 0), (0, 0.015, 0)),
        "carrier": ((-43, 9.2, -20), (0.34, 0, 0), (0.333, 0, 0)),
    },
    "rear_belly edge": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.162, 0, 0), (0.095, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.074, 0, 0.074), (0, 0, 0)),
        "front hook": ((-17.25, 48.7, 77.2), (-0.009, 0, 0.009), (0, 0, 0)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, 0), (0, 0, -0.021)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.08, 0), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.014, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0.187, 0, 0), (0.328, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0.091, -0.282, -0.003)),
    },
    "rear_belly up": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.03, 0, 0), (0.03, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.43, 0, 0.43), (0.43, 0, 0.43)),
        "carrier": ((-43, 9.2, -20), (-0.47, 0, 0), (-0.47, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (0, 0, 0.14)),
    },
    "rear_belly edge up": {
        "roof edge": ((-59.1, 41.3, 83.6), (0.06, 0, 0), (0.3, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0.7, 0, 0.7), (0, 0, 0)),
        "tower side": ((-106.5, 25.4, 68.5), (0, -0.22, 0), (0, 0, 0)),
        "carrier": ((-43, 9.2, -20), (-0.45, 0, 0), (-0.43, 0, 0)),
        "tail screw": ((-109.5, -21, 63), (-0.12, 0, 0)),
        "belly screw": ((-45, 0, -26.9), (-0.07, 0.22, 0.21)),
    },
    "rear_belly side": {
        "front hook": ((-17.25, 48.7, 77.2), (-0.746, 0, 0.746), (0, 0, 0)),
        "front roof": ((-16.3, 48.8, 85.8), (0, 0, -0.781), (0, 0, 0)),
        "rear hook": ((-49.7, 48.7, 77.2), (0, 0, 0), (0.419, 0, 0.419)),
        "roof": ((-49.7, 48.8, 85.8), (0, 0, -0.242), (0, 0, -0.158)),
        "roof side": ((-49.7, 49.8, 83.5), (0, -0.263, 0), (0, 0, 0)),
        "roof edge": ((-59.1, 41.3, 83.6), (0, 0, 0), (0.362, 0, 0)),
        "carrier": ((-43, 9.2, -20), (0, 0, 0), (0.36, 0, 0)),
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
UP = 0.06  # N upward for each N forward that the hits behind SHARES have in them
# Between the belly's feet and the hip carrier's back there are 0 to 0.7 mm of air, depending on how it's screwed on. SHARES have 0.1 mm.
# With 0.6 mm this much of what presses on the back stays there, goes to the belly's screw, and to the roof's edges
LOOSE = {"carrier": 0.18, "belly screw": 0.79, "roof edge": 0.06}
TOGETHER = (("tail edge", 0.0), ("tail edge, some belly", 0.346), ("tail edge, more belly", 1.29))  # N on the belly for each N on the tail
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


def together(tail, belly) -> tuple[dict, float]:
    """Hits on the edges of tail and rear belly at the same moment: {shares: N on the tail}, and how many N on the belly are left over."""
    on_tail, on_belly = on_edge(tail, "tail"), on_edge(belly, "rear_belly")
    if not on_tail or not on_belly or hit_at(tail, "tail")[1] * hit_at(belly, "rear_belly")[1] <= 0:
        return {"tail edge": on_tail}, on_belly
    names, much = zip(*TOGETHER)
    mix = np.interp(on_belly / on_tail, much, range(len(much)))
    return {name: on_tail * max(1 - abs(mix - k), 0) for k, name in enumerate(names)}, max(on_belly - much[-1] * on_tail, 0)


def leaning(w, cover: str, other=None, loose=False) -> dict:
    """What a hit on a cover does at every place where it leans on the frame: {"roof edge left": six numbers, ...}. See SHARES. other: for the
    tail the push on the rear belly at the same moment, and for the rear belly the one on the tail. What both do together is in the tail's.
    loose: with much air between the belly's feet and the hip carrier, see LOOSE."""
    force = np.asarray(w[:3], float)
    pushes = {name: np.zeros(3) for name in PLACES[cover]}
    if force[0] * HIT_FROM[cover] >= 0:  # nothing pushes it onto the frame
        for name in HANGS_ON[cover]:
            pushes[name] += force / len(HANGS_ON[cover])
    else:
        size, on_left = np.linalg.norm(force), hit_at(w, cover)[1] >= 0
        if cover == "tail":
            corner = size - on_edge(w, cover) if abs(force[1]) > EDGE * force[0] else 0.0
            straight = size - on_edge(w, cover) - corner
            hits = [("tail", straight, on_left), ("tail corner", corner, on_left)]
            hits += [(shares, much, on_left) for shares, much in together(w, other)[0].items()]
        elif cover == "rear_belly":
            aside = max(abs(force[1]) - EDGE * force[0], 0) * SIDE[cover]
            up, edge = max(force[2] - UP * force[0], 0), min(abs(force[1]) / force[0] / EDGE, 1)
            hits = [(cover, force[0] * np.hypot(1, UP) * (1 - edge), on_left), ("rear_belly edge", together(other, w)[1], on_left)]
            hits += [("rear_belly up", up * (1 - edge), on_left), ("rear_belly edge up", up * edge, on_left)]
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
        if loose:
            for side in ("left", "right"):
                if (back := f"carrier {side}") in pushes:
                    much, pushes[back] = pushes[back], pushes[back] * LOOSE["carrier"]
                    pushes["belly screw"] = pushes["belly screw"] + much * LOOSE["belly screw"]
                    pushes[f"roof edge {side}"] = pushes[f"roof edge {side}"] + much * LOOSE["roof edge"]
    return {name: np.r_[push, np.cross(place_of(name), push)] for name, push in pushes.items()}


def split(w, joint: str, moment: dict = {}, loose=False) -> dict:
    """A joint's load, shared between its two ends. moment: the loads of all joints at that time. loose: see leaning()."""
    if joint in HANGS_ON:
        return {"both": w, **leaning(w, joint, moment.get({"tail": "rear_belly", "rear_belly": "tail"}.get(joint)), loose)}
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


def shared(loads: dict, moment: dict, loose=False) -> dict:
    """{connection: On(...) or [On, On] or REST} and a moment of its section turned into {connection: six numbers}. REST is left out."""
    wants = {k: v if isinstance(v, list) else [v] for k, v in loads.items() if v != REST}
    ends = {joint: split(moment[joint], joint, moment, loose) for joint in {o.joint for v in wants.values() for o in v}}
    return {k: sum((ends[o.joint][o.end] for o in v), np.zeros(6)) for k, v in wants.items()}  # an empty list: nothing pushes on it


def airs(loads: dict) -> tuple:
    """Every moment counts twice for a part that the belly's feet or screw push on, or the roof's edges: with little and with much air at
    the feet. The harder one decides."""
    return (False, True) if any(o.end.startswith(tuple(LOOSE)) for v in loads.values() if v != REST for o in (v if isinstance(v, list) else [v])) else (False,)


def on_part(loads: dict, case: str) -> list[dict]:
    """The hardest moments of a case, each as {connection: six numbers}. In the body, neck and head also their mirror images: he may
    fall to either side, and those parts aren't the same on both. For a leg, loads.json has the moments of both legs."""
    name = section_of(loads)
    rows = data()["sections"][side_of(name)[1]][case]
    found = moments(name, rows) + ([] if side_of(name)[0] else moments(name, rows, other_way=True))
    return [shared(loads, moment, loose) for moment in found for loose in airs(loads)]


def events_on(loads: dict, case: str) -> dict[tuple[str, str], list[dict]]:
    """Every single event of a case as this part gets it, {("fall 12", "as it was"): [{connection: six numbers}, ...], ...}, and in the
    mirror image. For a leg that is what the other leg got."""
    name, events = section_of(loads), single_events()
    leg = side_of(name)[0]
    ways = {"as it was": (name, False), "mirrored": (turned(name), False) if leg else (name, True)}
    return {
        (event, way): [shared(loads, moment, loose) for moment in moments(name, rows, other_way=turn) for loose in airs(loads)]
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
