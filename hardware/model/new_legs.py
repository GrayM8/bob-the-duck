"""Our own legs: which part goes where, their screws, and the way of the ankles' wires.

    uv run new_legs.py    writes which way every servo turns into shared/servos.json

The left leg mirrors the right one, with the same parts. For that its knee and ankle servos sit turned half round: on
both legs the driving horn faces the other leg and the sockets face out. test_new_legs.py shows that a servo fits both ways.
"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from core import Item, Loop, Vec, Wire, turn_for, turned
from parts import hardware, new_legs
from screws import facing, tidy


def _spec():
    """frame_spec.py, the numbers that all frame parts share."""
    sys.path.append(str(new_legs.DESIGN))
    import frame_spec

    return frame_spec


X, HIP, KNEE, ANKLE = -35.06, -0.07, -78.72, -157.37  # x of the hip swing's, the knee's and the ankle's axis, and their heights
WASHER = 0.5  # thick
FOOT = _spec().FOOT_FORWARD

# What sits on a horn: the part, how much plastic is under each washer, and how long its four screws are
ON_HORNS = {"hip_pitch_horn": ("thigh_outer_plate", 4.9, 8), "knee_horn": ("shin_inner_plate", 4.9, 8), "knee_free_horn": ("shin_plate", 3.4, 6), "ankle_horn": ("foot_inner_arm", 4.9, 8), "ankle_free_horn": ("foot_outer_arm", 4.9, 8)}
EMPTY_SOCKETS = {("left_hip_pitch_servo", "plug b"), ("right_hip_pitch_servo", "plug a")}  # the lower one of each: the knee has its own cable from the power board
INWARD, OUTWARD = (0, 1, 0), (0, -1, 0)  # toward the other leg and away from it, on the right leg
UP, DOWN = (0, 0, 1), (0, 0, -1)
# Where two parts are screwed together with brass inserts, on the right leg:
# name, screw length, through, into, way out to the head, face the insert sits in, plastic under the head, order, places
JOINTS = [
    ("thigh_cover", 8, "thigh_shell", "thigh_outer_plate", OUTWARD, 119.8, 2.6, 3, [(-56.5, -34), (-9.6, -34)]),
    ("thigh_spacer", 10, "thigh_inner_plate", "thigh_spacer", INWARD, 72.0, 4.7, 43, [(X + a, HIP - 20.33) for a in (8, -8)]),
    ("thigh_spacer_out", 10, "thigh_outer_plate", "thigh_spacer", OUTWARD, 109.2, 4.4, 10, [(X + a, HIP - 20.33) for a in (8, -8)]),
    ("shin_spacer", 10, "shin_inner_plate", "shin_spacer", INWARD, 72.15, 4.4, 10, [(X + a, KNEE - 20.33) for a in (8, -8)]),
    ("shin_spacer_out", 10, "shin_plate", "shin_spacer", OUTWARD, 109.35, 4.4, 10, [(X + a, KNEE - 20.33) for a in (8, -8)]),
    ("inner_arm", 12, "foot_inner_arm", "foot_plate", INWARD, 75.2, 5.85, 7, [(X - 17.5, -183.4), (X + 17.5, -183.4), (X, -178.6)]),
    ("outer_arm", 12, "foot_outer_arm", "foot_plate", OUTWARD, 107.4, 4.65, 7, [(X - 17.5, -183.4), (X + 17.5, -183.4), (X, -178.6)]),
    ("foot_cover", 12, "foot_plate", "foot_shell", DOWN, -180.1, 5.6, 4, [(FOOT + 2.5, -76.5), (FOOT + 2.5, -104.5), (FOOT - 66.5, -90.0)]),
    ("sole", 8, "sole", "foot_plate", DOWN, -188.2, 1.3, 2, [(FOOT - 45.26, -90.25), (FOOT - 5.26, -90.25)]),
]  # fmt: skip


def other_side(way: Vec) -> Vec:
    return way[0], -way[1], way[2]


def leg(side: str) -> list[Item]:
    """Everything from the hip bracket down but the servos and the upper leg's covers."""
    s = -1 if side == "right" else 1
    p = lambda name: f"{side}_{name}"
    away, inward = (0, s, 0), (0, -s, 0)

    def put(name, body, pull, order, **more):
        touch = tuple(p(other) for other in more.pop("touch", ()))
        return Item(p(name), new_legs.part(side, name), p(body), f"{side} leg", pull=pull, order=order, may_touch=touch, **more)

    def pad(name, plate, at, turn, pull):
        """One of the soft pads where a joint's travel ends. Its pegs sit in the plate."""
        order = 10 if plate == "thigh_outer_plate" else 43
        return Item(p(name), new_legs.soft_pad(), p("thigh"), f"{side} leg", tidy(at), turn, pull, order, held_by=(p(plate),), may_touch=(p(plate),), rides=p(plate))

    low = lambda y: y if side == "left" else -y - 5.4  # y of a pad's one edge. It is 5.4 wide
    return [
        put("hip_bracket", "bracket", inward, 41),
        pad("hip_pad", "thigh_outer_plate", (X + 20, low(109.2), HIP - 21.7), turn_for(UP, (0, 1, 0)), (1, 0, 0)),
        pad("knee_pad_back", "thigh_inner_plate", (X - 16.9, low(66.75), -64.3), (0, 0, 0), DOWN),
        pad("knee_pad_front", "thigh_inner_plate", (X + 8.07, low(66.75), -58.1), (0, 0, 0), DOWN),
        put("thigh_outer_plate", "thigh", away, 10),
        put("thigh_inner_plate", "thigh", inward, 43, held_by=(p("hip_pitch_free_horn"),)),
        put("thigh_spacer", "thigh", away, 43),  # it stays on the inner plate until that is out of the hip bracket
        put("shin_plate", "shin", away, 10),
        put("shin_inner_plate", "shin", inward, 10),
        put("shin_spacer", "shin", away, 12),
        put("shin_guard", "shin", away, 3, touch=("shin_plate",)),
        put("foot_inner_arm", "foot", inward, 7, touch=("foot_plate", "sole")),
        put("foot_outer_arm", "foot", away, 7, touch=("foot_plate", "sole")),
        put("foot_plate", "foot", DOWN, 8),
        put("foot_shell", "foot", UP, 4, touch=("foot_plate", "toe_cap", "foot_inner_arm", "foot_outer_arm")),
        put("toe_cap", "foot", UP, 5, held_by=(p("foot_shell"),), touch=("foot_plate", "foot_shell")),
        put("ankle_cap", "foot", away, 1, touch=("foot_outer_arm", "foot_shell")),
        put("sole", "foot", DOWN, 2, touch=("foot_plate", "foot_shell", "toe_cap")),
    ]


def screws(items: dict[str, Item]) -> list[Item]:
    """The screws and brass inserts that hold the legs together."""
    found = []

    def add(id, part, on, at, out, touches, order):
        found.append(Item(id, part, on.on, on.area, tidy(at), facing(out), tidy(out), order, may_touch=(on.id, *touches)))

    for side in ("right", "left"):
        turn = (lambda way: way) if side == "right" else other_side
        for name, long, through, into, out, face, grip, order, places in JOINTS:
            through, into = items[f"{side}_{through}"], items[f"{side}_{into}"]
            for n, place in enumerate(places, 1):
                at = np.array([place[0], -face, place[1]] if out[1] else [*place, face], float)
                bolt, pocket = f"{side}_{name}_screw_{n}", f"{side}_{name}_insert_{n}"
                add(bolt, hardware.screw("M3", long, "button"), through, turn(at + grip * np.array(out)), turn(out), (into.id, pocket), order - 1)
                found.append(Item(pocket, hardware.insert("M3"), into.on, into.area, tidy(turn(at)), facing(turn(out)), into.pull, into.order + 1, (into.id,), (into.id, through.id, bolt)))
    for side in ("right", "left"):
        for cover, into, a, y, z in (("ankle_cap", "foot_outer_arm", 13 * np.sqrt(3) / 2, -116.2, ANKLE - 6.5), ("shin_guard", "shin_plate", 10.9, -117.65, KNEE - 52)):
            for n, way in enumerate((1, -1), 1):
                at, out = (X + way * a, y, z), OUTWARD
                if side == "left":
                    at, out = other_side(at), other_side(out)
                on = items[f"{side}_{cover}"]
                add(f"{on.id}_screw_{n}", hardware.servo_case_screw(6), on, at, out, (f"{side}_{into}",), on.order - 1)
    return found


PLATES = {"hip_pitch_horn": 109.2, "hip_pitch_free_horn": 72.0, "knee_horn": 72.15, "knee_free_horn": 109.35, "ankle_horn": 72.15, "ankle_free_horn": 109.35}  # how far each horn's face is from the robot's middle


def seated(horn: Item, face: float) -> Item:
    """The horn drawn where our plates hold it. The free one slides on its shaft; nobody has measured the other yet."""
    s = 1 if horn.at[1] > 0 else -1
    now = abs((turned(horn.turn) @ horn.part.holes[0].at + horn.at)[1])
    return replace(horn, at=(horn.at[0], round(horn.at[1] + s * (face - now), 3), horn.at[2]))


def horn_screws(items: dict[str, Item], horn: str, holes: list[tuple[np.ndarray, np.ndarray]]) -> list[Item]:
    """The four screws of a horn in ON_HORNS, each on a washer so the plastic doesn't give way under it."""
    side, _, name = horn.partition("_")
    plate, plastic, long = ON_HORNS[name]
    plate, servo, found = items[f"{side}_{plate}"], horn.replace("_free_horn", "_servo").replace("_horn", "_servo"), []
    first = 0 if plate.on.endswith("_foot") else plate.order - 2  # the foot's go in last, when its cover and sole are on: the cover doesn't get past their heads
    for n, (at, out) in enumerate(holes, 1):
        bolt, ring = f"{horn}_screw_{n}", f"{horn}_washer_{n}"
        place = dict(on=plate.on, area=plate.area, turn=facing(out), pull=tidy(out))
        found += [
            Item(bolt, hardware.screw("M3", long, "button"), at=tidy(at + (plastic + WASHER) * out), order=first, held_by=(horn,), may_touch=(plate.id, horn, servo, ring), **place),
            Item(ring, hardware.washer("M3"), at=tidy(at + plastic * out), order=first + 1, held_by=(bolt,), may_touch=(plate.id, bolt), **place),
        ]
    return found


def wires(today: list[Wire], items: dict[str, Item]) -> list[Wire]:
    """The wires, with those from knee to ankle on their way through our lower legs (hardware/body/frame/wires.py), with the
    loose loop at the knee for every 6 degrees it bends."""
    sys.path.append(str(new_legs.FRAME))
    import wires as path

    def front(servo, ahead=True):
        """Which of a servo's two sockets is the front one, or the rear one."""
        ports = sorted((port for port in items[servo].part.ports), key=lambda port: (turned(items[servo].turn) @ port.at)[0])
        return f"{servo}.{ports[-1 if ahead else 0].name}"

    def at_knee(side):
        """The loose loop at the knee, as the thigh sees it, from where the plug ends."""
        whole = np.array([point for _, point in path.cable()])[: path.PIECES + 1]
        shapes, angles = [], tuple(range(-42, 91, 6))
        for angle in angles:
            whole[:, :2] = path.loop(angle)
            shapes.append(tuple(tidy((X + u, (-1 if side == "right" else 1) * h, KNEE + w)) for u, w, h in whole[4::2]))
        return Loop((f"{side}_knee",), f"{side}_thigh", (angles,), tuple(shapes), thin=(0, 1, 0))

    changed = []
    for wire in today:
        side, _, rest = wire.id.partition("_")
        if rest != "ankle_servo_cable":
            changed.append(wire)
            continue
        s = -1 if side == "right" else 1
        shin = [(f"{side}_{on}", tidy((X + u, s * h, KNEE + w)), *([(0, 1, 0)] if w > -59 else [])) for on, (u, w, h) in path.cable()][path.PIECES + 1 : -3]
        changed.append(replace(wire, start=front(f"{side}_knee_servo"), end=front(f"{side}_ankle_servo", False), via=(at_knee(side), *shin)))
    return changed


ABOUT = """Which way each servo's driving horn turns when its joint's angle grows, looking straight at that horn. The left \
knee and ankle servos sit turned round, so those two turn the other way than in the published robot. Written by \
hardware/model/new_legs.py. The servo's position count grows clockwise, by its data sheet: robot/joints.toml has that, and \
robot/servo_numbers.py asks about it at the first real servo."""


def main():
    from robot import directions

    file = Path(__file__).parents[2] / "shared" / "servos.json"
    file.write_text(json.dumps({"about": ABOUT, "directions": directions()}, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
