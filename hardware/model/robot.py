"""The whole robot: which part goes where, the wires, and the steps to build it.

Places are in robot coordinates with the robot at rest: standing straight-legged, looking ahead.
`decided=False` marks places that are only an idea so far.
"""

import re
from dataclasses import replace
from fnmatch import fnmatchcase
from urllib.parse import urljoin

import numpy as np

import connections
import hip_cables
import neck_cables
import head_wires
import joints
import new_frame
import new_legs
import new_neck
import wiring
from check import bends
from core import Item, Question, Robot, Step, Wire, turn_for, turned
from parts import button_parts, hardware, head_board, motion, pin_guard, power, trunk, usb_plugs
from parts import head as head_parts
from parts import head_shell
from parts import new_legs as leg_parts
from parts.plastics import SOFT_TPU, TPU
from parts.printed import ours
from parts.stand_ins import box
from screws import in_color, tidy, with_screws

UP, DOWN, FRONT, BACK, LEFT, RIGHT = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)


def out(side: str):
    return LEFT if side == "left" else RIGHT


def into(side: str):
    return RIGHT if side == "left" else LEFT


# ---------------------------------------------------------------- servos
# One per joint: the moving body its case sits on, the body its horns turn with, and where the
# published robot has it (the place and turn of its case file, `wj-wk00-0123middlecase_56`). Only the left knee and
# ankle sit turned half round about z, so that the left leg mirrors the right one, and the head turn servo sits
# 6.5 mm higher (RAISE in hardware/body/frame/neck_links.py), still on its axis.
SERVOS = {
    "neck_pitch": ("trunk", "neck_lower", "neck", (1, 9.7, 64.5), (0, 90, 0)),
    "head_pitch": ("neck_lower", "neck_upper", "neck", (1, 9.7, 130.5), (0, 90, 0)),
    "head_yaw": ("neck_yaw", "neck_upper", "neck", (26.5, 0.1, 210.05), (90, 0, 0)),
    "head_roll": ("head", "neck_yaw", "head", (51.4, 0.1, 219.35), (90, -90, 0)),
    "left_hip_yaw": ("trunk", "left_hip", "body", (-44.5, 35, 55.39), (-90, 0, 180)),
    "left_hip_roll": ("left_hip", "left_bracket", "body", (-9.4, 35, 25.43), (-90, -90, 0)),
    "left_hip_pitch": ("left_bracket", "left_thigh", "left leg", (-9.56, 99.7, -0.07), (0, 0, 0)),
    "left_knee": ("left_thigh", "left_shin", "left leg", (-35.06, 81.6, -53.22), (180, -90, 0)),
    "left_ankle": ("left_shin", "left_foot", "left leg", (-35.06, 81.7, -131.87), (180, -90, 0)),
    "right_hip_yaw": ("trunk", "right_hip", "body", (-44.5, -35, 55.39), (-90, 0, 180)),
    "right_hip_roll": ("right_hip", "right_bracket", "body", (-9.4, -35, 25.43), (-90, -90, 0)),
    "right_hip_pitch": ("right_bracket", "right_thigh", "right leg", (-9.56, -99.7, -0.07), (180, 0, 0)),
    "right_knee": ("right_thigh", "right_shin", "right leg", (-35.06, -81.6, -53.22), (0, -90, 0)),
    "right_ankle": ("right_shin", "right_foot", "right leg", (-35.06, -81.7, -131.87), (0, -90, 0)),
}
JOINT_NAMES = {
    "neck_pitch": "neck", "head_pitch": "head nod", "head_yaw": "head turn", "head_roll": "head tilt",
    "hip_yaw": "hip turn", "hip_roll": "hip side", "hip_pitch": "hip swing", "knee": "knee", "ankle": "ankle",
}  # fmt: skip
# From that file's zero point to the servo's shaft, halfway between its mounting faces. This puts the
# mounting faces where hardware/body/design/FRAME.md measured them.
SHAFT = (-25.505, -9.6, 0)


def joint_name(joint: str) -> str:
    side, _, rest = joint.partition("_")
    return f"{side} {JOINT_NAMES[rest]}" if side in ("left", "right") else JOINT_NAMES[joint]


# Most servos slide out along their case, and their horns come off first. These don't.
OUT_ANOTHER_WAY = {"neck_pitch": UP, "head_yaw": BACK, "left_hip_yaw": FRONT, "right_hip_yaw": FRONT, "left_hip_roll": DOWN, "right_hip_roll": DOWN, "left_hip_pitch": DOWN, "right_hip_pitch": DOWN, "left_knee": LEFT, "right_knee": RIGHT, "left_ankle": DOWN, "right_ankle": DOWN}
HORNS_TURNED = {"head_roll": 32, "head_yaw": 45}  # degrees that a driving horn sits turned on its shaft while the servo is in the middle
NO_FREE_HORN = ("left_hip_yaw", "right_hip_yaw", "head_roll")  # nothing hangs on these three free horns, so they stay in the box
OUT_WITH_HORNS = ("left_hip_yaw", "right_hip_yaw", "left_hip_pitch", "right_hip_pitch", "head_pitch")


def servos() -> list[Item]:
    items = []
    for joint, (case, horns, area, at, turn) in SERVOS.items():
        name = joint_name(joint).capitalize()
        way = turned(turn)
        shaft, along = way[:, 1], way[:, 0]  # out of the driving side, and from the shaft along the case
        place, turn = tidy(way @ SHAFT + at), turn_for(along, -way[:, 2])
        servo, horn, back = f"{joint}_servo", f"{joint}_horn", f"{joint}_free_horn"
        pull = OUT_ANOTHER_WAY.get(joint, tidy(along))
        a = np.radians(HORNS_TURNED.get(joint, 0))
        horn_turn = turn_for(np.cos(a) * along + np.sin(a) * way[:, 2], np.sin(a) * along - np.cos(a) * way[:, 2]) if a else turn
        ways, order = ((pull, pull), 46) if joint in OUT_WITH_HORNS else ((tidy(shaft), tidy(-shaft)), 38)
        items += [
            Item(servo, replace(motion.STS3215, name=f"{name} servo"), case, area, place, turn, pull, 40, may_touch=(horn,) if joint in NO_FREE_HORN else (horn, back)),
            Item(horn, replace(motion.DRIVE_HORN, name=f"{name} servo's driving horn"), horns, area, place, horn_turn, ways[0], order, (servo,), (servo,)),
            *(() if joint in NO_FREE_HORN else (Item(back, replace(motion.FREE_HORN, name=f"{name} servo's free horn"), horns, area, place, turn, ways[1], order, (servo,), (servo,)),)),
        ]
    return [new_legs.seated(item, new_legs.PLATES[item.id.partition("_")[2]]) if item.id.partition("_")[2] in new_legs.PLATES else item for item in items]


def directions() -> dict[str, str]:
    """Which way each servo's driving horn turns when its joint's angle grows, looking straight at that horn."""
    joints_by_name = {body["joint"]["name"]: (body["id"], body["joint"]["axis"]) for body in joints.bodies() if body["joint"]}
    found = {}
    for joint, (_, horns, _, _, turn) in SERVOS.items():
        moving, axis = joints_by_name[joint]
        way = np.dot(turned(turn)[:, 1], axis) * (1 if horns == moving else -1)  # where the case is what moves, the horn turns the other way in it
        found[joint] = "counterclockwise" if way > 0 else "clockwise"
    return found


# ---------------------------------------------------------------- head
CAP = "Black cap on the head's corner. It comes off to reach the eye's USB port."
HUB = "Turns with the antenna servo and holds the antenna."


def usb_plugs_in(slope: float) -> list[Item]:
    """The plugs at both ends of the head's three USB cables, each in its socket. The hearing board's other end is its locking plug."""
    def plug(id, name, part, at, x, y, pull, order, into, rides=""):
        return Item(id, replace(part, name=name), "head", "head", at, turn_for(x, y), pull, order, held_by=(into,), may_touch=(into,), rides=rides)

    computer, eye, board = head_shell.COMPUTER_USB, head_shell.DEPTH_USB, head_shell.ADAPTER_USB
    low = [plug(f"usb_{who}", f"USB plug of the {long}", usb_plugs.low_a(), computer[k], UP, LEFT, BACK, 9, "computer") for k, (who, long) in enumerate((("camera", "depth camera's cable"), ("antennas", "antennas' cable"), ("ears", "hearing board's cable")))]
    return [
        *low,
        plug("usb_camera_end", "Depth camera's USB plug", usb_plugs.angled_c(), eye, LEFT, (np.cos(slope), 0, -np.sin(slope)), (-np.sin(slope), 0, -np.cos(slope)), 9, "depth_camera", "face_carrier"),
        plug("usb_antennas_end", "Antennas' USB plug", usb_plugs.straight_c(), board, UP, RIGHT, FRONT, 9, "antenna_adapter", "head_tray"),
        *[plug(f"{side}_antenna_plug", f"{side.capitalize()} antenna servo's plug", motion.SMALL_SERVO_PLUG, at, UP, BACK, RIGHT, 8, "antenna_adapter", "head_tray") for side, at in zip(("left", "right"), head_shell.ANTENNA_PLUGS)],
    ]


def head_bought() -> list[Item]:
    """The electronics in the head and what cools them."""

    def put(id, part, at, x, y, pull, order, by="face_carrier", **more):
        return Item(id, part, "head", "head", at, turn_for(x, y), pull, order, held_by=(by,), **more)

    slope, tilt = np.radians(15), np.radians(head_shell.LOOK_DOWN)  # of the back of the head, and of the depth camera
    plate = head_shell.drawn("heat_plate", "Heat plate", "Carries the depth camera's and the headlamp's heat away.", "frame", "aluminum", grams=9.5)
    items = [
        put("computer", head_parts.raspberry_pi_5(), head_shell.COMPUTER, BACK, DOWN, RIGHT, 12, "head_deck"),
        put("pin_plug", head_parts.pin_plug(), head_shell.PIN_PLUG, FRONT, UP, RIGHT, 9, "computer", may_touch=("computer",)),
        put("ears_board", head_parts.ears_board(), head_shell.EARS, BACK, UP, LEFT, 12, "head_deck"),
        put("microphone_ring", head_parts.microphone_ring(), head_shell.RING, LEFT, FRONT, UP, 11, "head_deck"),
        put("speaker", head_parts.speaker(), head_shell.SPEAKER, RIGHT, (np.cos(slope), 0, np.sin(slope)), (0.259, 0, -0.966), 11, "speaker_clamp", rides="head_cowl"),
        put("regulator", power.regulator(), head_shell.REGULATOR, RIGHT, UP, BACK, 13, "head_tray"),
        put("antenna_adapter", replace(motion.SERVO_ADAPTER, name="Antennas' servo board", purpose="Lets the computer talk to both antenna servos over USB."), head_shell.ADAPTER, UP, BACK, RIGHT, 13, "head_tray", rides="head_tray"),
        *(put(f"split_{name}", replace(motion.WAGO_5, name=f"Head's {word} connector", purpose="Shares out the 5 V for all in the head but the computer."), at, LEFT, BACK, UP, 13, "head_tray") for name, word, at in zip(("5v", "ground"), ("5 V", "ground"), head_shell.WAGOS)),
        put("head_board", head_board.head_board(), head_shell.HEAD_BOARD, FRONT, UP, RIGHT, 13, "head_tray", rides="head_tray"),
        put("pin_guard", pin_guard.pin_guard(), head_shell.PIN_GUARD, FRONT, UP, RIGHT, 9, "computer", may_touch=("computer",)),
        put("camera", head_parts.wide_camera(), head_shell.CAMERA, RIGHT, DOWN, FRONT, 12),
        put("depth_camera", head_parts.depth_camera(), head_shell.DEPTH, LEFT, (np.sin(tilt), 0, np.cos(tilt)), BACK, 11, rides="face_carrier"),
        *usb_plugs_in(slope=tilt),
        put("headlamp", head_parts.headlamp(), head_shell.LAMP, LEFT, UP, FRONT, 12, "heat_plate", rides="heat_plate"),
        put("reflector", head_parts.reflector(), (head_shell.REFLECTOR, *head_shell.LAMP[1:]), RIGHT, DOWN, FRONT, 11),
        Item("heat_plate", plate, "head", "head", pull=BACK, order=10, held_by=("face_carrier",), rides="face_carrier"),
    ]
    for side, s in (("left", 1), ("right", -1)):
        down = (0, -s * np.sin(head_shell.SPIN), -np.cos(head_shell.SPIN))
        servo, horn, name = f"{side}_antenna_servo", f"{side}_antenna_horn", side.capitalize()
        (x, z), eye = head_shell.ANTENNA, head_shell.EYE
        place, turn = (x, s * head_shell.SERVO_FACE, z), turn_for(FRONT, (0, 0, -s))  # in line with the antenna's hub
        items += [
            put(f"{side}_eye", replace(head_parts.amoled_eye(), name=f"{name} eye screen"), (eye[0], s * eye[1], eye[2]), np.cross(down, FRONT), down, BACK, 13, rides="face_carrier"),
            # The speaker only passes without the servos, and they only pass without its clamp. So they go in between. Their way out is
            # 7 mm down, 3 mm inward and on down. This straight line comes close to it
            Item(servo, replace(motion.SCS0009, name=f"{name} antenna servo"), "head", "antennas", place, turn, (0, -0.247 * s, -0.969), 9, ("head_cowl",), (horn,), rides="head_cowl"),
            Item(horn, replace(motion.SCS0009_HORN_PART, name=f"{name} antenna servo's horn"), f"{side}_antenna", "antennas", place, turn, out(side), 7, (servo,), (servo,)),
        ]
    return items


def head() -> list[Item]:
    """The head, as hardware/body/design/new_head.py draws it, and what is in it."""

    def part(id, name, purpose, pull, order, layer="shell", file=None, by=(), after=(), rides="", **more):
        return Item(id, head_shell.drawn(file or id, name, purpose, layer, **more), "head", "head", pull=pull, order=order, held_by=by, after=after, rides=rides)

    items = [
        part("head_hood", "Head hood", "The white top and front of the head. It takes the knock when the robot falls and props itself up.", UP, 2),
        part("head_face", "Face", "The white face: one plate with the eye rings and the holes for lamp and cameras.", FRONT, 3),
        part("camera_ring", "Camera cone", "Guards the camera's lens from knocks and from the lamp's light.", FRONT, 2, by=("head_face",)),
        part("face_carrier", "Face carrier", "Holds the eyes, the cameras and the lamp behind the face, and hides the boards.", FRONT, 4, "frame"),
        *(part(f"{side}_eye_foam", f"{side.capitalize()} eye's foam ring", "Keeps the edge of the glass off the hard rim.", FRONT, 4, "frame", by=("head_face",), material="black foam") for side in ("left", "right")),
        part("depth_foam", "Foam round the depth camera", "Covers the green board and keeps stray light out.", FRONT, 11, "frame", by=("depth_camera",), material="black foam"),
        part("head_cowl", "Back of the head", "Covers the back of the head and carries the speaker and the antennas.", BACK, 5, after=("left_antenna_hub", "right_antenna_hub", *(f"head_screw_horn_{side}_{k}" for side in ("left", "right") for k in range(3)))),
        part("speaker_foam", "Foam round the speaker", "Seals the speaker against the back of the head, so its sound goes out and not in.", (0.259, 0, -0.966), 12, "frame", by=("speaker",), rides="head_cowl", material="black foam"),
        part("speaker_clamp", "Speaker clamp", "Presses the speaker against the back of the head.", (0.259, 0, -0.966), 8, "frame", rides="head_cowl"),
        part("head_tray", "Head floor", "The black underside with the chin. The face stands on it, and both big boards stand in its grooves.", DOWN, 6),
        part("head_deck", "Head deck", "Sits on the tilt servo's holder. It carries the roof, the microphones and both big boards.", UP, 7, "frame"),
        part("head_bearing_mount", "Head bearing holder", "Holds the bearing the back of the head tilts on, and the back of the head.", BACK, 30, "frame", "bearing_mount"),
        Item("head_bearing", replace(hardware.bearing("6704ZZ"), name="Head bearing"), "head", "head", (-40.1, 0.1, 193.85), (0, -90, 0), BACK, 29, ("head_bearing_mount",), ("head_bearing_mount", "head_yoke")),
        Item("head_servo_mount", trunk.PARTS["head_servo_mount"], "head", "head", pull=UP, order=28, may_touch=("head_roll_servo",)),
        *head_bought(),
    ]
    soft = {**{f"roof_{k}": (f"roof_{k}", "head_deck") for k in range(4)}, **{f"side_{side}": (f"side_{side}_0", "head_tray") for side in ("left", "right")},
            **{f"low_{side}": (f"low_{side}", "head_tray") for side in ("left", "right")}, "back_left": ("bearing_0", "head_bearing_mount"), "back_right": ("bearing_1", "head_bearing_mount")}
    for name, (bolt, post) in soft.items():
        shell, order = ("head_cowl", 6) if name.startswith("back") else ("head_hood", 3)
        washer = part(f"washer_{name}", "Soft washer", "Lets the head's shell give a little in a fall.", UP, order, "frame", by=(f"head_screw_{bolt}",), material=SOFT_TPU)
        inserts = (f"head_screw_insert_{bolt[-1]}" if name.startswith("back") else f"head_insert_{bolt}",)
        items.append(replace(washer, may_touch=(shell, post, *inserts)))
    for side, s in (("left", 1), ("right", -1)):
        hub, name = f"{side}_antenna_hub", side.capitalize()
        items += [
            part(f"head_pad_{side}", f"{name} corner cap", CAP, (0, s * 0.707, 0.707), 1),
            Item(hub, head_shell.drawn(f"antenna_{side}_base", f"{name} antenna hub", HUB), f"{side}_antenna", "antennas", pull=out(side), order=2),
            Item(f"{side}_antenna", head_shell.drawn(f"antenna_{side}_rod", f"{name} antenna", "Moves to show mood."), f"{side}_antenna", "antennas", pull=(-0.26, 0, 0.97), order=1, held_by=(hub,), may_touch=(hub,)),
        ]
    return items


# ---------------------------------------------------------------- neck
def neck_cover() -> list[Item]:
    """Two halves that go on from the sides when everything under them is in, each with one screw."""
    x, z = 1, 107  # NECK_SCREW in design.py
    items = []
    for side, s, face in (("left", 1, 24.4), ("right", -1, -21.75)):
        half, plate, bolt, pocket = f"neck_yoke_{side}", f"neck_{side}_plate", f"neck_cover_screw_{side}", f"neck_cover_insert_{side}"
        way = turn_for(FRONT, (0, 0, -s))  # out of the plate
        items += [
            Item(half, ours(half, f"{side.capitalize()} half of the neck cover", "Hides the neck's servos and closes the gap in the body at every angle."), "neck_lower", "neck", pull=out(side), order=2,
                 held_by=(bolt,), may_touch=("neck_yoke_left", "neck_yoke_right", plate, pocket), after=("neck_collar", "trunk_tail", "battery_latch", "trunk_front", "pan_front", "pan_rear", "trunk_mid")),
            Item(bolt, hardware.screw("M3", 8, "button"), "neck_lower", "neck", (x, s * 26.6, z), way, out(side), 1, may_touch=(half, plate, pocket)),
            Item(pocket, hardware.insert("M3"), "neck_lower", "neck", (x, face, z), way, out(side), 9, held_by=(plate,), may_touch=(half, plate, bolt)),
        ]  # fmt: skip
    return items


def neck() -> list[Item]:
    return [
        *neck_cover(),
        *new_neck.links(),
    ]


# ---------------------------------------------------------------- body
def button() -> list[Item]:
    """The power button on the battery cradle, shown switched on: its key flush with the tail. hardware/body/frame/power_button.py."""
    out, inward, up = (-0.707, 0, 0.707), (0.707, 0, -0.707), 0.5**0.5
    d, slope = -18.0, 1.0  # the board's front: BOARD and BOARD_UP there
    at = tuple(round(v, 3) for v in (-143 + up * (slope - d), 0, 83.09 + up * (slope + d)))
    turn = turn_for((0, -1, 0), (1, 0, 1))
    inside = dict(on="trunk", area="body", pull=inward, rides="button_housing")
    return [
        Item("button_housing", trunk.PARTS["button_housing"], "trunk", "body", pull=out, order=7, may_touch=("battery_cradle", "button_board", "button_key")),
        Item("button_board", button_parts.board(), at=at, turn=turn, order=8, held_by=("battery_cradle",), may_touch=("battery_cradle", "button_housing", "button_switch", "button_light"), **inside),
        Item("button_switch", button_parts.switch(), at=at, turn=turn, order=9, held_by=("button_board",), may_touch=("button_board", "button_key"), **inside),
        Item("button_light", button_parts.light(), at=at, turn=turn, order=9, held_by=("button_board",), may_touch=("button_board",), **inside),
        Item("button_key", trunk.PARTS["button_key"], order=10, held_by=("button_housing", "button_switch"), may_touch=("button_housing", "button_switch"), **inside),
        Item("light_bar", trunk.PARTS["light_bar"], "trunk", "body", pull=inward, order=3, held_by=("trunk_tail",), may_touch=("trunk_tail",), rides="trunk_tail"),
    ]


# Parts that shouldn't be printed yet, because something about them will still change, and what that is, as a sentence
NOT_YET: tuple[str, ...] = ("trunk_top_front",)
WHY_NOT = ("In the hardest fall it's a little too weak beside the hip servos' upper screws, and it's being made "
           "stronger there: [our parts, weakest first](LOADS.md#our-parts-weakest-first).")


ON_GITHUB = "https://github.com/GrayM8/bob-the-duck/blob/main/hardware/model/"


def full_links(text: str) -> str:
    """The same with links that work everywhere, not only on a page in this folder."""
    return re.sub(r"\]\((?!https?:|#)([^)]+)\)", lambda link: f"]({urljoin(ON_GITHUB, link[1])})", text)


def not_yet(items: list[Item]) -> str:
    """The same as a sentence, or nothing once the list above is empty."""
    names = list(dict.fromkeys(item.part.name.lower().removeprefix("left ").removeprefix("right ") for item in items if item.id in NOT_YET))
    if not names:
        return ""
    return f"{' and '.join(filter(None, (', '.join(names[:-1]), names[-1])))}. {WHY_NOT}"


LATCH_SCREWS = "latch_screw_1", "latch_screw_2"  # from inside, for the whole tail is pulled off by the catch


def facing(way) -> tuple:
    """The turn that points a screw's head or an insert's open end along this direction."""
    way = np.array(way, float) / np.linalg.norm(way)
    across = np.cross(way, (0, 1, 0) if abs(way[1]) < 0.9 else (1, 0, 0))
    return turn_for(across, np.cross(way, across))


def cover_screws() -> list[Item]:
    """What holds the body's covers, besides the hooks and tongues that are part of them: mounts() in hardware/body/design/design.py."""
    lean, steep = np.array((0, 124, -10)) / np.hypot(124, 10), np.array((1, 0, -np.tan(np.radians(15)))) * np.cos(np.radians(15))
    side, low = np.array((24, 60 - 60 / 124, 84)), np.array((70 - 39 * np.tan(np.radians(15)), 35, 53))
    places = []  # screw, its length, the way out, under its head, the insert's open end or its name if new_frame.py puts it in, the cover, and what the insert sits in
    for name, s in (("left", 1), ("right", -1)):
        m = np.array((1, s, 1))
        places += [(f"chest_screw_side_{name}", 8, lean * m, (side - 1.3 * lean) * m, (side - 3.7 * lean) * m, "trunk_front", "trunk_mid"),
                   (f"chest_screw_low_{name}", 8, steep, (low + 0.2 * steep) * m, (low - 2.6 * steep) * m, "trunk_front", "pan_front")]  # fmt: skip
    places += [
        ("belly_screw_front", 8, DOWN, (9, 0, -30), "front_belly_insert", "pan_front", "trunk_bottom"),
        ("belly_screw_rear", 8, DOWN, (-45, 0, -30.4), "rear_belly_insert", "pan_rear", "trunk_bottom"),
        ("tail_screw", 12, BACK, (-116.3, -21, 63.0), "tail_insert", "trunk_tail", "trunk_top_back"),
    ]
    items = []
    for id, long, way, seat, face, cover, under in places:
        way, seat = (tuple(round(float(v), 4) for v in p) for p in (way, seat))
        brass = face if isinstance(face, str) else id.replace("_screw", "_insert")
        items.append(Item(id, hardware.screw("M3", long, "button"), "trunk", "body", seat, facing(way), way, 1, may_touch=(cover, under, brass, "tail_washer"), rides="trunk_tail" if id == "tail_screw" else ""))
        if not isinstance(face, str):
            face = tuple(round(float(v), 4) for v in face)
            items.append(Item(brass, hardware.insert("M3"), "trunk", "body", face, facing(way), way, 9, held_by=(under,), may_touch=(cover, under, id), rides=under))
    # the chest's upper two hold nothing, they are only there for the look, and cut their thread into the chest itself
    for name, s in (("left", 1), ("right", -1)):
        at = np.array((70 - 15 * np.tan(np.radians(15)), s * 29.5, 77)) + 0.2 * steep
        items.append(Item(f"chest_screw_top_{name}", hardware.screw("M3", 8, "button"), "trunk", "body", tuple(round(float(v), 4) for v in at), facing(steep), tuple(round(float(v), 4) for v in steep), 1, may_touch=("trunk_front",), rides="trunk_front"))
    # under the tail's screw, whose hole is 5 mm wide: so it holds the tail back, but passes on nothing across in a fall
    items.append(Item("tail_washer", hardware.washer("M3"), "trunk", "body", (-115.8, -21, 63.0), facing(BACK), DOWN, 2, held_by=("tail_screw",), may_touch=("trunk_tail", "tail_screw"), rides="trunk_tail"))
    return items


def body() -> list[Item]:
    return [
        Item("trunk_tail", ours("trunk_tail", "Tail cover", "The white back of the body. One screw holds it, behind the small hole in its catch. It lifts off backward at 45 degrees, with no wires on it."), "trunk", "body", pull=(-0.707, 0, 0.707), order=2, held_by=("tail_screw",), may_touch=("trunk_mid", "trunk_top_back")),
        Item("battery_latch", ours("battery_latch", "Tail catch", "The black grip on the back that the tail is pulled off by."), "trunk", "body", pull=BACK, order=1, held_by=LATCH_SCREWS, may_touch=("trunk_tail",), rides="trunk_tail"),
        *(Item(id, hardware.screw("M2", 6, "flat"), "trunk", "body", (-140.9, y, 64.5), turn_for(LEFT, UP), FRONT, 1, may_touch=("trunk_tail", "battery_latch"), rides="trunk_tail") for id, y in zip(LATCH_SCREWS, (-12.5, 12.5))),
        Item("trunk_front", ours("trunk_front", "Chest", "The white front of the body."), "trunk", "body", pull=FRONT, order=3, held_by=("chest_screw_side_left", "chest_screw_side_right", "chest_screw_low_left", "chest_screw_low_right"), may_touch=("trunk_mid", "pan_front", "neck_collar")),
        Item("neck_collar", ours("neck_collar", "Neck collar", "The black rim around the neck opening."), "trunk", "body", pull=UP, order=4, held_by=("trunk_front",), may_touch=("trunk_mid", "trunk_front")),
        Item("trunk_mid", ours("trunk_mid", "Middle of the body", "The black band over the hips that the chest and tail lap over. Four hooks hold it on the front deck."), "trunk", "body", pull=UP, order=6, held_by=("trunk_front", "trunk_tail"), may_touch=("trunk_top_front",)),
        *cover_screws(),
        Item("pan_front", ours("pan_front", "Front belly", "Closes the body from below and lets cooling air in at the front."), "trunk", "body", pull=(0.707, 0, -0.707), order=4, held_by=("belly_screw_front",), may_touch=("trunk_bottom", "front_belly_insert")),
        Item("pan_rear", ours("pan_rear", "Rear belly", "Closes the body below the battery."), "trunk", "body", pull=DOWN, order=4, held_by=("belly_screw_rear",), may_touch=("trunk_bottom", "trunk_tail", "rear_belly_insert", "pan_edge")),
        Item("pan_edge", ours("pan_edge", "Soft back edge", "The belly's back edge as a soft strip. In a fall on his back it lands before the hard covers do. A bulb along its inside sits in a groove, so it goes on and off without tools.", TPU), "trunk", "body", pull=(-0.707, 0, -0.707), order=1, may_touch=("pan_rear",)),
        Item("battery_bar", trunk.PARTS["battery_bar"], "trunk", "body", pull=LEFT, order=8, may_touch=("battery_cradle",)),
        Item("battery", power.battery(), "trunk", "body", (-92, 0, 20.5), pull=BACK, order=9, held_by=("battery_bar",), after=("battery_plug_male", "battery_plug_female")),
        Item("battery_cradle", trunk.PARTS["battery_cradle"], "trunk", "body", pull=DOWN, order=11, may_touch=("trunk_top_back", "battery_bar", "charging_jack", "button_housing", "button_board", "jack_washer")),
        Item("charging_jack", power.jack(), "trunk", "body", (-142.7, -30, 46), pull=(0.989, 0.15, 0), order=10, held_by=("jack_nut",), may_touch=("battery_cradle", "jack_washer", "jack_nut")),
        Item("jack_washer", power.jack_washer(), "trunk", "body", (-145.1, -30, 46), pull=BACK, order=6, held_by=("jack_nut",), may_touch=("battery_cradle", "charging_jack", "jack_nut")),
        Item("jack_nut", power.jack_nut(), "trunk", "body", (-145.6, -30, 46), pull=BACK, order=5, may_touch=("jack_washer", "charging_jack")),
        *button(),
        Item("body_wiring", box("body_wiring", "Room for the body's wires", "Stands for the weight and room of the wires in the body until they are drawn one by one.", (14, 40, 24), 30, "#5b5e63", layer="wire", kind="wire", note="Not a part. A guess at how much room and weight the wires need."), "trunk", "body", (-120, 5, 50), pull=BACK, order=7, decided=False),
        Item("motion_sensor", motion.IMU, "trunk", "body", (-87.1, 0, 44.79), (180, 0, 0), DOWN, 12, may_touch=("trunk_top_back",)),
        Item("trunk_top_back", trunk.PARTS["trunk_top_back"], "trunk", "body", pull=BACK, order=20, may_touch=("trunk_top_front", "battery_cradle", "power_board", "motion_sensor")),
        Item("neck_plate", trunk.PARTS["neck_plate"], "trunk", "body", pull=FRONT, order=19, may_touch=("trunk_top_front", "neck_pitch_servo")),
        Item("adapter_holder", trunk.PARTS["adapter_holder"], "trunk", "body", pull=FRONT, order=17, may_touch=("neck_plate",)),
        Item("servo_adapter", motion.SERVO_ADAPTER, "trunk", "body", (31, 0, 60), turn_for(LEFT, UP), FRONT, 15, may_touch=("adapter_holder",)),
        Item("adapter_blank_plug", motion.ADAPTER_BLANK, "trunk", "body", (31, 0, 60), turn_for(LEFT, UP), FRONT, 1, held_by=("servo_adapter",), may_touch=("servo_adapter",), rides="servo_adapter"),
        Item("trunk_top_front", trunk.PARTS["trunk_top_front"], "trunk", "body", pull=(-0.707, 0, 0.707), order=21, after=("trunk_top_back", "foot_screw_1", "foot_screw_2"), may_touch=("trunk_top_back", "trunk_bottom")),
        Item("trunk_bottom", trunk.PARTS["trunk_bottom"], "trunk", "body", pull=DOWN, order=22, may_touch=("trunk_top_front", "left_hip_bearing", "right_hip_bearing")),
        Item("left_hip_bearing", replace(hardware.bearing(), name="Left hip bearing"), "trunk", "body", (-19, 35, -20.39), pull=DOWN, order=23, held_by=("trunk_bottom",), may_touch=("trunk_bottom", "left_hip_lower")),
        Item("right_hip_bearing", replace(hardware.bearing(), name="Right hip bearing"), "trunk", "body", (-19, -35, -20.39), pull=DOWN, order=23, held_by=("trunk_bottom",), may_touch=("trunk_bottom", "right_hip_lower")),
    ]


# ---------------------------------------------------------------- legs
CAPS = {"hip_cap": ((-35, 0), 8), "knee_cap": ((-35.06, -78.72), 6)}  # CAP_SCREWS in design.py: the middle and the radius they sit on


def thigh_cover(side: str) -> list[Item]:
    """The white cover of the upper leg. Its two caps are screwed on from inside and come off with it."""
    s, area, body = 1 if side == "left" else -1, f"{side} leg", f"{side}_thigh"
    p = lambda name: f"{side}_{name}"
    cover = p("thigh_shell")
    screws = {cap: tuple(p(f"{cap}_screw_{n}") for n in (1, 2, 3)) for cap in CAPS}

    def shell(id, name, purpose, held, touch, **more):
        return Item(p(id), ours(p(id), f"{side.capitalize()} {name}", purpose), body, area, held_by=held, may_touch=touch, **more)

    items = [
        shell("thigh_shell", "thigh cover", "The white armor of the upper leg.", (), (*map(p, CAPS), *screws["hip_cap"], *screws["knee_cap"]), pull=out(side), order=3),
        shell("hip_cap", "hip cap", "Covers the hip servo's horn.", screws["hip_cap"], (cover,), pull=out(side), order=3, rides=cover),
        shell("knee_cap", "knee cap", "Covers the knee servo's horn.", screws["knee_cap"], (cover,), pull=out(side), order=3, rides=cover),
    ]
    for cap, ((x, z), r) in CAPS.items():
        for bolt, turn in zip(screws[cap], (90, 210, 330)):
            at = (x + r * float(np.cos(np.radians(turn))), s * 122.5, z + r * float(np.sin(np.radians(turn))))
            items.append(Item(bolt, hardware.screw("M2", 4, "flat"), body, area, at, turn_for(FRONT, (0, 0, s)), into(side), 1, may_touch=(cover, p(cap)), rides=cover))
    return items


def leg(side: str) -> list[Item]:
    """One leg. new_legs.py draws all of it but the hip blocks and the upper leg's covers."""
    p = lambda name: f"{side}_{name}"
    return [
        *new_legs.leg(side),
        *thigh_cover(side),
        Item(p("hip_upper"), trunk.PARTS[p("hip_upper")], p("hip"), "body", pull=DOWN, order=45, may_touch=(p("hip_yaw_horn"), p("hip_roll_servo"))),
        Item(p("hip_lower"), leg_parts.part(side, "hip_lower"), p("hip"), "body", pull=DOWN, order=39, may_touch=(p("hip_bearing"),)),
    ]


# ---------------------------------------------------------------- wires
# The servos in a row, each plugged into the one before. The first servo of each row gets its power and data
# from wiring.py: each leg has two short rows. A letter names the socket a cable goes into, or leaves from, where that
# isn't free to choose: the ankle's loop needs the knee servo's front socket, so the cable from the board gets the rear one.
ROWS = {
    "right leg": ["right_hip_yaw_servo.a", "right_hip_roll_servo.a", "right_hip_pitch_servo.b"],
    "right lower leg": ["right_knee_servo.b", "right_ankle_servo.a"],
    "left leg": ["left_hip_yaw_servo.b", "left_hip_roll_servo.b", "left_hip_pitch_servo.a"],
    "left lower leg": ["left_knee_servo.a", "left_ankle_servo.b"],
    "neck": ["neck_pitch_servo.a", "head_pitch_servo.a", "head_yaw_servo.a", "head_roll_servo.b"],
}


def leave(item: Item, name: str) -> tuple[np.ndarray, np.ndarray]:
    """Where a cable comes out of a plug, and which way."""
    port, way = next(port for port in item.part.ports if port.name == name), turned(item.turn)
    return way @ port.at + item.at + 8 * (way @ port.out), way @ port.out


def sweep(a: Item, start: str, b: Item, end: str) -> tuple:
    """A soft curve from one port to the other: the first half moves with a, the second with b."""
    (p, out), (q, back) = leave(a, start), leave(b, end)
    for reach in range(14, 90, 4):  # swing out just far enough for a gentle bend
        points = [(1 - t) ** 3 * p + 3 * (1 - t) ** 2 * t * (p + reach * out) + 3 * (1 - t) * t**2 * (q + reach * back) + t**3 * q for t in np.linspace(0, 1, 10)]
        if bends(np.array([p - 8 * out, *points, q - 8 * back])).min() > 9:
            break
    return tuple(((a if i < 5 else b).on, tidy(point)) for i, point in enumerate(points))


def wires(items: list[Item]) -> list[Wire]:
    """The servo cables. Their way is only a first idea: a curve from socket to socket."""
    known, found = {item.id: item for item in items}, []
    for names in ROWS.values():
        first, _, start = names[0].partition(".")

        def shortest(one, start, rest):
            """Which of its two sockets each cable goes into. They do the same, so take the nearer way."""
            if not rest:
                return 0, []
            ways, (two, _, only) = [], rest[0].partition(".")
            for into, onward in (("a", "b"), ("b", "a")):
                if only in ("", into):
                    far, others = shortest(two, onward, rest[1:])
                    ways.append((far + np.linalg.norm(leave(known[one], start)[0] - leave(known[two], into)[0]), [(one, start, two, into), *others]))
            return min(ways, key=lambda way: way[0])

        for one, start, two, end in shortest(first, start, names[1:])[1]:
            way = hip_cables.short(two) or neck_cables.way(f"{two}_cable")
            made = wiring.MADE.get(two.partition("_")[2] if "hip" in two else two)
            found.append(
                Wire(f"{two}_cable", f"Cable to the {known[two].part.name.lower()}", f"{one}.{start}", f"{two}.{end}", way or sweep(known[one], start, known[two], end),
                     flat=(4.6, 1.5), color=connections.color(f"{two}_cable"), carries="11.1 V, ground and servo data", gauge="22 AWG",
                     part=None if made else motion.SERVO_CABLE, long=None if made else 150, decided=False, note=made or "")
            )  # fmt: skip
    return found


# ---------------------------------------------------------------- building it
# `adds` can use "*". A part goes in with the first step that names it. The order follows FRAME.md.
# This is a first plan: nobody has built this robot yet.
# What the texts may hold is in README.md, "What the viewer reads". Links as on a page in this folder; steps() makes them whole
STEPS = [
    Step("Open the closed screw holes", "Many parts come off the printer with a thin skin over some of their screw holes, at the bottom of the pocket for the head. [The printing page](PRINTING.md) says how many each part has. Push a hex key through every one, from the side of the head.", (), "1.5 mm and 2 mm hex key", "body"),
    Step("Press in the brass inserts", "Push each insert into its hole with a soldering iron until it is level with the plastic. Let it cool before you touch it.", ("*_insert_*", "*_insert"), "Soldering iron", "body"),
    Step("Give every servo its number", "One at a time, because they all come as number 1, and before they are built in, because it is hard to do later. Lay the servo board on the table, with both yellow caps on B, and join it to the computer with the USB cable. The battery's charger feeds it: measure its round plug first, 12.4 to 12.8 volts with plus in the middle, then push it into the board's round socket. It can't give more than 2 A, so it is gentler than the battery. Then start [the program that numbers the servos](../../robot/README.md#the-real-servos), **uv run servo_numbers.py**, in the folder robot. It says which servo is next, gives it its number and leaves it in the middle of its range: write the number on it, and don't turn it before its horn is on. Pull the charger out whenever you change the servo. Keep the two small antenna servos away from it: 12 volts kill them. Their turn comes with the back of the head. If the charger gives nothing without a battery, the power board's page says what to do, under [What gets power when](../power-board-v3/README.md#what-gets-power-when). Keep the screws from the servos' boxes, for many of them are needed. There are two kinds of M3 x 6. The servos' own go where nobody sees them: in the middle of each driven horn, and into the upper hip blocks. The bought ones, with a hex socket, go where they show. Write **silver M3 x 6** on their bag now, because the steps call them that.", (), "Computer, servo board, charger, USB cable, multimeter"),
    Step("Long screws in the back cage's feet", "Lay the back cage on the table. In the front of each foot, at its lower outer corner, is a small hole. Drive one M2.5 x 30 into each. They cut their own thread: slowly, without oil or a coat, and half a turn back whenever one gets stiff. Stop when the head touches: snug, not tight, because pulled hard they strip the plastic. They join nothing. In a fall on the back they help the plastic, as a steel bar does in concrete. Once the front deck is on, nobody can reach them.",
         ("trunk_top_back", "foot_screw_*"), "2 mm hex key", "body"),
    Step("Front deck and back cage", "Slide the cage's two feet into the hollow middle of the front deck from behind. Eight screws hold it: two from behind, above the shield, two from below through the deck's floor, and four countersunk ones from the sides, through the walls of the still empty bays of the hip servos. Turn them until the heads touch, then an eighth of a turn more. Feel that no countersunk head stands out: the servos slide in right against them. They hold the battery in a fall, so coat them the evening before, as the frame's page says under [Tightening the screws](../body/frame/README.md#tightening-the-screws).",
         ("trunk_top_front", "deck_screw_*"), "2 and 2.5 mm hex keys", "body"),
    Step("Neck servo", "Push it down into its pocket from above. Two of its screws go in from the left and two from the right, through the still empty bays of the hip servos. All four are the longer ones, M2 x 8 with a hex socket: the 2 x 6 from its box would hardly reach into the servo here. Then the neck plate, with six 2 x 6, and both horns. "
         "Test it now, on the same servo board and charger: **uv run servo_numbers.py --move neck** turns it slowly both ways. Once the hip servos are in, its two rear screws can't be reached, and changing it takes 38 screws: 12 at the neck, 4 at the hip carrier, 8 at the hip blocks, 10 at the hip servos and its own 4.", ("neck_pitch_servo", "neck_pitch_horn", "neck_pitch_free_horn", "neck_pitch_*center_screw", "neck_pitch_servo_screw_*", "neck_plate", "neck_plate_screw_*"), "Small Phillips screwdriver, 1.3 mm hex key", "body"),
    Step("Hip turn servos", "Put on only the driven horn, the toothed one. Slide each servo in from the front. Four of its own screws go in from below and two from above, at the back. Plug in the cables through the window in the roof. From here on, every servo cable you made gets the multimeter first: ground beeps to ground, plus to plus, data to data, and no two of them together. Plus on the data wire kills servos. "
         "The second, free horn from the box stays off: nothing hangs on it.", ("*_hip_yaw_servo", "*_hip_yaw_horn", "*_hip_yaw_*center_screw", "*_hip_yaw_servo_screw_*"), "Small Phillips screwdriver", "body"),
    Step("Upper hip blocks", "Screw them to the horns of the hip turn servos, from below, with the servos' own M3 x 6.", ("*_hip_upper", "*_hip_yaw_horn_screw_*"), "Phillips screwdriver", "body"),
    Step("Hip side servos", "Slide each servo up into its upper hip block and screw it in. Plug in both of its cables and tie each one flat onto its pad on the block's finger, with waxed cord and the knot between the pads. Push the lower hip block onto it from below and put in its four countersunk screws, two in front and two behind. The horns go on after that: they are in the way of the block. Leave out their middle screws and keep them for the legs: with those in, the leg can't get past.", ("*_hip_lower", "*_hip_roll_servo", "*_hip_roll_servo_cable", "*_hip_roll_servo_screw_*", "*_hip_roll_horn", "*_hip_roll_free_horn"), "Small Phillips screwdriver, 1.3 mm hex key", "body"),
    Step("Hip carrier", "Push the two bearings into it by thumb. Bring it up from below, so the lower hip blocks go into the bearings, and put in its four long screws from below. The rear two end in the feet of the back cage and hold all three parts together: until the head touches, then an eighth of a turn more. Check these two again after his first two hours of walking.",
         ("trunk_bottom", "*_hip_bearing", "carrier_screw_*"), "2.5 mm hex key with an arm of at least 65 mm", "body"),
    *(
        step
        for side in ("left", "right")
        for step in (
            Step(f"{side.capitalize()} hip swing servo", "Put both horns on the servo and screw the inner thigh plate to its free horn. Plug in its cable. Screw the spacer to the plate. Swing the plate about 40 degrees back, bring the servo into the hip bracket from below, its front edge first, tilt it up under the roof and screw it in. Split the three wires of its cable for the last 2 cm before the plug and push them one after the other into the clip behind the bracket's wall. The rest of the cable makes a loose loop outside past the wall: leave it loose, because it moves at every step. The screws of the inner plate and the spacer can't be reached later.", (f"{side}_hip_bracket", f"{side}_hip_pitch_servo", f"{side}_hip_pitch_servo_screw_*", f"{side}_hip_pitch_horn", f"{side}_hip_pitch_free_horn*", f"{side}_hip_pitch_*center_screw", f"{side}_thigh_inner_plate", f"{side}_thigh_spacer", f"{side}_thigh_spacer_screw_*"), "2 mm hex key, small Phillips screwdriver", f"{side} leg"),
            Step(f"{side.capitalize()} upper leg", "Press the three soft pads into their holes first: two under the inner thigh plate, one in front on the outer plate, whose hole is closed off once the plate is on. Screw the knee servo to the inner plate, then close it with the outer plate, which also goes onto the hip swing servo's horn, with a washer under each screw. Put both horns on the knee servo, with their middle screws. Plug the knee's cable into the rear socket, lead it down behind the plug and tie it to the pad on the outer plate.", (f"{side}_thigh_outer_plate", f"{side}_thigh_spacer_out_screw_*", f"{side}_hip_pitch_horn_screw_*", f"{side}_hip_pitch_horn_washer_*", f"{side}_*_pad*", f"{side}_knee_servo*", f"{side}_knee_horn", f"{side}_knee_free_horn", f"{side}_knee_*center_screw"), "2 mm hex key, small Phillips screwdriver", f"{side} leg"),
            Step(f"{side.capitalize()} foot", "It is built round the ankle servo, before that goes into the leg: later neither its arms nor its cover get past. Put both horns on the servo, with their middle screws. Lay one arm onto each horn from outside, so that the horn's middle screw sits in the arm's round pocket, push the foot plate up between the arms and put in their six screws from the sides. Slide the toe cap into the foot cover from the front, lower both together over the servo and the arms, until the cap's shelf lies on the two studs, and screw the cover on from below. The sole goes on last and hides those screws. Now screw the arms to the horns, four screws on each side with a washer under each. Not before, because the cover doesn't get past their heads. To take the cover off again, undo them first.", (f"{side}_ankle_servo", f"{side}_ankle_horn", f"{side}_ankle_free_horn", f"{side}_ankle_*center_screw", f"{side}_foot_*arm", f"{side}_*_arm_screw_*", f"{side}_foot_plate", f"{side}_toe_cap", f"{side}_foot_shell", f"{side}_foot_cover_screw_*", f"{side}_sole", f"{side}_sole_screw_*", f"{side}_ankle_*horn_screw_*", f"{side}_ankle_*horn_washer_*"), "2 mm hex key, small Phillips screwdriver", f"{side} foot"),
            Step(f"{side.capitalize()} lower leg", "Screw the inner shin plate to the knee's driving horn, with a washer under each screw, and the spacer to the plate. Plug the ankle's cable into the knee servo. Then screw the outer shin plate to the free horn, with four silver M3 x 6 from the bag marked so and a washer under each, and to the spacer. Slide the ankle servo, with the whole foot on it, up between the plates and hold it with its four small screws. Lay its cable in the channel, plug it in, and tie it down. Only then put on the ankle caps: one of them covers the plug. To change an ankle servo later, take out the same four screws.", (f"{side}_shin_plate", f"{side}_shin_inner_plate", f"{side}_shin_spacer*", f"{side}_knee_*horn_screw_*", f"{side}_knee_*horn_washer_*", f"{side}_ankle_servo_screw_*", f"{side}_ankle_servo_cable", f"{side}_ankle_cap", f"{side}_ankle_cap_screw_*", f"{side}_ankle_plus", f"{side}_ankle_minus"), "2 mm hex key, small Phillips screwdriver", f"{side} leg"),
        )
    ),
    Step("Head tilt servo", "Put the driven horn on the tilt servo, with its middle screw, when the servo is in the middle. Hold the link level against it and choose the tooth where the holes match best: they sit turned there, by about a third of the way from one hole to the next. Its other horn stays off. Then the servo holder, with four small screws: behind the link two of them would be hard to reach. Then screw the turn and tilt link to the horn, from behind while the link is empty. Close the servo's free socket with the blank plug and a drop of hot glue: it carries 12 V, and an antenna's plug would fit.",
         ("neck_blank_plug", "head_neck_link", "head_roll_servo", "head_roll_servo_screw_*", "head_roll_*horn*", "head_servo_mount"), "2 mm hex key, small Phillips screwdriver", "head"),
    Step("Head turn servo", "Put on both horns, without their middle screws: the driven horn's only goes in later, and the free horn needs none here. When the servo is in the middle, the driven horn's holes stand like an X. Slide the servo into the same link from behind, with both plugs in. Two of its own screws go in from above, and two of the longer M2 x 8 from below, into the two deep holes. Nowhere else: they would reach the servo's gears.",
         ("head_yaw_servo", "head_yaw_servo_screw_*", "head_yaw_horn", "head_yaw_free_horn", "head_roll_servo_cable"), "Small Phillips screwdriver, 1.3 mm hex key", "head"),
    Step("Neck post with its wire tray", "Stand the nod and turn link up. Put the wire tray over its post from above, with the opening to the front. Stick a strip of cloth tape over the ramp at the back of the post, because its plastic conducts. Then lay the head's wires up there, flat side by side, one by one past the tongue: on the left the regulator's two 12 V wires, then its two ground wires, then the single ground wire, and on the right the turn servo's own cable. On top come the seven thin wires: the servo board's three lie on the 12 V wires, the motion sensor's four on the two ground wires. Tie them on with thread every 2 cm, loosely, because they slide a little as the head turns. A cable tie around all of them right above and right below the tongue keeps them from sliding. Turn them to the left, so that the 12 V ones lie lowest, and lay them round the tray in one flat turn, which must be able to roll along when the head turns. Tie the regulator's four, with the thin ones on them, to the lip behind on the right and push their ends out through the window beside it. The servo's cable and the single ground wire go on to the first of the two slots in front and are tied there, with 6.5 cm left up to its plug. Then lower the head yoke over the post and screw the tray to it.",
         ("neck_head_link", "nod_cheek_insert_*", "wire_tray", "head_yoke", "head_yoke_insert_*", "wire_tray_screw_*"), "Small Phillips screwdriver", "head"),
    Step("Neck post onto the turn servo", "Plug the cable from the tray into the turn servo first. Slide the post on from behind: the servo's horns go between the two arms of the post, and the yoke's arms into the rails of the turn and tilt link. Put in the yoke's four screws, then the horns' screws, four from above and four from below, and last the driven horn's middle screw through the hole in the upper arm.",
         ("head_yoke_screw_*", "head_yaw_*horn_screw_*", "head_yaw_*center_screw"), "2 and 2.5 mm hex keys, Phillips screwdriver", "head"),
    Step("Head nod servo", "Put both horns on the nod servo, with their middle screws, and slide it into the link from the right, where the cheek is still missing. Screw its driving horn to the link. Turn the head all the way to the right, so that the opening of the wire tray lets the cheek in, and close the link with it on the right side. The cheek goes onto the free horn with four silver M3 x 6 from the bag marked so. Plug in both of the servo's cables.",
         ("head_pitch_servo", "head_pitch_*horn*", "nod_cheek", "nod_cheek_screw_*", "head_yaw_servo_cable"), "2 mm hex key, small Phillips screwdriver", "head"),
    Step("Neck onto the body", "Screw the two neck plates to the horns of the neck servo, one from the left and one from the right. The right one gets four silver M3 x 6 from the bag marked so. Lay the neck collar round them, on the front deck: it is a closed ring, and later neither the head nor the wires let it pass. Lower the neck between the plates and screw them to the nod servo, each with two of the longer M2 x 8 screws. Lead the nod servo's two cables straight down on the outside of the right plate, side by side, between its two upper screws and inside the collar. Of these two, the front one goes down in front of the neck's hinge into the neck servo. The rear one is the turn servo's: it goes past behind the hinge, back over the front deck and in one wide turn forward again, to the right edge of the flat bundle. Tie the bundle to the two slots in the front deck, so that 117 mm of it stay loose from there up to the nod link. Now lean the neck and nod the head by hand as far as they go, both ways: nothing may pull tight, and the loop has to slip in between the two servos by itself.", ("neck_pitch_*horn*", "neck_left_plate", "neck_right_plate", "head_pitch_servo_screw_*", "head_pitch_servo_cable"), "1.3 and 2 mm hex keys"),
    Step("Neck cover", "Lay the flat bundle into the middle, where the cover has its notch, and the nod servo's two cables into the groove inside the right half. Bring the halves together from the left and the right, so the tongues of the left one slide under the right one, and put in one screw on each side. From now on, keep the neck upright whenever you plug or unplug a hip turn servo: bent far forward, the cover is in the way.", ("neck_yoke_*", "neck_cover_screw_*"), "2 mm hex key"),
    Step("Legs onto the hips", "Bring each leg to its hip from outside and a bit below: the rear shaft of the hip side servo slides through the slanted groove in the bracket's rear arm. At the last 12 mm go in and up at 45 degrees, until the arms sit on both horns. Screw the bracket to them, four screws in front and four behind. Then put in the middle screws of both horns, through the holes in the middle of the arms, and hold the leg against them while you tighten: the wide one goes behind. Plug the swing servo's cable into the side servo. Lead the knee's cable over the bracket's roof and tie it down twice there: 9.5 cm stay loose between the roof and the thigh plate, and 10 cm between the roof and the tie inside the body. Then a drop of hot glue on every plug in hips and knees, so that none shakes loose. After every 50 hours of walking, check both brackets for cracks.", ("*_hip_roll_*horn_screw_*", "*_hip_roll_*center_screw", "*_hip_pitch_servo_cable"), "2 mm hex key, small Phillips screwdriver"),
    Step("Servo board", "Screw its holder to the neck plate, then the board to the holder, with its two servo sockets at the top. Put both yellow caps on A now, or the computer can't talk to the servos. Close its servo socket next to the three pins with the empty plug and a drop of hot glue.",
         ("adapter_holder", "adapter_holder_screw_*", "servo_adapter", "servo_adapter_screw_*", "adapter_blank_plug"), "Small Phillips screwdriver, 2 mm hex key"),
    Step("Motion sensor", "Screw it under the back cage and push its cable up through the slot in front of it. It must not wobble, or the robot has a wrong idea of which way is up.", ("motion_sensor", "motion_sensor_screw_*"), "2 mm hex key"),
    Step("Power button", "Solder the switch and the LED to the little board, both flat on it. The LED's long leg goes to the wire for the light. Solder on the five wires, on the back. "
         "Print the housing and the key first and try them: the key has to fall through the housing by its own weight until its rim stops it. Sand it if it doesn't. Push the key in from behind, then the board, until the key snaps onto the switch. "
         "Lead the wires through the window in the cradle's sloped seat and screw the housing on. Press the key ten times: it must stay in, come out again, and never stick.",
         ("battery_cradle", "button_*"), "Soldering iron, fine sandpaper, 2.5 mm hex key", "cradle"),
    Step("Charging jack", "Solder the jack's wires first. Bring it into the cradle from above and in front, with its thread toward the back, push it through the back plate from the inside and tighten its nut outside. Tie its wires and the button's to the fin under the seat, through its window. All of them end in one plug.", ("charging_jack", "jack_washer", "jack_nut"), "Soldering iron, small wrench", "cradle"),
    Step("Battery cradle", "Hang it under the rear deck with four long screws from above.", ("cradle_screw_*", "body_wiring"), "2.5 mm hex key"),
    Step("Power board and its wires", "Make the cables in [the cable list](cables.md#to-cut-and-crimp), which also says how long to cut each wire. Go through [the checklist on the power board's page](../power-board-v3/README.md#before-the-battery-goes-on) before the board goes in. The battery feeds it through a car bulb then, and comes off again afterwards. "
         "Set the board on its four posts, the battery's two wires to the back, and screw it down. Count the screws: none may stay behind under the board. "
         "Plug the servo board's two cables into it and into the power board, and tie them to the upper bar of its holder.",
         ("power_board", "power_board_screw_*", "battery_plug_*", *(wire.id for wire in wiring.wires() if not wire.id.startswith("regulator_"))), "Soldering iron, wire stripper, crimping pliers, multimeter, 2.5 mm hex key"),
    Step("Head's power", "On the bench: screw the antennas' servo board to its two posts on the head's floor, with the 4 mm screw at the back and the 6 mm one in front, and press the two lever connectors into their springs, one for 5 V and one for ground. Screw the regulator to its three feet, its round cans to the back: they and the screws can be reached when the back is off. It gets hot, so nothing but these feet may touch it. Solder the little board as [this drawing](head_board.png) shows and screw it to its two posts on the left. Put all their wires in now, while they are easy to reach. The regulator's four go up in front of the bar over it, under one tie through its two slots, and their other ends stay loose for now. Those of the lever connectors lie on the small bridges in front of them, and those that go to the other side on the low block between the bridges, all under one tie each. With the multimeter on beep, the two lever connectors must stay silent against each other. A short chirp is only a capacitor filling. Its 5 volts get measured in the next step. Plug the antennas' USB cable into their board. The little board's two thin signal wires, for the eyes and the lamp, go over the low block to the right and get crimped contacts for the computer's black plug. The lamp comes later, with its own cable.", ("head_tray", "regulator", "antenna_adapter", "head_screw_adapter_*", "head_board", "head_screw_board_*", "head_screw_regulator_*", "split_5v", "split_ground", "ears_5v", "ears_ground", "board_in_*", "antennas_*", "left_eye_cable", "right_eye_cable", "eyes_data", "lamp_switch", "usb_antennas_end", "usb_antennas_cable"), "1.5 and 2 mm hex keys, screwdriver, soldering iron, multimeter", "head's floor"),
    Step("Head floor over the neck", "Now, because later the deck is in its way. Lay a cotton cloth over the body: it keeps solder and screws off the boards. Hold the floor above the head, its chin 30 degrees down and the whole floor 6 cm too far forward. Lower it until the front edge of its big hole is under the holder of the tilt servo. Then push it back, tilting it a little more, until the rear edge has passed the turn servo too, level it, and lay it down round the neck, on the cloth. All loose wires of the neck come up through the hole. Press the two brass inserts into the bearing holder and the bearing too, and push it onto the yoke's pin from behind.",
         ("head_bearing", "head_bearing_mount", "head_screw_insert_*")),
    Step("Head deck", "Lay the microphone ring on its two pins and screw the computer and the hearing board to the deck, the hearing board with two silver M3 x 6 from the bag marked so. Plug the fan into its small socket beside the computer's pins. Join the ring and the hearing board with the short flat cable, folded twice as [the cable list](cables.md#what-to-watch-for) says. Push the pin guard onto the computer's pins 17 to 36, with the neck's three thin wires at the back: count the pins twice. Then screw the deck to the holder of the tilt servo, from below, past the floor that still lies low. The rear left screw needs a key with a ball end.", ("head_deck", "microphone_ring", "microphone_ribbon", "computer", "fan_cable", "pin_guard", "ears_board", "head_screw_computer_*", "head_screw_ears_*", "head_screw_deck_*"), "2 mm hex key", aside="head's floor"),
    Step("Head floor", "While it still lies low, push the neck's four wires into the regulator from the front: both plus wires into VIN, both ground wires into GND beside it. Bend their bare ends over at the back, so that they stay in. Then lift the floor until both big boards stand in its grooves, and tie it up there with four threads, which hold it until the back and the hood are on. In front they go from the rear two of the four screw holes in its corners to the deck's front posts, on the left from the tunnel in the rear low block to the deck's rear post, and at the back from the bar over the regulator to the bearing holder's right arm. Now both hands are free. Solder the four wires from behind, with the iron coming a bit from above, and cut off what stands out: the back sits close behind. Then take the cloth away, with all that fell on it. Lay the regulator's four 5 volt wires along the deck's right rail, two on two, and tie them down at both pairs of slots. In front they go down again: one pair into the lever connectors, the other round the computer's front edge. Now measure, before anything is plugged in behind the 5 volts. The battery lies on the table and feeds the power board through the car bulb, as in [its checklist](../power-board-v3/README.md#before-the-battery-goes-on). Press the key: the bulb stays dark, and the multimeter shows 4.8 to 5.2 volts in the black plug, plus at contacts 2 and 4 and ground at 6 and 14, between the lever connectors, and at the middle and the ground pin of an antenna's socket. If not, look for the mistake now, while nothing can break. Key out, battery off. Leave the black plug hanging beside the computer until the antennas have their numbers. Plug all three USB cables into the computer, with their low plugs. Lead them to the left behind the deck and tie them to the bearing holder, through its two small holes: the hearing board's at the bottom, above it the depth camera's, on top the antennas'. From there they go down to the floor and lie side by side on the two low blocks along the left wall, under one tie each. The locking plug goes into the hearing board. The depth camera's cable hangs out at the front until the face comes.", ("regulator_*", "split_in_*", "computer_5v", "computer_ground", "pin_plug", "usb_camera", "usb_antennas", "usb_ears", "usb_camera_cable", "usb_ears_cable"), "Soldering iron, multimeter, car bulb on its lead"),
    Step("Back of the head", "Lay in the ring of foam and the speaker first, because it doesn't pass between the antenna servos. Then push each servo up from below until it hangs on its two posts, with its shaft in the middle of the round hole, and put in both screws from inside with a long hex key. The rear one of each needs a ball end. Screw the clamp over the speaker last. Drill three holes of 1.6 mm into each servo's round horn, with the antenna's hub as a guide. Now the two servos get their numbers. The back stands beside the head. The computer runs on its own USB-C charger, with the black plug still off. The battery feeds the power board through the car bulb again, so the key switches the antennas' 5 volts. Start **uv run servo_numbers.py --antennas** in the folder robot and plug in one servo at a time, with the key out. While a servo holds its middle, push its horn on from outside, put in its middle screw, screw on the hub and push in the rod with a drop of glue for ASA, as upright as it gets: it has 0.4 mm of air in the hub, and nothing else holds it. Then the program stores how far the antenna may turn: without that it can hit the head. At the end key out, battery off, the computer's charger out, and the bulb has done its work. Now push the black plug onto the computer's pins 1 to 14, the end of the row. From here on only the robot's battery feeds the computer, and its USB-C socket stays empty.", ("head_cowl", "speaker", "speaker_foam", "speaker_clamp", "*_antenna_servo", "*_antenna_horn", "*_antenna_hub", "*_antenna", "head_screw_speaker_*", "head_screw_servo_*", "head_screw_horn_*"), "1.5 and 2 mm hex keys", "back of the head"),
    Step("Back onto the head", "Plug both antenna servos into their board, the right one's cable made longer before, with three short wires soldered in. These two are the only sockets their plugs may ever go into: 12 V would kill them. Put a rubber washer on each of the two brass inserts of the bearing holder. Cut the thread at the regulator and hold the floor by hand while the back goes on. Two long screws go down through them into the inserts, until the washers begin to give, and one on each side into the floor. Cut the thread on the left too. Then lead the speaker's wire along the left wall and plug it into the hearing board from above.", ("washer_back_*", "head_screw_bearing_*", "head_screw_back_*", "*_antenna_plug", "*_antenna_cable", "speaker_cable"), "2 mm hex key"),
    Step("Face", "Press the two M2.5 nuts into the upper corners of the carrier from behind: the depth camera covers them later. Screw the eyes, the cameras with their foam, and the heat plate into the carrier, with the lamp stuck onto it with heat-conducting tape. Solder the lamp's cable to it before. Set the lamp's reflector into its seat from the front and fix it with two drops of glue. It must lie flat on the black floor of that seat: this floor keeps its metal coat 1 mm away from the LED's legs, which it would short. So no solder or wire on the LED may stand up more than 2 mm. Then lay the camera's cone on it: the face holds it there. Lay soft foam tape, 0.5 mm thick and cut into strips of 1 mm, round the edge of each eye's glass, outside the lit circle, and put on the face: it presses the foam a little and keeps the glass off its hard rim. Its two lower outer corners get silver M3 x 6 from the bag marked so. Tighten the eyes' screws by hand only.", ("face_carrier", "*_eye_foam", "*_eye", "camera", "depth_camera", "depth_foam", "heat_plate", "headlamp", "reflector", "camera_ring", "head_face", "lamp_cable", "head_screw_eye_*", "head_nut_*", "head_screw_camera_*", "head_screw_depth_*", "head_screw_face_*"), "1.3 and 2 mm hex keys", "face"),
    Step("Face onto the head", "Plug the lamp's cable into the little board and the USB cable into the depth camera, its long side toward the left. The color camera's flat cable goes back under that plug and straight up behind the depth camera. Fold it over once at 45 degrees, 64 mm from its wide end, so that it runs to the right, and press the fold flat with a finger. Leave it alone after that: bending the crease back and forth breaks the copper. Then stand the face on the head's floor and put in two screws from below. Lay the cable's spare length in five loose layers in the corner in front of the computer, with a strip of tape round them, and plug its end into the computer's socket CAM/DISP 0, from the right.", ("head_screw_foot_*", "usb_camera_end", "camera_ribbon"), "2.5 mm hex key"),
    Step("Hood", "Plug in both eyes first: once the hood is on, nobody reaches their plugs. Cut the last two threads, and hold the chin up by hand until the two screws from below are in. Put a rubber washer on each of the eight posts with a dot of glue, and the hood over them from above: four screws in the roof, one on each side and two from below, each with a dry coat of Vibra-Tite VC-3. Tighten them only until the washers begin to give, about 0.2 mm, so that the seam stays even. Then screw on the black corner caps, each with two silver M3 x 6 from the bag marked so.", ("head_hood", "washer_roof_*", "washer_side_*", "washer_low_*", "head_pad_*", "head_screw_roof_*", "head_screw_side_*", "head_screw_low_*", "head_screw_cap_*"), "2 mm hex key"),
    Step("Battery", "Push the battery in from the back and put the bar across behind it. Check that the power button stands out by 1 mm, which means off, before you plug it in. Now hang him on his strap for the first switch-on, as [the power board's page](../power-board-v3/README.md#the-first-switch-on) says, while everything can still be reached.", ("battery", "battery_bar", "battery_bar_screw"), "2.5 mm hex key"),
    Step("Tail", "Lay the black catch into its pocket from outside, with the groove for the fingers at the bottom, and screw it on from inside with two small countersunk screws. The key for the tail's screw goes through the small hole at its right end, so check that it's free. Now the tail's own screw and its washer, in the end of the right rib: push the washer up through the slot at the front of the room there, stick the screw's tip through it from below at a slant, and press its head up until it clicks. Now neither can get lost. Blacken the pocket behind the slit with a permanent marker, so that the light doesn't shine into the white plastic, and glue the clear bead in from inside with two small drops.", ("trunk_tail", "battery_latch", "latch_screw_*", "tail_screw", "tail_washer", "light_bar"), "1.3 and 2 mm hex keys", "tail"),
    Step("Middle and collar", "The middle comes from behind. First stick strips of the 0.5 mm foam tape on its front and rear lips, where chest and tail will lie over them, so that nothing rattles. Tilt its front edge well up, by about 60 degrees, push it forward over the power board and under the head until its open side is round the neck, and let the front down over the hips. The neck collar is round the neck already: hold it up under the head meanwhile. Press the middle down on both sides until all four hooks snap under the edges of the front deck's roof. If it stays about 4 mm too high, it's too far forward: pull it back a little, until the two blocks at its rear edge drop down behind the roof. Then let the collar down 4 mm too far forward and slide it back: the hook on its left goes under the middle's rear edge.", ("trunk_mid", "neck_collar")),
    Step("Bellies and chest", "Press the soft strip onto the back edge of the rear belly first: lay the bulb on its inside along the groove and push it in with both thumbs, from one end to the other. Then hold each half of the belly in its place and put in its one screw from below, both into the hip carrier. Then push the chest on from the front, over the collar's two tongues: it keeps the collar where it is. Two screws go in low in front and one on each side. The two above them, just as long, hold nothing and are only there for the look. They cut their own thread, so stop when the head lies on. He can stand on his feet for all of it.", ("pan_front", "pan_rear", "pan_edge", "trunk_front", "belly_screw_*", "chest_screw_*"), "2 mm hex key"),
    Step("Tail onto the body", "Bring it down from behind and above, along a slope of 45 degrees, over the power button. Its tongues go under the edge of the middle, and its two ribs onto the ends of the back cage. Then find the small hole at the right end of the black catch: 40 mm in sits the screw that holds the tail. Put a 2 mm hex key through it and turn the screw in hand-tight, no more, because it gets opened for every change of the battery. With the tail on, nobody reaches the fuse or the power board's plugs for the head and the tail: switch the robot off and take the tail off for them. The power button works from outside.", (), "2 mm hex key"),
    Step("Thigh covers", "Screw the two caps to each thigh cover from inside.", ("*_thigh_shell", "*_hip_cap", "*_knee_cap", "*_cap_screw_?"), "1.3 mm hex key", "covers"),
    Step("Leg covers", "Put on the thigh covers, with two screws each into the black posts, then the shin guards.", ("*_shin_guard", "*_shin_guard_screw_*", "*_thigh_cover_screw_*"), "2 mm hex key, small Phillips screwdriver"),
]  # fmt: skip


def steps(ids: list[str]) -> list[Step]:
    """STEPS with every "*" filled in."""
    left, filled = list(ids), []
    for step in STEPS:
        adds = tuple(id for id in left if any(fnmatchcase(id, name) for name in step.adds))
        left = [id for id in left if id not in adds]
        if adds or not step.adds:  # leave out steps for parts this version doesn't have
            filled.append(replace(step, adds=adds, text=full_links(step.text)))
    assert not left, f"No step adds {', '.join(left)}"
    return filled


def last_in_first_out(items: list[Item], plan: list[Step]) -> list[Item]:
    """Sets each item's order: the robot comes apart in the opposite order of the steps. The orders
    written with the items only count within one step."""
    step = {id: i for i, one in enumerate(plan) for id in one.adds}
    for i, one in enumerate(plan):
        step |= {id: i + 0.5 for before in plan[:i] if one.aside and before.bench == one.aside for id in before.adds}  # it gets to its place only after this step
    known = {item.id: item for item in items}

    def when(item: Item) -> tuple[float, float]:
        if item.part.id.startswith("insert_"):  # an insert stays in the part it was pressed into
            early, order = when(known[item.held_by[0]])
            return early, order + 0.5
        return -step[item.id], item.order

    ranks = sorted({when(item) for item in items})
    return [replace(item, order=ranks.index(when(item)) + 1) for item in items]


# What only a real part can tell. Where such a part overlaps something by no more than `slack`, the
# checker asks the question instead of calling it a clash.
QUESTIONS = {
    "wires": Question(
        "Do the wires really lie like this?",
        "Every wire has its own way past the parts here, and none bends more sharply than it may. But nothing is built yet, and a real "
        "wire is stiffer or softer than a calculated one. So lay a string along the way before you cut one.",
    ),
    "free_horn": Question(
        "How far out do the servo's two horns sit?",
        "The free horn can slide 0.9 mm along its shaft, and nobody has measured where it ends up once the parts are screwed on. "
        "The maker says the driving horn is 4.5 mm tall; the published robot's file says 5.05. From horn to horn that makes 36.5 to 37.4 mm, "
        "and the printed parts leave 36.85 to 37.1. Measure one servo with both horns on before printing the legs.",
        slack=0.9,
    ),
}

# Parts that are screwed together, lie on each other or lap over each other on purpose. "*" stands for
# left and right. The checker only complains about these when they overlap by more than a tight fit.
MEET = {
    "trunk_top_front": "neck_pitch_servo *_hip_yaw_servo",
    "trunk_mid": "trunk_front trunk_tail pan_front pan_rear neck_collar",
    "trunk_front": "neck_collar pan_front",
    "trunk_tail": "pan_rear pan_edge",
    "neck_left_plate": "neck_pitch_horn head_pitch_servo",
    "neck_right_plate": "neck_pitch_free_horn head_pitch_servo",
    "head_servo_mount": "head_roll_servo",
    "head_hood": "head_cowl head_tray head_face head_pad_* head_deck",
    "head_cowl": "head_tray *_antenna_hub *_antenna_servo speaker speaker_clamp speaker_foam head_bearing_mount",
    "speaker": "speaker_clamp speaker_foam",
    "head_face": "head_tray camera_ring",
    "face_carrier": "head_face head_tray *_eye camera depth_camera reflector depth_foam camera_ring",
    "head_tray": "computer ears_board antenna_adapter split_5v split_ground",
    "head_deck": "computer ears_board microphone_ring head_servo_mount",
    "*_antenna_hub": "*_antenna_horn",
    "left_eye_foam": "left_eye",
    "right_eye_foam": "right_eye",
    "depth_foam": "depth_camera",
    "heat_plate": "depth_camera headlamp",
    "*_hip_upper": "*_hip_yaw_horn *_hip_roll_servo",
    "*_hip_lower": "*_hip_roll_servo",
    "*_hip_bracket": "*_hip_roll_horn *_hip_roll_free_horn *_hip_pitch_servo",
    "*_thigh_outer_plate": "*_hip_pitch_horn *_thigh_spacer *_knee_servo *_thigh_shell",
    "*_thigh_inner_plate": "*_hip_pitch_free_horn *_thigh_spacer *_knee_servo",
    "*_shin_plate": "*_knee_horn *_knee_free_horn *_shin_spacer *_ankle_servo",
    "*_shin_inner_plate": "*_knee_horn *_knee_free_horn *_shin_spacer *_ankle_servo",
    "*_knee_pad_back": "*_shin_inner_plate",  # the knee ends on these two, tested in test_new_legs.py
    "*_knee_pad_front": "*_shin_inner_plate",
    "*_foot_shell": "*_ankle_horn *_ankle_free_horn *_toe_cap *_foot_plate *_sole",
    "*_foot_inner_arm": "*_ankle_horn",
    "*_foot_outer_arm": "*_ankle_free_horn",
    "*_toe_cap": "*_sole *_foot_plate",
}


def meet(items: list[Item]) -> list[Item]:
    """Writes MEET into the items' may_touch."""
    partners: dict[str, list[str]] = {}
    for one, others in MEET.items():
        for side in ("left", "right"):
            partners.setdefault(one.replace("*", side), []).extend(others.replace("*", side).split())
    return [replace(i, may_touch=tuple(dict.fromkeys(i.may_touch + tuple(partners.pop(i.id, ()))))) for i in items]


def robot() -> Robot:
    """The whole robot."""
    items = [*body(), *neck(), *head(), *leg("left"), *leg("right"), *servos()]
    items = in_color(with_screws(wiring.fit_into(items), new_legs, new_frame, new_neck))
    cables = new_legs.wires([*wires(items), *wiring.wires(), *head_wires.wires()], {item.id: item for item in items})
    cables = [wiring.real_size(wire) for wire in cables]
    plan = steps([thing.id for thing in (*items, *cables)])
    return Robot(last_in_first_out(meet(items), plan), cables, plan, QUESTIONS)
