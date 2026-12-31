# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""The head with its calm face. All in mm, in robot coordinates.

    uv run new_head.py                draw it into _out/new_head.pkl
    uv run check_new_head.py          then check it

hardware/model reads it from here, and design.py and the pictures get it from there.

How it holds together: the deck is screwed to the holder of the tilt servo and carries the roof, the
microphones and both big boards. The back is screwed to the bearing holder. The floor hangs from both by
the side screws. The face is a flat plate on the carrier, which holds the eyes, the cameras and the lamp
and stands on the floor. When the robot pushes itself up on its brow, the push goes from the hood through
the deck into the frame, and never through the face.
"""

import copy
import math
import pickle
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "_out"
sys.path.insert(0, str(HERE.parents[1] / "model"))
import design_rules as rules  # noqa: E402
import shapes  # noqa: E402
from core import Body, Item, turned  # noqa: E402
from parts import motion  # noqa: E402
from parts.head_shell import ADAPTER, ANTENNA, BEARING_TOP, CAMERA, COMPUTER, DEPTH, EARS, EYE, HEAD_BOARD, LAMP, LOOK_DOWN, REFLECTOR, REGULATOR, RING, SERVO_FACE, SPEAKER, SPIN, WAGOS  # noqa: E402
from parts.printed import _design  # noqa: E402
from robot import head_bought  # noqa: E402

from build123d import Box, Cone, Cylinder, Plane, Polygon, Pos, Rectangle, RegularPolygon, Rot, chamfer, extrude, loft  # noqa: E402
from scipy.optimize import linprog  # noqa: E402
from scipy.spatial import HalfspaceIntersection  # noqa: E402

D = _design()  # design.py's own functions, without its robot
Hull, Region, T15 = D["Hull"], D["Region"], D["T15"]
box, prism, disc, ring, slab, fuse, cut45, slots, loop, rod, mirror_y = (D[n] for n in "box prism disc ring slab fuse cut45 slots loop rod mirror_y".split())
WHITE, BLACK, STEEL, FOAM = D["WHITE"], D["BLACK"], "#8e9195", "#101113"
X, Y, Z = np.eye(3)
SIDES = (("left", 1), ("right", -1))

NAME = "new_head"  # of the files in _out

# ---------------------------------------------------------------- the head's outside
FRONT = 5  # how much longer the brow and chin are than on the first head
ROOF, SPLIT, STEP = 6, 183, 2.2  # x where the roof breaks, height of the floor's edge, how far back and floor sit in
TOP, NOSE, TAIL = 240, 118 + FRONT, -106
SLOPE = 29.5 / (NOSE + 72)  # how fast the sides come together toward the back

HELM = Hull(
    side=[(NOSE, 226), (NOSE - 12, TOP - 1), (ROOF, TOP), (TAIL + 12, TOP - (ROOF - TAIL - 12) * T15), (TAIL, 200), (TAIL, 196.4),
          (TAIL + 20, 170 + 24 * T15), (-62, 170), (NOSE - 56 * T15, 170)],
    top=[(NOSE, -80), (NOSE - 18, -98), (-90, -68.5), (TAIL, -52), (TAIL, 52), (-90, 68.5), (NOSE - 18, 98), (NOSE, 80)],
    front=[(98, 214), (72, TOP), (-72, TOP), (-98, 214), (-98, 190), (-78, 170), (78, 170), (98, 190)],
    bevel=2.4, mid=(0, 0, 205), extra=[((-0.15, s, -1), (-62, s * 62, 170)) for s in (1, -1)] + [((0, s * T15, -1), (0, s * 63, 170)) for s in (1, -1)],  # the last two: room for the head to tilt and nod
)  # fmt: skip
OPENING = [(-89, 150), (89, 150), (89, 211.5), (68.5, 232), (-68.5, 232), (-89, 211.5)]


FLAT = copy.copy(HELM)  # the same, but its underside stays where it is when the rest steps in, so the floor is one flat sheet
FLAT.pl, FLAT.c = [(n, k + STEP * (n[2] < -0.9)) for n, k in HELM.pl], {}


def upright(deep):
    """Walls that go straight up from the inside of a rim at the height of the floor's edge, `deep` mm in from the
    head's outside. What stands on the floor stays within them, so the white parts lift off."""
    walls = copy.copy(HELM)
    walls.pl, walls.c = [], {}
    for n, k in HELM.pl:
        flat = math.hypot(n[0], n[1])
        if flat > 0.5 and n[2] < 0.05:
            walls.pl.append((np.array([n[0], n[1], 0]) / flat, (k - deep - n[2] * SPLIT) / flat))
    return walls


HOOD_RIM, BACK_RIM = upright(3.0), upright(STEP + 2.8)


def half_width(x):
    return 98 - (NOSE - 18 - x) * SLOPE


def roof(x):
    """Height of the outside, on the middle line."""
    return TOP - (x - ROOF) / (NOSE - 12 - ROOF) if x > ROOF else TOP - (ROOF - x) * T15


def side_out(s):
    """Straight out of the head's side."""
    return np.array([-SLOPE, s, 0]) / math.hypot(SLOPE, 1)


def floor_line(z):
    """How far forward the floor is at this height when the robot lies on its brow and chin. No rim may reach it."""
    return NOSE - (226 - z) * T15


# ---------------------------------------------------------------- round the bought parts
# Where they sit is in hardware/model/parts/head_shell.py.
CARRIER, SKIN = 105.5, 105.7  # flat front of the carrier, back of the face
EYE_BACK = EYE[0] - 6.5  # back of an eye's board; its plugs reach further
PLATE = 1.0  # thickness of the aluminum behind the depth camera
TILTED = Pos(*DEPTH) * Rot(0, LOOK_DOWN, 0)  # puts what is drawn round the depth camera, x out of its base's front and z up, in its place
LENS_FRONT = 7.2  # of the depth camera, from its base's front
LENSES = (-25, 25)  # the depth camera's, across
SEES = 75, 50  # degrees, depth camera


def eye_axes(s):
    """Where an eye's own x and y axes point: its USB socket goes up and out."""
    down = np.array([0, -s * math.sin(SPIN), -math.cos(SPIN)])
    return np.cross(down, X), down


def on_tilted(x, y, z):
    """Where a point drawn round the depth camera is on the robot."""
    turn = math.radians(LOOK_DOWN)
    return np.array(DEPTH) + [x * math.cos(turn) + z * math.sin(turn), y, z * math.cos(turn) - x * math.sin(turn)]


def heat_plate():
    """1 mm aluminum behind the depth camera, with a bent tab the headlamp's star is stuck to."""
    y, t, back = LAMP[1], PLATE, LAMP[0] - 1.5  # the back of the star
    plate = box(-3 - t, -3, -47.5, 47.5, -16, 16) - [disc("front", (s * 43.5, 12 * k), 1.7, -10, 0) for s in (1, -1) for k in (1, -1)]
    x, _, z = on_tilted(-3 - t, 0, -18)
    tab = box(x, back, y - 9, y + 9, z - t, z) + box(back - t, back, y - 9, y + 9, LAMP[2] - 10, z)
    plate = TILTED * (plate + box(-3 - t, -3, y - 9, y + 9, -18, -16)) + tab
    return plate - box(80, 93, -11.2, 11.2, 190, 211.6)  # open where the tilt servo's plugs are


def layout() -> list[Item]:
    """Every bought part of the head, where hardware/model puts it."""
    items = {item.id: item for item in head_bought()}
    items["heat_plate"] = replace(items["heat_plate"], part=replace(items["heat_plate"].part, bodies=lambda: [Body("plate", heat_plate(), "#aab0b5", "metal")]))
    return list(items.values())


# ---------------------------------------------------------------- panels that stay on one flat face
class Face:
    """One flat face of the head, to draw panels on. Outlines are (along, across) in mm: `along` is the robot's
    forward direction laid onto the face. No panel drawn here can fold over an edge."""

    def __init__(self, out, *cuts, hull=HELM):
        """out: which way the face looks. cuts: (direction, distance) of planes where the part itself ends."""
        self.out, far = max(hull.pl, key=lambda plane: plane[0] @ (np.array(out, float) / np.linalg.norm(out)))
        self.start = self.out * far
        self.along = X - self.out * self.out[0]
        self.along /= np.linalg.norm(self.along)
        self.across = np.cross(self.out, self.along)
        rows = []
        for way, k in [plane for plane in hull.pl if plane[0] @ self.out < 1 - 1e-9] + [(np.array(w, float), k) for w, k in cuts]:
            a, b = way @ self.along, way @ self.across
            if math.hypot(a, b) > 1e-6:
                rows.append(np.array([a, b, way @ self.start - k]) / math.hypot(a, b))
        self.edges = np.array(rows)  # one row per edge: its direction, and minus its distance

    def outline(self, margin=0.0, corner=0.0):
        """The face's own shape, `margin` smaller all round, with small cut corners."""
        edges = self.edges + [0, 0, margin]
        middle = linprog([0, 0, -1], A_ub=np.c_[edges[:, :2], np.ones(len(edges))], b_ub=-edges[:, 2], bounds=[(None, None)] * 2 + [(0, None)]).x[:2]
        points = HalfspaceIntersection(edges, middle).intersections
        points = points[np.argsort(np.arctan2(*(points - points.mean(0)).T[::-1]))]
        points = points[np.linalg.norm(points - np.roll(points, 1, 0), axis=1) > 1e-6]
        if not corner:
            return points
        found = []
        for before, point, after in zip(np.roll(points, 1, 0), points, np.roll(points, -1, 0), strict=True):
            one, two = (before - point) / np.linalg.norm(before - point), (after - point) / np.linalg.norm(after - point)
            found += [point] if one @ two < -0.75 else [point + one * corner, point + two * corner]
        return np.array(found)

    def point(self, along, across, out=0.0):
        return self.start + self.along * along + self.across * across + self.out * out

    def middle(self, outline, along):
        """The spot at this distance along that is equally far from the outline's two long sides."""
        after = np.roll(outline, -1, 0)
        way = (after - outline) / np.linalg.norm(after - outline, axis=1)[:, None]
        spots = np.array([(along, v) for v in np.linspace(outline[:, 1].min(), outline[:, 1].max(), 2001)])
        room = ((spots[:, None, 1] - outline[:, 1]) * way[:, 0] - (spots[:, None, 0] - outline[:, 0]) * way[:, 1]).min(1)  # below 0 outside
        return spots[room.argmax()]

    def plate(self, outline, low, high, edge=0.0):
        """A flat plate on this outline, from low to high mm out of the face. edge: a small chamfer round its front."""
        flat = Plane(origin=tuple(self.start + self.out * low), x_dir=tuple(self.along), z_dir=tuple(self.out))
        solid = extrude(flat * Polygon(*map(tuple, outline), align=None), high - low)
        if edge:
            front = max(solid.faces(), key=lambda face: np.array(tuple(face.center())) @ self.out)
            solid = chamfer(front.outer_wire().edges(), edge)
        return solid

    def line(self, margin, corner, wide=1.2, deep=0.9):
        """A fine groove round a panel, as a cutter."""
        return self.plate(self.outline(margin - wide / 2, corner), -deep, 5) - self.plate(self.outline(margin + wide / 2, corner - wide * 0.41), -9, 9)


# ---------------------------------------------------------------- small helpers
def at(place, out, turn=(0, 0, 1)):
    """A flat place on the robot to put a cutter or a screw: `out` points out of the part."""
    out = np.array(out, float)
    turn = np.cross(turn, out) if abs(np.dot(turn, out)) < 0.9 * np.linalg.norm(out) else np.cross((0, 1, 0), out)
    return Plane(origin=tuple(map(float, place)), x_dir=tuple(turn), z_dir=tuple(out))


def round_(yz, r, x0=90.0, x1=130.0):
    return disc("front", yz, r, x0, x1)


def eye_holes(r, x0=90.0, x1=130.0):
    return [round_((s * EYE[1], EYE[2]), r, x0, x1) for s in (1, -1)]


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

    def __init__(self):
        super().__init__()
        self.screws = {}  # name -> what hardware/model needs to put a real one there
        self.inserts, self.nuts = {}, {}  # the same for the brass inserts and nuts, by the name of the screw that goes in

    def put(self, name, shape, color, finish="plastic", body="head"):
        solids = sorted(shape.solids(), key=lambda s: -s.volume)
        if len(solids) > 1:
            print(f"   {name}: {len(solids)} pieces, dropping {[round(s.volume, 1) for s in solids[1:6]]} mm3")
        assert solids[0].is_valid, name
        self[name] = solids[0], color, finish, body

    def screw(self, name, place, out, long, sunk=1.0, size="M3", head="button", body="head"):
        """A screw whose head sits `sunk` below the point `place` on the surface: its underside, or for a flat head its top."""
        out = np.array(out, float) / np.linalg.norm(out)
        self.screws[name] = dict(at=[round(float(v), 3) for v in np.array(place) - out * sunk], out=[round(float(v), 5) for v in out], size=size, long=long, head=head, on=body)
        d = rules.THREAD[size]
        table = {"button": rules.BUTTON, "socket": rules.SOCKET, "flat": rules.FLAT}[head][size]
        key = extrude(RegularPolygon(table.key / 2, 6, major_radius=False), 3)
        if head == "flat":
            shape = fuse(Pos(0, 0, -table.h / 2) * Cone(d / 2, table.d / 2 * 0.86, table.h), Pos(0, 0, -long / 2) * Cylinder(d / 2, long)) - Pos(0, 0, -0.8) * key
        else:
            top = Cone(table.d / 2, table.d / 2 * 0.62, table.h) if head == "button" else Cylinder(table.d / 2, table.h)
            shape = fuse(Pos(0, 0, table.h / 2) * top, Pos(0, 0, -long / 2) * Cylinder(d / 2, long)) - Pos(0, 0, table.h * 0.4) * key
        self.put(f"screw_{name}", at(np.array(place) - out * sunk, out) * shape, STEEL, "metal", body)

    def insert(self, screw, place, out, size="M3", deep=None):
        """The pocket for the brass insert this screw goes into. `place` is on the surface, `out` points out of the plastic."""
        out = np.array(out, float) / np.linalg.norm(out)
        self.inserts[screw] = dict(at=[round(float(v), 3) for v in place], out=[round(float(v), 5) for v in out], size=size)
        return at(place, out) * rules.insert_pocket(size, deep)

    def nut(self, screw, place, way, size):
        """The nut on the end of this screw. `place` is on the face it is pulled against, and `way` the way it lies from there."""
        flat = np.array(place, float) + np.array(way, float) * rules.NUT[size][1]
        self.nuts[screw] = dict(at=[round(float(v), 3) for v in flat], out=[-float(v) for v in way], size=size)


# ---------------------------------------------------------------- hood, back and floor
MOUNT_EARS = [(x, s * 27.4) for x in (46, 76) for s in (1, -1)]  # the four holes of the tilt servo's holder
EAR_TOP, EAR_SEAT = 223.8, 220.3  # of those holes: their upper end, and where a screw's head sits below. ../frame/head_holder.py has the same
ROOF_SCREWS = [(x, s * 38) for x in (27, 76.5) for s in (1, -1)]  # hood to deck
SHOWN = 2.6  # mm from the roof down to the seat of these screws: the head's top is level with the roof at the hole's low edge
RAIL_TIES = [(14, 34, 0, 6.8), (62, 39, 0, 6.8), (14, -30.6, 0, 4.5), (41.5, -39.5, -45, 4.8)]  # x, y: where wires are tied to the deck's rails, which way they run there, and mm between the slots.
# The regulator's four lie on the right rail
BEARING_SCREWS = [(-45.3, s * 23.5) for s in (1, -1)]  # back to bearing holder
SIDE_SCREWS = [(22, 195)]  # hood to floor, from the side: x, z
LOW_SCREWS = [(88, s * 79) for s in (1, -1)]  # hood to floor, from below: there the hood's rim turns in, and a post on the floor would lock it
BACK_SCREW = (-35.3, 195)  # back to floor, between the USB plugs and the regulator
LOW_SEAT, LOW_SOFT = 180.0, 183.0  # height of their heads, and of the floor's posts there
MIC_SPOTS = [(RING[0] + a, b) for a in (22, -22) for b in (22, -22)]
CAP_SCREW = 81.5  # x of the corner cap's front screw: just behind the opening for the USB plug
FEET = [(99.5, s * 73) for s in (1, -1)]  # the carrier stands on these
SOFT = 2.0  # thickness of the rubber washers under the hood, at all eight of its screws, and under the back's two long ones: in a blow the shell can tilt and flex there
NECK_OPENING = (54, 59)  # the hole in the floor, front to back and side to side, each way from the middle


def hood(parts):
    """White. 2.6 mm walls, a solid brow, and a frame round the face that reaches back to it. Prints on its roof."""
    far = box(ROOF, 300, -300, 300, SPLIT, 400)
    opening = Region("front", OPENING, 80, 145)
    frame = box(SKIN + 2.0, 145, -200, 200, 100, 300)
    shape = fuse(HELM.layer(-2.6, 0) - opening(0), (opening(2.4) - opening(0)) & HELM(-2.5) & frame, HELM(-2) & frame & box(0, 145, -72, 72, 232, 300)) & far
    # ribs behind the brow, where the robot pushes itself up from the floor (see hardware/model/LOADS.md)
    outline = [(95, 239), (99, 232.4), (SKIN - 0.5, 232.4), (SKIN - 0.5, 234), (110, 234), (110, 239)]
    shape = fuse(shape, *[Region("side", outline, y - 1.2, y + 1.2)(0) & HELM(-1) for y in (-64, -52, -34, -23, -11.5, 0, 11.5, 23, 34, 52, 64)])
    # a web round the opening, up to the edge of the face plate: in a fall the side walls lean on it (LOADS.md)
    shape = fuse(shape, (HELM(-1.5) & box(SKIN + 0.1, SKIN + 2.1, -200, 200, SPLIT + 0.5, 300)) - opening(1.3))
    shape = shape - [box(SKIN - 0.4, SKIN + 2.1, *sorted((s * 80, s * 90.4)), SPLIT - 1, 194) for _, s in SIDES]  # so the rim passes the edge of the face when the hood lifts off
    shape = shape - TILTED * (box(-4.6, 0.6, -48.1, 48.1, 0, 16.6) + box(0, 2.4, -40.4, 40.4, 0, 15.6))  # the ribs end above the depth camera
    # roof: one panel, seven small holes over each microphone and a screw in each corner
    shape = shape - loop(HELM, Region("top", cut45(15, 90, -47, 47, 13), 200, 300))
    for x, y in MIC_SPOTS:
        spots = [(0, 0)] + [(3.2 * math.cos(k * math.pi / 3), 3.2 * math.sin(k * math.pi / 3)) for k in range(6)]
        shape = shape - [disc("top", (x + i, y + j), 0.9, 230, 260) for i, j in spots]
    for x, y in ROOF_SCREWS:  # pads that spread the push of the deck's posts
        for r, deep in ((11.6, 4.4), (8.5, 6.2)):
            pad = Pos(x, y, 235) * Cylinder(r, 30) & HELM.layer(-deep, -1.6) & box(ROOF + 8.6, 86.8, -300, 300, 100, 300)
            shape = fuse(shape, pad - Pos(RING[0], 0, 230) * Cylinder(37.5, 40) - Pos(x, y, 230) * Cylinder(4.9, 60))
    for k, (x, y) in enumerate(ROOF_SCREWS):
        shape = shape - at((x, y, roof(x)), Z) * rules.screw_hole("M3", 6, "button", 1.0)
        parts.screw(f"roof_{k}", (x, y, roof(x)), Z, 10)
        parts.put(f"washer_roof_{k}", Pos(x, y, 230) * (Cylinder(4.6, 40) - Cylinder(1.7, 41)) & HELM.layer(-2.6 - SOFT, -2.6), BLACK, "rubber")
    for side, s in SIDES:
        lo, hi = sorted((s * 40, s * 125))
        shape = fuse(shape, *front_corner(s)) - side_panel(s)
        shape = shape - [Region("side", q, lo, hi)(0) for q in slots(6, 38, 194.5, 212, 3.4, 6.8)]  # straight in front of the computer's fan
        for k, (x, z) in enumerate(SIDE_SCREWS):
            place = np.array([x, s * half_width(x), z])
            shape = shape - at(place, side_out(s)) * rules.screw_hole("M3", 8, "button", 1.0)
            parts.screw(f"side_{side}_{k}", place, side_out(s), 10)
            parts.put(f"washer_side_{side}", at(place, side_out(s)) * Pos(0, 0, -2.6 - SOFT / 2) * (Cylinder(4.6, SOFT) - Cylinder(1.7, 9)), BLACK, "rubber")
        shape = cap(parts, shape, side, s)
        x, y = LOW_SCREWS[0][0], s * LOW_SCREWS[0][1]
        post = prism("front", [(s * a, b) for a, b in ((74.8, LOW_SOFT + SOFT), (94, LOW_SOFT + SOFT), (94, 205), (89, 205), (74.8, 192.8))], x - 4.2, x + 4.2) & HELM(-1)
        shape = fuse(shape, post) - parts.insert(f"low_{side}", (x, y, LOW_SOFT + SOFT), -Z)
        parts.screw(f"low_{side}", (x, y, LOW_SEAT), -Z, 10, 0)
        parts.put(f"washer_low_{side}", Pos(x, y, LOW_SOFT + SOFT / 2) * (Cylinder(4.6, SOFT) - Cylinder(1.7, 9)), BLACK, "rubber")
    parts.put("head_hood", shape, WHITE)


def front_corner(s):
    """Two solid blocks inside the hood's front corner, beside the face: it lands on this corner when it falls (LOADS.md).
    They meet, because the first crack starts where only the wall is left between them."""
    outline = [(90.6, 196), (99, 196), (99, 226), (84, 226), (84, 216.1), (90.6, 209.5)]
    high = prism("front", [(s * y, z) for y, z in outline], 91, SKIN - 0.3) & HELM(-1.5)
    lo, hi = sorted((s * 86.7, s * 99))
    low = fuse(box(94.3, SKIN - 0.4, lo, hi, 183.05, 192), box(91.5, SKIN - 0.4, lo, hi, 187.4, 197)) & HELM(-1.5)
    joint = box(SKIN - 0.5, SKIN + 0.2, *sorted((s * 90.6, s * 99)), 183.05, 226) & HELM(-1.5)  # to the web behind the edge of the face
    return high, low, joint


def side_panel(s):
    """A shallow panel round the vents. Its top runs along with the edge above it."""
    around = 5.5
    wall = Face(side_out(s), (-X, around - 32), (X, 84 + around), (-Z, around - 190))
    return wall.plate(wall.outline(around, 5), -0.9, 5)


CORNER_MARGIN, CORNER_CUT = 4.5, 2.4  # mm: from the edges of the sloped face to the cap, and the cap's own cut corners


def corner(s):
    """The head's sloped upper corner, which narrows toward the back, and the outline of the black cap on it."""
    face = Face((0, s, 1), (-X, -ROOF))
    return face, face.outline(CORNER_MARGIN, CORNER_CUT)


def cap(parts, shape, side, s):
    """The black corner cap: one flat plate on a solid ledge, two screws. Under it is the eye's USB socket."""
    face, outline = corner(s)
    room = face.outline(CORNER_MARGIN - 0.3, CORNER_CUT + 0.12)  # 0.3 mm of air all round
    under = face.plate(face.outline(CORNER_MARGIN - 1.5, CORNER_CUT), -3.6, -2.5) & box(ROOF + 8.6, 200, -200, 200, 100, 300)
    shape = fuse(shape, under) - face.plate(room, -0.9, 9)
    cover = face.plate(outline, -0.8, 1.3, 0.5)
    # both screws on the middle line, equally far from the two ends, and clear of the plug's opening
    ends = outline[:, 0].min(), outline[:, 0].max()
    inset = ends[1] - CAP_SCREW
    for k, along in enumerate((ends[0] + inset, ends[1] - inset)):
        spot = face.middle(outline, along)
        top, seat = face.point(*spot, 1.3), face.point(*spot, -0.9)
        shape = fuse(shape, (at(face.point(*spot, -3), face.out) * Pos(0, 0, -2.6) * Cylinder(4.1, 5.2)) & HELM(-1.3)) - parts.insert(f"cap_{side}_{k}", seat, face.out)
        cover = cover - at(top, face.out) * rules.screw_hole("M3", 6, "button", 0.8)
        parts.screw(f"cap_{side}_{k}", top, face.out, 6, 0.8)
    # room for a USB-C plug, 14.8 x 8.4, on the socket's own line
    socket = np.array([EYE[0] - 8.1, s * EYE[1], EYE[2]])
    shape = shape - at(socket, -eye_axes(s)[1], (1, 0, 0)) * Pos(0, 0, 40) * Box(14.8, 8.4, 30)
    parts.put(f"head_pad_{side}", cover, BLACK)
    return shape


def back(parts):
    """White. Sits one step in, with a lip under the hood. Carries the speaker and both antennas. Prints standing on its lip."""
    shape = fuse(HELM.layer(-STEP - 2.4, -STEP) & box(-300, ROOF - 0.4, -300, 300, SPLIT - 0.5, 400), HELM.layer(-STEP - 2.4, -STEP - 0.7) & box(-300, ROOF + 8, -300, 300, SPLIT, 400))
    shape = shape - box(ROOF, ROOF + 9, -26, 26, 226, 242) - (box(-12, ROOF, -54, -48, 200, 240) & HELM(-STEP - 1.75))  # room for the microphone ring and the corner of the computer
    inner = HELM(-STEP - 1)
    shape = fuse(shape, *thicker())
    shape = speaker_holder(parts, shape, inner)
    # two long posts down to the bearing holder
    for k, (x, y) in enumerate(BEARING_SCREWS):
        z = roof(x) - STEP / math.cos(math.radians(15))
        pad = Pos(x, y, 225) * Cylinder(11, 40) & HELM.layer(-STEP - 4.4, -STEP - 1) & box(-53, ROOF - 3, -300, 300, 190, 300)
        shape = fuse(shape, pad, Pos(x, y, BEARING_TOP + SOFT + 10) * Cylinder(4.2, 20) & inner) - at((x, y, z), Z) * rules.screw_hole("M3", 30, "button", SHOWN)
        wide = (rules.BUTTON["M3"].d + rules.HEAD_ROOM) / 2
        shape = shape - Pos(x, y, z + 1.9) * Cylinder(wide, 4)  # the roof slopes, so the hole goes on above its middle
        parts.screw(f"bearing_{k}", (x, y, z), Z, 12, SHOWN, head="button")
        parts.put(f"washer_back_{('left', 'right')[k]}", Pos(x, y, BEARING_TOP + SOFT / 2) * (Cylinder(4.6, SOFT) - Cylinder(1.7, 9)), BLACK, "rubber")
    for side, s in SIDES:
        lo, hi = sorted((s * 40, s * 125))
        out = side_out(s)
        x, z = BACK_SCREW
        place = np.array([x, s * half_width(x), z]) - out * STEP
        shape = shape - at(place, out) * rules.screw_hole("M3", 8, "button", 0.8)
        parts.screw(f"back_{side}", place, out, 8, 0.8)
        shape = antenna(parts, shape, side, s, inner)
    parts.put("head_cowl", (shape & box(-300, ROOF + 8, -300, 300, SPLIT - 0.5, 400)), WHITE)


def thicker():
    """More wall inside the back where it cracks first in a fall on a hard floor (LOADS.md): round the rings that catch the antennas' hubs, and under both screws in the roof."""
    (x, z), found = ANTENNA, []
    for _, s in SIDES:
        side = sorted((s * 40, s * 125))
        found.append(HELM.layer(-STEP - 3.2, -STEP - 2.3) & disc("side", (x, z), 26, *side) - box(-85.6, -83.9, *sorted((s * 45, s * 55.5)), 180, 185.5))  # a corner of the antenna servo passes there
    for x, y in BEARING_SCREWS:
        found.append(HELM.layer(-STEP - 3.6, -STEP - 2.3) & Pos(x, y, 225) * Cylinder(19, 40) & box(-90, ROOF - 3, -300, 300, 190, 300))
    return found


def speaker_holder(parts, shape, inner):
    """Slots over the speaker's cone, and a clamp that presses it against the wall with a ring of foam in between, so its
    sound stays out of the head. Its two ears aren't used. Without their rubber rings they fit just above the antenna servos."""
    shape = shape - loop(HELM, Region("top", cut45(-91.5, -53.6, -38, 38, 8), 195, 300), depth=STEP + 1.0)
    shape = shape - [Region("top", [(b, a) for a, b in q], 195, 300)(0) for q in slots(7, -24.5, -86.5, -58.5)]
    slope = math.radians(15)
    out, up = np.array([-math.sin(slope), 0, math.cos(slope)]), np.array([math.cos(slope), 0, math.sin(slope)])
    long, wide, deep, foam = 30, 16.5, 17.8, 0.6  # half of its case's length and width, its depth, and the foam: 1 mm before it is pressed

    def plate(y, u0, u1, z0, z1):
        """A box on the speaker: y mm to both sides, from u0 to u1 up the slope and from z0 to z1 out of its front."""
        return at(SPEAKER, out, X) * Pos(0, (u0 + u1) / 2, (z0 + z1) / 2) * Box(2 * y, u1 - u0, z1 - z0)

    feet = [np.array(SPEAKER) + Y * s * 33.5 - up * 9 - out * deep for s in (1, -1)]
    fences = [plate(10, *sorted((k * (wide + 0.5), k * (wide + 2.1))), -5, 10) for k in (1, -1)]
    shape = fuse(shape, *[solid & inner for solid in fences + [at(foot, out) * Pos(0, 0, 15) * Cylinder(2.9, 30) for foot in feet]])
    shape = shape - plate(long + 0.3, -wide - 0.3, wide + 0.3, -deep - 1, foam)
    clamp = plate(36.4, -13, -5, -deep - 2.4, -deep) + plate(24, -13, 6, -deep - 2.4, -deep) - at(np.array(SPEAKER) - out * deep, out) * Cylinder(4, 10)  # a hole for its wires
    for k, foot in enumerate(feet):
        shape = shape - at(foot, -out) * rules.pilot_hole("M2.5")
        clamp = clamp - at(foot, out) * Cylinder(rules.CLEARANCE["M2.5"] / 2, 10)
        parts.screw(f"speaker_{k}", foot - out * 2.4, -out, 8, 0, "M2.5", "socket")
    parts.put("speaker_clamp", clamp, BLACK)
    parts.put("speaker_foam", plate(long, -wide, wide, 0, foam) - plate(26, -13.5, 13.5, -1, 2), FOAM, "rubber")
    return shape


# The antenna servo's mount. For another servo, change these and SERVO_FACE.
HORN_FACE = SERVO_FACE + motion.SCS0009_HORN  # front of its horn, from the middle of the head
HORN_HOLES = 6  # how far the horn's M2 screws are from the axis


def antenna(parts, shape, side, s, inner):
    """The servo hangs on two posts behind the wall, by a screw from inside through each of its ears, so no hole shows outside.
    Its horn goes on from outside, through the hole for the hub. The hub is screwed to the horn."""
    (x, z), wall = ANTENNA, half_width(ANTENNA[0]) - STEP
    lo, hi = sorted((s * 40, s * 125))
    out = np.array([0, s, 0])
    # the hub ends 0.3 mm in front of this ring: in a fall the shell takes the blow, not the servo's shaft. Inside, the wall is thicker there
    boss = ring("side", (x, wall - 4.6, z), [(9.4, 0), (14.5, 0), (14.5, 2.2), (13.6, 2.2), (13.6, 6.3), (9.4, 6.3)])
    ear = SERVO_FACE + motion.SCS0009_EAR  # the ears' front, where the posts end
    for k, (dx, _) in enumerate(motion.SCS0009_EARS):
        near = x + dx + (2.15 if k == 0 else -2.15)  # the side toward the servo's case, 0.45 off it
        # seen from above: a post with a slope behind it, so that it prints without support
        rear = [(near, ear), (near, 75), (x - 38, 75), (x - 14.5, ear)]
        front = [(near, ear), (near + 4.7, ear), (near + 4.7, 75), (near, 75)], [(near + 1, SERVO_FACE - 4), (near + 1, 75), (near - 16, 75)]
        for outline in front if k else (rear,):
            shape = fuse(shape, prism("top", [(a, s * b) for a, b in outline], z - 4, z + 4) & inner)
    shape = fuse(shape, boss if s > 0 else mirror_y(boss)) - disc("side", (x, z), 9.4, *sorted((s * (HORN_FACE - 3.4), s * 125)))  # the tips of the hub's screws reach 2.8 behind the horn's face
    shape = shape - disc("side", (x, z), 9.85, *sorted((s * (HORN_FACE - 3.4), s * (HORN_FACE + 0.6))))  # wider where the horn turns, unseen behind the hub
    for k, (dx, _) in enumerate(motion.SCS0009_EARS):
        shape = shape - at((x + dx, s * ear, z), -out) * rules.pilot_hole("M2", 7, up=(s, 0))
        parts.screw(f"servo_{side}_{k}", (x + dx, s * (ear - 1.6), z), -out, 8, 0, "M2", "socket")
    # hub: a disc outside with a step behind it that meets the ring in a fall, a sleeve through the wall down to the horn, three screws in deep holes
    y = wall + 3.3
    lean = np.array([-T15, 0, 1]) / math.hypot(1, T15)
    middle = np.array([x, s * (y + 4.75), z])

    def point(t):
        return tuple(middle + lean * t)

    hub = ring("side", (x, HORN_FACE + 0.1, z), [(0, 0), (8.9, 0), (8.9, y - HORN_FACE - 1.4), (10.7, y - HORN_FACE - 1.4), (10.7, y - HORN_FACE), (11, y - HORN_FACE), (11, y - HORN_FACE + 7.4), (9, y - HORN_FACE + 9.4), (0, y - HORN_FACE + 9.4)])
    hub = fuse(hub if s > 0 else mirror_y(hub), rod(point(3), point(24), 4.2)) - disc("side", (x, z), 3.1, *sorted((s * 60, s * (HORN_FACE + 1.8))))  # room for the horn's middle and its screw
    for k, turn in enumerate((0, 180, 270)):  # the horn's own holes; the fourth is under the rod
        a = math.radians(turn)
        spot = (x + HORN_HOLES * math.cos(a), s * (y + 9.5), z + HORN_HOLES * math.sin(a))
        deep = y + 9.5 - HORN_FACE - 3.2  # down to 3.2 mm above the horn, so the tip of the screw stays off the servo
        hub = hub - at(spot, out) * Pos(0, 0, -20) * Cylinder(rules.CLEARANCE["M2"] / 2, 60) - at(spot, out) * Pos(0, 0, 10 - deep / 2) * Cylinder(2.05, deep + 20)
        parts.screw(f"horn_{side}_{k}", spot, out, 6, deep, "M2", "socket", f"{side}_antenna")
    parts.put(f"antenna_{side}_base", hub, BLACK, body=f"{side}_antenna")
    parts.put(f"antenna_{side}_rod", fuse(rod(point(24.4), point(46), 2.6), rod(point(46), point(138), 1.5)), BLACK, body=f"{side}_antenna")
    return shape


def into_the_wall(x):
    """What stands on the floor beside the wall ends in here: in the middle of the wall, which steps in behind ROOF."""
    return HELM(-1) if x > ROOF else FLAT(-STEP - 1)


def tray(parts):
    """The black floor with its chin, lips that reach into the white parts, posts for the screws, and grooves the two boards stand in."""

    def low(x0, x1, z):
        return box(x0, x1, -300, 300, 100, z)

    up = box(-300, 300, -300, 300, 177, 300)
    floor = fuse(
        HELM.layer(-2.4, 0) & low(ROOF, 300, SPLIT - 0.8), FLAT.layer(-STEP - 2.4, -STEP) & low(-300, ROOF + 3, SPLIT - 0.8), HELM.layer(-STEP - 2.8, -2) & low(ROOF - 4, ROOF + 3, SPLIT - 0.8),
        (HOOD_RIM(0) - HOOD_RIM(-2)) & low(ROOF + 9, 94, SPLIT + 4) & up & HELM(-1), HELM.layer(-6, -2.2) & low(ROOF + 9, 94, 181) & up - HOOD_RIM(-2),
        (BACK_RIM(0) - BACK_RIM(-2)) & low(-46, ROOF - 1, SPLIT + 4) & up & HELM(-STEP - 1), HELM.layer(-STEP - 6, -STEP - 2) & low(-46, ROOF - 1, 181) & up - BACK_RIM(-2),
        (HELM(0) - Pos(-6, 0, 0) * HELM(-1)) & low(94, 300, SPLIT - 0.8),
    )  # fmt: skip
    # 2 mm are enough in the middle of the chin and behind the neck, where no fall asks much of it (LOADS.md)
    floor = floor - [HELM.layer(-2.5, -2.0) & box(50, 112, -62, 62, 100, 177), FLAT.layer(-STEP - 2.5, -STEP - 2.0) & box(-92, -54.5, -58, 58, 100, 177)]  # it stops 0.5 mm behind the hole for the neck: two edges that only touch make a mesh that the simulation refuses
    for s in (1, -1):
        out = side_out(s)
        for x, z, deep in [(x, z, 2.6 + SOFT) for x, z in SIDE_SCREWS] + [(*BACK_SCREW, STEP + 2.7)]:
            place = np.array([x, s * half_width(x), z]) - out * deep
            flat = at(place, out)
            post = fuse(flat * Pos(0, 0, -4.2) * Box(8, 9.4, 8.4), flat * Pos(0, -9, -4.2) * Box(8, 10, 8.4)) & HELM(-deep)
            side = "left" if s > 0 else "right"
            floor = fuse(floor, post) - parts.insert(f"back_{side}" if (x, z) == BACK_SCREW else f"side_{side}_{SIDE_SCREWS.index((x, z))}", place, out)
    for x, y in FEET:
        floor = fuse(floor, Pos(x, y, 176.4) * Cylinder(5, 12) & HELM(0)) - at((x, y, 170), -Z) * rules.screw_hole("M3", 20, "socket", 9)
        parts.screw(f"foot_{'left' if y > 0 else 'right'}", (x, y, 170), -Z, 10, 9, head="socket")
    floor = floor - (box(ROOF + 0.2, 300, -300, 300, SPLIT - 0.75, 300) - HOOD_RIM(0))
    for x, y in FEET:  # up to the carrier's feet, past the seam
        floor = fuse(floor, Pos(x, y, 181.7) * (Cylinder(4.5, 3.1) - Cylinder(rules.CLEARANCE["M3"] / 2, 9)))
    for x, y in LOW_SCREWS:
        floor = floor - box(x - 5, x + 5, *sorted((math.copysign(74.4, y), math.copysign(99, y))), SPLIT - 0.75, 210)  # the hood's own post
        floor = fuse(floor, Pos(x, y, 176.1) * Cylinder(5.4, 12.2) & HELM(0), Pos(x, y, 181.5) * Cylinder(4.5, 3)) - at((x, y, 172), -Z) * rules.screw_hole("M3", 20, "button", LOW_SEAT - 172)
    # the lower front corners of the computer and the hearing board; screws in the deck hold their upper edges
    for y0, y1, edge, x0, x1 in ((-52, -50.6, 176.0, 73.2, 77.2), (EARS[1] - 1.5, EARS[1], 178.7, EARS[0] + 29, EARS[0] + 34)):
        floor = fuse(floor, box(x0, x1, y0 - (2.2 if y0 < 0 else 1.8), y1 + (1.8 if y0 < 0 else 2.2), 171, edge + 2.2)) - box(x0 - 1, x1 + 1, y0 - 0.15, y1 + 0.15, edge - 0.2, edge + 5)
    for x, y, z in WAGOS:  # each lever connector snaps in between two thin springs with a nose, against a stop behind it
        floor = fuse(floor, box(x - 10.8, x - 9.5, y - 12, y + 12, 171, z + 5))
        for s in (1, -1):
            a = y + s * 15.1
            spring = [(a, 171), (a + s * 1.2, 171), (a + s * 1.2, z + 9.6), (a, z + 9.6), (a - s * 0.5, z + 8.9), (a, z + 8.4)]
            floor = fuse(floor, prism("front", spring, x - 7, x + 10.7), box(x + 9.5, x + 10.7, *sorted((a - s * 1, a + s * 1.2)), 171, z + 8))  # the spring's end is bent in, so that it can't slide out to the front
        # a small bridge in front of it, each wire before its own hole: a cable tie goes under it from side to side and round all of them
        floor = fuse(floor, box(x + 21.5, x + 27.5, y - 11.9, y + 11.9, 171, z + 3)) - box(x + 23, x + 26, y - 13, y + 13, z - 0.7, z + 1.2)
    x, y, z = ADAPTER  # two posts behind the antennas' adapter: a screw in each of its lower corners, and nothing behind its solder pins
    for k, (dx, long) in enumerate(((-14, 4), (14, 6))):  # the rear one is short, for the post behind it is only 3 mm thick there
        post = box(x + dx - 3.5, x + dx + 3.5, y + 0.1, y + 5.5, 171, z - 14.5) & into_the_wall(x + dx)
        if dx < 0:
            post = post - (box(-100, 0, 0, 200, SPLIT - 0.75, 300) - HELM(-5.7))  # above the seam the back's wall is there, so it stays 1 mm off that
        floor = fuse(floor, post) - at((x + dx, y + 0.1, z - 18.5), -Y) * rules.pilot_hole("M2.5", 5, up=(0, 1))
        parts.screw(f"adapter_{k}", (x + dx, y - 1.6, z - 18.5), -Y, long, 0, "M2.5", "socket")
    # two low blocks along the left wall for the three USB cables, each with a tunnel for a tie
    for x, y0, y1 in ((10, 60.9, 69.3), (52, 62.6, 72.4)):
        floor = fuse(floor, box(x - 3.5, x + 3.5, y0, y1, 171.5, 177) & into_the_wall(x)) - (box(x - 1.5, x + 1.5, y0 - 5, y1 + 5, 173.4, 175.2) & into_the_wall(x))
    x, y, z = HEAD_BOARD  # the same for the little board along the left wall, by the two screw holes at its lower edge
    for k, dx in enumerate((-17.6, 17.6)):
        post = box(x + dx - 3.2, x + dx + 3.2, y + 1.6, y + 9, 171, z - 10.1) & HELM(-1)
        post = post - (box(0, 200, 0, 200, SPLIT - 0.75, 300) - HELM(-3.7))  # above the seam the hood's wall is there, so it stays 1 mm off that
        floor = fuse(floor, post) - at((x + dx, y + 1.6, z - 12.6), -Y) * rules.pilot_hole("M2", 5, up=(0, 1))
        parts.screw(f"board_{k}", (x + dx, y, z - 12.6), -Y, 6, 0, "M2", "socket")
    # a pad under the computer's lower USB sockets for the two thin cables that come up the neck. Its inner edge is round, because
    # they move there when the head tilts. The tie goes round it through a tunnel, so nothing shows from below
    edge = [(-60 + 1.5 * math.sin(a), 173.3 + 1.5 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 7)]
    floor = fuse(floor, prism("front", [(-67, 171.5), (-67, 174.8), *edge, (-58.5, 171.5)], -15.9, -6.5) & FLAT(-STEP - 1)) - box(-17, -5, -64.5, -61.5, 172.0, 173.6)
    # the regulator gets hot, so only three small feet at its screws touch it. The posts stand 2.5 mm behind the board, and
    # the inner one starts beside the neck's hole and leans over it. They end at x -34: from there on the neck's wires swing
    x, y, z = REGULATOR
    x, outer, inner = x + 1.6, y - 10.55, y + 10.55
    lean = prism("front", [(inner - 14.5, 171), (inner - 7.5, 171), (inner + 3, z - 16), (inner - 3, z - 16)], x + 2.5, x + 6.1)
    tall = box(x + 2.5, x + 6.1, outer - 3, outer + 3, 171, z + 13.5)
    # between them a shelf under the wires, with two slots for a 2.5 mm cable tie: it takes every pull off the solder joints
    shelf = box(x + 2.5, x + 7.7, outer, inner, z - 14.7, z - 12) - tie_slots(x + 5.1, y, 180, 195) - box(x + 2, x + 3.1, y - 7.6, y + 7.6, z - 12.8, z)  # lower at the edge, clear of the solder
    floor = fuse(floor, lean, box(x + 2.5, x + 6.1, inner - 2.6, inner + 3, z - 16, z - 7.5), tall & FLAT(-STEP - 1), shelf)
    # a mast beside the board, and a crossbar from it to the outer post: the board's four wires go up in front of its nose,
    # two before two, and their tie goes through the slots beside the nose
    root = prism("front", [(inner, z - 16), (inner + 3, z - 16), (inner + 6.6, z - 12), (inner + 6.6, z - 10), (inner, z - 10)], x + 2.5, x + 6.1)
    mast = box(x + 2.5, x + 6.1, inner + 2.9, inner + 6.6, z - 11, z + 13.5)
    bar = box(x + 2.5, x + 6.9, outer - 3, inner + 6.6, z + 6.5, z + 13.5) & FLAT(-STEP - 1)
    middle = y + 7.95  # between the four wires, clear of the neck's two that swing beside them
    nose = prism("side", [(x + 6, z + 6.5), (x + 7.6, z + 6.5), (x + 11.1, z + 9), (x + 11.1, z + 13.5), (x + 6, z + 13.5)], middle - 2.65, middle + 2.65)
    floor = fuse(floor, root, mast, bar, nose) - [box(x, x + 12, *sorted((middle + s * 2.7, middle + s * 4.3)), z + 9, z + 12) for s in (1, -1)]
    floor = floor - box(x + 2, x + 9, y + 2.7, y + 7.5, z - 12.6, z - 11.5)  # the lower two come out just above the shelf
    for k, (across, up) in enumerate(((inner, -10.55), (outer, -10.55), (outer, 10.55))):
        foot = at((x, across, z + up), -X)
        floor = fuse(floor, foot * Pos(0, 0, -2) * Cylinder(2.6, 4)) - foot * rules.pilot_hole("M2", 5, up=(0, 1))
        parts.screw(f"regulator_{k}", (x - 1.6, across, z + up), -X, 6, 0, "M2", "socket")
    # two air slots in the chin, for the depth camera's heat plate behind it
    ribs = [box(90, 130, y - 1, y + 1, 170, 183) & HELM(-1.2) for y in (-14, 0, 14)]  # behind them, so the printer never has to bridge far
    floor = floor - [box(90, 130, -w, w, z, z + 1.8) - ribs for w, z in ((26, 177.2), (22, 173.6))]
    # behind the middle rib a low block for the wires that cross from one side to the other, with a tunnel for their tie
    floor = fuse(floor, box(89.6, 99.2, -3.2, 3.2, 171.5, 177)) - box(88, 101, -1.5, 1.5, 173.2, 175)
    # an oval hole with a flared edge: the neck stays clear in all poses that head_may() in hardware/model/joints.py allows
    a, b = NECK_OPENING
    turns = np.linspace(0, 2 * math.pi, 64, endpoint=False)
    hole = [prism("top", [((a + g) * math.cos(t), (b + g) * math.sin(t)) for t in turns], z0, z1) for g, z0, z1 in ((0, 150, 178), (0.9, 150, 171.8), (1.8, 150, 171.2), (2.7, 150, 170.6), (3.6, 150, 170.05))]
    ex, ey, _ = EARS
    parts.put("head_tray", floor - hole - ((box(ex + 12, ex + 27.5, ey - 1.3, ey + 13, 171, 176) + box(ex + 27, ex + 43, ey + 2.2, ey + 11, 171, 176)) & HELM(-1)) - (box(-30, -9, -90, -60, 174.5, 187) & FLAT(-STEP - 1.9)), BLACK)  # and room for the hearing board's wires and the computer's USB plugs


# ---------------------------------------------------------------- the deck under the roof
def deck(parts):
    """Black. Four screws into the tilt servo's holder. Carries the roof, the microphone ring and the upper edge of both boards."""
    low, z0, z1 = EAR_TOP, 226.4, 230.0  # two flat side rails, and a bridge above the neck, which reaches 224 at the very end of its travel
    rails = [fuse(box(10.5, 81.5, *sorted((s * 21.5, s * 46)), low, low + 3.4), box(10.5, 39.7, *sorted((s * 21.5, s * 25)), low, z1)) for s in (1, -1)]
    shape = fuse(box(10.5, 17, -23, 23, z0, z1), box(17, 20, 12, 23, z0, z1), *rails)  # it reaches forward under one of the microphones' pads
    shape = shape - [prism("top", [(51.5, s * 20), (55, s * 25.5), (67, s * 25.5), (70.5, s * 20)], low - 1, low + 4) for s in (1, -1)]  # the holder's shelves end here
    # the rear of the bridge arches up by 2.5 mm: when the head is tilted and turned all the way, the neck's upper link passes under it
    arch = [prism("front", [(-a, z), (a, z), (a - 3, z + 2.5), (-a + 3, z + 2.5)], 10.5, 17) for a, z in ((17, z1), (16, z0))]
    shape = fuse(shape, arch[0]) - arch[1]
    for x, y in MOUNT_EARS:
        shape = fuse(shape, Pos(x, y, (low + z1 + 1.3) / 2) * Cylinder(4.2, z1 + 1.3 - low), Pos(x, y, low + 5.2) * Cone(7.6, 4.2, 3.6) & box(0, 100, -33, 33, low, 240))  # clear of the microphones' ribbon
    for x, y in ROOF_SCREWS:
        shape = fuse(shape, Pos(x, y, (low + 250) / 2) * Cylinder(4.6, 250 - low) & HELM(-2.6 - SOFT))
    for s in (1, -1):  # a cone at the foot of both front posts, which break first in a blow on the front corner (LOADS.md)
        foot = box(81.4, 85, *sorted((s * 30, s * 46)), low, low + 3.4)
        cone = Pos(76.5, s * 38, low + 6.0) * Cone(8.0, 4.9, 5.2) & box(0, 85, -300, 300, low + 3.4, 260)
        shape = fuse(shape, *[piece - Pos(RING[0], 0, 230) * Cylinder(37.0, 40) for piece in (foot, cone)])
    # the ring lies on four soft pads, and two pins keep it in place
    for x, y in ((60, -30.6), (60, 30.6), (43.8, -31.25), (16.7, 15.6)):
        shape = fuse(shape, Pos(x, y, (low + 1 + RING[2] - 1) / 2) * Cylinder(3.3, RING[2] - 2 - low))
    for x, y in ((43.8, -31.25), (16.7, 15.6)):
        shape = fuse(shape, Pos(x, y, RING[2] - 1) * Cylinder(1.45, 4.6))
    shape = shape - box(9, 17, -13, 13, 200, z0 + 2.5)
    # upper edge of the computer (M2.5) and of the hearing board (M3)
    for x in (COMPUTER[0] - 19, COMPUTER[0] + 39):
        shape = fuse(shape, box(x - 4, x + 4, -50.4, -42, low, 232.5) - box(x - 9, x + 9, -51, -48.6, low - 1, 225.9)) - parts.insert(f"computer_{round(x)}", (x, -50.4, 228.5), -Y, "M2.5")  # clear of the cooler's pins
        parts.screw(f"computer_{round(x)}", (x, -52, 228.5), -Y, 6, 0, "M2.5", "socket")
    for name, x in ((15, EARS[0] - 31.2), (77, EARS[0] + 31.2)):
        face = EARS[1] - 1.7
        shape = fuse(shape, box(x - 4.3, x + 4.3, 42, face, low, 230.8)) - parts.insert(f"ears_{name}", (x, face, 226.9), Y)
        parts.screw(f"ears_{name}", (x, EARS[1], 226.9), Y, 6, 0)
    for k, (x, y) in enumerate(MOUNT_EARS):
        shape = shape - parts.insert(f"deck_{k}", (x, y, EAR_TOP), -Z, deep=6.5)
        parts.screw(f"deck_{k}", (x, y, EAR_SEAT), -Z, 8, 0)
    for k, (x, y) in enumerate(ROOF_SCREWS):
        shape = shape - parts.insert(f"roof_{k}", (x, y, roof(x) - 2.6 - SOFT), Z)
    for x, y, way, apart in RAIL_TIES:
        shape = shape - [Pos(x, y, 0) * Rot(0, 0, way) * slot for slot in tie_slots(0, 0, 200, low + 3.5, apart)]
    shape = shape - (box(44, 66, -46.1, -42.6, low, low + 3.5) - Pos(55, -42.6, low) * Rot(0, 90, 0) * Cylinder(3.4, 40))  # round, where those four go over the right rail's edge
    parts.put("head_deck", shape, BLACK)


def tie_slots(x, y, z0, z1, apart=6.8):
    """Two slots for a 2.5 mm cable tie that holds wires running front to back. `apart`: room between them for the wires."""
    return [box(x - 1.4, x + 1.4, *sorted((y + s * apart / 2, y + s * (apart / 2 + 1.6))), z0, z1) for s in (1, -1)]


def bearing_holder(parts):
    """Our own bearing holder, drawn in ../frame/bearing.py, with the brass inserts the back is screwed to."""
    sys.path.append(str(HERE.parent / "frame"))
    from bearing import bearing_mount

    for side, (x, y) in zip(("left", "right"), BEARING_SCREWS):
        parts.put(f"screw_insert_{side}", Pos(x, y, BEARING_TOP - 2.85) * (Cylinder(2.1, 5.7) - Cylinder(1.5, 10)), "#b58b3f", "metal")
    parts.put("bearing_mount", bearing_mount(), BLACK)


# ---------------------------------------------------------------- the carrier behind the face
FACE_SCREWS = [(s * y, z) for s in (1, -1) for y, z in ((36.0, 187.5), (37.0, 226.6))]  # from the front into the carrier: y, z. The upper heads leave two printed lines to the cover's edges, and an eye's board has a corner 4 mm beside the lower ones
EDGE_SCREWS = [(s * 81.5, 189.5) for s in (1, -1)]
CLIPS = {1: (56, 195, 315), -1: (56, 205, 315)}  # where a screw and washer hold an eye's edge: degrees from its own x axis


REFLECTOR_ROOM = ring("front", (0, *LAMP[1:]), [(0, REFLECTOR), (6.95, REFLECTOR), (9.3, REFLECTOR + 9.05), (0, REFLECTOR + 9.05)])
RIB_ROOM = box(REFLECTOR, REFLECTOR + 10.3, LAMP[1] - 10.6, LAMP[1], LAMP[2] - 1.5, LAMP[2] + 1.5)


def face_screw(y, z):
    return f"face_{'left' if y > 0 else 'right'}_{round(abs(y))}_{round(z)}"


def carrier(parts):
    """Black. Holds both eyes, both cameras and the lamp, and hides the boards.
    It prints face down, because its whole front is flat."""
    add = [prism("front", [(-85, 183.3), (85, 183.3), (85, 212.5), (67, 230.5), (-67, 230.5), (-85, 212.5)], CARRIER - 1.8, CARRIER)]
    add.append(box(CARRIER - 2.4, CARRIER, CAMERA[1] - 14.5, CAMERA[1] + 14.5, 183.3, 212))  # thicker behind the camera, whose board rests on it
    cut = []
    for side, s in SIDES:
        c = s * EYE[1], EYE[2]
        add.append(round_(c, 20.6, EYE_BACK, CARRIER))
        cut.append(round_(c, 18.55, 80, 120))  # 0.3 mm of air all round the eye, so that nothing hard pushes on its glass
        across, down = eye_axes(s)
        for k, angle in enumerate(CLIPS[s]):
            way = across * math.cos(math.radians(angle)) + down * math.sin(math.radians(angle))
            spot = c[0] + way[1] * 20.6, c[1] + way[2] * 20.6
            add.append(round_(spot, 3.2, EYE_BACK, CARRIER))
            cut.append(round_(spot, rules.PILOT["M2.5"] / 2, 90, CARRIER - 0.4))
            parts.screw(f"eye_{side}_{k}", (EYE_BACK - 0.5, *spot), -X, 4, 0, "M2.5", "socket")  # short, but an eye weighs only 14 g
        for way, wide, deep in ((-down, 15, EYE[0] - 3.9), (down, 17, EYE[0] - 4.5)):  # the USB plug and the wires
            cut.append(at((0, *c), way, (1, 0, 0)) * Pos(0, 90, 24) * Box(wide, 2 * (deep - 90), 16))
        cut.append(at((100, *c), down, (1, 0, 0)) * Pos(0, 0, 18.6) * Box(11.5, 20, 1.8))  # the screen's ribbon
    # a black box round the depth camera's lenses, with one calm slot in front of them
    behind = box(80, CARRIER, -200, 200, 100, 300)
    add.append(TILTED * box(5.9, 30, -36, 36, -8.8, 8.8) & behind)
    cut += [TILTED * box(-12, 0, -48.2, 48.2, -17, 17), TILTED * box(-12, 2.2, -40.3, 40.3, -15.5, 15.5)]  # its base and its board
    cut += [TILTED * round_((y, 0), 4.2, -2, 7.5) for y in LENSES]
    projector = funnel((5, -0.3, 0), (1.8, 2.0), SEES, 3, 7.5, 0.3)  # its place is a guess: check it on the real one
    cut += [TILTED * projector, TILTED * (funnel((LENS_FRONT, 0, 0), (27.8, 4.2), SEES, 7.5, 22, 0.3) & box(0, 30, -35, 35, -7.5, 7.5))]
    foam = box(3, 5.8, -32.4, 32.4, -7, 8.8) - [box(-10, 6.5, y - 4.4, y + 4.4, -4.3, 4.3) for y in LENSES] - projector - box(-10, 5.3, -2.6, 2.0, -2.4, 2.4)
    parts.put("depth_foam", TILTED * foam & box(80, CARRIER - 2.5, -200, 200, 100, 300), FOAM, "rubber")  # black foam that covers the green board
    # camera: a window for its lens and chips; two flat M2 screws with nuts below, two pegs above
    _, cy, cz = CAMERA
    cut += [box(90, CAMERA[0] + 0.15, cy - 12.8, cy + 12.8, 184.5, cz + 14.7), box(90, 120, cy - 6.6, cy + 6.6, cz - 6.6, cz + 13.1)]
    for side, s in SIDES:
        cut.append(at((CARRIER, cy + s * 10.5, cz - 0.1), X) * rules.screw_hole("M2", 6, "flat"))
        parts.screw(f"camera_{side}", (CARRIER, cy + s * 10.5, cz - 0.1), X, 6, 0.3, "M2", "flat")
        parts.nut(f"camera_{side}", (CAMERA[0] - 1.12, cy + s * 10.5, cz - 0.1), -X, "M2")  # behind its board
    # lamp: a seat for its reflector, with a groove for the rib on it. The floor of the seat keeps the reflector's metal coat
    # off the LED's legs, and only the LED looks through it, so no light gets into the head
    add.append(round_(LAMP[1:], 11.9, REFLECTOR - 0.8, CARRIER))
    # screws from the front, the depth camera's two posts, and the feet
    for y, z in FACE_SCREWS + EDGE_SCREWS:
        add.append(round_((y, z), 4.3, 98.5, CARRIER))
        if z > DEPTH[2]:  # right in front of the depth camera's board: a flat nut pressed in from behind, instead of an insert
            cut += [round_((y, z), rules.CLEARANCE["M2.5"] / 2, 90, 110), at((98, y, z), -X) * rules.nut_pocket("M2.5", CARRIER - 2 - 98)]
            parts.nut(face_screw(y, z), (CARRIER - 2, y, z), -X, "M2.5")
        else:
            cut.append(parts.insert(face_screw(y, z), (CARRIER, y, z), X, "M2.5" if (y, z) in FACE_SCREWS else "M3"))
    for s in (1, -1):
        add.append(TILTED * round_((s * 43.5, 12), 4.0, 0.1, 30) & behind)
        cut.append(parts.insert(f"depth_{s}", on_tilted(0.1, s * 43.5, 12), DEPTH - on_tilted(1, 0, 0), deep=5.7))
        parts.screw(f"depth_{s}", on_tilted(-3 - PLATE, s * 43.5, 12), DEPTH - on_tilted(1, 0, 0), 8, 0)
    for x, y in FEET:
        add.append(Pos(x, y, 187.1) * Cylinder(4.0, 7.6) + box(x, CARRIER, y - 4, y + 4, 183.3, 190.9))
        cut.append(parts.insert(f"foot_{'left' if y > 0 else 'right'}", (x, y, 183.3), -Z))
    cut += [round_(LAMP[1:], 4.8, 80, 120), REFLECTOR_ROOM, RIB_ROOM]
    solid = fuse(*add) - cut
    for y, z in FACE_SCREWS:
        if z < DEPTH[2]:  # the plastic round these two inserts stands beside the eyes' plugs, and ends where the inserts end: the eyes' cables pass behind it
            solid = fuse(solid, round_((y, z), 3.7, 99.7, CARRIER)) - parts.insert(face_screw(y, z), (CARRIER, y, z), X, "M2.5")
    solid = fuse(solid, *[round_((cy + y, cz + 12.4), 0.95, CAMERA[0] - 1.3, 104.5) for y in (10.5, -10.5)])
    parts.put("face_carrier", solid & HELM(-3) & box(80, 120, -200, 200, 183.3, 300), BLACK, "matte")
    # the small cone that guards the camera's lens
    guard = ring("front", (0, cy, cz), [(4.8, 105.6), (10.4, 105.6), (10.4, 106.9), (8.8, 106.9), (8.8, 110.3), (7.6, 111.5), (6.2, 111.5), (4.8, 110.3)])
    parts.put("camera_ring", guard - box(90, 108.3, cy - 6.0, cy + 6.0, cz - 6.0, cz + 6.0), BLACK, "matte")


# ---------------------------------------------------------------- the face
def window(x, room=0.6):
    """What both lenses of the depth camera see at this distance forward: half its width, its lower and its upper edge."""
    wide, edges = 0, []
    for k in (-1, 1):
        lens = on_tilted(LENS_FRONT, 0, k * 2.75)
        way = on_tilted(LENS_FRONT + 1, 0, k * (2.75 + math.tan(math.radians(SEES[1] / 2)))) - lens
        far = (x - lens[0]) / way[0]
        wide = max(wide, LENSES[1] + 2.75 + far * math.tan(math.radians(SEES[0] / 2)))
        edges.append(lens[2] + far * way[2] + k * room)
    return wide + room, *edges


GAP = 1.0  # between an eye ring and the middle cover
RIM = 23.0  # outside of the eye rings


def face(parts):
    """White. One plate with everything on one grid: the depth camera's slot on top, lamp and camera in equal
    rims below, and between the eyes a quiet cover whose sides follow their rings. Prints flat on its back."""
    front = 109.1
    plate = prism("front", OPENING, SKIN, SKIN + 1.8, 1.0) & HELM(-0.9) & box(0, 200, -200, 200, SPLIT - 0.6, 300)

    def cover(x0, x1, t=0.0):
        return prism("front", cut45(-47, 47, 183.8, 231.0, 5), x0, x1, t) - eye_holes(RIM + GAP - t, x0 - 1, x1 + 1)

    solid = fuse(plate, cover(SKIN, front - 1.2), stepped(cover, front, 1.2))
    # his left eye: a wide round rim, sloped outside so the depth camera sees past it, with a fine groove
    y, z = EYE[1], EYE[2]
    solid = fuse(solid, ring("front", (0, y, z), [(17.2, SKIN), (RIM, SKIN), (RIM, 107.0), (20.0, 110.0), (18.0, 110.0), (17.2, 109.2)]))
    solid = solid - ring("front", (0, y, z), [(RIM - 0.55, 109.1), (21.0, 109.1), (21.0, 108), (RIM - 0.55, 108)])
    # his right eye keeps its square plate and the longer rim
    square = slab("front", [(-y + a, z + b) for a, b in cut45(-22.4, 22.4, -22.4, 22.4, 12)], SKIN, 108.5, 1.2) - cover(90, 130, GAP)
    solid = fuse(solid, square, ring("front", (0, -y, z), [(17.2, SKIN), (20.4, SKIN), (20.4, 109.8), (19.9, 110.4), (18.0, 110.4), (17.2, 109.6)]))
    solid = solid - ring("front", (0, -y, z), [(21.0, 109.3), (20.4, 109.3), (20.4, 109.2), (19.9, 109.2), (19.9, 109.5), (21.0, 109.5)])
    for side, s in SIDES:  # soft foam between the edge of the glass and the rim, pressed from 0.5 to 0.3 mm. It is hidden behind the rim
        parts.put(f"{side}_eye_foam", ring("front", (0, s * y, z), [(17.35, EYE[0]), (18.2, EYE[0]), (18.2, EYE[0] + 0.3), (17.35, EYE[0] + 0.3)]), FOAM, "rubber")
    rims = CAMERA[1:], LAMP[1:]  # two equal ones, side by side
    solid = fuse(solid, *[ring("front", (0, *c), [(5, 106.5), (11, 106.5), (11, 109.4), (10.4, 110.0), (5, 110.0)]) for c in rims])
    slot = loft([Plane((x, 0, (low + high) / 2), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * Rectangle(2 * wide, high - low) for x in (SKIN - 0.1, front + 0.1) for wide, low, high in [window(x)]])
    # the lip in front of the reflector stays 0.4 mm off it: the reflector may be 0.2 mm longer than drawn, and then the face would push it onto the LED
    solid = solid - slot - [round_(c, 9.0) for c in rims] - round_(LAMP[1:], 10.3, 90, REFLECTOR + 10.3) - RIB_ROOM - ring("front", (0, *LAMP[1:]), [(0, 108.5), (9.7, 108.5), (9.7, 109.6), (10.3, 110.0), (11.2, 110.6), (0, 110.6)]) - round_(CAMERA[1:], 10.7, 90, 107.1) - eye_holes(17.2) - eye_holes(18.6, 90, EYE[0] + 0.3)  # the eyes reach into their rims
    for spots, surface, sunk, long, size, head in ((FACE_SCREWS, front, 1.6, 6, "M2.5", "socket"), (EDGE_SCREWS, SKIN + 1.8, 0, 6, "M3", "button")):
        for y, z in spots:
            solid = solid - at((surface, y, z), X) * rules.screw_hole(size, 12, head, sunk)
            parts.screw(face_screw(y, z), (surface, y, z), X, long, sunk, size, head)
    parts.put("head_face", solid, WHITE)


# ---------------------------------------------------------------- build and save
WASHERS = *(f"roof_{k}" for k in range(4)), "side_left", "side_right", "low_left", "low_right", "back_left", "back_right"
# Which way is up on the printer, for every printed part.
PRINT_UP = {"head_hood": -Face(Z + X * 0.01).out, "head_cowl": X, "head_tray": Z, "head_deck": Z, "bearing_mount": X, "face_carrier": -X, "head_face": X, "camera_ring": X, "washer_side_left": Y, "washer_side_right": -Y, **{f"washer_{name}": Z for name in WASHERS if not name.startswith("side")}, "speaker_clamp": (-T15, 0, 1), "head_pad_left": (0, 1, 1), "head_pad_right": (0, -1, 1),
            "antenna_left_base": Y, "antenna_right_base": -Y, "antenna_left_rod": Y, "antenna_right_rod": Y}  # fmt: skip


# What comes off together, in this order, and which way. Its screws are out before.
TAKE_OFF = (
    (("head_pad_left",), (0, 1, 1)),
    (("head_pad_right",), (0, -1, 1)),
    (("head_hood", "head_pad_left", "head_pad_right", *(f"washer_{name}" for name in WASHERS if not name.startswith("back"))), Z),
    (("head_face", "camera_ring", "left_eye_foam", "right_eye_foam"), X),
    (("face_carrier", "left_eye", "right_eye", "camera", "depth_camera", "heat_plate", "headlamp", "reflector", "depth_foam"), X),
    (("head_cowl", "speaker", "speaker_clamp", "speaker_foam", "left_antenna_servo", "right_antenna_servo", "left_antenna_horn", "right_antenna_horn", "antenna_left_base", "antenna_right_base", "antenna_left_rod", "antenna_right_rod"), -X),
    (("head_deck", "computer", "ears_board", "microphone_ring"), Z),
)


def build():
    parts = Parts()
    for draw in (hood, back, tray, deck, bearing_holder, carrier, face):
        draw(parts)
    return parts


def pieces(parts, bought=True):
    """Triangles of everything in and on the head: name -> what it looks like and which body it moves with."""
    found = {}
    for name, (solid, color, finish, body) in parts.items():
        mesh = shapes.mesh_of(name, solid)
        found[name] = dict(v=mesh.corners, f=mesh.sides, color=color, finish=finish, body=body, cm3=solid.volume / 1000, bought=False)
    for item in layout() if bought else []:
        meshes = [shapes.mesh_of(b.name, b.solid, b.color, b.finish) for b in item.part.bodies()] if item.id == "heat_plate" else shapes.build(item.part).bodies
        for i, mesh in enumerate(meshes):
            found[f"{item.id}.{mesh.name}"] = dict(v=mesh.corners @ turned(item.turn).T + np.array(item.at), f=mesh.sides, color=mesh.color, finish=mesh.finish, body=item.on, bought=True)
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.time()
    parts = build()
    found = pieces(parts)
    pickle.dump(found, open(OUT / f"{NAME}.pkl", "wb"))
    from build123d import export_step, Compound

    export_step(Compound(children=[solid for solid, *_ in parts.values()]), str(OUT / f"{NAME}.step"))
    printed = {n: p for n, p in found.items() if not p["bought"] and "screw" not in n}
    print(", ".join(f"{n} {p['cm3']:.0f}" for n, p in printed.items()))
    print(f"{len(printed)} printed parts, {sum(p['cm3'] for p in printed.values()):.0f} cm3, {sum('screw' in n for n in found)} screws and nuts, {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
