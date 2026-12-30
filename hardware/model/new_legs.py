"""The second layout of the legs: our own lower legs and feet, and a left leg that mirrors the right one.

    uv run check.py --legs new       checks it
    uv run export.py --legs new      shows it in the viewer
    uv run new_legs.py               writes which way every servo turns into shared/servos.json

In the published robot both knee servos and both ankle servos face the same way, so the left leg and the right leg
need different parts. Here the left servos are turned round: on both legs the driving horn faces the other leg and
the sockets face out. test_new_legs.py shows that the servo fits both ways.
"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from core import Item, Loop, Step, Vec, Wire, turn_for, turned
from parts import hardware, new_legs
from screws import facing, tidy


def _spec():
    """frame_spec.py, the numbers that all frame parts share."""
    sys.path.append(str(new_legs.DESIGN))
    import frame_spec

    return frame_spec


X, KNEE, ANKLE = -35.06, -78.72, -157.37  # x of the knee's and the ankle's axis, and their heights
WASHER = 0.5  # thick
FOOT = _spec().FOOT_FORWARD

# The left knee and ankle servos, in the form of robot.py's SERVOS: the right ones turned half round about z.
SERVOS = {
    "left_knee": ("left_thigh", "left_shin", "left leg", (X, 81.6, -53.22), turn_for((0, 0, 1), (0, -1, 0))),
    "left_ankle": ("left_shin", "left_foot", "left leg", (X, 81.7, -131.87), turn_for((0, 0, 1), (0, -1, 0))),
}

OUT = {"left_ankle": (0, 0, -1), "right_ankle": (0, 0, -1)}  # these servos slide out downward, with the leg still on the robot

# What sits on a horn: the part, how much plastic is under each washer, and how long its four screws are
ON_HORNS = {"knee_horn": ("shin_inner_plate", 4.9, 8), "knee_free_horn": ("shin_plate", 3.4, 6), "ankle_horn": ("foot_inner_arm", 4.9, 8), "ankle_free_horn": ("foot_outer_arm", 4.9, 8)}
INWARD, OUTWARD = (0, 1, 0), (0, -1, 0)  # toward the other leg and away from it, on the right leg
UP, DOWN = (0, 0, 1), (0, 0, -1)
# Where two parts are screwed together with brass inserts, on the right leg:
# name, screw length, through, into, way out to the head, face the insert sits in, plastic under the head, order, places
JOINTS = [
    ("shin_spacer", 10, "shin_inner_plate", "shin_spacer", INWARD, 72.15, 4.4, 10, [(X + a, KNEE - 20.33) for a in (8, -8)]),
    ("shin_spacer_out", 10, "shin_plate", "shin_spacer", OUTWARD, 109.35, 4.4, 10, [(X + a, KNEE - 20.33) for a in (8, -8)]),
    ("inner_arm", 12, "foot_inner_arm", "foot_plate", INWARD, 75.2, 5.85, 7, [(X - 17.5, -183.4), (X + 17.5, -183.4), (X, -178.6)]),
    ("outer_arm", 10, "foot_outer_arm", "foot_plate", OUTWARD, 107.4, 4.65, 7, [(X - 17.5, -183.4), (X + 17.5, -183.4), (X, -178.6)]),
    ("foot_cover", 12, "foot_plate", "foot_shell", DOWN, -180.1, 5.6, 4, [(FOOT + 2.5, -76.5), (FOOT + 2.5, -104.5), (FOOT - 66.5, -90.0)]),
    ("sole", 8, "sole", "foot_plate", DOWN, -188.2, 1.7, 2, [(FOOT - 45.26, -90.25), (FOOT - 5.26, -90.25)]),
]  # fmt: skip

STOCK = {
    "thigh_outer_plate": ("left_knee_to_ankle_right_sheet", (-19, -181.2, 143.58), "Outer thigh plate", "Joins the hip to the knee servo on the outside.", 6.7),
    "thigh_inner_plate": ("left_knee_to_ankle_left_sheet", (-19, -181.2, 143.58), "Inner thigh plate", "Joins the hip to the knee servo on the inside.", 7.1),
    "thigh_spacer": ("leg_spacer", (-19, -181.3, 143.58), "Thigh spacer", "Keeps the two thigh plates apart.", 5.3),
}  # fmt: skip


def other_side(way: Vec) -> Vec:
    return way[0], -way[1], way[2]


def leg(side: str) -> list[Item]:
    """Everything below the hip but the servos and the upper leg's covers."""
    s = -1 if side == "right" else 1
    p = lambda name: f"{side}_{name}"
    away, inward = (0, s, 0), (0, -s, 0)

    def put(name, body, pull, order, **more):
        touch = tuple(p(other) for other in more.pop("touch", ()))
        part = new_legs.part(side, name) if name in new_legs.PARTS else new_legs.stock(side, name, *STOCK[name])
        return Item(p(name), part, p(body), f"{side} leg", pull=pull, order=order, may_touch=touch, **more)

    return [
        put("thigh_outer_plate", "thigh", away, 10),
        put("thigh_inner_plate", "thigh", inward, 43, held_by=(p("hip_pitch_free_horn"),)),
        put("thigh_spacer", "thigh", away, 12),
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


def steps(today: list[Step]) -> list[Step]:
    """robot.py's steps, with ours for the lower legs and feet."""
    plan = []
    for step in today:
        side = step.title.partition(" ")[0].lower()
        if step.title.endswith("lower leg"):
            plan.append(replace(step, text="Screw the inner shin plate to the knee's driving horn, with a washer under each screw, and the spacer to the plate. Plug the ankle's cable into the knee servo. Then screw the outer shin plate to the free horn and the spacer. Put both horns on the ankle servo, slide it up between the plates and hold it with its four small screws. Lay the wires in the channel, plug them in, and tie them down.",
                adds=(f"{side}_shin_plate", f"{side}_shin_inner_plate", f"{side}_shin_spacer", f"{side}_shin_spacer*", f"{side}_knee_*horn_screw_*", f"{side}_knee_*horn_washer_*", f"{side}_ankle_servo*", f"{side}_ankle_horn", f"{side}_ankle_free_horn", f"{side}_ankle_*center_screw", f"{side}_ankle_plus", f"{side}_ankle_minus")))  # fmt: skip
        elif step.title.endswith("foot"):
            plan.append(replace(step, text="Screw both arms to the foot plate. Lay the toe cap's shelf over the two studs, lower the foot cover over the arms and screw it on from below. The sole goes on last and hides those screws.",
                adds=(f"{side}_foot_*arm", f"{side}_*_arm_screw_*", f"{side}_foot_plate", f"{side}_toe_cap", f"{side}_foot_shell", f"{side}_foot_cover_screw_*", f"{side}_sole", f"{side}_sole_screw_*"), tool="2 mm hex key", bench=f"{side} foot"))  # fmt: skip
        elif step.title == "Leg covers":
            plan.append(replace(step, adds=(*step.adds, "*_shin_guard_screw_*")))
        else:
            plan.append(step)
        if step.title == "Legs onto the hips":
            plan.append(Step("Feet onto the ankles", "Slide each foot up over the ankle's horns and screw it to them from both sides, with a washer under each screw. Then put on the ankle caps. To change an ankle servo, undo the same screws.", ("*_ankle_*horn_screw_*", "*_ankle_*horn_washer_*", "*_ankle_cap", "*_ankle_cap_screw_*"), "2 mm hex key, small Phillips screwdriver"))
    return plan


def screws(items: dict[str, Item]) -> list[Item]:
    """The screws, washers and brass inserts of both lower legs."""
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


PLATES = {"knee_horn": 72.15, "knee_free_horn": 109.35, "ankle_horn": 72.15, "ankle_free_horn": 109.35}  # how far each horn's face is from the robot's middle


def seated(horn: Item, face: float) -> Item:
    """The horn drawn where our plates hold it. The free one slides on its shaft; nobody has measured the other yet."""
    s = 1 if horn.at[1] > 0 else -1
    now = abs((turned(horn.turn) @ horn.part.holes[0].at + horn.at)[1])
    return replace(horn, at=(horn.at[0], round(horn.at[1] + s * (face - now), 3), horn.at[2]))


def horn_screws(items: dict[str, Item], horn: str, holes: list[tuple[np.ndarray, np.ndarray]]) -> list[Item]:
    """The four screws of a knee or ankle horn, each on a washer so the plastic doesn't give way under it."""
    side, _, name = horn.partition("_")
    plate, plastic, long = ON_HORNS[name]
    plate, servo, found = items[f"{side}_{plate}"], horn.replace("_free_horn", "_servo").replace("_horn", "_servo"), []
    for n, (at, out) in enumerate(holes, 1):
        bolt, ring = f"{horn}_screw_{n}", f"{horn}_washer_{n}"
        place = dict(on=plate.on, area=plate.area, turn=facing(out), pull=tidy(out))
        found += [
            Item(bolt, hardware.screw("M3", long, "button"), at=tidy(at + (plastic + WASHER) * out), order=plate.order - 2, held_by=(horn,), may_touch=(plate.id, horn, servo, ring), **place),
            Item(ring, hardware.washer("M3"), at=tidy(at + plastic * out), order=plate.order - 1, held_by=(bolt,), may_touch=(plate.id, bolt), **place),
        ]
    return found


def wires(today: list[Wire], items: dict[str, Item]) -> list[Wire]:
    """Today's wires with the ankles' ones on their way through our lower legs (hardware/body/frame/wires.py), with the
    loose loop at the knee for every 6 degrees it bends."""
    sys.path.append(str(new_legs.FRAME))
    import wires as path

    def front(servo, ahead=True):
        """Which of a servo's two sockets is the front one, or the rear one."""
        ports = sorted((port for port in items[servo].part.ports), key=lambda port: (turned(items[servo].turn) @ port.at)[0])
        return f"{servo}.{ports[-1 if ahead else 0].name}"

    def at_knee(side, name, first):
        """The loose loop at the knee, as the thigh sees it, from its point number `first`."""
        whole = np.array([point for _, point in path.cable(name)])[: path.PIECES + 1]
        shapes = []
        for angle in range(-42, 91, 6):
            whole[:, :2] = path.loop(angle)
            shapes.append((float(angle), tuple(tidy((X + u, (-1 if side == "right" else 1) * h, KNEE + w)) for u, w, h in whole[first::2])))
        return Loop(f"{side}_knee", f"{side}_thigh", tuple(shapes), thin=(0, 1, 0))

    changed = []
    for wire in today:
        side, _, rest = wire.id.partition("_")
        if rest not in ("ankle_servo_cable", "ankle_cable"):  # from the knee servo, and from the power board
            changed.append(wire)
            continue
        s, servo = -1 if side == "right" else 1, f"{side}_ankle_servo"
        short = rest == "ankle_servo_cable"
        name = "servo cable" if short else "second cable"
        shin = [(f"{side}_{on}", tidy((X + u, s * h, KNEE + w)), *([(0, 1, 0)] if w > -59 else [])) for on, (u, w, h) in path.cable(name)][path.PIECES + 1 : -3]
        if short:
            changed.append(replace(wire, start=front(f"{side}_knee_servo"), end=front(servo, False), via=(at_knee(side, name, 4), *shin)))
        else:  # down to the hip as before, then under the thigh cover from behind and above
            before = tuple(point for point in wire.via if point[0] == "trunk" or point[0].endswith("bracket"))
            over = tuple((f"{side}_thigh", tidy((x, s * y, z))) for x, y, z in ((-60, 70, -24), (-62, 90, -31), (-57, 108, -37), (-48, 116, -45), (-38, 117.4, -52), (-31, 117.5, -58)))
            changed.append(replace(wire, end=front(servo), via=(*before, *over, at_knee(side, name, 6), *shin)))
    return changed


ABOUT = """Which way each servo's driving horn turns when its joint's angle grows, looking straight at that horn. \
"today" is the published robot's legs, "new" our own lower legs: there the left knee and ankle servos sit turned round, \
so those two turn the other way. Written by hardware/model/new_legs.py. Still to measure on the first real servo: which \
way its position count grows, and whether that is the same for every joint."""


def main():
    from robot import LEGS, directions

    file = Path(__file__).parents[2] / "shared" / "servos.json"
    file.write_text(json.dumps({"about": ABOUT, "layouts": {layout: directions(layout) for layout in LEGS}}, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
