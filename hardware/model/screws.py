"""Every screw that holds the frame to the servos, and the frame together.

The holes are where the maker's drawing has them on the servo and its horns. How far out each head
sits was measured on the printed parts, with a line through every hole. All of these line up.
"""

from dataclasses import replace
from fnmatch import fnmatchcase

import numpy as np

from core import Item, turn_for, turned
from parts import hardware, head_shell, stand_ins

OWN = hardware.servo_horn_screw()  # nine of these come with each servo. They go where nobody sees them, and bought silver ones of the same length go where they show
CASE = hardware.servo_case_screw(6)  # eight of these too
LONG_CASE = hardware.servo_case_screw(8)  # only where the plastic under the head is thicker than 3.5 mm. Elsewhere it would reach the servo's gears
SUNK = hardware.screw("M2", 6, "flat")  # where a round head would rub on the part that turns behind it


CAPTIVE = "head_yaw_free_horn"  # it sits between the servo and the lower arm and can't come off, so it does without its middle screw, which has no room there


def horns() -> dict[str, tuple[str, float, int]]:
    """Which part is screwed to a horn, how far from the horn the screw heads rest, and how long the screws are. new_legs.py has
    those with washers. A screw that is too long goes through the free horn and scrapes the servo."""
    seats = {
        "neck_pitch_horn": ("neck_left_plate", 5.5, 8),
        "neck_pitch_free_horn": ("neck_right_plate", 3.6, 6),
        "head_pitch_horn": ("neck_head_link", 2.4, 5),
        "head_pitch_free_horn": ("nod_cheek", 3.6, 6),
        "head_yaw_horn": ("neck_head_link", 7.5, 10),
        "head_yaw_free_horn": ("neck_head_link", 5.5, 8),
        "head_roll_horn": ("head_neck_link", 4.2, 8),
    }
    for side in ("left", "right"):
        seats |= {
            f"{side}_hip_yaw_horn": (f"{side}_hip_upper", 3.0, 6),
            f"{side}_hip_roll_horn": (f"{side}_hip_bracket", 5.2, 8),
            f"{side}_hip_roll_free_horn": (f"{side}_hip_bracket", 5.2, 8),
            f"{side}_hip_pitch_free_horn": (f"{side}_thigh_inner_plate", 2.35, 5),
        }
    return seats


def cases() -> dict[str, list[tuple[str, tuple[int, ...], float]]]:
    """Which part is screwed to a servo's case, through which of its holes (0 to 3 on the driving side,
    4 to 7 on the back) and how far out the heads rest."""
    seats = {
        "neck_pitch_servo": [("trunk_top_front", (2, 6, 3, 7), 4.5)],
        "head_pitch_servo": [("neck_left_plate", (2, 3), 5.4), ("neck_right_plate", (6, 7), 3.9)],
        "head_yaw_servo": [("head_neck_link", (2, 3), 3.2), ("head_neck_link", (6, 7), 5.3)],
        "head_roll_servo": [("head_servo_mount", (2, 3), 2.3), ("head_servo_mount", (6, 7), 2.7)],
    }
    for side, near in (("left", 1), ("right", 0)):  # near: which of the two front holes is the one toward the robot's middle
        seats |= {
            f"{side}_hip_yaw_servo": [("trunk_top_front", (1 - near,), 2.23), ("trunk_top_front", (2, 3), 2.69), ("trunk_top_front", (6, 7), 4.81)],
            f"{side}_hip_roll_servo": [(f"{side}_hip_upper", (2, 3, 6, 7), 3.0), (f"{side}_hip_lower", (4, 5), 1.3), (f"{side}_hip_lower", (0, 1), 2.25)],
            f"{side}_hip_pitch_servo": [(f"{side}_hip_bracket", (near,), 2.2), (f"{side}_hip_bracket", (2, 3), 2.6)],  # the fourth is behind the thigh
            f"{side}_knee_servo": [(f"{side}_thigh_inner_plate", (2, 3), 2.65), (f"{side}_thigh_outer_plate", (6, 7), 2.65)],
            f"{side}_ankle_servo": [(f"{side}_shin_inner_plate", (2, 3), 2.65), (f"{side}_shin_plate", (6, 7), 2.65)],
        }
    return seats


def facing(out) -> tuple:
    """The turn that points a screw's head along `out`."""
    out = np.array(out, float)
    side = np.cross(out, (0, 0, 1) if abs(out[2]) < 0.9 else (1, 0, 0))
    return turn_for(side, np.cross(out, side))


def tidy(values) -> tuple:
    return tuple((np.round(values, 3) + 0.0).tolist())


def screw(id: str, part, on: Item, at, out, touches: tuple[str, ...], order: int = 99) -> Item:
    """A screw through `on`, taken out just before it, or before `order` if that comes first."""
    return Item(id, part, on.on, on.area, tidy(at), facing(out), tidy(out), min(on.order, order) - 1, may_touch=(on.id, *touches))


def servo_screws(items: dict[str, Item], legs) -> list[Item]:
    """legs: as in with_screws()."""
    found = []
    for horn, (plate, seat, long) in horns().items():
        way, servo = turned(items[horn].turn), horn.replace("_free_horn", "_servo").replace("_horn", "_servo")
        bolt = OWN if horn.endswith("hip_yaw_horn") else hardware.screw("M3", long, "button")
        for n, hole in enumerate(items[horn].part.holes[:4], 1):
            out = way @ hole.out
            found.append(screw(f"{horn}_screw_{n}", bolt, items[plate], way @ hole.at + items[horn].at + seat * out, out, (horn, servo)))
            found[-1] = replace(found[-1], held_by=(horn,))
    for horn in (f"{side}_{name}" for side in ("left", "right") for name in legs.ON_HORNS):
        way = turned(items[horn].turn)
        found += legs.horn_screws(items, horn, [(way @ hole.at + items[horn].at, way @ hole.out) for hole in items[horn].part.holes[:4]])
    for servo, seats in cases().items():
        way, n = turned(items[servo].turn), 0
        for plate, holes, seat in seats:
            for i in holes:
                hole, n = items[servo].part.holes[i], n + 1
                out = way @ hole.out
                bolt = SUNK if plate.endswith("hip_lower") else LONG_CASE if seat > 3.5 else CASE
                found.append(screw(f"{servo}_screw_{n}", bolt, items[plate], way @ hole.at + items[servo].at + seat * out, out, (servo,), items[servo].order))
        # The two in the middle hold the horns on the servo.
        drive, free = items[servo.replace("_servo", "_horn")], items.get(servo.replace("_servo", "_free_horn"))
        top, end = drive.part.holes[4], items[servo].part.holes[9]
        out = way @ top.out
        found.append(replace(screw(f"{drive.id}_center_screw", OWN, drive, way @ top.at + drive.at, out, (servo,)), order=drive.order - 1, held_by=(servo,)))
        out = way @ end.out
        if free and free.id != CAPTIVE:
            found.append(replace(screw(f"{free.id}_center_screw", stand_ins.WIDE_SCREW, free, way @ end.at + items[servo].at, out, (servo,)), order=free.order - 1, held_by=(servo,)))
    return found


# What each screw of the head goes through, and what it goes into, by how its name starts in design/new_head.py.
HEAD = {
    "roof": ("head_hood", "head_deck"),
    "side": ("head_hood", "head_tray"),
    "low": ("head_tray", "head_hood"),
    "cap_left": ("head_pad_left", "head_hood"),
    "cap_right": ("head_pad_right", "head_hood"),
    "back": ("head_cowl", "head_tray"),
    "bearing": ("head_cowl", "head_bearing_mount"),
    "speaker": ("speaker_clamp", "head_cowl"),
    "servo_left": ("left_antenna_servo", "head_cowl"),
    "servo_right": ("right_antenna_servo", "head_cowl"),
    "horn_left": ("left_antenna_hub", "left_antenna_horn"),
    "horn_right": ("right_antenna_hub", "right_antenna_horn"),
    "foot": ("head_tray", "face_carrier"),
    "computer": ("computer", "head_deck"),
    "ears": ("ears_board", "head_deck"),
    "deck": ("head_servo_mount", "head_deck"),
    "adapter": ("antenna_adapter", "head_tray"),
    "board": ("head_board", "head_tray"),
    "regulator": ("regulator", "head_tray"),
    "eye_left": ("left_eye", "face_carrier"),
    "eye_right": ("right_eye", "face_carrier"),
    "camera": ("face_carrier", "camera"),
    "depth": ("heat_plate", "depth_camera", "face_carrier"),
    "face": ("head_face", "face_carrier"),
}


def head_screws(items: dict[str, Item]) -> list[Item]:
    """Every screw, brass insert and nut of the head where design/new_head.py puts it, and the two inserts in the bearing holder."""
    found = []
    for name, one in head_shell.about()["screws"].items():
        through, *into = next(parts for start, parts in HEAD.items() if name.startswith(start))
        pocket = head_shell.about()["inserts"].get(name)
        insert = (f"head_screw_insert_{name[-1]}",) if name.startswith("bearing") else (f"head_insert_{name}",) if pocket else ()
        order = min(items[id].order for id in into)
        bolt = screw(f"head_screw_{name}", hardware.screw(one["size"], one["long"], one["head"]), items[through], one["at"], one["out"], (*into, *insert), order)
        bolt = replace(bolt, on=one["on"])
        if items[through].rides:  # on the table, right before the part it holds
            bolt = replace(bolt, rides=items[through].rides, order=items[through].order - 1)
        found.append(bolt)
        if pocket:
            holds = items[into[-1]]
            found.append(Item(insert[0], hardware.insert(pocket["size"]), holds.on, holds.area, tidy(pocket["at"]), facing(pocket["out"]), holds.pull, holds.order + 1, (holds.id,), (holds.id, bolt.id, through, *into), rides=holds.rides))
        if nut := head_shell.about()["nuts"].get(name):
            last = items[into[-1]]
            found.append(Item(f"head_nut_{name}", hardware.nut(nut["size"]), last.on, last.area, tidy(nut["at"]), facing(nut["out"]), tuple(-v for v in nut["out"]), last.order - 1, (bolt.id,), (last.id, bolt.id, through), rides=last.rides))
        if insert and not pocket:
            x, y, _ = one["at"]
            found.append(Item(insert[0], hardware.insert("M3"), "head", "head", (x, y, head_shell.BEARING_TOP), (0, 0, 0), (0, 0, 1), 29, ("head_bearing_mount",), ("head_bearing_mount", bolt.id, "head_cowl")))
    return found


# The color of every screw's head. hardware.BLACK_STEEL for the second one gives black screws in black parts.
IN_WHITE, IN_BLACK = hardware.STEEL, hardware.STEEL
WHITE = ("trunk_front", "trunk_tail", "head_hood", "head_cowl", "head_face", "*_thigh_shell", "*_shin_guard", "*_foot_shell")  # the white parts


def color_of(seat: str) -> str:
    """The color of a screw whose head sits on this item."""
    return IN_WHITE if any(fnmatchcase(seat, name) for name in WHITE) else IN_BLACK


def in_color(items: list[Item]) -> list[Item]:
    """Every screw and washer in its color. A screw's head sits on the first part it may touch."""
    return [replace(item, part=hardware.painted(item.part, color_of(item.may_touch[0]))) if item.part.kind == "screw" and item.may_touch else item for item in items]


def with_screws(items: list[Item], legs, frame, neck) -> list[Item]:
    """The items, held by their screws, and the screws. legs: new_legs.py, which knows the screws below the hips.
    frame, neck: new_frame.py and new_neck.py, which know those of the trunk frame and of the links between the head's servos."""
    known = {item.id: item for item in items}
    found = [*servo_screws(known, legs), *frame.screws(known), *neck.screws(known), *head_screws(known), *legs.screws(known)]
    held: dict[str, list[str]] = {}
    for item in found:
        if "screw" in item.id:
            held.setdefault(item.may_touch[0], []).append(item.id)
            if item.part in (CASE, LONG_CASE, SUNK) or "spacer" in item.id:  # it holds the servo or spacer behind too
                held.setdefault(item.may_touch[1], []).append(item.id)
    return [replace(item, held_by=item.held_by + tuple(held.get(item.id, ()))) for item in items] + found
