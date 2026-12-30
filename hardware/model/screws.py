"""Every screw that holds the frame to the servos, and the frame together.

The holes are where the maker's drawing has them on the servo and its horns. How far out each head
sits was measured on the printed parts, with a line through every hole. All of these line up.
"""

from dataclasses import replace
from fnmatch import fnmatchcase

import numpy as np

from core import Item, turn_for, turned
from parts import hardware, head_shell, stand_ins

HORN = hardware.screw("M3", 6, "button")  # nine of these come with each servo
SHORT = hardware.screw("M3", 5, "button")  # for thin plates: a 6 mm screw goes through the free horn and scrapes the servo
CASE = hardware.servo_case_screw(6)  # eight of these too
SUNK = hardware.screw("M2", 6, "flat")  # where a round head would rub on the part that turns behind it


def horns(ours=None) -> dict[str, tuple[str, float]]:
    """Which part is screwed to a horn, and how far from the horn the screw heads rest."""
    seats = {
        "neck_pitch_horn": ("neck_left_plate", 2.25),
        "neck_pitch_free_horn": ("neck_right_plate", 2.15),
        "head_pitch_horn": ("neck_head_link", 2.25),
        "head_pitch_free_horn": ("neck_head_link", 2.15),
        "head_yaw_horn": ("neck_head_link", 2.25),
        "head_yaw_free_horn": ("neck_head_link", 2.25),
        "head_roll_horn": ("head_neck_link", 2.09),
    }
    for side in ("left", "right"):
        seats |= {
            f"{side}_hip_yaw_horn": (f"{side}_hip_upper", 2.99),
            f"{side}_hip_roll_horn": (f"{side}_hip_bracket", 3.25),
            f"{side}_hip_roll_free_horn": (f"{side}_hip_bracket", 3.15),
            f"{side}_hip_pitch_horn": (f"{side}_thigh_outer_plate", 3.15),
            f"{side}_hip_pitch_free_horn": (f"{side}_thigh_inner_plate", 3.2),
        }
    return seats if ours else seats | {
        "left_knee_horn": ("left_shin_plate", 3.75),
        "left_knee_free_horn": ("left_shin_inner_plate", 3.2),
        "right_knee_horn": ("right_shin_inner_plate", 3.15),
        "right_knee_free_horn": ("right_shin_plate", 3.85),
    }  # nothing for the ankles: our foot covers have no holes for their horns yet


def cases(ours=None) -> dict[str, list[tuple[str, tuple[int, ...], float]]]:
    """Which part is screwed to a servo's case, through which of its holes (0 to 3 on the driving side,
    4 to 7 on the back) and how far out the heads rest."""
    seats = {
        "neck_pitch_servo": [("trunk_top_front", (2, 3), 3.53), ("trunk_top_front", (6, 7), 3.73)],
        "head_pitch_servo": [("neck_left_plate", (2, 3), 3.05), ("neck_right_plate", (6, 7), 1.85)],
        "head_yaw_servo": [("head_neck_link", (2, 3), 2.0), ("head_neck_link", (6, 7), 3.2)],
        "head_roll_servo": [("head_servo_mount", (2, 3, 6, 7), 1.0)],
    }
    for side, near in (("left", 1), ("right", 0)):
        front, back = ("outer", "inner") if side == "left" and not ours else ("inner", "outer")
        ankle = (2.65, 2.65) if ours else (2.05, 2.0)
        shin = {"outer": f"{side}_shin_plate", "inner": f"{side}_shin_inner_plate"}
        seats |= {
            f"{side}_hip_yaw_servo": [("trunk_top_front", (0, 1, 2, 3), 2.2), ("trunk_top_front", (4, 5, 6, 7), 2.8)],
            f"{side}_hip_roll_servo": [(f"{side}_hip_upper", (2, 3, 6, 7), 3.0), (f"{side}_hip_lower", (4, 5), 1.5)],
            f"{side}_hip_pitch_servo": [(f"{side}_hip_bracket", (near, 2, 3), 2.0)],  # on its back a wall covers the holes
            f"{side}_knee_servo": [(f"{side}_thigh_{front}_plate", (2, 3), 2.05), (f"{side}_thigh_{back}_plate", (6, 7), 2.0)],
            f"{side}_ankle_servo": [(shin[front], (2, 3), ankle[0]), (shin[back], (6, 7), ankle[1])],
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


def servo_screws(items: dict[str, Item], ours=None, frame=None) -> list[Item]:
    """ours and frame: as in with_screws()."""
    found = []
    for horn, (plate, seat) in horns(ours).items():
        way, servo = turned(items[horn].turn), horn.replace("_free_horn", "_servo").replace("_horn", "_servo")
        for n, hole in enumerate(items[horn].part.holes[:4], 1):
            out = way @ hole.out
            bolt = SHORT if horn.startswith(("neck", "head")) else HORN  # the neck's plates are thin, and one kind is easier than two
            found.append(screw(f"{horn}_screw_{n}", bolt, items[plate], way @ hole.at + items[horn].at + seat * out, out, (horn, servo)))
            found[-1] = replace(found[-1], held_by=(horn,))
    if ours:
        for horn in (f"{side}_{name}" for side in ("left", "right") for name in ours.ON_HORNS):
            way = turned(items[horn].turn)
            found += ours.horn_screws(items, horn, [(way @ hole.at + items[horn].at, way @ hole.out) for hole in items[horn].part.holes[:4]])
    for servo, seats in (frame.cases(cases(ours)) if frame else cases(ours)).items():
        way, n = turned(items[servo].turn), 0
        for plate, holes, seat in seats:
            for i in holes:
                hole, n = items[servo].part.holes[i], n + 1
                out = way @ hole.out
                bolt = SUNK if plate.endswith("hip_lower") else CASE
                found.append(screw(f"{servo}_screw_{n}", bolt, items[plate], way @ hole.at + items[servo].at + seat * out, out, (servo,), items[servo].order))
        # The two in the middle hold the horns on the servo.
        drive, free = items[servo.replace("_servo", "_horn")], items.get(servo.replace("_servo", "_free_horn"))
        top, end = drive.part.holes[4], items[servo].part.holes[9]
        out = way @ top.out
        found.append(replace(screw(f"{drive.id}_center_screw", HORN, drive, way @ top.at + drive.at, out, (servo,)), order=drive.order - 1, held_by=(servo,)))
        out = way @ end.out
        if free:
            found.append(replace(screw(f"{free.id}_center_screw", stand_ins.WIDE_SCREW, free, way @ end.at + items[servo].at, out, (servo,)), order=free.order - 1, held_by=(servo,)))
    return found


def spacer_screws(items: dict[str, Item], ours=None) -> list[Item]:
    """Two through each leg plate into the brass inserts in the ends of the spacers."""
    found = []
    for side in ("left", "right"):
        for section, z, plates in (("thigh", -20.4, ("thigh_outer_plate", "thigh_inner_plate")), ("shin", -99.05, ("shin_plate", "shin_inner_plate")))[: 1 if ours else 2]:
            spacer, n = items[f"{side}_{section}_spacer"], 0
            middle = {"left": {"thigh": 90.7 if ours else 90.5, "shin": 90.4}, "right": {"thigh": -90.7, "shin": -90.8}}[side][section]
            for plate in plates:
                plate = items[f"{side}_{plate}"]
                out = np.array(plate.pull, float)
                seat = 2.1 if (side == "left") == (out[1] > 0) else 1.85
                for x in (-27.06, -43.06):
                    n += 1
                    face = np.array([x, middle + 18.45 * out[1], z])
                    pocket, bolt = f"{side}_{section}_spacer_insert_{n}", f"{side}_{section}_spacer_screw_{n}"
                    found.append(screw(bolt, hardware.screw("M3", 8, "button"), plate, face + seat * out, out, (spacer.id, pocket), spacer.order))
                    found.append(Item(pocket, hardware.insert("M3"), spacer.on, spacer.area, tidy(face), facing(out), spacer.pull, spacer.order + 1, (spacer.id,), (spacer.id, plate.id, bolt)))
    return found


def deck_screws(items: dict[str, Item]) -> list[Item]:
    """The six that hold today's three frame parts of the body together. new_frame.py has the ones of the new frame."""
    found = []

    def join(name, n, long, through, into, head, out, face):
        pocket, bolt = f"{name}_insert_{n}", f"{name}_screw_{n}"
        found.append(screw(bolt, hardware.screw("M3", long), items[through], head, out, (into, pocket)))
        found.append(Item(pocket, hardware.insert("M3"), "trunk", "body", tidy(face), facing(out), items[into].pull, 30, (into,), (into, through, bolt)))

    for n, s in enumerate((1, -1), 1):
        join("carrier", n, 12, "trunk_top_front", "trunk_bottom", (5.28, s * 7, 51.9), (0, 0, 1), (5.28, s * 7, 44.79))
        join("deck", n, 8, "trunk_top_back", "trunk_top_front", (-61.11, s * 10, 60.54), (-1, 0, 0), (-59.11, s * 10, 60.54))
        join("deck", n + 2, 8, "trunk_top_front", "trunk_top_back", (-57.11, s * 27.03, 53.19), (1, 0, 0), (-59.11, s * 27.03, 53.19))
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
    "servo_left": ("head_cowl", "left_antenna_servo"),
    "servo_right": ("head_cowl", "right_antenna_servo"),
    "horn_left": ("left_antenna_hub", "left_antenna_horn"),
    "horn_right": ("right_antenna_hub", "right_antenna_horn"),
    "foot": ("head_tray", "face_carrier"),
    "computer": ("computer", "head_deck"),
    "ears": ("ears_board", "head_deck"),
    "deck": ("head_servo_mount", "head_deck"),
    "eye_left": ("left_eye", "face_carrier"),
    "eye_right": ("right_eye", "face_carrier"),
    "camera": ("face_carrier", "camera"),
    "depth": ("heat_plate", "depth_camera", "face_carrier"),
    "face": ("head_face", "face_carrier"),
}


def head_screws(items: dict[str, Item]) -> list[Item]:
    """Every screw of the head where design/new_head.py puts it, and the two brass inserts in the bearing holder."""
    found = []
    for name, one in head_shell.about()["screws"].items():
        through, *into = next(parts for start, parts in HEAD.items() if name.startswith(start))
        insert = (f"head_screw_insert_{name[-1]}",) if name.startswith("bearing") else ()
        order = min(items[id].order for id in into)
        bolt = screw(f"head_screw_{name}", hardware.screw(one["size"], one["long"], one["head"]), items[through], one["at"], one["out"], (*into, *insert), order)
        found.append(replace(bolt, on=one["on"]))
        if insert:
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


def with_screws(items: list[Item], ours=None, frame=None) -> list[Item]:
    """The items, held by their screws, and the screws. ours: new_legs.py, if the robot has our own lower legs.
    frame: new_frame.py, if it has our own trunk frame."""
    known = {item.id: item for item in items}
    found = [*servo_screws(known, ours, frame), *spacer_screws(known, ours), *(frame.screws(known) if frame else deck_screws(known)), *head_screws(known), *(ours.screws(known) if ours else [])]
    held: dict[str, list[str]] = {}
    for item in found:
        if "screw" in item.id:
            held.setdefault(item.may_touch[0], []).append(item.id)
            if item.part in (CASE, SUNK) or "spacer" in item.id:  # it holds the servo or spacer behind too
                held.setdefault(item.may_touch[1], []).append(item.id)
    return [replace(item, held_by=item.held_by + tuple(held.get(item.id, ()))) for item in items] + found
