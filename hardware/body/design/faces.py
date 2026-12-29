# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""Three faces to choose from, on one new head that takes the better electronics. All in mm.

    uv run faces.py              build all three into _out/faces/ and check them
    uv run faces.py duck         only this one: calm, visor or duck
    uv run faces.py --no-check   only build

The three share everything but the face: hood, back, floor, corner caps, and one black carrier that holds
the eyes, the cameras, the bumper sensor and the headlamp. A face is a flat-backed skin on the front of
that carrier, held by screws from the front, so faces can be swapped. design.py still has today's head.
"""

import math
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "_out" / "faces"
sys.path.insert(0, str(HERE.parents[1] / "model"))
import design_rules as rules  # noqa: E402
from core import turn_for  # noqa: E402
from parts import head as bought  # noqa: E402
from parts.printed import _design  # noqa: E402

from build123d import (  # noqa: E402
    Box, Circle, Cone, Cylinder, Plane, Pos, Rectangle, RegularPolygon, Rot, extrude, loft, make_face, Polyline,
)  # fmt: skip

D = _design()  # design.py's own functions
Hull, Region, Disc, T15 = D["Hull"], D["Region"], D["Disc"], D["T15"]
box, prism, disc, ring, slab, fuse, cut45, slots = (D[n] for n in ("box", "prism", "disc", "ring", "slab", "fuse", "cut45", "slots"))
WHITE, BLACK, SCREW = D["WHITE"], D["BLACK"], "#8e9195"
X, Y, Z = np.eye(3)
SIDES = (("left", 1), ("right", -1))

# ---------------------------------------------------------------- the head's outside
UP, FRONT, WIDE, REAR = 4, 5, 1, 9  # grown against today's head: roof, face, each side, back
ROOF, SPLIT, STEP = 6, 183, 2.2  # x where the roof breaks, height where the floor starts, how far the back and floor sit in
TOP, NOSE, TAIL = 240 + UP, 118 + FRONT, -106 - REAR


def helm():
    slope = TOP - (ROOF - (TAIL + 12)) * T15
    w = WIDE
    return Hull(
        side=[(NOSE, 226 + UP), (NOSE - 12, TOP - 1), (ROOF, TOP), (TAIL + 12, slope), (TAIL, 200 + UP * 0.6), (TAIL, 196.4),
              (TAIL + 20, 170 + 24 * T15), (-62 - REAR, 170), (NOSE - 56 * T15, 170)],
        top=[(NOSE, -80 - w), (NOSE - 18, -98 - w), (-90 - REAR, -68.5 - w), (TAIL, -52 - w), (TAIL, 52 + w), (-90 - REAR, 68.5 + w), (NOSE - 18, 98 + w), (NOSE, 80 + w)],
        front=[(98 + w, 214 + UP), (72 + w, TOP), (-72 - w, TOP), (-98 - w, 214 + UP), (-98 - w, 190), (-78 - w, 170), (78 + w, 170), (98 + w, 190)],
        bevel=2.4, mid=(0, 0, 205), extra=[((-0.15, s, -1), (-62 - REAR, s * (62 + w), 170)) for s in (1, -1)],
    )  # fmt: skip


HELM = helm()
OPENING = [(-89 - WIDE, 150), (89 + WIDE, 150), (89 + WIDE, 211.5 + UP), (68.5 + WIDE, 232 + UP), (-68.5 - WIDE, 232 + UP), (-89 - WIDE, 211.5 + UP)]


def half_width(x):
    """How far the straight side of the head is from the middle."""
    return 98 + WIDE - (NOSE - 18 - x) * (29.5 / (NOSE - 18 + 90 + REAR))


def floor_line(z):
    """How far forward the floor is at this height when the robot lies on its brow and chin. Nothing may reach it."""
    return NOSE - (226 + UP - z) * T15


# ---------------------------------------------------------------- where the bought parts sit
EYE = (102.5, 58, 208.5)  # middle of the left eye's glass
DEPTH = (89.0, 0, 220.0)  # front of the depth camera's metal base
CAMERA = (100.87, 0, 198.5)  # front of the camera's board, on the lens axis
BUMPER = (99.5, 25, 198.5)  # front of the bumper sensor's board
LAMP = (106.5, -25, 198.5)  # front rim of the headlamp's reflector
CARRIER, SKIN = 103.0, 103.2  # flat front of the carrier, back of every face
LENSES = ((-25, 7.2, 2.75), (25, 7.2, 2.75))  # the depth camera's: across, ahead of its base, radius
SEES = 75, 50  # degrees, depth camera
WIDE_VIEW = 102, 67  # degrees, camera


def bumper_sensor():
    """Pololu 3419 (VL53L8CX), its long side across. Origin in the middle of the board's front."""
    from core import Body, Part, Shape

    def bodies():
        board = Pos(0, 0, -0.51) * Box(22.86, 12.7, 1.02) - [Pos(s * 8.93, 3.85, 0) * Cylinder(1.09, 5) for s in (1, -1)]
        return [Body("board", board, "#1f6b3f", "board"), Body("sensor", Pos(0, 0, 0.9) * Box(6.4, 3, 1.8), "#141518", "glass")]

    return Part("bumper_sensor_3419", "Bumper sensor", "bought", "electronics", "Feels for things right in front, in the dark too.", bodies,
                Shape("maker drawing", "https://www.pololu.com/file/0J2032/vl53l8cx-carrier-dimensions.pdf", 0.3), 0.7)  # fmt: skip


def headlamp():
    """A 1 W LED on its star, in a 20 mm reflector. Origin in the middle of the reflector's rim."""
    from core import Body, Part, Shape

    def bodies():
        cup = Pos(0, 0, -5.5) * Cylinder(10, 11) - Pos(0, 0, -4.9) * Cone(3.6, 9.4, 10)
        star = Pos(0, 0, -13.5) * extrude(RegularPolygon(10, 6), 1.6)
        led = Pos(0, 0, -9.4) * Cylinder(2.7, 5)
        return [Body("reflector", cup, "#d5d7da", "metal"), Body("star", star, "#c9ccd0", "metal"), Body("light", led, "#fff3cf", "glow"), Body("base", Pos(0, 0, -11.5) * Cylinder(4, 1.2), "#e9e6da")]

    return Part("headlamp_518", "Headlamp", "bought", "electronics", "Lights the way in the dark.", bodies,
                Shape("estimated", "https://www.adafruit.com/product/518", 1.5, "The reflector's shape is a guess."), 8)  # fmt: skip


def block(id, name, size, grams, color):
    """A plain box, as in the fit study."""
    from core import Body, Part, Shape

    return Part(id, name, "bought", "electronics", "", lambda: [Body("box", Box(*size), color)], Shape("placeholder"), grams)


def layout():
    """Everything bought in the head, as the fit study placed it: id, part, place, and where its own x and y axes point."""
    found = []
    spin = math.radians(45)  # the eyes' USB sockets point straight at the corner caps
    for side, s in SIDES:
        down = np.array([0, -s * math.sin(spin), -math.cos(spin)])
        found.append((f"{side}_eye", bought.amoled_eye(), (EYE[0], s * EYE[1], EYE[2]), np.cross(down, X), down))
        found.append((f"{side}_antenna_servo", block("xl330", "Antenna servo", (34, 26, 20), 18, "#3b3f46"), (-66, s * 51.5, 195.6), X, Y))
    c, d = math.cos(math.radians(15)), math.sin(math.radians(15))
    speaker = np.array([-80.6, 0, TOP - (ROOF + 80.6) * T15]) - np.array([-d, 0, c]) * 6
    return found + [
        ("depth_camera", bought.depth_camera(), DEPTH, Y, Z),
        ("heat_plate", block("heat_plate", "Heat plate", (2, 95, 32), 16, "#aab0b5"), (DEPTH[0] - 4, 0, DEPTH[2]), X, Y),
        ("camera", bought.wide_camera(), CAMERA, -Y, -Z),
        ("bumper_sensor", bumper_sensor(), BUMPER, Y, Z),
        ("headlamp", headlamp(), LAMP, Y, Z),
        ("computer", bought.raspberry_pi_5(), (37, -53, 205.5), -X, -Z),
        ("ears_board", bought.ears_board(), (46, 49.8, 207.5), -X, Z),
        ("microphone_ring", bought.microphone_ring(), (45, 0, 238.6), Y, X),
        ("speaker", bought.speaker(), tuple(speaker), Y, (-c, 0, -d)),
        ("servo_adapter", block("servo_adapter_box", "Servo adapter", (42, 14, 33), 16, "#1c3f7a"), (-13, 57, 199), X, Y),
        ("regulator", block("regulator_box", "Regulator", (9.5, 25.4, 25.4), 7, "#1f5a34"), (-41, -55, 200), X, Y),
    ]


# ---------------------------------------------------------------- small helpers
def at(place, out, turn=(0, 0, 1)):
    """A flat place on the robot to put a cutter or a screw: `out` points out of the part."""
    out = np.array(out, float)
    turn = np.cross(turn, out) if abs(np.dot(turn, out)) < 0.9 * np.linalg.norm(out) else np.cross((0, 1, 0), out)
    return Plane(origin=tuple(place), x_dir=tuple(turn), z_dir=tuple(out))


def button(size="M3", long=8):
    """A button head screw, its head's underside at z = 0."""
    d, head = rules.THREAD[size], rules.BUTTON[size]
    top = Pos(0, 0, head.h / 2) * Cone(head.d / 2, head.d / 2 * 0.62, head.h)
    return fuse(top, Pos(0, 0, -long / 2) * Cylinder(d / 2, long)) - Pos(0, 0, head.h - 1.0) * extrude(RegularPolygon(head.key / 2, 6, major_radius=False), 2)


def funnel(place, half, angles, x0, x1, room=0.5):
    """What a lens needs in front of it, from x0 to x1: a widening rectangular hole. half: of the lens itself, across and up."""
    x, y, z = place
    a, b = (math.tan(math.radians(v / 2)) for v in angles)
    faces = [Plane((q, y, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * Rectangle(2 * (half[0] + room + (q - x) * a), 2 * (half[1] + room + (q - x) * b)) for q in (x0, x1)]
    return loft(faces)


class Parts(dict):
    """Name -> (solid, color, finish, moving body)."""

    def put(self, name, shape, color, finish="plastic", body="head"):
        solids = sorted(shape.solids(), key=lambda s: -s.volume)
        if len(solids) > 1:
            print(f"   {name}: {len(solids)} pieces, dropping {[round(s.volume, 1) for s in solids[1:6]]}")
        assert solids[0].is_valid, name
        self[name] = solids[0], color, finish, body

    def screw(self, name, place, out, size="M3", long=8, sunk=1.0):
        """A button head screw whose head sits `sunk` below the point `place` on the surface."""
        out = np.array(out, float) / np.linalg.norm(out)
        self.put(f"screw_{name}", at(np.array(place) - out * sunk, out) * button(size, long), SCREW, "metal")


# ---------------------------------------------------------------- the shell all three share
ROOF_SCREWS = [(10.5, s * 34) for s in (1, -1)]
SIDE_SCREWS = [(93, 195), (22, 195)]  # hood to floor: x, z
BACK_SCREW = (-21, 195)  # back to floor
MIC_SPOTS = [(45 + a, b) for a in (22, -22) for b in (22, -22)]
CAP_SCREWS = (63, 82)
FEET = [(97, s * 73) for s in (1, -1)]  # the carrier stands on these


def side_out(s):
    """Straight out of the head's side."""
    slope = 29.5 / (NOSE - 18 + 90 + REAR)
    return np.array([-slope, s, 0]) / math.hypot(slope, 1)


def cap_place(s, x):
    """On the 45 degree corner, in the middle of the black cap."""
    middle = 0.5 * (np.array([72 + WIDE, TOP]) + np.array([98 + WIDE, TOP - 26])) + np.array([-1, 1]) * 0.6
    return np.array([x, s * middle[0], middle[1]])


def shell(parts):
    far = box(-300, 300, -300, 300, SPLIT, 400)
    opening = Region("front", OPENING, 80, 145)
    # hood: 2.6 mm walls, and a frame round the face that reaches back to it
    hood = HELM.layer(-2.6, 0) - opening(0)
    hood = fuse(hood, (opening(2.4) - opening(0)) & HELM(-2.5) & box(SKIN + 2.0, 145, -200, 200, 100, 300)) & far & box(ROOF, 300, -300, 300, 0, 400)
    # back: sits one step in, with a lip under the hood
    back = fuse(HELM.layer(-STEP - 2.4, -STEP) & box(-300, ROOF - 0.4, -300, 300, SPLIT - 0.5, 400), HELM.layer(-STEP - 2.4, -STEP - 0.7) & far & box(-300, ROOF + 8, -300, 300, 0, 400))

    # roof: one panel line, and seven small holes over each microphone
    hood = hood - D["loop"](HELM, Region("top", cut45(16.5, 98, -47, 47, 13), 200, 300))
    for x, y in MIC_SPOTS:
        for i, j in [(0, 0)] + [(3.2 * math.cos(k * math.pi / 3), 3.2 * math.sin(k * math.pi / 3)) for k in range(6)]:
            hood = hood - disc("top", (x + i, y + j), 0.9, 230, 260)
    for x, y in ROOF_SCREWS:
        back = fuse(back, Pos(x, y, TOP - 6.9) * Cylinder(4.2, 7.6) & HELM(-STEP - 0.7))
        back = back - at((x, y, TOP - 2.9), Z) * rules.insert_pocket("M3")
        hood = hood - at((x, y, TOP), Z) * rules.screw_hole("M3", 6, "button", 1.0)
        parts.screw(f"roof_{'left' if y > 0 else 'right'}", (x, y, TOP), Z)

    # the speaker's slots, in the slope of the back
    for q in slots(7, -26, -101, -61):
        back = back - Region("top", [(b, a) for a, b in q], 195, 300)(0)

    floor = tray()
    for side, s in SIDES:
        lo, hi = sorted((s * 40, s * 125))
        flat = lambda pts: Region("side", pts, lo, hi)  # noqa: B023, E731
        # side vents, straight in front of the computer's fan
        hood = hood - HELM.skin(flat(cut45(32, 84, 190, 216.5, 6)), -0.9, 5)
        for q in slots(6, 38, 194.5, 212, 3.4, 6.8):
            hood = hood - flat(q)(0)
        # screws into the floor's posts
        for k, (x, z) in enumerate(SIDE_SCREWS):
            place, out = np.array([x, s * half_width(x), z]), side_out(s)
            hood = hood - at(place, out) * rules.screw_hole("M3", 8, "button", 1.0)
            floor = floor - at(place - out * 2.9, out) * rules.insert_pocket("M3")
            parts.screw(f"side_{side}_{k}", place, out)
        x, z = BACK_SCREW
        place, out = np.array([x, s * half_width(x), z]) - side_out(s) * STEP, side_out(s)
        back = back - at(place, out) * rules.screw_hole("M3", 8, "button", 0.8)
        floor = floor - at(place - out * 2.7, out) * rules.insert_pocket("M3")
        parts.screw(f"back_{side}", place, out, sunk=0.8)
        # flat boss the antenna turns on
        wall = half_width(-74.5) - STEP
        back = back - disc("side", (-74.5, 194.6), 7, lo, hi)
        boss = ring("side", (-74.5, wall - 2.4, 194.6), [(7, 0), (12.4, 0), (12.4, 4.1), (7, 4.1)])
        back = fuse(back, boss if s > 0 else D["mirror_y"](boss))
        hood = cap(parts, hood, side, s)
        antenna(parts, side, s, wall + 2.3)
    parts.put("head_hood", hood, WHITE)
    parts.put("head_cowl", back, WHITE)
    parts.put("head_tray", floor, BLACK)


def cap(parts, hood, side, s):
    """The black corner cap, 2.3 mm thick, over a solid ledge. Off comes the cap, and the eye's USB socket is right under it."""
    out = np.array([0, s, 1]) / math.sqrt(2)
    y, z = cap_place(s, 0)[1:]
    long, wide = np.array([s, -1]) * 10.2 / math.sqrt(2), np.array([s, 1]) * 9 / math.sqrt(2)
    corners = [np.array([y, z]) + a * long + b * wide for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
    pad = Region("front", [tuple(p) for p in corners], 55, 109)
    hood = fuse(hood, HELM.skin(pad, -3.6, -2.5, 1.5)) - HELM.skin(pad, -1.2, 5)
    cover = HELM.skin(pad, -1.1, 1.2, -0.3)
    for k, x in enumerate(CAP_SCREWS):
        place = cap_place(s, x)
        top = place + out * (np.dot(np.array([0, s * (72 + WIDE), TOP]) - place, out))  # on the corner's own surface
        hood = fuse(hood, (at(top - out * 3, out) * Pos(0, 0, -2.6) * Cylinder(4.1, 5.2)) & HELM(-1.3)) - at(top - out * 1.2, out) * rules.insert_pocket("M3")
        cover = cover - at(top + out * 1.2, out) * rules.screw_hole("M3", 6, "button", 0.9)
        parts.screw(f"cap_{side}_{k}", top + out * 1.2, out, long=6, sunk=0.9)
    # room for a USB-C plug, 14.8 x 8.4
    socket = np.array([EYE[0] - 8.1, s * EYE[1], EYE[2]])
    hood = hood - at(socket, out, (1, 0, 0)) * Pos(0, 0, 40) * Box(14.8, 8.4, 30)
    parts.put(f"head_pad_{side}", cover, BLACK)
    return hood


def antenna(parts, side, s, y):
    lean = np.array([-T15 / math.hypot(1, T15), 0, 1 / math.hypot(1, T15)])
    middle = np.array([-74.5, s * (y + 4.75), 194.6])
    point = lambda t: tuple(middle + lean * t)  # noqa: E731
    shape = [(0, 0), (11, 0), (11, 7.5), (9, 9.5), (0, 9.5)]
    hub = ring("side", (-74.5, y, 194.6), shape)
    hub = fuse(hub if s > 0 else D["mirror_y"](hub), D["rod"](point(3), point(24), 4.2))
    parts.put(f"antenna_{side}_base", hub, BLACK, body=f"{side}_antenna")
    parts.put(f"antenna_{side}_rod", fuse(D["rod"](point(24.4), point(46), 2.6), D["rod"](point(46), point(138), 1.5)), BLACK, body=f"{side}_antenna")


def tray():
    """The black floor with its chin, lips that reach into the white parts, and posts for the screws."""
    low = lambda x0, x1, z: box(x0, x1, -300, 300, 100, z)  # noqa: E731
    up = box(-300, 300, -300, 300, 177, 300)
    floor = fuse(
        HELM.layer(-2.4, 0) & low(ROOF, 300, SPLIT - 0.8), HELM.layer(-STEP - 2.2, -STEP) & low(-300, ROOF + 3, SPLIT - 0.8), HELM.layer(-STEP - 2.8, -2) & low(ROOF - 4, ROOF + 3, SPLIT - 0.8),
        HELM.layer(-5, -3) & low(ROOF + 9, 94, SPLIT + 4) & up, HELM.layer(-5, -2.2) & low(ROOF + 9, 94, 181) & up,
        HELM.layer(-STEP - 4.6, -STEP - 2.8) & low(-46, ROOF - 1, SPLIT + 4) & up, HELM.layer(-STEP - 4.6, -STEP - 2) & low(-46, ROOF - 1, 181) & up,
        (HELM(0) - Pos(-6, 0, 0) * HELM(-1)) & low(94, 300, SPLIT - 0.8),
    )  # fmt: skip
    for s in (1, -1):
        for x, z, depth in [(x, z, 2.9) for x, z in SIDE_SCREWS] + [(*BACK_SCREW, STEP + 2.7)]:
            place, out = np.array([x, s * half_width(x), z]), side_out(s)
            post = at(place - out * depth, out) * Pos(0, 0, -3.8) * Box(9, 9.4, 7.6)
            foot = at(place - out * depth, out) * Pos(0, -9, -3.8) * Box(9, 10, 7.6)  # down to the lip
            floor = fuse(floor, (fuse(post, foot)) & HELM(-depth))
    for x, y in FEET:
        floor = fuse(floor, Pos(x, y, 176.4) * Cylinder(5, 12) & HELM(0)) - Pos(x, y, 0) * at((0, 0, 170), -Z) * rules.screw_hole("M3", 20, "socket", 9)
    return floor - disc("top", (0, 0), 50, 150, 178)


# ---------------------------------------------------------------- the carrier behind every face
FACE_SCREWS = [(s * y, z) for s in (1, -1) for y, z in ((39.5, 188), (40, 231.3))]  # middle: y, z
EDGE_SCREWS = [(s * 82.5, 189.5) for s in (1, -1)]
CLIPS = (56, 180, 315)  # where a screw and washer hold an eye's edge: degrees from its own x axis


def carrier(parts):
    """Holds both eyes, the depth camera, the camera, the bumper sensor and the lamp, and hides the boards.
    It prints face down without supports, because its whole front is flat."""
    plate = prism("front", [(-86, 183.3), (86, 183.3), (86, 214.5), (68, 233.8), (-68, 233.8), (-86, 214.5)], CARRIER - 2.4, CARRIER)
    add, cut = [plate], []
    front = lambda c, r, x0, x1: disc("front", c, r, x0, x1)  # noqa: E731
    spin = math.radians(45)
    for side, s in SIDES:
        c = s * EYE[1], EYE[2]
        add.append(front(c, 20.6, 96, CARRIER))
        cut.append(front(c, 18.45, 80, 120))
        down = np.array([0, -s * math.sin(spin), -math.cos(spin)])
        across = np.cross(down, X)
        for angle in CLIPS:
            way = across * math.cos(math.radians(angle)) + down * math.sin(math.radians(angle))
            spot = (c[0] + way[1] * 20.9, c[1] + way[2] * 20.9)
            add.append(front(spot, 3.2, 96, CARRIER))
            cut.append(front(spot, rules.PILOT["M3"] / 2, 90, CARRIER - 0.6))
        for way, wide, deep in ((-down, 15, 99.4), (down, 17, 98.5)):  # the USB plug and the wires
            cut.append(at((0, c[0], c[1]), way, (1, 0, 0)) * Pos(0, 90, 24) * Box(wide, 2 * (deep - 90), 16))
    # black box round the depth camera's lenses, open only where they look
    x, _, z = DEPTH
    add.append(box(95.2, CARRIER, -36, 36, z - 8.6, z + 8.6))
    for y, ahead, r in LENSES:
        cut += [front((y, z), 4.2, 90, 97.2), funnel((x + ahead, y, z), (r, r), SEES, x + ahead, 110)]
    cut.append(funnel((94, -0.3, z), (2.1, 2.3), SEES, 95, 110))  # the projector's place is a guess: check it on the real one
    cut.append(funnel((96.2, 0, z), (27, 2.75), SEES, 98.5, 110))  # in front of them one calm slot
    parts.put("depth_foam", box(92.2, 95.1, -34, 34, z - 9, z + 9) - [box(90, 96, y - 4.3, y + 4.3, z - 4.3, z + 4.3) for y, _, _ in LENSES] - box(90, 96, -2.6, 2.0, z - 2.5, z + 2.5), "#101113", "rubber")
    # camera: a window for its lens and chips; four flat M2 screws with nuts
    cut += [box(90, 101.0, -12.8, 12.8, 186, 211.4), box(90, 120, -6.6, 6.6, 192.4, 210.9)]
    cut += [at((CARRIER, sy, sz), X) * rules.screw_hole("M2", 6, "flat") for sy in (10.5, -10.5) for sz in (198.4, 210.9)]
    # bumper sensor: a small open hole; two flat M2 screws with nuts
    bx, by, bz = BUMPER
    cut += [box(90, 101.4, by - 11.8, by + 11.8, bz - 6.8, bz + 6.8), funnel((bx + 1.8, by, bz), (3.2, 1.5), (47, 47), 101, 110)]
    cut += [at((CARRIER, by + s * 8.93, bz + 3.85), X) * rules.screw_hole("M2", 6, "flat") for s in (1, -1)]
    # lamp: a closed sleeve, so no light gets inside the head
    _, ly, lz = LAMP
    add.append(front((ly, lz), 11.8, 92.5, CARRIER))
    # screws from the front, the depth camera's two posts, and the feet
    for y, z in FACE_SCREWS + EDGE_SCREWS:
        add.append(front((y, z), 3.7, 96, CARRIER))
        cut.append(at((CARRIER, y, z), X) * rules.insert_pocket("M3"))
    for s in (1, -1):
        add.append(front((s * 43.5, 232), 4.0, 89.1, CARRIER))
        cut.append(at((89.1, s * 43.5, 232), -X) * rules.insert_pocket("M3", 6.5))
    for x, y in FEET:
        add.append(Pos(x, y, 187.1) * Cylinder(4.0, 7.6) + box(x, CARRIER, y - 4, y + 4, 183.3, 190.9))
        cut.append(at((x, y, 183.3), -Z) * rules.insert_pocket("M3"))
    solid = fuse(*add) - cut - [front((ly, lz), 10.2, 80, 120)]
    parts.put("face_carrier", solid & HELM(-3) & box(80, 120, -200, 200, 183.3, 300), BLACK)
    # the small cone that guards the camera's lens
    cx, cy, cz = CAMERA
    guard = ring("front", (0, cy, cz), [(4.8, 103.1), (10.4, 103.1), (10.4, 104.0), (8.8, 104.0), (8.8, 109.2), (7.4, 110.6), (6.2, 110.6), (4.8, 109.4)])
    parts.put("camera_ring", guard, BLACK, "matte")


# ---------------------------------------------------------------- the faces
GAP = 1.0  # between an eye ring and the middle cover
DEPTH_HALF = lambda x: (25 + 2.75 + (x - 96.2) * math.tan(math.radians(37.5)), 2.75 + (x - 96.2) * math.tan(math.radians(25)))  # noqa: E731


def skin(thick=1.8):
    """The plate every face starts from. It rests on the chin and sits behind the hood's frame."""
    return prism("front", OPENING, SKIN, SKIN + thick, 2.1) & HELM(-2.9) & box(0, 200, -200, 200, SPLIT - 0.6, 300)


def eye_holes(r, x0=90, x1=130):
    return [disc("front", (s * EYE[1], EYE[2]), r, x0, x1) for s in (1, -1)]


def eye_ring(s, outer, front, inner=17.2, land=1.8, base=SKIN):
    """A strong round rim: 45 degrees outside, so the depth camera sees past it, and flared inside."""
    mouth = outer - (front - 105.2) - land
    return ring("front", (0, s * EYE[1], EYE[2]), [(inner, base), (outer, base), (outer, 105.2), (outer - (front - 105.2), front), (mouth, front), (inner, 104.2)])


def between_eyes(top, bottom, half, cut, r):
    """The shape between the eyes: a panel whose sides follow both eye rings."""
    return lambda x0, x1, t=0.0: prism("front", cut45(-half, half, bottom, top, cut), x0, x1, t) - [disc("front", (s * EYE[1], EYE[2]), r - t, x0 - 1, x1 + 1) for s in (1, -1)]


def openings(solid, front, r=9.0):
    """Holes for camera, lamp and bumper sensor, and the slot the depth camera looks through."""
    half, tall = DEPTH_HALF(front)
    solid = solid - prism("front", cut45(-half - 0.7, half + 0.7, DEPTH[2] - tall - 0.5, DEPTH[2] + tall + 0.5, 0.6), 90, 130)
    solid = solid - [disc("front", (y, z), r, 90, 130) for y, z in (CAMERA[1:], LAMP[1:], BUMPER[1:])]
    solid = solid - disc("front", LAMP[1:], 10.3, 90, 106.7)  # the reflector's rim stays hidden
    return solid - disc("front", CAMERA[1:], 10.7, 90, 104.2)  # the camera ring's flange


def face_screws(parts, solid, spots, front, sunk=1.0, long=8):
    for y, z in spots:
        solid = solid - at((front, y, z), X) * rules.screw_hole("M3", 12, "button", sunk)
        parts.screw(f"face_{'left' if y > 0 else 'right'}_{round(abs(y))}_{round(z)}", (front, y, z), X, long=long, sunk=sunk)
    return solid


def calm(parts):
    """Closest to today: all white, one quiet cover between the eyes, everything in it on one grid."""
    cover, front = between_eyes(233.8, 183.8, 47, 5, 23.2 + GAP), 106.6
    solid = fuse(skin(), cover(SKIN, front - 1.2), loft_edge(cover, front, 1.2))
    for y, z in (CAMERA[1:], LAMP[1:], BUMPER[1:]):
        solid = fuse(solid, ring("front", (0, y, z), [(5, 104), (11, 104), (11, 107.4), (10.4, 108.0), (5, 108.0)]))
    solid = fuse(solid, eye_ring(1, 23.2, 108.0))
    square = slab("front", [(-EYE[1] + a, EYE[2] + b) for a, b in cut45(-22.6, 22.6, -22.6, 22.6, 9)], SKIN, 106.2, 1.2)
    solid = fuse(solid, square, ring("front", (0, -EYE[1], EYE[2]), [(17.2, 104), (20.4, 104), (20.4, 108.3), (19.8, 108.9), (18.4, 108.9), (17.2, 106)]))
    solid = openings(solid, front) - eye_holes(17.2)
    solid = face_screws(parts, solid, FACE_SCREWS, front)
    solid = face_screws(parts, solid, EDGE_SCREWS, SKIN + 1.8, sunk=0, long=6)
    parts.put("head_face", solid, WHITE)


def loft_edge(shape, front, c):
    """The last c mm of a raised panel, stepped in like a chamfer."""
    steps = 6
    return fuse(*[shape(front - c + k * c / steps - 0.01, front - c + (k + 1) * c / steps, -(k + 0.5) * c / steps) for k in range(steps)])


VISOR = [(-66.5, 231.4), (66.5, 231.4), (85, 212.9), (85, 203), (69, 187), (-69, 187), (-85, 203), (-85, 212.9)]
VISOR_BACK, VISOR_FRONT = 104.0, 107.0


def visor(parts):
    """One glossy black sheet from cheek to cheek, with the eyes in it. Black to us, clear to the depth camera's infrared light."""
    shape = Region("front", VISOR, VISOR_BACK, VISOR_FRONT)
    sheet = shape(-0.3) - eye_holes(17.4)
    sheet = sheet - disc("front", CAMERA[1:], 9.1, 90, 120) - disc("front", LAMP[1:], 9.3, 90, 120) - disc("front", BUMPER[1:], 7, 90, 120)
    parts.put("head_visor", sheet, "#060607", "glass")
    # black foam between the carrier and the sheet: keeps the projector's light away from the two lenses
    foam = Region("front", VISOR, CARRIER, VISOR_BACK)(-1.5) - eye_holes(18.5) - [disc("front", c, 10.6, 90, 120) for c in (CAMERA[1:], LAMP[1:], BUMPER[1:])]
    slot = prism("front", cut45(-35, 35, DEPTH[2] - 7.2, DEPTH[2] + 7.2, 0.5), 90, 120)
    ribs = [box(97, VISOR_BACK, s * 13 - 1.8, s * 13 + 1.2, DEPTH[2] - 9, DEPTH[2] + 9) for s in (1, -1)]
    ribs = [rib & (funnel((94, 0, DEPTH[2]), (40, 2.0), SEES, 96, 110) + box(CARRIER, VISOR_BACK, -40, 40, 200, 240)) for rib in ribs]
    parts.put("visor_foam", fuse(foam - slot, *ribs), "#101113", "rubber")
    front = 108.8
    solid = fuse(skin(), Region("front", OPENING, SKIN, front - 1)(-0.5), loft_edge(lambda a, b, t: Region("front", OPENING, a, b)(t - 0.5), front, 1.0)) & box(0, 200, -200, 200, SPLIT - 0.6, 300) & HELM(-2.9)
    solid = solid - Region("front", VISOR, 90, VISOR_FRONT + 0.05)(0) - Region("front", VISOR, 90, 130)(-1.6)
    solid = face_screws(parts, solid, EDGE_SCREWS, front, sunk=3.0)
    parts.put("head_face", solid, WHITE)


ROOT = 107.4  # front of the bill where it runs up between the eyes


def bill_outline(x0, x1, t=0.0):
    """Front view of the bill's root: it runs from the brow down between the eyes, along their rings."""
    return prism("front", [(-46, 183), (46, 183), (46, 189), (38, 197), (38, 224), (34, 228), (34, 240), (-34, 240), (-34, 228), (-38, 224), (-38, 197), (-46, 189)], x0, x1, t) - [disc("front", (s * EYE[1], EYE[2]), 23.4 + GAP - t, x0 - 1, x1 + 1) for s in (1, -1)]


def duck(parts):
    """A dark bill that runs down between the eyes and sticks out below them. The sensors disappear in its root."""
    plate = fuse(skin(), *[eye_ring(s, 23.4, 108.6, land=2.0) for s in (1, -1)]) - eye_holes(17.2) - bill_outline(90, 130, 0.3)
    for side, s in SIDES:
        cheek = plate & box(0, 200, *sorted((0, s * 200)), 0, 300)
        cheek = face_screws(parts, cheek, [q for q in FACE_SCREWS if q[1] > 200 and q[0] * s > 0] + [q for q in EDGE_SCREWS if q[0] * s > 0], SKIN + 1.8, sunk=0, long=6)
        parts.put(f"head_cheek_{side}", cheek, WHITE)

    inside = Region("front", OPENING, 80, 145)(-0.4)
    root = fuse(bill_outline(SKIN, ROOT - 1.2) & inside, loft_edge(bill_outline, ROOT, 1.2) & inside, bill_outline(SKIN, SKIN + 1.8) & skin())
    side = [(SKIN, 191), (ROOT, 191), (112.5, 187.6), (121, 183.4), (130, 180.6), (132, 178.6), (130.2, 175.6), (119, 173.6), (110.4, 182.4), (SKIN, 182.4)]
    top = [(100, -40), (112, -39), (124, -41), (132, -30), (132, 30), (124, 41), (112, 39), (100, 40)]
    beak = prism("side", side, -60, 60) & prism("top", top, 160, 200)
    solid = fuse(root, beak)
    half, tall = DEPTH_HALF(ROOT)
    solid = solid - prism("front", cut45(-half - 0.7, half + 0.7, DEPTH[2] - tall - 0.5, DEPTH[2] + tall + 0.5, 0.6), 90, 130)
    solid = solid - disc("front", LAMP[1:], 9.2, 90, 130) - disc("front", LAMP[1:], 10.3, 90, 106.7)
    solid = solid - disc("front", CAMERA[1:], 9.0, 90, 130) - disc("front", CAMERA[1:], 10.7, 90, 104.2)
    solid = solid - funnel((BUMPER[0] + 1.8, *BUMPER[1:]), (3.2, 1.5), (47, 47), 101, 120)
    solid = face_screws(parts, solid, [q for q in FACE_SCREWS if q[1] < 200], ROOT, sunk=2.0)
    parts.put("head_bill", solid, BLACK, "matte")


def chamfer_all(solid, c):
    from build123d import chamfer

    try:
        return chamfer([e for e in solid.edges() if e.center().X > ROOT + 2], c)
    except Exception as why:
        print("   bill edges stay sharp:", why)
        return solid


FACES = {"calm": calm, "visor": visor, "duck": duck}


# ---------------------------------------------------------------- build and save
def build(name):
    parts = Parts()
    shell(parts)
    carrier(parts)
    FACES[name](parts)
    return parts


def save(name, parts):
    from kit import triangles

    pieces = {n: dict(v=v, f=f, color=c, finish=fin, body=b) for n, (s, c, fin, b) in parts.items() for v, f in [triangles(s)]}
    for id, part, place, x, y in layout():
        turn = turn_for(x, y)
        from core import turned

        way = turned(turn)
        for body in part.bodies():
            v, f = triangles(body.solid)
            pieces[f"{id}.{body.name}"] = dict(v=v @ way.T + np.array(place), f=f, color=body.color, finish=body.finish, body="head", bought=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pickle.dump(pieces, open(OUT / f"{name}.pkl", "wb"))


if __name__ == "__main__":
    import time

    for name in [a for a in sys.argv[1:] if not a.startswith("-")] or FACES:
        t = time.time()
        parts = build(name)
        save(name, parts)
        print(f"{name}: {len(parts)} parts, {time.time() - t:.0f} s", flush=True)
