# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""Three faces to choose from, on one new head that takes the better electronics. All in mm.

    uv run faces.py                build all three into _out/faces/
    uv run faces.py duck           only this one: calm, visor or duck
    uv run faces.py --no-bumper    without the small bumper sensor and its hole
    uv run check_faces.py          then check them

The three share everything but the face: hood, back, floor, corner caps, and one black carrier that holds
the eyes, both cameras, the bumper sensor and the headlamp. A face is a flat-backed skin on the front of
that carrier, held by screws from the front, so faces can be swapped. design.py still has today's head.
"""

import math
import pickle
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "_out" / "faces"
sys.path.insert(0, str(HERE.parents[1] / "model"))
import design_rules as rules  # noqa: E402
from core import Body, Part, Shape, turn_for, turned  # noqa: E402
from parts import head as bought  # noqa: E402
from parts.printed import _design  # noqa: E402

from build123d import Box, Cone, Cylinder, Plane, Polyline, Pos, Rectangle, RegularPolygon, extrude, loft, make_face  # noqa: E402

D = _design()  # design.py's own functions, without its robot
Hull, Region, T15 = D["Hull"], D["Region"], D["T15"]
box, prism, disc, ring, slab, fuse, cut45, slots, loop, rod, mirror_y = (D[n] for n in "box prism disc ring slab fuse cut45 slots loop rod mirror_y".split())
WHITE, BLACK, STEEL, FOAM = D["WHITE"], D["BLACK"], "#8e9195", "#101113"
X, Y, Z = np.eye(3)
SIDES = (("left", 1), ("right", -1))
WITH_BUMPER = "--no-bumper" not in sys.argv

# ---------------------------------------------------------------- the head's outside
UP, FRONT, REAR = 4, 5, 10  # grown against today's head: roof, brow and chin, back
ROOF, SPLIT, STEP = 6, 183, 2.2  # x where the roof breaks, height of the floor's edge, how far back and floor sit in
TOP, NOSE, TAIL = 240 + UP, 118 + FRONT, -106 - REAR
SLOPE = 29.5 / (NOSE + 72 + REAR)  # how fast the sides come together toward the back

HELM = Hull(
    side=[(NOSE, 226 + UP), (NOSE - 12, TOP - 1), (ROOF, TOP), (TAIL + 12, TOP - (ROOF - TAIL - 12) * T15), (TAIL, 200 + UP * 0.6), (TAIL, 196.4),
          (TAIL + 20, 170 + 24 * T15), (-62 - REAR, 170), (NOSE - 56 * T15, 170)],
    top=[(NOSE, -80), (NOSE - 18, -98), (-90 - REAR, -68.5), (TAIL, -52), (TAIL, 52), (-90 - REAR, 68.5), (NOSE - 18, 98), (NOSE, 80)],
    front=[(98, 214 + UP), (72, TOP), (-72, TOP), (-98, 214 + UP), (-98, 190), (-78, 170), (78, 170), (98, 190)],
    bevel=2.4, mid=(0, 0, 205), extra=[((-0.15, s, -1), (-62 - REAR, s * 62, 170)) for s in (1, -1)],
)  # fmt: skip
OPENING = [(-89, 150), (89, 150), (89, 211.5 + UP), (68.5, 232 + UP), (-68.5, 232 + UP), (-89, 211.5 + UP)]


def half_width(x):
    return 98 - (NOSE - 18 - x) * SLOPE


def floor_line(z):
    """How far forward the floor is at this height when the robot lies on its brow and chin. No rim may reach it."""
    return NOSE - (226 + UP - z) * T15


# ---------------------------------------------------------------- where the bought parts sit
EYE = (102.2, 58, 208.5)  # middle of the left eye's glass
DEPTH = (88.5, 0, 220.5)  # front of the depth camera's metal base
CAMERA = (101.0, 0, 199.0)  # front of the camera's board, on the lens axis
LAMP = (94.7, -25, 199.0)  # front of the headlamp's star; its reflector ends 12 further
BUMPER = (99.5, 25, 199.0)  # front of the bumper sensor's board; the sensor itself ends 1.8 further
CARRIER, SKIN = 103.0, 103.2  # flat front of the carrier, back of every face
LENS_FRONT = DEPTH[0] + 7.2
LENSES = (-25, 25)  # the depth camera's, across
SEES = 75, 50  # degrees, depth camera
SPIN = math.radians(50)  # the eyes' USB sockets point at the middle of the corner caps


def eye_axes(s):
    """Where an eye's own x and y axes point: its USB socket goes up and out."""
    down = np.array([0, -s * math.sin(SPIN), -math.cos(SPIN)])
    return np.cross(down, X), down


def block(id, name, size, grams, color):
    return Part(id, name, "bought", "electronics", "", lambda: [Body("box", Box(*size), color)], Shape("placeholder"), grams)


def heat_plate():
    """2 mm aluminum behind the depth camera, with a bent tab the headlamp's star is screwed to."""
    y, z = LAMP[1], LAMP[2]
    x = DEPTH[0] - 5
    plate = box(x, x + 2, -47.5, 47.5, DEPTH[2] - 16, DEPTH[2] + 16)
    neck = box(x, x + 2, y - 8, y + 8, DEPTH[2] - 18.6, DEPTH[2] - 16) + box(x, LAMP[0] - 1.5, y - 8, y + 8, DEPTH[2] - 18.6, DEPTH[2] - 16.6)
    tab = box(LAMP[0] - 3.5, LAMP[0] - 1.5, y - 8, y + 8, z - 11, DEPTH[2] - 16.6)
    return Part("heat_plate", "Heat plate", "printed", "electronics", "Spreads the heat of the depth camera and the headlamp.",
                lambda: [Body("plate", fuse(plate, neck, tab), "#aab0b5", "metal")], Shape("estimated"), 18)  # fmt: skip


def layout():
    """Everything bought in the head, placed as in the fit study: id, part, place, and where its own x and y axes point."""
    found = []
    for side, s in SIDES:
        found.append((f"{side}_eye", bought.amoled_eye(), (EYE[0], s * EYE[1], EYE[2]), *eye_axes(s)))
        found.append((f"{side}_antenna_servo", block("xl330", "Antenna servo", (34, 26, 20), 18, "#3b3f46"), (-66, s * 51.5, 195.6), X, Y))
    if WITH_BUMPER:
        found.append(("bumper_sensor", bought.bumper_sensor(), BUMPER, Z, -Y))
    c, d = math.cos(math.radians(15)), math.sin(math.radians(15))
    speaker = np.array([-80.6, 0, TOP - (ROOF + 80.6) * T15]) - np.array([-d, 0, c]) * 6.2
    return found + [
        ("depth_camera", bought.depth_camera(), DEPTH, Y, Z),
        ("heat_plate", heat_plate(), (0, 0, 0), X, Y),
        ("camera", bought.wide_camera(), CAMERA, -Y, -Z),
        ("headlamp", bought.headlamp(), LAMP, Y, Z),
        ("computer", bought.raspberry_pi_5(), (37, -52, 205.5), -X, -Z),
        ("ears_board", bought.ears_board(), (46, 49.8, 207.5), -X, Z),
        ("microphone_ring", bought.microphone_ring(), (43.8, 0, 238.2), Y, X),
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


def round_(yz, r, x0=90.0, x1=130.0):
    return disc("front", yz, r, x0, x1)


def eye_holes(r, x0=90.0, x1=130.0):
    return [round_((s * EYE[1], EYE[2]), r, x0, x1) for s in (1, -1)]


def button(long, size="M3"):
    """A button head screw, its head's underside at z = 0."""
    d, head = rules.THREAD[size], rules.BUTTON[size]
    dome = Pos(0, 0, head.h / 2) * Cone(head.d / 2, head.d / 2 * 0.62, head.h)
    return fuse(dome, Pos(0, 0, -long / 2) * Cylinder(d / 2, long)) - Pos(0, 0, head.h - 1.0) * extrude(RegularPolygon(head.key / 2, 6, major_radius=False), 2)


def funnel(place, half, angles, x0, x1, room=0.5):
    """What a lens needs in front of it, from x0 to x1: a widening rectangular hole. half: of the lens itself, across and up."""
    x, y, z = place
    a, b = (math.tan(math.radians(v / 2)) for v in angles)
    faces = [Plane((q, y, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * Rectangle(2 * (half[0] + room + (q - x) * a), 2 * (half[1] + room + (q - x) * b)) for q in (x0, x1)]
    return loft(faces)


def stepped(shape, front, c, steps=6):
    """The last c mm of a raised panel, stepping in like a chamfer. shape(x0, x1, grown by)."""
    return fuse(*[shape(front - c + k * c / steps - 0.01, front - c + (k + 1) * c / steps, -(k + 0.5) * c / steps) for k in range(steps)])


class Parts(dict):
    """Name -> (solid, color, finish, moving body)."""

    def put(self, name, shape, color, finish="plastic", body="head"):
        solids = sorted(shape.solids(), key=lambda s: -s.volume)
        if len(solids) > 1:
            print(f"   {name}: {len(solids)} pieces, dropping {[round(s.volume, 1) for s in solids[1:6]]} mm3")
        assert solids[0].is_valid, name
        self[name] = solids[0], color, finish, body

    def screw(self, name, place, out, long=8, sunk=1.0):
        """A button head M3 screw whose head sits `sunk` below the point `place` on the surface."""
        out = np.array(out, float) / np.linalg.norm(out)
        self.put(f"screw_{name}", at(np.array(place) - out * sunk, out) * button(long), STEEL, "metal")


# ---------------------------------------------------------------- the shell all three share
ROOF_SCREWS = [(10.5, s * 34) for s in (1, -1)]  # hood to back
SIDE_SCREWS = [(93, 195), (22, 195)]  # hood to floor: x, z
BACK_SCREW = (-21, 195)  # back to floor
MIC_SPOTS = [(43.8 + a, b) for a in (22, -22) for b in (22, -22)]
CAP_SCREWS = (63, 82)
FEET = [(97, s * 73) for s in (1, -1)]  # the carrier stands on these
NECK_OPENING = (51, 59)  # the hole in the floor, front to back and side to side, each way from the middle


def side_out(s):
    """Straight out of the head's side."""
    return np.array([-SLOPE, s, 0]) / math.hypot(SLOPE, 1)


def shell(parts):
    far = box(-300, 300, -300, 300, SPLIT, 400)
    opening = Region("front", OPENING, 80, 145)
    # hood: 2.6 mm walls, and a frame round the face that reaches back to it
    hood = HELM.layer(-2.6, 0) - opening(0)
    hood = fuse(hood, (opening(2.4) - opening(0)) & HELM(-2.5) & box(SKIN + 2.0, 145, -200, 200, 100, 300)) & far & box(ROOF, 300, -300, 300, 0, 400)
    # back: sits one step in, with a lip under the hood
    back = fuse(HELM.layer(-STEP - 2.4, -STEP) & box(-300, ROOF - 0.4, -300, 300, SPLIT - 0.5, 400), HELM.layer(-STEP - 2.4, -STEP - 0.7) & far & box(-300, ROOF + 8, -300, 300, 0, 400))

    # roof: one panel line, seven small holes over each microphone, two screws into the back
    hood = hood - loop(HELM, Region("top", cut45(15, 98, -47, 47, 13), 200, 300))
    for x, y in MIC_SPOTS:
        for i, j in [(0, 0)] + [(3.2 * math.cos(k * math.pi / 3), 3.2 * math.sin(k * math.pi / 3)) for k in range(6)]:
            hood = hood - disc("top", (x + i, y + j), 0.9, 230, 260)
    for x, y in ROOF_SCREWS:
        back = fuse(back, Pos(x, y, TOP - 6.9) * Cylinder(4.2, 7.6) & HELM(-STEP - 0.7)) - at((x, y, TOP - 2.9), Z) * rules.insert_pocket("M3")
        hood = hood - at((x, y, TOP), Z) * rules.screw_hole("M3", 6, "button", 1.0)
        parts.screw(f"roof_{'left' if y > 0 else 'right'}", (x, y, TOP), Z)
    for q in slots(7, -26, -101, -61):  # the speaker's slots, in the slope of the back
        back = back - Region("top", [(b, a) for a, b in q], 195, 300)(0)

    floor = tray()
    for side, s in SIDES:
        lo, hi = sorted((s * 40, s * 125))
        out = side_out(s)
        # side vents, straight in front of the computer's fan
        hood = hood - HELM.skin(Region("side", cut45(32, 84, 190, 216.5, 6), lo, hi), -0.9, 5)
        for q in slots(6, 38, 194.5, 212, 3.4, 6.8):
            hood = hood - Region("side", q, lo, hi)(0)
        for k, (x, z) in enumerate(SIDE_SCREWS):
            place = np.array([x, s * half_width(x), z])
            hood = hood - at(place, out) * rules.screw_hole("M3", 8, "button", 1.0)
            floor = floor - at(place - out * 2.9, out) * rules.insert_pocket("M3")
            parts.screw(f"side_{side}_{k}", place, out)
        x, z = BACK_SCREW
        place = np.array([x, s * half_width(x), z]) - out * STEP
        back = back - at(place, out) * rules.screw_hole("M3", 8, "button", 0.8)
        floor = floor - at(place - out * 2.7, out) * rules.insert_pocket("M3")
        parts.screw(f"back_{side}", place, out, sunk=0.8)
        # the antenna, and the flat boss it turns on
        wall = half_width(-74.5) - STEP
        boss = ring("side", (-74.5, wall - 2.4, 194.6), [(7, 0), (12.4, 0), (12.4, 4.1), (7, 4.1)])
        back = fuse(back - disc("side", (-74.5, 194.6), 7, lo, hi), boss if s > 0 else mirror_y(boss))
        antenna(parts, side, s, wall + 2.3)
        hood = cap(parts, hood, side, s)
    parts.put("head_hood", hood, WHITE)
    parts.put("head_cowl", back, WHITE)
    parts.put("head_tray", floor, BLACK)


def cap(parts, hood, side, s):
    """The black corner cap: 2.3 mm thick, on a solid ledge, two screws. Under it is the eye's USB socket."""
    out, along = np.array([0, s, 1]) / math.sqrt(2), np.array([0, s, -1]) / math.sqrt(2)
    middle = np.array([0, s * 85.5, 230.5])  # on the 45 degree corner
    pad = Region("front", [tuple((middle + along * a + out * b)[1:]) for a, b in ((10.2, 9), (10.2, -9), (-10.2, -9), (-10.2, 9))], 55, 109)
    hood = fuse(hood, HELM.skin(pad, -3.6, -2.5, 1.5)) - HELM.skin(pad, -1.2, 5)
    cover = HELM.skin(pad, -1.1, 1.2, -0.3)
    for k, x in enumerate(CAP_SCREWS):
        top = np.array([x, s * 85, 231.0])  # on the corner's own surface
        hood = fuse(hood, (at(top - out * 3, out) * Pos(0, 0, -2.6) * Cylinder(4.1, 5.2)) & HELM(-1.3)) - at(top - out * 1.2, out) * rules.insert_pocket("M3")
        cover = cover - at(top + out * 1.2, out) * rules.screw_hole("M3", 6, "button", 0.9)
        parts.screw(f"cap_{side}_{k}", top + out * 1.2, out, long=6, sunk=0.9)
    # room for a USB-C plug, 14.8 x 8.4, on the socket's own line
    socket = np.array([EYE[0] - 8.1, s * EYE[1], EYE[2]])
    hood = hood - at(socket, -eye_axes(s)[1], (1, 0, 0)) * Pos(0, 0, 40) * Box(14.8, 8.4, 30)
    parts.put(f"head_pad_{side}", cover, BLACK)
    return hood


def antenna(parts, side, s, y):
    lean = np.array([-T15, 0, 1]) / math.hypot(1, T15)
    middle = np.array([-74.5, s * (y + 4.75), 194.6])

    def point(t):
        return tuple(middle + lean * t)

    hub = ring("side", (-74.5, y, 194.6), [(0, 0), (11, 0), (11, 7.5), (9, 9.5), (0, 9.5)])
    parts.put(f"antenna_{side}_base", fuse(hub if s > 0 else mirror_y(hub), rod(point(3), point(24), 4.2)), BLACK, body=f"{side}_antenna")
    parts.put(f"antenna_{side}_rod", fuse(rod(point(24.4), point(46), 2.6), rod(point(46), point(138), 1.5)), BLACK, body=f"{side}_antenna")


def tray():
    """The black floor with its chin, lips that reach into the white parts, and posts for the screws."""

    def low(x0, x1, z):
        return box(x0, x1, -300, 300, 100, z)

    up = box(-300, 300, -300, 300, 177, 300)
    floor = fuse(
        HELM.layer(-2.4, 0) & low(ROOF, 300, SPLIT - 0.8), HELM.layer(-STEP - 2.2, -STEP) & low(-300, ROOF + 3, SPLIT - 0.8), HELM.layer(-STEP - 2.8, -2) & low(ROOF - 4, ROOF + 3, SPLIT - 0.8),
        HELM.layer(-5, -3) & low(ROOF + 9, 94, SPLIT + 4) & up, HELM.layer(-5, -2.2) & low(ROOF + 9, 94, 181) & up,
        HELM.layer(-STEP - 4.6, -STEP - 2.8) & low(-46, ROOF - 1, SPLIT + 4) & up, HELM.layer(-STEP - 4.6, -STEP - 2) & low(-46, ROOF - 1, 181) & up,
        (HELM(0) - Pos(-6, 0, 0) * HELM(-1)) & low(94, 300, SPLIT - 0.8),
    )  # fmt: skip
    for s in (1, -1):
        out = side_out(s)
        for x, z, deep in [(x, z, 2.9) for x, z in SIDE_SCREWS] + [(*BACK_SCREW, STEP + 2.7)]:
            flat = at(np.array([x, s * half_width(x), z]) - out * deep, out)
            floor = fuse(floor, fuse(flat * Pos(0, 0, -3.8) * Box(9, 9.4, 7.6), flat * Pos(0, -9, -3.8) * Box(9, 10, 7.6)) & HELM(-deep))
    for x, y in FEET:
        floor = fuse(floor, Pos(x, y, 176.4) * Cylinder(5, 12) & HELM(0)) - at((x, y, 170), -Z) * rules.screw_hole("M3", 20, "socket", 9)
    # an oval hole with a flared edge: the neck stays clear as long as nod and tilt together stay under 55 degrees
    a, b = NECK_OPENING
    turns = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    hole = [prism("top", [((a + g) * math.cos(t), (b + g) * math.sin(t)) for t in turns], z0, z1) for g, z0, z1 in ((0, 150, 178), (0.9, 150, 171.8), (1.8, 150, 171.2), (2.7, 150, 170.6), (3.6, 150, 170.05))]
    return floor - hole


# ---------------------------------------------------------------- the carrier behind every face
LOW_SCREWS = [(s * 39.5, 188) for s in (1, -1)]  # from the front into the carrier: y, z
HIGH_SCREWS = [(s * 40, 231.3) for s in (1, -1)]
EDGE_SCREWS = [(s * 81.5, 189.5) for s in (1, -1)]
CLIPS = (56, 180, 315)  # where a screw and washer hold an eye's edge: degrees from its own x axis


def carrier(parts):
    """Holds both eyes, both cameras, the bumper sensor and the lamp, and hides the boards.
    It prints face down without supports, because its whole front is flat."""
    add = [prism("front", [(-85, 183.3), (85, 183.3), (85, 214.5), (67, 233.8), (-67, 233.8), (-85, 214.5)], CARRIER - 2.4, CARRIER)]
    cut = []
    for s in (1, -1):
        c = s * EYE[1], EYE[2]
        add.append(round_(c, 20.6, 95.7, CARRIER))
        cut.append(round_(c, 18.45, 80, 120))
        across, down = eye_axes(s)
        for angle in CLIPS:
            way = across * math.cos(math.radians(angle)) + down * math.sin(math.radians(angle))
            spot = (c[0] + way[1] * 20.9, c[1] + way[2] * 20.9)
            add.append(round_(spot, 3.2, 95.7, CARRIER))
            cut.append(round_(spot, rules.PILOT["M3"] / 2, 90, CARRIER - 0.6))
        for way, wide, deep in ((-down, 15, 99.2), (down, 17, 98.3)):  # the USB plug and the wires
            cut.append(at((0, *c), way, (1, 0, 0)) * Pos(0, 90, 24) * Box(wide, 2 * (deep - 90), 16))
    # a black box round the depth camera's lenses, with one calm slot in front of them
    z = DEPTH[2]
    add.append(box(94.4, CARRIER, -36, 36, z - 8.8, z + 8.8))
    cut += [round_((y, z), 4.2, 90, 97) for y in LENSES]
    cut.append(box(90, 97, -2.6, 2.0, z - 2.5, z + 2.5))  # the pattern projector. Its place is a guess: check it on the real one
    cut.append(funnel((LENS_FRONT, 0, z), (27.8, 4.2), SEES, LENS_FRONT + 0.3, 110, 0.3) & box(90, 120, -35, 35, z - 7.5, z + 7.5))
    foam = box(DEPTH[0] + 3, 94.3, -34, 34, z - 8.8, z + 8.8) - [box(80, 96, y - 4.4, y + 4.4, z - 4.3, z + 4.3) for y in LENSES] - box(80, 96, -2.6, 2.0, z - 2.5, z + 2.5)
    parts.put("depth_foam", foam, FOAM, "rubber")  # black foam that covers the green board
    # camera: a window for its lens and chips; two flat M2 screws with nuts below, two pegs above
    _, _, cz = CAMERA
    cut += [box(90, CAMERA[0] + 0.15, -12.8, 12.8, 186, cz + 12.8), box(90, 120, -6.6, 6.6, cz - 6.6, cz + 11.9)]
    cut += [at((CARRIER, y, cz - 0.1), X) * rules.screw_hole("M2", 6, "flat") for y in (10.5, -10.5)]
    # bumper sensor: a small open hole; two flat M2 screws with nuts
    if WITH_BUMPER:
        bx, by, bz = BUMPER
        cut += [box(90, bx + 1.9, by - 11.8, by + 11.8, bz - 6.8, bz + 6.8), funnel((bx + 1.8, by, bz), (3.2, 1.6), (47, 47), bx + 1.8, 110)]
        cut += [at((CARRIER, by + s * 8.95, bz + 3.85), X) * rules.screw_hole("M2", 6, "flat") for s in (1, -1)]
        pad = box(bx + 1.2, bx + 1.85, by - 7.5, by + 7.5, bz - 5.8, bz + 5.8) - box(90, 120, by - 3.6, by + 3.6, bz - 1.9, bz + 1.9)
        parts.put("bumper_foam", pad, FOAM, "rubber")  # hides the green board and keeps its own light from leaking back
    # lamp: a closed sleeve, so no light gets inside the head
    add.append(round_(LAMP[1:], 11.9, 95.0, CARRIER))
    # screws from the front, the depth camera's two posts, and the feet
    for y, z in LOW_SCREWS + HIGH_SCREWS + EDGE_SCREWS:
        add.append(round_((y, z), 3.7, 96, CARRIER))
        cut.append(at((CARRIER, y, z), X) * rules.insert_pocket("M3"))
    for s in (1, -1):
        y, z = s * 43.5, DEPTH[2] + 12
        add.append(round_((y, z), 4.0, DEPTH[0] + 0.1, CARRIER))
        cut.append(at((DEPTH[0] + 0.1, y, z), -X) * rules.insert_pocket("M3", 6.5))
    for x, y in FEET:
        add.append(Pos(x, y, 187.1) * Cylinder(4.0, 7.6) + box(x, CARRIER, y - 4, y + 4, 183.3, 190.9))
        cut.append(at((x, y, 183.3), -Z) * rules.insert_pocket("M3"))
    solid = fuse(*add) - cut - round_(LAMP[1:], 10.25, 80, 120)
    solid = fuse(solid, *[round_((y, cz + 12.4), 0.95, CAMERA[0] - 1.3, 102) for y in (10.5, -10.5)])
    parts.put("face_carrier", solid & HELM(-3) & box(80, 120, -200, 200, 183.3, 300), BLACK, "matte")
    # the small cone that guards the camera's lens
    guard = ring("front", (0, *CAMERA[1:]), [(4.8, 103.1), (10.4, 103.1), (10.4, 104.0), (8.8, 104.0), (8.8, 109.4), (7.4, 110.8), (6.2, 110.8), (4.8, 109.6)])
    parts.put("camera_ring", guard, BLACK, "matte")


# ---------------------------------------------------------------- what the faces share
GAP = 1.0  # between an eye ring and whatever is next to it
RING = 23.0  # outside of the eye rings


def skin(thick=1.8):
    """The plate every face starts from. It rests on the chin, and the hood's frame holds its upper edge."""
    return prism("front", OPENING, SKIN, SKIN + thick, 2.1) & HELM(-2.9) & box(0, 200, -200, 200, SPLIT - 0.6, 300)


def eye_ring(s, front=108.3, land=1.9):
    """A strong round rim: sloped outside, so the depth camera sees past it, and flared inside."""
    edge = RING - (front - 104.4) * 0.72
    return ring("front", (0, s * EYE[1], EYE[2]), [(17.2, SKIN), (RING, SKIN), (RING, 104.4), (edge, front), (edge - land, front), (17.2, 104.2)])


def between_eyes(outline, r=RING + GAP):
    """A shape between the eyes whose sides follow both rings: gives shape(x0, x1, grown by)."""
    return lambda x0, x1, t=0.0: prism("front", outline, x0, x1, t) - eye_holes(r - t, x0 - 1, x1 + 1)


def slot(front):
    """The opening the depth camera looks through, for a face this far forward."""
    return funnel((LENS_FRONT, 0, DEPTH[2]), (27.75, 2.75), SEES, SKIN - 0.1, front + 0.1, 0.6)


def lamp_hole():
    return [round_(LAMP[1:], 9.3), round_(LAMP[1:], 10.4, 90, LAMP[0] + 12.2)]  # the reflector's rim stays hidden


def camera_hole():
    return [round_(CAMERA[1:], 9.0), round_(CAMERA[1:], 10.7, 90, 104.2)]


def bumper_hole():
    return [funnel((BUMPER[0] + 1.8, *BUMPER[1:]), (3.2, 1.6), (47, 47), 101, 130)] if WITH_BUMPER else []


def face_screws(parts, solid, spots, front, sunk=1.0, long=8):
    for y, z in spots:
        solid = solid - at((front, y, z), X) * rules.screw_hole("M3", 12, "button", sunk)
        parts.screw(f"face_{'left' if y > 0 else 'right'}_{round(abs(y))}_{round(z)}", (front, y, z), X, long=long, sunk=sunk)
    return solid


# ---------------------------------------------------------------- 1: calm
def calm(parts):
    """Closest to today: all white. One quiet cover between the eyes, and everything in it on one grid."""
    front = 106.6
    cover = between_eyes(cut45(-47, 47, 183.8, 233.8, 5))
    solid = fuse(skin(), cover(SKIN, front - 1.2), stepped(cover, front, 1.2), eye_ring(1))
    rims = (CAMERA[1:], LAMP[1:], BUMPER[1:])
    solid = fuse(solid, *[ring("front", (0, *c), [(5, 104), (11, 104), (11, 107.4), (10.4, 108.0), (5, 108.0)]) for c in rims])
    y, z = -EYE[1], EYE[2]  # his right eye keeps its square plate and longer rim
    solid = fuse(solid, slab("front", [(y + a, z + b) for a, b in cut45(-22.4, 22.4, -22.4, 22.4, 9)], SKIN, 105.8, 1.2))
    solid = fuse(solid, ring("front", (0, y, z), [(17.2, 104), (20.4, 104), (20.4, 107.8), (19.8, 108.6), (18.4, 108.6), (17.2, 106)]))
    solid = solid - slot(front) - [round_(c, 9.0) for c in rims] - lamp_hole() - camera_hole() - eye_holes(17.2)
    if not WITH_BUMPER:  # a blank in the third rim, so the grid stays whole
        solid = fuse(solid, round_(BUMPER[1:], 9.2, SKIN, 105.4))
    solid = face_screws(parts, solid, LOW_SCREWS + HIGH_SCREWS, front)
    solid = face_screws(parts, solid, EDGE_SCREWS, SKIN + 1.8, sunk=0, long=6)
    parts.put("head_face", solid, WHITE)


# ---------------------------------------------------------------- 2: visor
VISOR = [(-66, 231.4), (66, 231.4), (84, 213.4), (84, 203), (68, 187), (-68, 187), (-84, 203), (-84, 213.4)]
SHEET = 104.0, 107.0  # back and front of the black sheet


def visor(parts):
    """One glossy black sheet from cheek to cheek with the eyes in it: black to us, clear to the depth camera's infrared light."""
    sheet = Region("front", VISOR, *SHEET)(-0.3) - eye_holes(17.4) - round_(CAMERA[1:], 9.1) - round_(LAMP[1:], 9.3)
    if WITH_BUMPER:
        sheet = sheet - round_(BUMPER[1:], 7)
    parts.put("head_visor", sheet, "#060607", "glass")
    # black foam between carrier and sheet. It also keeps the projector's light away from the two lenses beside it
    z = DEPTH[2]
    foam = Region("front", VISOR, CARRIER, SHEET[0])(-1.5) - eye_holes(18.5) - [round_(c, 10.6) for c in (CAMERA[1:], LAMP[1:])]
    foam = foam - (round_(BUMPER[1:], 7) if WITH_BUMPER else []) - prism("front", cut45(-36, 36, z - 7.6, z + 7.6, 0.5), 90, 120)
    ribs = [fuse(box(LENS_FRONT + 0.4, CARRIER + 0.1, y - 1.5, y + 1.5, z - 4.3, z + 4.3), box(CARRIER, SHEET[0], y - 1.5, y + 1.5, z - 9, z + 9)) for y in (13.5, -13.5)]
    parts.put("visor_foam", fuse(foam, *ribs), FOAM, "rubber")
    # white frame that holds the sheet against the carrier
    front = 108.8
    frame = between_eyes(OPENING, 0.01)
    solid = fuse(skin(), frame(SKIN, front - 1, -0.5), stepped(lambda a, b, t: frame(a, b, t - 0.5), front, 1.0)) & box(0, 200, -200, 200, SPLIT - 0.6, 300) & HELM(-2.9)
    solid = solid - Region("front", VISOR, 90, SHEET[1] + 0.05)(0) - Region("front", VISOR, 90, 130)(-1.6)
    parts.put("head_face", face_screws(parts, solid, EDGE_SCREWS, front, sunk=3.0), WHITE)


# ---------------------------------------------------------------- 3: duck
MASK = 107.4  # front of the black mask
NOSTRILS = [np.array([floor_line(177.5), s * 14, 177.5]) for s in (1, -1)]  # where the bill's two screws go into the chin
# The bill's flat-sided cross-sections, from inside the chin to the tip:
# x, then half width and height of the crest, the shoulder, the edge (its upper and lower corner) and the belly
BILL = [
    (100, (9, 193.5), (22, 190.5), (30, 184.0), (30, 178.0), (25, 173.2)),
    (112, (9, 188.6), (23, 186.4), (32, 181.6), (32, 177.4), (27, 173.4)),
    (121, (9, 184.2), (25, 182.6), (36, 179.2), (36, 176.4), (31, 173.8)),
    (131, (8, 180.6), (27, 179.8), (39, 177.8), (39, 175.6), (34, 174.2)),
    (136.5, (8, 178.4), (23, 178.0), (32, 177.0), (32, 175.4), (28, 174.4)),
    (139, (6, 176.6), (15, 176.4), (20, 176.0), (20, 175.4), (17, 174.8)),
]


def bill_shape(inset=0.0):
    """The outside of the bill, or the same shape with walls this thick taken off."""
    rows = []
    for x, *points in BILL:
        middle = (points[0][1] + points[4][1]) / 2
        half = [(max(y - inset, 1), middle + math.copysign(max(abs(z - middle) - inset, 0.4), z - middle)) for y, z in points]
        outline = half + [(-y, z) for y, z in half[::-1]]
        rows.append(Plane((x - inset, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * make_face(Polyline(*outline, close=True)))
    return loft(rows, ruled=True)


def duck(parts):
    """A bill below a dark mask that runs from the brow down between the eyes. The sensors disappear in the mask."""
    outline = between_eyes([(-44, 189), (44, 189), (38, 197), (38, 224), (34, 228), (34, 240), (-34, 240), (-34, 228), (-38, 224), (-38, 197)])

    def behind_chin(t):  # everything behind the chin's front, moved forward by t
        return at((NOSE, 0, 226 + UP), (1, 0, -T15)) * Pos(0, 0, t - 100) * Box(300, 300, 200)

    outside = bill_shape()
    # white: plate, rings, and a shelf that carries the bill's line back to the face
    shelf = outside & behind_chin(-0.15) & box(SKIN, 130, -60, 60, SPLIT - 0.6, 189)
    plate = fuse(skin(), eye_ring(1), eye_ring(-1)) - eye_holes(17.2) - outline(90, 130, 0.3)
    plate = plate - [round_(q, 5.5, SKIN + 1.8) for q in LOW_SCREWS] - [round_(q, 1.7) for q in LOW_SCREWS]
    parts.put("head_face", face_screws(parts, plate, HIGH_SCREWS + EDGE_SCREWS, SKIN + 1.8, sunk=0, long=6), WHITE)

    # black: the mask, with two ears that are screwed down over the white plate
    inside = Region("front", OPENING, 80, 145)(-0.4)
    mask = fuse(outline(SKIN, MASK - 1.2) & inside, stepped(outline, MASK, 1.2) & inside, outline(SKIN, SKIN + 1.8) & skin(), *[round_(q, 5.2, SKIN + 1.9, MASK) for q in LOW_SCREWS], shelf & box(SKIN + 1.9, 130, -60, 60, 0, 300))
    mask = mask - eye_holes(RING + GAP) - slot(MASK) - lamp_hole() - camera_hole() - bumper_hole()
    parts.put("head_mask", face_screws(parts, mask, LOW_SCREWS, MASK, sunk=1.4), BLACK, "satin")

    # white: the upper bill. Hollow, flat at the back where it lies on the chin, its two screws deep in the nostrils
    bill = outside - behind_chin(0)
    hollow = bill_shape(2.8) & box(100, 131, -60, 60, 160, 200)
    up = np.array([math.cos(math.radians(35)), 0, math.sin(math.radians(35))])
    hollow = hollow - [at(spot, up) * Cylinder(5.4, 60) for spot in NOSTRILS]
    bill, chin = bill - hollow, parts["head_tray"][0]
    for side, spot in zip(("left", "right"), NOSTRILS):
        seat = spot + up * 4
        bill = bill - at(seat + up * 20, up) * rules.screw_hole("M3", 40, "socket", 20)
        chin = chin - at(spot, up) * rules.insert_pocket("M3")
        screw = Pos(0, 0, 1.5) * Cylinder(2.75, 3) + Pos(0, 0, -5) * Cylinder(1.5, 10) - Pos(0, 0, 2) * extrude(RegularPolygon(1.25, 6, major_radius=False), 2)
        parts.put(f"screw_bill_{side}", at(seat, up) * screw, STEEL, "metal")
    # white: the lower bill, a little wider, so a light line runs round the dark one
    low = prism("top", [(100, -26), (112, -30), (121, -35), (130.5, -39.5), (137.5, -33), (141, -21), (141, 21), (137.5, 33), (130.5, 39.5), (121, 35), (112, 30), (100, 26)], 169.4, 173.6) - behind_chin(0.05)
    parts.put("head_bill_low", low, WHITE)
    parts.put("head_tray", chin, BLACK)
    parts.put("head_bill", bill, BLACK, "satin")


FACES = {"calm": calm, "visor": visor, "duck": duck}


# ---------------------------------------------------------------- build and save
def build(name):
    parts = Parts()
    shell(parts)
    carrier(parts)
    FACES[name](parts)
    return parts


def pieces(parts):
    """Triangles of everything in and on the head: name -> what it looks like and which body it moves with."""
    from shapes import build as built
    from shapes import mesh_of

    found = {}
    for name, (solid, color, finish, body) in parts.items():
        mesh = mesh_of(name, solid)
        found[name] = dict(v=mesh.corners, f=mesh.sides, color=color, finish=finish, body=body, grams=weight(solid), bought=False)
    for id, part, place, x, y in layout():
        way = turned(turn_for(x, y))
        for i, mesh in enumerate(built(part).bodies if part.id != "heat_plate" else [mesh_of("plate", part.bodies()[0].solid, "#aab0b5", "metal")]):
            found[f"{id}.{mesh.name}"] = dict(v=mesh.corners @ way.T + np.array(place), f=mesh.sides, color=mesh.color, finish=mesh.finish, body="head", grams=0 if i else part.grams, bought=True)
    return found


def weight(solid):
    """As export.py does it: 1 mm of solid wall with 15% infill inside, at 1.24 g/cm3."""
    wall = min(solid.volume, solid.area)
    return 1.24 * (wall + 0.15 * (solid.volume - wall)) / 1000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in [a for a in sys.argv[1:] if not a.startswith("-")] or FACES:
        start = time.time()
        found = pieces(build(name))
        pickle.dump(found, open(OUT / f"{name}.pkl", "wb"))
        printed = {n: p for n, p in found.items() if not p["bought"] and "screw" not in n}
        print("  ", ", ".join(f"{n} {p['grams']:.0f}" for n, p in printed.items()))
        print(f"{name}: {len(printed)} printed parts, {sum(p['grams'] for p in printed.values()):.0f} g, {time.time() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main()
