"""The whole robot: which part goes where, the wires, and the steps to build it.

Places are in robot coordinates with the robot at rest: standing straight-legged, looking ahead.
`decided=False` marks places that are only an idea so far.
"""

from dataclasses import replace
from fnmatch import fnmatchcase

import numpy as np

import joints
import new_legs
import wiring
from check import bend
from core import Item, Question, Robot, Step, Wire, turn_for, turned
from parts import adapted, hardware, motion, power, stand_ins
from parts import head as head_parts
from parts.printed import next_version, only_new, ours, stock
from parts.stand_ins import box
from screws import tidy, with_screws

UP, DOWN, FRONT, BACK, LEFT, RIGHT = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)


def out(side: str):
    return LEFT if side == "left" else RIGHT


def into(side: str):
    return RIGHT if side == "left" else LEFT


# ---------------------------------------------------------------- servos
# One per joint: the moving body its case sits on, the body its horns turn with, and where the
# published robot has it (the place and turn of its case file, `wj-wk00-0123middlecase_56`).
SERVOS = {
    "neck_pitch": ("trunk", "neck_lower", "neck", (1, 9.7, 64.5), (0, 90, 0)),
    "head_pitch": ("neck_lower", "neck_upper", "neck", (1, 9.7, 130.5), (0, 90, 0)),
    "head_yaw": ("neck_yaw", "neck_upper", "neck", (26.5, 0.1, 203.55), (90, 0, 0)),
    "head_roll": ("head", "neck_yaw", "head", (51.4, 0.1, 219.35), (90, -90, 0)),
    "left_hip_yaw": ("trunk", "left_hip", "body", (-44.5, 35, 55.39), (-90, 0, 180)),
    "left_hip_roll": ("left_hip", "left_bracket", "body", (-9.4, 35, 25.43), (-90, -90, 0)),
    "left_hip_pitch": ("left_bracket", "left_thigh", "left leg", (-9.56, 99.7, -0.07), (0, 0, 0)),
    "left_knee": ("left_thigh", "left_shin", "left leg", (-35.06, 99.6, -53.22), (0, -90, 0)),
    "left_ankle": ("left_shin", "left_foot", "left leg", (-35.06, 99.5, -131.87), (0, -90, 0)),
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
OUT_ANOTHER_WAY = {"left_hip_yaw": FRONT, "right_hip_yaw": FRONT, "left_hip_roll": DOWN, "right_hip_roll": DOWN, "left_hip_pitch": BACK, "right_hip_pitch": BACK, "left_knee": LEFT, "right_knee": RIGHT}
OUT_WITH_HORNS = ("left_hip_yaw", "right_hip_yaw", "left_hip_pitch", "right_hip_pitch", "head_pitch")


def servos(legs: str = "today") -> list[Item]:
    items = []
    for joint, (case, horns, area, at, turn) in (SERVOS | (new_legs.SERVOS if legs == "new" else {})).items():
        name = joint_name(joint).capitalize()
        way = turned(turn)
        shaft, along = way[:, 1], way[:, 0]  # out of the driving side, and from the shaft along the case
        place, turn = tidy(way @ SHAFT + at), turn_for(along, -way[:, 2])
        servo, horn, back = f"{joint}_servo", f"{joint}_horn", f"{joint}_free_horn"
        pull = (new_legs.OUT if legs == "new" else {}).get(joint) or OUT_ANOTHER_WAY.get(joint, tidy(along))
        ways, order = ((pull, pull), 46) if joint in OUT_WITH_HORNS else ((tidy(shaft), tidy(-shaft)), 38)
        items += [
            Item(servo, replace(motion.STS3215, name=f"{name} servo"), case, area, place, turn, pull, 40, may_touch=(horn, back)),
            Item(horn, replace(motion.DRIVE_HORN, name=f"{name} servo's driving horn"), horns, area, place, turn, ways[0], order, (servo,), (servo,)),
            Item(back, replace(motion.FREE_HORN, name=f"{name} servo's free horn"), horns, area, place, turn, ways[1], order, (servo,), (servo,)),
        ]
    if legs == "new":
        items = [new_legs.seated(item, new_legs.PLATES[item.id.partition("_")[2]]) if item.id.partition("_")[2] in new_legs.PLATES else item for item in items]
    return items


def directions(legs: str = "today") -> dict[str, str]:
    """Which way each servo's driving horn turns when its joint's angle grows, looking straight at that horn."""
    joints_by_name = {body["joint"]["name"]: (body["id"], body["joint"]["axis"]) for body in joints.bodies() if body["joint"]}
    found = {}
    for joint, (_, horns, _, _, turn) in (SERVOS | (new_legs.SERVOS if legs == "new" else {})).items():
        moving, axis = joints_by_name[joint]
        way = np.dot(turned(turn)[:, 1], axis) * (1 if horns == moving else -1)  # where the case is what moves, the horn turns the other way in it
        found[joint] = "counterclockwise" if way > 0 else "clockwise"
    return found


# ---------------------------------------------------------------- head
def antenna_servo(side: str) -> list[Item]:
    """The servo and its arm, on the shaft of the small servo in the published robot. That shaft leans
    21 degrees away from the way our antenna hubs turn, so this place can't stay."""
    s = 1 if side == "left" else -1
    way = turned((s * 76.31, 3.69, s * -165.19))
    along, shaft = -way[:, 0], way[:, 2]
    place, turn = tidy(way @ (5.67, 0, 16.7) + (-60.86, 0.1 + s * 33.14, 187.6)), turn_for(along, np.cross(shaft, along))
    servo, arm, name = f"{side}_antenna_servo", f"{side}_antenna_arm", side.capitalize()
    return [
        Item(servo, replace(motion.SG92R, name=f"{name} antenna servo"), "head", "antennas", place, turn, into(side), 20, may_touch=(arm,), decided=False),
        Item(arm, replace(motion.SG92R_ARM, name=f"{name} antenna servo's arm"), f"{side}_antenna", "antennas", place, turn, tidy(shaft), 19, (servo,), (servo,), decided=False),
    ]


def head(layout: str = "today") -> list[Item]:
    items = [
        Item("head_hood", ours("head_hood", "Head hood", "The white top and front of the head. It takes the knock when the robot falls and props itself up."), "head", "head", pull=UP, order=2),
        Item("head_cowl", ours("head_cowl", "Back of the head", "Covers the back of the head and carries the antennas."), "head", "head", pull=BACK, order=3, held_by=("left_antenna_hub", "right_antenna_hub")),
        Item("head_tray", ours("head_tray", "Head floor", "The black underside that the rest of the head sits on."), "head", "head", pull=DOWN, order=5),
        Item("head_face", ours("head_face", "Face plate", "The flat face behind the eye rings, with holes for the eyes and the camera."), "head", "head", pull=(0.707, 0, 0.707), order=4),
        Item("sensor_window", ours("sensor_window", "Camera cover", "Frames the camera and the distance sensor between the eyes."), "head", "head", pull=FRONT, order=1),
        Item("lens_left", ours("lens_left", "Left eye ring", "The wide round rim of the robot's left eye."), "head", "head", pull=FRONT, order=1),
        Item("lens_right", ours("lens_right", "Right eye ring", "The square, longer rim of the robot's right eye."), "head", "head", pull=FRONT, order=1),
        Item("head_bearing_mount", ours("bearing_mount", "Head bearing holder", "Holds the bearing the back of the head tilts on."), "head", "head", pull=BACK, order=30),
        Item("head_bearing", replace(hardware.bearing(), name="Head bearing"), "head", "head", (-40.1, 0.1, 193.85), (0, -90, 0), BACK, 29, ("head_bearing_mount",), ("head_bearing_mount", "head_neck_link")),
        Item("head_servo_mount", stock("head_servo_mount", "head_roll_mount", "Head servo holder", "Fixes the head to the servo that tilts it.", 12.0), "head", "head", (-19, 0.1, 64.79), pull=UP, order=28, may_touch=("head_roll_servo",)),
        Item("head_wiring", box("head_wiring", "Room for the head's wires", "Stands for the weight and room of the wires in the head until they are drawn one by one.", (40, 30, 20), 20, "#5b5e63", layer="wire", kind="wire", note="Not a part. A guess at how much room and weight the wires need."), "head", "head", (20, 45, 195), pull=UP, order=11, decided=False),
    ]
    for side, s in (("left", 1), ("right", -1)):
        items += [
            Item(f"head_pad_{side}", ours(f"head_pad_{side}", f"{side.capitalize()} corner cap", "Black cap on the head's corner. It comes off to reach the eye's USB port."), "head", "head", pull=(0, s * 0.707, 0.707), order=1),
            Item(f"{side}_antenna_hub", ours(f"antenna_{side}_base", f"{side.capitalize()} antenna hub", "Turns with the antenna servo and holds the antenna."), f"{side}_antenna", "antennas", pull=out(side), order=2),
            Item(f"{side}_antenna", ours(f"antenna_{side}_rod", f"{side.capitalize()} antenna", "Moves to show mood."), f"{side}_antenna", "antennas", pull=(-0.26, 0, 0.97), order=1, held_by=(f"{side}_antenna_hub",), may_touch=(f"{side}_antenna_hub",)),
        ]
    return items + HEADS[layout]()


def today() -> list[Item]:
    """What is inside today's head. The computer, its sound and the camera are only boxes."""
    items = [
        Item("computer", box("computer", "Computer", "Runs the robot: balance, walking, camera, sound and Wi-Fi.", (66, 31, 10), 20, maker="Radxa Zero 3W", note="Only the room kept for a Radxa Zero 3W. The parts review suggests a Raspberry Pi 5, which is bigger."), "head", "head", (33, 48, 219), pull=UP, order=12, decided=False),
        Item("regulator", power.regulator(), "head", "head", (56, 28, 197.5), pull=LEFT, order=13, decided=False),
        Item("speaker", box("speaker", "Speaker", "The robot's voice and music.", (41, 21, 41), 27.3, "#2a2b2e", maker="Adafruit 3968"), "head", "head", (36, -71, 203), pull=UP, order=12, decided=False),
        Item("speaker_amp", box("speaker_amp", "Speaker amplifier", "Makes the computer's sound strong enough for the speaker.", (18, 3, 19), 1.2, "#1d5fa8", maker="Adafruit 3006"), "head", "head", (43, -57, 199), pull=UP, order=13, decided=False),
        Item("camera", box("camera", "Camera", "Lets the robot see and stream video.", (9, 25, 24), 4, "#1c3f7a", maker="Radxa Camera 8M 219", note="Only the room kept for a Radxa Camera 8M 219. The parts review suggests another camera."), "head", "head", (89.8, 10.4, 207.3), pull=FRONT, order=14, decided=False),
        Item("depth_sensor", head_parts.bumper_sensor(), "head", "head", (92.4, -12.6, 207.5), turn_for(LEFT, UP), FRONT, 14, decided=False),
        Item("spare_board", stand_ins.UNKNOWN_BOARD, "head", "head", (47.5, -33.9, 225.9), (0, 0, -90), UP, 10, decided=False),
    ]
    for side, s in (("left", 1), ("right", -1)):
        items += [
            # The USB port points at the corner cap, up and out.
            Item(f"{side}_eye", replace(head_parts.lcd_eye(), name=f"{side.capitalize()} eye screen"), "head", "head", (94, s * 51, 207.5), turn_for((0, -1, s), (0, -s, -1)), FRONT, 14, decided=False),
            Item(f"{side}_microphone", box("microphone", f"{side.capitalize()} microphone", "Hears you. Two of them can tell which side a sound comes from.", (15, 3, 15), 1, "#1d5fa8", maker="Adafruit 6049"), "head", "head", (78, s * 88, 195), pull=into(side), order=14, decided=False),
            *antenna_servo(side),
        ]
    return items


def new_head() -> list[Item]:
    """The parts we picked for the new head, where the fit study put them. They need a slightly bigger
    shell, which isn't drawn yet: until then they stick out of today's."""

    def put(id, part, at, x, y, pull, order, **more):
        return Item(id, part, "head", "head", at, turn_for(x, y), pull, order, decided=False, **more)

    slope = np.radians(15)  # the back of the head
    items = [
        put("computer", head_parts.raspberry_pi_5(), (37, -52, 205.5), BACK, DOWN, RIGHT, 12),
        put("depth_camera", head_parts.depth_camera(), (88, 0, 220.5), LEFT, UP, FRONT, 14, may_touch=("heat_plate",)),
        put("heat_plate", stand_ins.HEAT_PLATE, (84, 0, 220.5), FRONT, LEFT, FRONT, 15),
        put("camera", head_parts.wide_camera(), (101.4, 0, 200), RIGHT, DOWN, FRONT, 13),
        put("ears_board", head_parts.ears_board(), (46, 49.8, 207.5), BACK, UP, LEFT, 12),
        put("microphone_ring", head_parts.microphone_ring(), (43.8, 0, 238.2), LEFT, FRONT, UP, 11),
        put("speaker", head_parts.speaker(), (-79, 0, 215), LEFT, (-np.cos(slope), 0, -np.sin(slope)), (-0.259, 0, 0.966), 11),
        put("bumper_sensor", head_parts.bumper_sensor(), (101.7, 26.5, 196.5), DOWN, LEFT, FRONT, 13),
        put("headlamp", head_parts.headlamp(), (94.3, -25, 197), LEFT, UP, FRONT, 13),
        put("regulator", power.regulator(), (-42.4, -55, 200), LEFT, UP, UP, 13),
    ]
    spin = np.radians(55)  # turns each eye's USB port up and outward, under the corner cap
    for side, s in (("left", 1), ("right", -1)):
        down = (0, -s * np.sin(spin), -np.cos(spin))
        servo, horn, name = f"{side}_antenna_servo", f"{side}_antenna_horn", side.capitalize()
        place, turn = (-74.5, s * 61.5, 194.6), turn_for(FRONT, (0, 0, -s))  # in line with the antenna's hub
        items += [
            put(f"{side}_eye", replace(head_parts.amoled_eye(), name=f"{name} eye screen"), (101.7, s * 58, 208.5), np.cross(down, FRONT), down, FRONT, 14),
            Item(servo, replace(motion.XL330, name=f"{name} antenna servo"), "head", "antennas", place, turn, into(side), 20, may_touch=(horn,), decided=False),
            Item(horn, replace(motion.XL330_HORN, name=f"{name} antenna servo's horn"), f"{side}_antenna", "antennas", place, turn, out(side), 19, (servo,), (servo,), decided=False),
        ]
    return items


HEADS = {"today": today, "new": new_head}


# ---------------------------------------------------------------- neck
def neck_cover() -> list[Item]:
    """The next version: two halves that go on from the sides when everything under them is in, each with one screw."""
    x, z = 1, 107  # NECK_SCREW in design.py
    items = []
    for side, s, face in (("left", 1, 23.15), ("right", -1, -21.75)):
        half, plate, bolt, pocket = f"neck_yoke_{side}", f"neck_{side}_plate", f"neck_cover_screw_{side}", f"neck_cover_insert_{side}"
        way = turn_for(FRONT, (0, 0, -s))  # out of the plate
        items += [
            Item(half, only_new(half, f"{side.capitalize()} half of the neck cover", "Hides the neck's servos and closes the gap in the body at every angle.", 15.0), "neck_lower", "neck", pull=out(side), order=2,
                 held_by=(bolt,), may_touch=("neck_yoke_left", "neck_yoke_right", plate, pocket), after=("neck_collar", "trunk_tail", "battery_latch", "trunk_front", "pan_front", "pan_rear", "trunk_mid")),
            Item(bolt, hardware.screw("M3", 10, "button"), "neck_lower", "neck", (x, s * 26.6, z), way, out(side), 1, may_touch=(half, plate, pocket)),
            Item(pocket, hardware.insert("M3"), "neck_lower", "neck", (x, face, z), way, out(side), 9, held_by=(plate,), may_touch=(half, plate, bolt)),
        ]  # fmt: skip
    return items


def neck(shell: str = "today") -> list[Item]:
    at = (-19, 0.1, 64.89)
    yoke = Item("neck_yoke", ours("neck_yoke", "Neck cover", "Hides the neck's servo and closes the gap in the body at every angle."), "neck_lower", "neck", pull=DOWN, order=2)
    return [
        *([yoke] if shell == "today" else neck_cover()),
        Item("neck_left_plate", adapted.neck_plate("left"), "neck_lower", "neck", pull=LEFT, order=10),
        Item("neck_right_plate", adapted.neck_plate("right"), "neck_lower", "neck", pull=RIGHT, order=10),
        Item("neck_head_link", stock("neck_head_link", "head_pitch_to_yaw", "Nod and turn link", "Joins the servo that nods the head to the one that turns it.", 12.5), "neck_upper", "neck", at, pull=UP, order=8),
        Item("head_neck_link", stock("head_neck_link", "head_yaw_to_roll", "Turn and tilt link", "Joins the servo that turns the head to the one that tilts it.", 18.9), "neck_yaw", "neck", (-19, 0.1, 64.79), pull=UP, order=6, may_touch=("head_bearing",)),
    ]


# ---------------------------------------------------------------- body
CRADLE_SCREWS = tuple(f"cradle_screw_{i}" for i in range(1, 5))


def cradle_screws() -> list[Item]:
    """The screws of the battery cradle, with the brass inserts they go into."""
    items = []
    for i, (x, y) in enumerate([(-101, 20.5), (-73, 20.5), (-101, -20.5), (-73, -20.5)], 1):
        screw, insert = f"cradle_screw_{i}", f"cradle_insert_{i}"
        items += [
            Item(screw, hardware.screw("M3", 16), "trunk", "body", (x, y, 55.79), pull=UP, order=10, may_touch=("trunk_top_back", insert)),
            Item(insert, hardware.insert("M3"), "trunk", "body", (x, y, 47.75), pull=DOWN, order=18, held_by=("battery_cradle",), may_touch=("battery_cradle", "trunk_top_back", screw)),
        ]
    bar = (-140.55, 37.3)  # beside the battery, where design.py puts the hole
    items += [
        Item("battery_bar_screw", hardware.screw("M3", 8), "trunk", "body", (*bar, 16.9), pull=UP, order=7, may_touch=("battery_bar", "battery_bar_insert")),
        Item("battery_bar_insert", hardware.insert("M3"), "trunk", "body", (*bar, 14.45), pull=DOWN, order=18, held_by=("battery_cradle",), may_touch=("battery_cradle", "battery_bar_screw", "battery_bar")),
    ]
    return items


def body() -> list[Item]:
    return [
        Item("trunk_tail", ours("trunk_tail", "Tail cover", "The white back of the body. It slides back, then lifts off, with no wires on it."), "trunk", "body", pull=(-0.707, 0, 0.707), order=2),
        Item("battery_latch", ours("battery_latch", "Tail catch", "The black grip on the back that the tail is pulled off by."), "trunk", "body", pull=BACK, order=1, held_by=("trunk_tail",), may_touch=("trunk_tail",)),
        Item("trunk_front", ours("trunk_front", "Chest", "The white front of the body."), "trunk", "body", pull=FRONT, order=3),
        Item("neck_collar", ours("neck_collar", "Neck collar", "The black rim around the neck opening."), "trunk", "body", pull=UP, order=1),
        Item("trunk_mid", ours("trunk_mid", "Middle of the body", "The black band over the hips that the chest and tail lap over."), "trunk", "body", pull=UP, order=6),
        Item("pan_front", ours("pan_front", "Front belly", "Closes the body from below and lets cooling air in at the front."), "trunk", "body", pull=(0.707, 0, -0.707), order=4),
        Item("pan_rear", ours("pan_rear", "Rear belly", "Closes the body below the battery."), "trunk", "body", pull=DOWN, order=4),
        Item("battery_bar", ours("battery_bar", "Battery bar", "Goes across behind the battery and keeps it in."), "trunk", "body", pull=LEFT, order=8, held_by=("battery_bar_screw",), may_touch=("battery_cradle",)),
        Item("battery", power.battery(), "trunk", "body", (-92, 0, 20.5), pull=BACK, order=9, held_by=("battery_bar",)),
        Item("battery_cradle", ours("battery_cradle", "Battery cradle", "Holds the battery, the charging jack and the power switch, so the tail comes off without wires."), "trunk", "body", pull=DOWN, order=11, held_by=CRADLE_SCREWS, may_touch=("trunk_top_back", "battery_bar", "charging_jack", "power_switch", "jack_washer")),
        Item("charging_jack", power.jack(), "trunk", "body", (-142.1, -30, 46), pull=FRONT, order=10, held_by=("jack_nut",), may_touch=("battery_cradle", "jack_washer", "jack_nut")),
        Item("jack_washer", power.jack_washer(), "trunk", "body", (-145.1, -30, 46), pull=BACK, order=6, held_by=("jack_nut",), may_touch=("battery_cradle", "charging_jack", "jack_nut")),
        Item("jack_nut", power.jack_nut(), "trunk", "body", (-145.6, -30, 46), pull=BACK, order=5, may_touch=("jack_washer", "charging_jack")),
        Item("power_switch", power.power_switch(), "trunk", "body", (-134.92, -0.65, 88.25), turn_for((1, 0, 1), (1, 0, -1)), (-0.707, 0, 0.707), 7, held_by=("trunk_tail",), may_touch=("battery_cradle",)),
        *cradle_screws(),
        Item("body_wiring", box("body_wiring", "Room for the body's wires", "Stands for the weight and room of the wires in the body until they are drawn one by one.", (14, 40, 24), 30, "#5b5e63", layer="wire", kind="wire", note="Not a part. A guess at how much room and weight the wires need."), "trunk", "body", (-120, 5, 50), pull=BACK, order=7, decided=False),
        Item("motion_sensor", motion.IMU, "trunk", "body", (-87.1, 0, 44.79), (180, 0, 0), DOWN, 12, decided=False),
        Item("trunk_top_back", ours("trunk_top_back", "Rear deck", "The back half of the body's frame. The battery cradle hangs below it."), "trunk", "body", pull=BACK, order=20, may_touch=("trunk_top_front", "battery_cradle")),
        Item("trunk_top_front", ours("trunk_top_front", "Front deck", "The front half of the body's frame. It holds the neck servo and both hip turn servos."), "trunk", "body", pull=(-0.707, 0, 0.707), order=21, may_touch=("trunk_top_back", "trunk_bottom")),
        Item("trunk_bottom", ours("trunk_bottom", "Hip carrier", "The bottom of the body's frame. It holds the two bearings the legs hang from."), "trunk", "body", pull=(0.707, 0, -0.707), order=22, may_touch=("trunk_top_front", "left_hip_bearing", "right_hip_bearing")),
        Item("left_hip_bearing", replace(hardware.bearing(), name="Left hip bearing"), "trunk", "body", (-19, 35, -20.39), pull=DOWN, order=23, held_by=("trunk_bottom",), may_touch=("trunk_bottom", "left_hip_lower")),
        Item("right_hip_bearing", replace(hardware.bearing(), name="Right hip bearing"), "trunk", "body", (-19, -35, -20.39), pull=DOWN, order=23, held_by=("trunk_bottom",), may_touch=("trunk_bottom", "right_hip_lower")),
    ]


# ---------------------------------------------------------------- legs
def leg(side: str, layout: str = "today") -> list[Item]:
    """One leg. In the new layout, new_legs.py draws all of it but the hip and the upper leg's covers."""
    if layout == "new":
        lower = new_legs.leg(side)
        replaced = {item.id for item in lower}
        return [item for item in leg(side) if item.id not in replaced] + lower
    s = 1 if side == "left" else -1
    area, Side = f"{side} leg", side.capitalize()
    away, inward = out(side), into(side)
    shift = 0 if s > 0 else -70  # the published right hip parts are the left ones, moved over
    low = 0 if s > 0 else -181.2  # and so are the right leg's plates, which swaps their inner and outer sides
    outer, inner = ("left_knee_to_ankle_left_sheet", "left_knee_to_ankle_right_sheet")[:: 1 if s > 0 else -1]
    grams = {"left_knee_to_ankle_left_sheet": 7.1, "left_knee_to_ankle_right_sheet": 6.7}
    p = lambda name: f"{side}_{name}"

    def shell(id, body, name, purpose, pull, order, **more):
        return Item(p(id), ours(p(id), f"{Side} {name.lower()}", purpose), p(body), area, pull=pull, order=order, **more)

    def frame(id, file, body, name, purpose, weight, at, pull, order, **more):
        touch, on_leg = tuple(p(other) for other in more.pop("touch", ())), "body" if body == "hip" else area  # the hip blocks stay on the body when the leg comes off
        look = {k: more.pop(k) for k in ("material", "finish") if k in more}
        return Item(p(id), stock(f"stock_{file}", file, f"{Side} {name.lower()}", purpose, weight, **look), p(body), on_leg, at, pull=pull, order=order, may_touch=touch, **more)

    return [
        shell("hip_cap", "thigh", "Hip cap", "Covers the hip servo's horn.", away, 1),
        shell("hip_ring", "thigh", "Hip ring", "Trim around the hip cap.", away, 2),
        shell("knee_cap", "thigh", "Knee cap", "Covers the knee servo's horn.", away, 1),
        shell("thigh_shell", "thigh", "Thigh cover", "The white armor of the upper leg.", away, 3, may_touch=(p("hip_ring"), p("hip_cap"), p("knee_cap"))),
        shell("shin_guard", "shin", "Shin guard", "The white armor of the lower leg.", away, 3),
        shell("hip_collar", "bracket", "Hip collar", "Covers the inside of the hip.", away, 47),
        shell("foot_shell", "foot", "Foot cover", "The white top of the foot.", BACK, 4),
        shell("toe_cap", "foot", "Toe cap", "The soft black tip of the foot.", FRONT, 3),
        shell("shin_plate", "shin", "Outer shin plate", "Joins the knee to the ankle servo on the outside.", away, 10),
        frame("shin_inner_plate", inner if s > 0 else "left_knee_to_ankle_left_sheet", "shin", "Inner shin plate", "Joins the knee to the ankle servo on the inside.", grams[inner], (-19, -0.1 if s > 0 else -181.3, 64.93), inward, 10),
        frame("shin_spacer", "leg_spacer", "shin", "Shin spacer", "Keeps the two shin plates apart.", 5.3, (-19, low - 0.2, 64.93), away, 12),
        frame("thigh_outer_plate", outer, "thigh", "Outer thigh plate", "Joins the hip to the knee servo on the outside.", grams[outer], (-19, low, 143.58), away, 10),
        frame("thigh_inner_plate", inner, "thigh", "Inner thigh plate", "Joins the hip to the knee servo on the inside.", grams[inner], (-19, low, 143.58), inward, 43, held_by=(p("hip_pitch_free_horn"),)),
        frame("thigh_spacer", "leg_spacer", "thigh", "Thigh spacer", "Keeps the two thigh plates apart.", 5.3, (-19, low - 0.1, 143.58), away, 12),
        frame("hip_bracket", f"{side}_roll_to_pitch", "bracket", "Hip bracket", "Joins the servo that leans the leg to the one that swings it.", 21.8, (-19, 0, 64.93), inward, 41),
        frame("hip_upper", "roll_motor_top", "hip", "Upper hip block", "Hangs the leg from the servo that turns it.", 7.3, (-19, shift, 64.99), DOWN, 45),
        frame("hip_lower", "roll_motor_bottom", "hip", "Lower hip block", "Holds the leg in the hip bearing.", 7.3, (-19, shift, 64.99), BACK, 24, touch=("hip_bearing",)),
        frame("foot_plate", "foot_bottom_pla", "foot", "Foot plate", "The stiff base of the foot.", 10.2, (-18.5, -0.6 if s > 0 else -181.8, 65.43), DOWN, 9, touch=("sole",)),
        frame("sole", "foot_bottom_tpu", "foot", "Sole", "Soft grip against the floor.", 14.2, (-18.5, -0.6 if s > 0 else -181.8, 65.43), DOWN, 8, touch=("foot_plate",), material="TPU", finish="rubber"),
    ]  # fmt: skip


# ---------------------------------------------------------------- wires
# The servos in a row, each plugged into the one before. The first servo of each row gets its power and data
# from wiring.py, and so does each ankle's second socket. The sockets named here are the ones that leaves free.
ROWS = {
    "right leg": ["right_hip_yaw_servo.a", "right_hip_roll_servo", "right_hip_pitch_servo", "right_knee_servo", "right_ankle_servo.b"],
    "left leg": ["left_hip_yaw_servo.b", "left_hip_roll_servo", "left_hip_pitch_servo", "left_knee_servo", "left_ankle_servo.a"],
    "neck": ["neck_pitch_servo.a", "head_pitch_servo", "head_yaw_servo", "head_roll_servo"],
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
        if bend(np.array([p - 8 * out, *points, q - 8 * back]))[0] > 9:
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
            found.append(
                Wire(f"{two}_cable", f"Cable to the {known[two].part.name.lower()}", f"{one}.{start}", f"{two}.{end}", sweep(known[one], start, known[two], end),
                     flat=(4.6, 1.5), color="#c5202a", carries="11.1 V, ground and servo data", gauge="22 AWG", part=motion.SERVO_CABLE, long=150, decided=False)
            )  # fmt: skip
    return found


# ---------------------------------------------------------------- building it
# `adds` can use "*". A part goes in with the first step that names it. The order follows FRAME.md.
# This is a first plan: nobody has built this robot yet.
STEPS = [
    Step("Press in the brass inserts", "Push each insert into its hole with a soldering iron until it is level with the plastic. Let it cool before you touch it.", ("*_insert_*", "*_insert"), "Soldering iron", "body"),
    Step("Give every servo its number", "Plug the servos into the computer one at a time and give each one its own number. It is hard to do once they are built in. Set each to the middle of its range before its horn goes on.", (), "Computer and power board"),
    Step("Deck", "Screw the rear deck onto the front deck, two screws from each side.", ("trunk_top_front", "trunk_top_back", "deck_screw_*"), "2.5 mm hex key", "body"),
    Step("Neck servo", "It goes into the front deck from above. Its screws go in through the two empty bays beside it, so do this before the hip servos. Then put on its horns.", ("neck_pitch_servo", "neck_pitch_horn", "neck_pitch_free_horn", "neck_pitch_*center_screw", "neck_pitch_servo_screw_*"), "Small Phillips screwdriver", "body"),
    Step("Hip turn servos", "Put on their horns first, then slide them in from the front. Plug in their cables now, while you can still reach the sockets.", ("*_hip_yaw_servo", "*_hip_yaw_horn", "*_hip_yaw_free_horn", "*_hip_yaw_*center_screw", "*_hip_yaw_servo_screw_*"), "Small Phillips screwdriver", "body"),
    Step("Upper hip blocks", "Screw them to the horns of the hip turn servos, from below.", ("*_hip_upper", "*_hip_yaw_horn_screw_*"), "2.5 mm hex key", "body"),
    Step("Hip side servos", "Slide each servo up into its upper hip block and screw it in, then screw the lower hip block to it.", ("*_hip_lower", "*_hip_roll_servo", "*_hip_roll_servo_cable", "*_hip_roll_servo_screw_*", "*_hip_roll_horn", "*_hip_roll_free_horn", "*_hip_roll_*center_screw"), "Small Phillips screwdriver", "body"),
    Step("Hip carrier", "Press the two bearings into it. They should go in by thumb and stay in. Bring it up from below, so the lower hip blocks go into the bearings, and screw it to the front deck. In this frame the neck servo covers its two screws, and the hip servos cover the neck servo's: the new frame has to fix that.", ("trunk_bottom", "*_hip_bearing", "carrier_screw_*"), "2.5 mm hex key", "body"),
    *(
        step
        for side in ("left", "right")
        for step in (
            Step(f"{side.capitalize()} hip swing servo", "Put both horns on the servo and screw the inner thigh plate to its free horn. Plug in its cable. Then slide it into the hip bracket from the back and screw it in. The screws of the inner plate can't be reached later.", (f"{side}_hip_bracket", f"{side}_hip_collar", f"{side}_hip_pitch_servo", f"{side}_hip_pitch_servo_screw_*", f"{side}_hip_pitch_horn", f"{side}_hip_pitch_free_horn*", f"{side}_hip_pitch_*center_screw", f"{side}_thigh_inner_plate"), "Small Phillips screwdriver, 2.5 mm hex key", f"{side} leg"),
            Step(f"{side.capitalize()} upper leg", "Screw the knee servo and the spacer to the inner thigh plate, then close it with the outer plate, which also goes onto the hip swing servo's horn.", (f"{side}_thigh_outer_plate", f"{side}_thigh_spacer", f"{side}_thigh_spacer_screw_*", f"{side}_hip_pitch_horn_screw_*", f"{side}_knee_servo*", f"{side}_knee_horn", f"{side}_knee_free_horn", f"{side}_knee_*center_screw"), "2.5 mm hex key", f"{side} leg"),
            Step(f"{side.capitalize()} lower leg", "Screw the two shin plates to the knee's horns and to the spacer, then the ankle servo between them.", (f"{side}_shin_plate", f"{side}_shin_inner_plate", f"{side}_shin_spacer", f"{side}_shin_spacer_screw_*", f"{side}_knee_*horn_screw_*", f"{side}_ankle_*"), "2.5 mm hex key", f"{side} leg"),
            Step(f"{side.capitalize()} foot", "Join the sole, the foot plate and the toe cap to the foot cover, then the foot to the ankle's horns. The foot cover has no screw holes for the horns yet: they still have to be designed.", (f"{side}_sole", f"{side}_foot_plate", f"{side}_toe_cap", f"{side}_foot_shell"), "", f"{side} leg"),
        )
    ),
    Step("Head tilt servo", "Put both horns on the tilt servo and screw them to the turn and tilt link, then the servo holder to the servo. The bearing with its holder goes on the other end of the link.", ("head_neck_link", "head_roll_servo", "head_roll_servo_screw_*", "head_roll_*horn*", "head_servo_mount", "head_bearing", "head_bearing_mount"), "2.5 mm hex key", "head"),
    Step("Head turn servo", "Screw it into the other half of the same link, plug in its cable and put on both horns.", ("head_yaw_servo", "head_yaw_servo_screw_*", "head_yaw_horn", "head_yaw_free_horn", "head_yaw_*center_screw", "head_roll_servo_cable"), "Small Phillips screwdriver", "head"),
    Step("Nod and turn link", "Screw it to the two horns of the head turn servo.", ("neck_head_link", "head_yaw_*horn_screw_*"), "2.5 mm hex key", "head"),
    Step("Head nod servo and neck plates", "Put both horns on the nod servo, screw them into the link, then screw the two neck plates to the servo.", ("head_pitch_servo", "head_pitch_servo_screw_*", "head_pitch_*horn*", "head_yaw_servo_cable", "neck_left_plate", "neck_right_plate"), "2.5 mm hex key", "head"),
    Step("Neck cover", "Push it up over the neck from below. Later the body is in its way.", ("neck_yoke",), "", "head"),
    Step("Neck onto the body", "Screw the neck plates to the horns of the neck servo.", ("neck_pitch_*horn*", "head_pitch_servo_cable"), "2.5 mm hex key"),
    Step("Neck cover, two halves", "Plug in the neck's cables first. Bring the halves together from the left and the right, so the tongues of the left one slide under the right one, and put in one screw on each side.", ("neck_yoke_*", "neck_cover_screw_*"), "2 mm hex key"),
    Step("Legs onto the hips", "Screw the hip brackets to the horns of the hip side servos, front and back.", ("*_hip_roll_*horn_screw_*", "*_hip_pitch_servo_cable"), "2.5 mm hex key"),
    Step("Motion sensor", "It goes under the rear deck. It must not wobble, or the robot has a wrong idea of which way is up.", ("motion_sensor",), "Small Phillips screwdriver"),
    Step("Charging jack and power switch", "Solder the jack's wires first. Push it through the cradle's back plate from the inside and tighten its nut outside. Slide the switch board into its groove.", ("battery_cradle", "charging_jack", "jack_washer", "jack_nut", "power_switch"), "Soldering iron, small wrench", "cradle"),
    Step("Battery cradle", "Hang it under the rear deck with four long screws from above.", ("cradle_screw_*", "body_wiring"), "2.5 mm hex key"),
    Step("Power board and its wires", "Make the cables in the list of `uv run wiring.py`, which also says how long to cut each wire. Test the board on the bench first, as its README says, and take its fuse out until everything else is checked. It has no mount yet.", ("power_board", "battery_plug_*", *(wire.id for wire in wiring.wires() if not wire.id.startswith("regulator_"))), "Soldering iron, wire stripper, crimping pliers"),
    Step("Head floor", "It carries everything else in the head. How it is fastened isn't designed yet.", ("head_tray",)),
    Step("Head electronics", "Computer, regulator, sound and antenna servos. Their places are only ideas so far. In the new head, put each antenna servo's cable into the lower of its two plugs, before the back goes on: the speaker is in the way of the upper one.", ("computer", "regulator", "regulator_*", "speaker", "speaker_amp", "*_microphone", "head_wiring", "spare_board", "ears_board", "microphone_ring", "*_antenna_servo", "*_antenna_arm", "*_antenna_horn")),
    Step("Face", "Put the eyes, the camera and the distance sensors into the face plate, then the rings and the camera cover in front.", ("head_face", "*_eye", "camera", "depth_sensor", "depth_camera", "heat_plate", "bumper_sensor", "headlamp", "lens_*", "sensor_window")),
    Step("Close the head", "First the back, then the hood. The black corner caps cover the eyes' USB ports.", ("head_cowl", "head_hood", "head_pad_*")),
    Step("Antennas", "Push the rods into the hubs and the hubs onto the antenna servos.", ("*_antenna_hub", "*_antenna")),
    Step("Battery", "Push the battery in from the back and put the bar across behind it. Check that the switch is off before you plug it in, and put the fuse in last.", ("battery", "battery_bar", "battery_bar_screw"), "2.5 mm hex key"),
    Step("Body covers", "The middle first, then both halves of the belly, the chest, the neck collar and the tail.", ("trunk_mid", "pan_front", "pan_rear", "trunk_front", "neck_collar", "trunk_tail", "battery_latch")),
    Step("Leg covers", "Thigh covers with their caps and rings, then the shin guards.", ("*_thigh_shell", "*_hip_ring", "*_hip_cap", "*_knee_cap", "*_shin_guard")),
]  # fmt: skip


def steps(ids: list[str], legs: str = "today") -> list[Step]:
    """STEPS with every "*" filled in."""
    left, filled = list(ids), []
    for step in new_legs.steps(STEPS) if legs == "new" else STEPS:
        adds = tuple(id for id in left if any(fnmatchcase(id, name) for name in step.adds))
        left = [id for id in left if id not in adds]
        if adds or not step.adds:  # leave out steps for parts this version doesn't have
            filled.append(replace(step, adds=adds))
    assert not left, f"No step adds {', '.join(left)}"
    return filled


def last_in_first_out(items: list[Item], plan: list[Step]) -> list[Item]:
    """Sets each item's order: the robot comes apart in the opposite order of the steps. The orders
    written with the items only count within one step."""
    step = {id: i for i, one in enumerate(plan) for id in one.adds}
    known = {item.id: item for item in items}

    def when(item: Item) -> tuple[int, float]:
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
        "Which way do the servo cables run, and how long must they be?",
        "The cables are drawn as plain curves from socket to socket, not along a real route, and some go straight through plastic. "
        "The ones in the servos' boxes are 15 cm. The ones listed here come out too short or too sharply bent that way.",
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
    "trunk_top_front": "trunk_bottom trunk_top_back neck_pitch_servo *_hip_yaw_servo",
    "trunk_top_back": "motion_sensor",
    "trunk_mid": "trunk_front trunk_tail pan_front pan_rear neck_collar",
    "trunk_front": "neck_collar pan_front",
    "trunk_tail": "pan_rear",
    "neck_left_plate": "neck_pitch_horn head_pitch_servo",
    "neck_right_plate": "neck_pitch_free_horn head_pitch_servo",
    "neck_head_link": "head_pitch_horn head_pitch_free_horn head_yaw_horn head_yaw_free_horn",
    "head_neck_link": "head_yaw_servo head_roll_horn head_roll_free_horn",
    "head_servo_mount": "head_roll_servo",
    "head_hood": "head_cowl head_tray head_face head_pad_*",
    "head_cowl": "head_tray",
    "head_face": "head_tray lens_left lens_right sensor_window",
    "*_hip_upper": "*_hip_yaw_horn *_hip_yaw_free_horn *_hip_roll_servo",
    "*_hip_lower": "*_hip_roll_servo",
    "*_hip_bracket": "*_hip_roll_horn *_hip_roll_free_horn *_hip_pitch_servo *_hip_collar",
    "*_thigh_outer_plate": "*_hip_pitch_horn *_hip_pitch_free_horn *_thigh_spacer *_knee_servo",
    "*_thigh_inner_plate": "*_hip_pitch_horn *_hip_pitch_free_horn *_thigh_spacer *_knee_servo",
    "*_shin_plate": "*_knee_horn *_knee_free_horn *_shin_spacer *_ankle_servo",
    "*_shin_inner_plate": "*_knee_horn *_knee_free_horn *_shin_spacer *_ankle_servo",
    "*_foot_shell": "*_ankle_horn *_ankle_free_horn *_toe_cap *_foot_plate *_sole",
    "*_foot_inner_arm": "*_ankle_horn",
    "*_foot_outer_arm": "*_ankle_free_horn",
    "*_toe_cap": "*_sole *_foot_plate",
    "*_hip_ring": "*_hip_cap",
}


def meet(items: list[Item]) -> list[Item]:
    """Writes MEET into the items' may_touch."""
    partners: dict[str, list[str]] = {}
    for one, others in MEET.items():
        for side in ("left", "right"):
            partners.setdefault(one.replace("*", side), []).extend(others.replace("*", side).split())
    return [replace(i, may_touch=tuple(dict.fromkeys(i.may_touch + tuple(partners.pop(i.id, ()))))) for i in items]


SHELLS = ("today", "new")  # new: the next version of body, thigh covers and neck, until the owner has seen it
LEGS = ("today", "new")  # new: our own lower legs and feet (new_legs.py), until the owner has seen them


def robot(head_layout: str = "today", shell: str = "today", legs: str = "today") -> Robot:
    """The whole robot, with today's head or the new one (see HEADS), and today's shell and lower legs or the next ones."""
    items = [*body(), *neck(shell), *head(head_layout), *leg("left", legs), *leg("right", legs), *servos(legs)]
    if shell == "new":
        items = [replace(item, part=next_version(item.part)) for item in items]
    items = with_screws(wiring.fit_into(items), new_legs if legs == "new" else None)
    cables = [*wires(items), *wiring.wires()]
    if legs == "new":
        cables = new_legs.wires(cables, {item.id: item for item in items})
    plan = steps([thing.id for thing in (*items, *cables)], legs)
    return Robot(last_in_first_out(meet(items), plan), cables, plan, QUESTIONS)
