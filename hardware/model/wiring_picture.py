"""Draws the whole robot's wiring on one page, wiring.png, for people who don't know electronics.

    uv run wiring_picture.py

What is joined to what comes from connections.py, and how thick the wires are from the 3D model: the script stops if a
connection or one of the head's parts is missing here. test_wiring_picture.py fails when wiring.png is older than what
this draws. The colors are those of the 3D model. They say nothing about the real wires. Why they are joined this way is in
../power-board/review/head-5v.md.
"""

import hashlib
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

import connections
import robot
import wiring

plt.rcParams["font.family"] = ["Segoe UI", "Arial", "DejaVu Sans"]
INK, SOFT, PAPER = "#22252b", "#666c77", "#fbfaf7"
BATTERY, GROUND, FIVE, SERVO, COMPUTER, SENSOR, SIGNAL, USB, RIBBON = (color for color, _ in connections.COLORS.values())  # the same as in the 3D model

# Kind of cable: the colors of its wires side by side, how wide each is drawn, and what the legend says
CABLES = {
    "battery": ((BATTERY, GROUND), 3.4, "Battery power, 11.1 V (9 to 12.6 V), and its ground wire"),
    "five": ((FIVE, GROUND), 3.0, "5 V and its ground wire"),
    "servo": ((BATTERY, GROUND, SERVO), 2.1, "Servo cable: battery power, ground and data in one flat cable"),
    "small servo": ((FIVE, GROUND, SERVO), 2.1, "Antenna servo cable: 5 V, ground and data"),
    "eye": ((FIVE, GROUND, SIGNAL), 1.6, "Eye cable: 5 V, ground and data, three thin wires"),
    "usb": ((USB,), 5.0, "USB: data, and 5 V for small things"),
    "computer": ((COMPUTER,), 3.4, "Three thin wires: what the computer and the servos tell each other"),
    "sensor": ((SENSOR,), 3.4, "Four thin wires: 3.3 V, ground and the motion sensor's data"),
    "ribbon": ((RIBBON,), 6.5, "Flat ribbon: camera picture or sound"),
    "signal": ((SIGNAL,), 2.2, "Thin wires that only carry a signal or sound"),
}
PICTURE = Path(__file__).with_name("wiring.png")
drawn: set[str] = set()  # the ids of the connections in the picture

fig = plt.figure(figsize=(19, 16), dpi=140, facecolor=PAPER)
ax = fig.add_axes((0, 0, 1, 1))
ax.set(xlim=(0, 190), ylim=(-20, 140), aspect="equal")
ax.axis("off")


# ---------------------------------------------------------------- pencils
def zone(x0, y0, x1, y1, name, color):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=3", fc=color, ec="none", zorder=0))
    ax.text(x0 + 2, y1 - 1.6, name, fontsize=17, weight="bold", color=SOFT, va="top", zorder=1)


def card(x0, y0, x1, y1, title, text="", icon=None, fc="white", size=11.5, ec=INK, dash=False, tc=INK):
    """A part: a box with its name, a line or two about it, and a small drawing on the left."""
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=1.2", fc=fc, ec=ec, lw=1.6, ls="--" if dash else "-", zorder=5))
    left = x0 + 1.4
    if icon:
        icon(x0 + 4.6, (y0 + y1) / 2)
        left = x0 + 9
    ax.text(left, y1 - 1.3, title, fontsize=size, weight="bold", color=tc, va="top", zorder=8, linespacing=1.05)
    if text:
        ax.text(left, y1 - 1.7 - 1.72 * (title.count("\n") + 1) * size / 11.5, text, fontsize=9.3, color=tc, va="top", zorder=8, linespacing=1.18)


def cable(kind, *points, of):
    """Straight runs with round corners. Every wire in the cable gets its own line. of: the ids of its connections, with spaces between them."""
    colors, wide, _ = CABLES[kind]
    drawn.update(of.split())
    line = np.array(points, float)
    step = wide / 72 * 10  # points to the drawing's units
    ax.plot(*rounded(line).T, color=PAPER, lw=len(colors) * wide + 4, solid_capstyle="butt", zorder=3)
    for i, color in enumerate(colors):
        shift = (i - (len(colors) - 1) / 2) * step
        ax.plot(*rounded(beside(line, shift)).T, color=color, lw=wide, solid_capstyle="round", solid_joinstyle="round", zorder=3.1)


def beside(line, shift):
    """The same way, a little to one side."""
    ways = np.diff(line, axis=0)
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    sides = np.stack([-ways[:, 1], ways[:, 0]], 1) * shift
    out = [line[0] + sides[0]]
    for p, a, b in zip(line[1:-1], sides, sides[1:]):
        out.append(p + (a + b) / max(1e-6, 1 + (a @ b) / max(shift**2, 1e-9)) if shift else p)
    return np.array([*out, line[-1] + sides[-1]])


def rounded(line, r=1.8):
    out = [line[0]]
    for a, p, b in zip(line, line[1:], line[2:]):
        u, v = a - p, b - p
        reach = min(r, np.linalg.norm(u) / 2, np.linalg.norm(v) / 2)
        s, e = p + u / np.linalg.norm(u) * reach, p + v / np.linalg.norm(v) * reach
        t = np.linspace(0, 1, 9)[:, None]
        out += list((1 - t) ** 2 * s + 2 * t * (1 - t) * p + t**2 * e)
    return np.array([*out, line[-1]])


def tag(x, y, text, ha="center", va="center", size=8.8):
    """The plug or the thickness of a wire."""
    ax.text(x, y, text, fontsize=size, color=INK, ha=ha, va=va, zorder=9, linespacing=1.12, bbox={"boxstyle": "round,pad=0.25", "fc": "#fffdf2", "ec": "#c9c2a4", "lw": 0.8})


def shape(kind, *args, **look):
    ax.add_patch(kind(*args, **({"fc": INK, "ec": "none", "zorder": 7} | look)))


# ---------------------------------------------------------------- small drawings
def servo_icon(x, y):
    shape(Rectangle, (x - 2.9, y - 1.9), 5.8, 3.8, fc="#3a3d44")
    shape(Circle, (x + 1.1, y), 1.35, fc="#c9cdd4", zorder=7.1)
    shape(Circle, (x + 1.1, y), 0.35, fc="#3a3d44", zorder=7.2)


def eye_icon(x, y):
    shape(Circle, (x, y), 3.1, fc="#111215", ec="#9aa0aa", lw=1.6)


def lens_icon(x, y):
    shape(Rectangle, (x - 2.7, y - 2.7), 5.4, 5.4, fc="#1c3f7a")
    shape(Circle, (x, y), 1.8, fc="#15171b", ec="#aeb4bd", lw=1.4, zorder=7.1)


def depth_icon(x, y):
    shape(Rectangle, (x - 3.5, y - 1.4), 7, 2.8, fc="#5d626b")
    for i in (-2.3, 0, 2.3):
        shape(Circle, (x + i, y), 0.8 if i else 0.5, fc="#15171b", zorder=7.1)


def speaker_icon(x, y):
    shape(Rectangle, (x - 2.8, y - 2.8), 5.6, 5.6, fc="#2a2b2e")
    shape(Circle, (x, y), 2.1, fc="#6b7079", zorder=7.1)
    shape(Circle, (x, y), 0.8, fc="#2a2b2e", zorder=7.2)


def ring_icon(x, y):
    shape(Circle, (x, y), 2.9, fc="none", ec="#1d6b46", lw=4.5)
    for dx, dy in ((2.9, 0), (-2.9, 0), (0, 2.9), (0, -2.9)):
        shape(Circle, (x + dx, y + dy), 0.55, fc="#f2c94c", zorder=7.1)


def chip_icon(color):
    def draw(x, y):
        shape(Rectangle, (x - 3, y - 2.2), 6, 4.4, fc=color)
        shape(Rectangle, (x - 1.2, y - 1.2), 2.4, 2.4, fc="#17181b", zorder=7.1)
    return draw


def lamp_icon(x, y):
    shape(Circle, (x, y), 1.7, fc="#ffe27a", ec="#caa21d", lw=1.2)
    for a in np.radians(range(0, 360, 45)):
        ax.plot([x + 2.2 * np.cos(a), x + 3.2 * np.cos(a)], [y + 2.2 * np.sin(a), y + 3.2 * np.sin(a)], color="#caa21d", lw=1.6, zorder=7)


def battery_icon(x, y):
    for i in (-2.2, 0, 2.2):
        shape(Rectangle, (x - 3.2, y + i - 0.95), 6, 1.9, fc="#3f7fd1", ec="white", lw=0.8)
        shape(Rectangle, (x + 2.8, y + i - 0.4), 0.6, 0.8, fc="#9aa0aa")


def jack_icon(x, y):
    shape(Circle, (x, y), 2.8, fc="#2a2b2e")
    shape(Circle, (x, y), 1.6, fc="#e8e8e4", zorder=7.1)
    shape(Circle, (x, y), 0.6, fc="#c9a227", zorder=7.2)


def button_icon(x, y):
    shape(FancyBboxPatch, (x - 1.9, y - 1.5), 3.8, 2.2, boxstyle="round,pad=0,rounding_size=0.5", fc="#2a2b2e")
    shape(FancyBboxPatch, (x - 1.1, y + 1.3), 2.2, 0.3, boxstyle="round,pad=0,rounding_size=0.1", fc="#ffffff", ec="#9aa0aa", lw=0.8)


def split_icon(x, y):
    for side, color in ((-1.7, FIVE), (1.7, GROUND)):
        shape(Rectangle, (x + side - 1.4, y - 1.6), 2.8, 3.2, fc="#d9dce1", ec="#9aa0aa", lw=0.8)
        for i in (-0.8, 0, 0.8):
            shape(Rectangle, (x + side + i - 0.25, y + 0.1), 0.5, 1.5, fc=color, zorder=7.1)


# ---------------------------------------------------------------- facts from the model
WIRES = robot.robot().wires
HEAD_PARTS = {item.id for item in robot.head_bought()}


def gauge(id):
    return next(w for w in WIRES if w.id == id).gauge.removeprefix("2 x ")


# ---------------------------------------------------------------- the page
ax.text(4, 137, "Bob's wiring", fontsize=30, weight="bold", color=INK, va="top")
ax.text(41, 135.9, "How everything in the robot is joined. A plan: nothing here is built or tested yet.", fontsize=13, color=SOFT, va="top")
zone(4, 78, 186, 130, "Head", "#e9eef6")
zone(54, 53, 136, 75, "Neck", "#f0ece2")
zone(46, -4, 144, 50, "Body", "#e8f1ea")
zone(4, -4, 40, 75, "Left leg", "#f5ebe6")
zone(150, -4, 186, 75, "Right leg", "#f5ebe6")

# ---- legs: two short rows each, the hip's three servos and the knee with the ankle
JOINTS = ["Hip, turns", "Hip, to the side", "Hip, swings", "Knee", "Ankle"]
assert [n.partition(".")[0].removeprefix("left_") for row in ("left leg", "left lower leg") for n in robot.ROWS[row]] == ["hip_yaw_servo", "hip_roll_servo", "hip_pitch_servo", "knee_servo", "ankle_servo"]
LEG_Y = [59.5 - 14 * i for i in range(5)]
for side, x0 in (("left", 10), ("right", 154)):
    for name, y in zip(JOINTS, LEG_Y):
        card(x0, y - 4, x0 + 26, y + 4, name, "Servo", servo_icon)
    for number, below in ((0, "hip_roll"), (1, "hip_pitch"), (3, "ankle")):
        cable("servo", (x0 + 13, LEG_Y[number] - 4), (x0 + 13, LEG_Y[number + 1] + 4), of=f"{side}_{below}")

# ---- the power board
board = (72, 13, 118, 39)
ax.add_patch(FancyBboxPatch(board[:2], 46, 26, boxstyle="round,pad=0,rounding_size=1.4", fc="#1d5c3f", ec="#123c29", lw=2, zorder=5))
ax.text(95, 35.6, "Power board (our own)", fontsize=15, weight="bold", color="white", ha="center", va="center", zorder=8)
y = 32.2
for text in ("7.5 A main fuse, and a 4 A one for each servo cable", "The power button turns him on and off. It cuts\nthe servos in two ways", "Servos only have power while the computer sends:\nif its program ends, crashes or freezes, they go off", "Blocks wrong and backward chargers", "Catches spikes from the motors"):
    shape(Circle, (75.4, y + 0.15), 0.5, fc="#8fe0b4", zorder=8)
    ax.text(76.8, y + 0.95, text, fontsize=9.8, color="white", va="top", zorder=8, linespacing=1.15)
    y -= 2.7 + 1.6 * text.count("\n")


def socket(x, y, w=5, h=2.2, color="#efe9d9"):
    shape(Rectangle, (x - w / 2, y - h / 2), w, h, fc=color, ec="#123c29", lw=1, zorder=6)


# legs' cables
for side, edge, lane, x_near, s in (("left", 72, 43, 36, -1), ("right", 118, 147, 154, 1)):
    socket(edge, 34, 2.2, 4.4), socket(edge, 20, 2.2, 4.4)
    cable("servo", (edge + s * 1.1, 34), (lane, 34), (lane, LEG_Y[0]), (x_near, LEG_Y[0]), of=f"{side}_hip")
    cable("servo", (edge + s * 1.1, 20), (lane, 20), (lane, LEG_Y[3]), (x_near, LEG_Y[3]), of=f"{side}_knee")
    tag(edge + s * 13, 34, f"To the hip\nservo plug, {gauge(f'{side}_cable')}"), tag(edge + s * 13, 20, f"To the knee\nservo plug, {gauge(f'{side}_knee_cable')}")

# ---- battery, jack and button
card(50, -1, 76, 8, "Battery", "3 lithium cells, 11.1 V\n(12.6 V when full), 10 A", battery_icon)
cable("battery", (76, 3.5), (84, 3.5), (84, 11.9), of="battery board")
shape(Rectangle, (78.4, 1.9), 3.6, 3.2, fc="#e0b83c", ec="#8d7019", lw=1, zorder=6)
tag(85.6, 0.4, f"XT30 plug: pull it to cut everything\n{gauge('board_plus')} wires", ha="left", va="center")
socket(84, 13, 4.4, 2.0, "#c8b27a")
card(120, 3.2, 141, 10.6, "Charging jack", "12.6 V, 2 A charger\nonly", jack_icon, size=11)
card(120, -3.2, 141, 2.2, "Power button", "On, off and a light", button_icon, size=11)
socket(108, 13, 7, 2.2, "#3a3d44")
cable("battery", (110, 11.9), (110, 7.4), (120, 7.4), of="jack")
cable("signal", (106.4, 11.9), (106.4, 4.2), (116.8, 4.2), (116.8, -0.6), (120, -0.6), of="button")
tag(99.6, 9.6, f"One locking plug\nfor all of them,\n{gauge('jack_plus')} and {gauge('button_on')}", size=8.4)

# ---- motion sensor
card(48.6, 37.4, 68.6, 45, "Motion sensor", "Feels balance", chip_icon("#b3261e"), size=11)

# ---- servo board
card(120, 39.4, 141.4, 47.2, "Servo board", "Bought. Between the\ncomputer and servos", chip_icon("#2a4f9c"), size=11)
socket(113.8, 39, 4.4), socket(117.6, 39, 2.2)
cable("servo", (120, 45.4), (113.8, 45.4), (113.8, 40.1), of="adapter_data")
cable("computer", (120, 42.2), (117.6, 42.2), (117.6, 40.1), of="adapter_talk")

# ---- up the neck
socket(87, 39, 6, 2.2, "#3a3d44"), socket(107.6, 39, 5)
cable("battery", (87, 40.1), (87, 83), (79, 83), of="regulator")
tag(87, 50.6, f"Locking plug, 4 pins\n2 + 2 wires, {gauge('regulator_plus')}")
NECK = ["Neck", "Head, nods", "Head, turns", "Head, tilts"]
assert [n.partition(".")[0] for n in robot.ROWS["neck"]] == ["neck_pitch_servo", "head_pitch_servo", "head_yaw_servo", "head_roll_servo"]
spots = [(104, 56), (120, 56), (120, 65), (104, 65)]
for name, (x, y) in zip(NECK, spots):
    card(x, y, x + 14.6, y + 6, "", "", None)
    servo_icon(x + 3.6, y + 3)
    ax.text(x + 7.2, y + 3, name.replace(", ", "\n"), fontsize=9.6, weight="bold", color=INK, va="center", zorder=8, linespacing=1.05)
cable("servo", (107.6, 40.1), (107.6, 56), of="neck")
tag(107.6, 48, f"Servo plug, {gauge('neck_cable')}")
cable("servo", (118.6, 59), (120, 59), of="nod")
cable("servo", (127.3, 62), (127.3, 65), of="turn")
cable("servo", (120, 68), (118.6, 68), of="tilt")
shape(FancyBboxPatch, (102.4, 66.6), 2.2, 2.8, boxstyle="round,pad=0,rounding_size=0.3", fc="#e8b84a", ec=INK, lw=1.2)
tag(101.8, 72.6, "Yellow: closes this 12 V socket, glued in.\nOnly a ground wire goes in", ha="left", size=8.4)
line = np.array([(100, 39), (100, 68), (102.4, 68)])
for color, wide, over in ((PAPER, 6, 3), (GROUND, 2.6, 3.1)):
    ax.plot(*line.T, color=color, lw=wide, solid_capstyle="butt", zorder=over)
shape(Circle, line[0], 0.55, fc="#c9cdd4", ec="#123c29", lw=1)
tag(100, 43.6, f"Second ground wire,\nsoldered, {gauge('neck_ground')}", size=8.4)
drawn.update(("neck_ground", "fan"))  # the fan sits on the computer

# ---- head
pi = (84, 99, 112, 124)
ax.add_patch(FancyBboxPatch(pi[:2], pi[2] - pi[0], pi[3] - pi[1], boxstyle="round,pad=0,rounding_size=1.4", fc="#2b7a4b", ec="#174a2c", lw=2, zorder=5))
ax.text(98, 120, "Raspberry Pi 5", fontsize=15, weight="bold", color="white", ha="center", va="center", zorder=8)
ax.text(98, 114.6, "The robot's computer:\nbalance, walking, seeing,\nhearing, talking, Wi-Fi", fontsize=10, color="white", ha="center", va="center", zorder=8, linespacing=1.2)
shape(Circle, (98, 105), 3.2, fc="#d6dae0", ec="#8b919b", lw=1.2, zorder=8)
for a in np.radians(range(0, 360, 60)):
    ax.plot([98, 98 + 2.6 * np.cos(a)], [105, 105 + 2.6 * np.sin(a + 0.5)], color="#8b919b", lw=2.6, zorder=8.1)

# the servo board's and the motion sensor's thin cables
cable("computer", (130.5, 47.2), (130.5, 51.4), (95, 51.4), (95, 92.4), of="servo_link")
card(93.6, 92.4, 110.4, 97.6, "Pin guard", "Keeps 12 V off the pins", size=11)
for x in (99, 104):
    cable("computer", (x, 97.6), (x, 99), of="servo_link")
tag(95, 60, "Three thin wires,\n29 AWG")
cable("sensor", (58.5, 45), (58.5, 54), (74.5, 54), (74.5, 76.5), (92, 76.5), (92, 99), of="motion_sensor")
tag(74.5, 66, "Four thin wires, 29 AWG,\nsmall plug below,\nthe Pi's pins above")

# 5 V: one way only for the computer, one for all the rest
card(56, 80.6, 79, 89.6, "5 V regulator", "Turns battery power\ninto 5 V, up to 5.5 A", chip_icon("#1d5fa8"))
card(56, 93, 79, 99.2, "5 V split", "Two lever connectors", split_icon, size=11)
card(53, 102.4, 79, 112.4, "Head's little board", "Soldered by hand: the\nantennas' fuse, a diode for\neach eye, the lamp's switch", chip_icon("#1f5a34"))
card(53, 115.6, 79, 123.2, "Antennas' servo board", "Turns USB into\nservo data", chip_icon("#2a4f9c"), size=11)
cable("five", (79, 87), (88.4, 87), (88.4, 99), of="computer_power")
tag(88.4, 93, f"the Pi's\n5 V pins,\n{gauge('computer_5v')}", size=8.2)
cable("five", (67.5, 89.6), (67.5, 93), of="split_power")
cable("five", (67.5, 99.2), (67.5, 102.4), of="board_power")
cable("five", (67.5, 112.4), (67.5, 115.6), of="antennas_power")
cable("five", (79, 96), (81.5, 96), (81.5, 80), (133, 80), (133, 86.2), (138, 86.2), of="ears_power")
tag(133, 83.2, f"5 V, {gauge('ears_5v')}", size=8.4)

# left: antennas, eyes, headlamp
card(8, 115.6, 43, 123, "Left antenna servo", "Small 5 V servo, 3-pin plug", servo_icon)
card(8, 107.4, 43, 114.8, "Right antenna servo", "Never plug it into\nthe leg servos' cables", servo_icon)
card(8, 99.2, 43, 106.6, "Left eye screen", "Waveshare round AMOLED,\nsmall plug with 12 pins", eye_icon)
card(8, 91, 43, 98.4, "Right eye screen", "The same signal goes\nto both eyes", eye_icon)
card(8, 82.8, 43, 90.2, "Headlamp", "1 watt white light", lamp_icon)
cable("small servo", (53, 120.6), (43, 120.6), of="left_antenna")
cable("small servo", (53, 117.4), (48, 117.4), (48, 111.1), (43, 111.1), of="right_antenna")
cable("eye", (53, 109.6), (45.8, 109.6), (45.8, 102.9), (43, 102.9), of="left_eye")
cable("eye", (53, 107), (48.4, 107), (48.4, 94.7), (43, 94.7), of="right_eye")
cable("five", (53, 104.2), (51, 104.2), (51, 86.5), (43, 86.5), of="lamp")
tag(48.4, 99, f"3 wires,\n{gauge('left_eye_cable')}", size=8.2)
cable("usb", (84, 119.6), (79, 119.6), of="antennas_usb")
cable("signal", (84, 109), (79, 109), of="eyes_data")
cable("signal", (84, 106), (79, 106), of="lamp_switch")

# right: cameras and sound
card(126, 114.5, 154, 123.5, "Depth camera", "Sees how far away things\nare. USB-C plug", depth_icon)
card(126, 103.5, 154, 112.5, "Color camera", "Video for you and for\nfinding faces", lens_icon)
card(138, 82, 164, 94, "Hearing board", "Cleans up the sound, says\nwhere it comes from, and\ndrives the speaker", chip_icon("#1d6b46"))
card(162, 108, 184, 117, "Microphones", "Ring of four", ring_icon)
card(168, 82, 184, 94, "Speaker", "2 W", speaker_icon, size=11)
cable("usb", (112, 119), (126, 119), of="depth_camera")
tag(119, 119, "USB", size=8.4)
cable("ribbon", (112, 108), (126, 108), of="camera")
tag(119, 108, "ribbon", size=8.4)
cable("usb", (112, 102), (117, 102), (117, 90.8), (138, 90.8), of="ears_usb")
tag(127, 90.8, "USB, locking plug", size=8.4)
cable("ribbon", (158, 94), (158, 112.5), (162, 112.5), of="microphones")
tag(158, 101, "ribbon", size=8.4)
cable("signal", (164, 88), (168, 88), of="speaker")

# ---- legend
ax.text(4, -7.2, "What the lines mean", fontsize=12.5, weight="bold", color=INK, va="center")
for i, (colors, wide, text) in enumerate(CABLES.values()):
    x, y = 4 + 62 * (i // 4), -9.6 - 2.45 * (i % 4)
    for k, color in enumerate(colors):
        dy = (k - (len(colors) - 1) / 2) * wide / 72 * 10
        ax.plot([x, x + 6], [y + dy, y + dy], color=color, lw=wide, solid_capstyle="round", zorder=5)
    ax.text(x + 8, y, text, fontsize=10.3, color=INK, va="center")
ax.text(54, -6.4, "Colors only tell the jobs apart here. The real wires' colors aren't decided yet. Each leg has two cables from the board: one for the hip, one for knee and ankle.", fontsize=10.3, color=SOFT, va="top", linespacing=1.25)


def mark() -> str:
    """A short code for all the picture says and joins. It changes when any word, box or wire does."""
    words = [f"{t.get_text()} {(np.round(t.get_position(), 1) + 0.0).tolist()}" for t in ax.texts]
    lines = [f"{line.get_color()} {(np.round(line.get_xydata(), 1) + 0.0).tolist()}" for line in ax.lines]
    boxes = [f"{type(p).__name__} {p.get_facecolor()} {(np.round(p.get_path().vertices, 1) + 0.0).tolist()}" for p in ax.patches]
    return hashlib.md5("\n".join(words + lines + boxes).encode()).hexdigest()


def check():
    assert drawn == set(connections.BY_ID), f"Not in the picture, or not in connections.py: {sorted(drawn ^ set(connections.BY_ID))}"
    known = {"computer", "depth_camera", "heat_plate", "camera", "ears_board", "microphone_ring", "speaker", "headlamp", "reflector", "regulator", "antenna_adapter", "split_5v", "split_ground", "head_board", "pin_guard", "pin_plug",
             *(f"{side}_{part}" for side in ("left", "right") for part in ("eye", "antenna_servo", "antenna_horn")),
             "usb_camera", "usb_antennas", "usb_ears", "usb_camera_end", "usb_antennas_end", "left_antenna_plug", "right_antenna_plug"}  # the last seven are the cables' own plugs, and need no box
    assert HEAD_PARTS <= known, f"New in the head: {sorted(HEAD_PARTS - known)}"


def main():
    check()
    fig.savefig(PICTURE, facecolor=PAPER, metadata={"Mark": mark()})
    print(PICTURE)


if __name__ == "__main__":
    main()
