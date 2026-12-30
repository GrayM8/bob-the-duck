"""The foot and the cover of the shin. In millimeters.

    uv run --project ../../model feet.py       writes STEP files into _out/

What carries the robot: a stiff plate under the ankle servo and an arm on each side of it, screwed to the servo's
two horns. The arms are flat, so they print lying down and their layers can't split. The white foot cover, the
soft toe cap and the sole only go round that. The outer arm is narrow at the top, because the servo's plugs swing
past it as the ankle turns, and a round cap covers the plugs and the cable there.

Drawn for the left foot (y positive) and mirrored for the right one. a and c are x and z from the ankle's axis.
"""

import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]

import design_rules as rules  # noqa: E402
import legs  # noqa: E402
import numpy as np  # noqa: E402
from build123d import Axis, Box, Cylinder, Plane, Polyline, Pos, Rot, export_step, extrude, loft, make_face, revolve  # noqa: E402
from outline import flipped, octagon, plate, rod, rounded, wedge  # noqa: E402
from parts.printed import _design  # noqa: E402

D = _design()  # the shell's own drawing tools, from design.py
Hull, T15, chamfer_ring = D["Hull"], D["T15"], D["chamfer_ring"]

X, Z = legs.KNEE[0], legs.KNEE[1] + legs.ANKLE  # the ankle's axis
IN, OUT = -legs.INNER, -legs.INNER + legs.WIDE  # y of the two horns' faces. As at the knee, the free horn slides to fit
MIDDLE = 90.7  # y of the middle of the cover
WALL = 1.7  # of the cover and the toe cap: four print lines
HALF = 25.6  # half the cover's width
SIDES = 67.15, OUT + legs.GRIP  # y where the arms end, just inside the cover's walls. The outer horn's washers lie on that face, under the ankle cap
SOLE, DECK, SADDLE = -188.2, -180.2, -174.4  # heights: the sole's flat top, the top of the foot plate, and its middle, 1 below the servo's corners
EDGE = 75.2, 107.4  # y of the foot plate's sides, 1.4 or more from the servo, so a horn that is 0.7 higher or lower does no harm. The servo is thinner below its horns, so the arms can be thicker there
KNEEL = -170.4  # height below which they are
FOOT = SOLE - Z
SHIFT = legs.spec.FOOT_FORWARD  # moves plate, sole, cover and toe cap forward under the ankle. The arms and the ankle stay

M3 = rules.CLEARANCE["M3"]
HEAD = rules.BUTTON["M3"].d + rules.HEAD_ROOM
INSERT = rules.INSERT["M3"]
ARM_BOLTS = [(-17.5, -183.4), (17.5, -183.4), (0, -178.6)]  # a, z: M3 x 12 through both arms into the plate
SOLE_BOLTS = [(SHIFT - 45.26, 90.25), (SHIFT - 5.26, 90.25)]  # x, y: M3 x 8 through the sole, where the published one has its holes
COVER_BOLTS = [(SHIFT + 2.5, 76.5), (SHIFT + 2.5, 104.5), (SHIFT - 66.5, 90.0)]  # x, y: M3 x 10 from below, hidden by the sole
CAP_HOLES = 13.0  # radius of the ring of six holes on the ankle cap
CAP_BOLTS = [(s * CAP_HOLES * math.sin(math.pi / 3), -CAP_HOLES / 2) for s in (1, -1)]  # a, c: two of the servo's own 2 x 6 screws, in the lowest holes
SWING = -100, 106  # degrees from straight up, forward positive: where the plugs and their wires pass, seen from the foot
CAP = 18.6  # radius: just inside the shin cover's round edge
CAP_TOP = 122.6  # y: the wires need 7.7 beyond the plugs to turn upward


def block(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def upright(x, y, d, z0, z1):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)


def across(a, z, d, y0, y1):
    return rod(X + a, z, d, *sorted((y0, y1)))


def at_ankle(corners, y0, y1):
    """A flat piece with corners (a, c, radius), standing in the robot's side view."""
    return Pos(X, 0, Z) * plate(corners, *sorted((y0, y1)))


def flat(corners, z0, z1):
    """A flat piece with corners (x, y, radius), lying down."""
    return extrude(Plane((0, 0, z0)) * rounded(corners), amount=z1 - z0, dir=(0, 0, 1))


# ---------------------------------------------------------------- what carries the robot
HIGH = [(-26, FOOT + 3, 0), (-26, -14, 0), (-17, -5, 3), (-17, 7.4, 0), (-7.6, 16.8, 0), (7.6, 16.8, 0), (17, 7.4, 0), (17, -5, 3), (26, -14, 0), (26, FOOT + 3, 0), (23, FOOT, 0), (-23, FOOT, 0)]
NARROW = [(-26, FOOT + 3, 0), (-26, -15, 0), (-13.6, -2.6, 3), *octagon(11.1, -90, 90), (13.0, -5.0, 3), (22.5, -14.5, 0), (26, -18, 0), (26, FOOT + 3, 0), (23, FOOT, 0), (-23, FOOT, 0)]
LOW = [(-26, FOOT + 3, 0), (-26, KNEEL - Z, 0), (26, KNEEL - Z, 0), (26, FOOT + 3, 0), (23, FOOT, 0), (-23, FOOT, 0)]


def arm(outer):
    """One side of the fork on the ankle's horns: flat outside, thicker below the horn."""
    horn, side, edge, out = (OUT, SIDES[1], EDGE[1], 1) if outer else (IN, SIDES[0], EDGE[0], -1)
    shape = at_ankle(NARROW if outer else HIGH, horn, side) + at_ankle(LOW, edge, side)
    for a, c in legs.HORN:
        shape -= across(a, Z + c, M3, horn - out, side + out)
        if not outer:
            shape -= across(a, Z + c, legs.WASHER, horn + out * legs.GRIP, side + out)
    shape -= across(0, Z, 8.2 if outer else 7, horn - out, horn + out * 3)  # the ends of the servo's shafts and their screws
    for a, z in ARM_BOLTS:
        shape -= across(a, z, M3, edge - out, side + out) + across(a, z, HEAD, side - out * 2.2, side + out)
    for a, c in CAP_BOLTS if outer else ():
        shape -= across(a, Z + c, rules.PILOT_TAPPING["M2"], side - 4.6, side + 1)
    return shape


def foot_plate():
    """The stiff base: flat below for the sole, hollow with ribs above. The arms are screwed to its sides."""
    low, high, floor = X - 26.3, X + 26.3, SOLE + 3.2
    outline = [(27.0, 82.5, 3), (20.0, 71.5, 3), (-66.0, 71.5, 3), (-72.0, 79.0, 3), (-72.0, 101.0, 3), (-66.0, 109.0, 3), (20.0, 109.0, 3), (27.0, 97.5, 3)]
    shape = flat([(x + SHIFT, y, r) for x, y, r in outline], SOLE, DECK) - block(low, high, 60, EDGE[0], SOLE - 1, DECK + 1) - block(low, high, EDGE[1], 120, SOLE - 1, DECK + 1)
    shape += block(X - 25, X + 25, *EDGE, SOLE, SADDLE)
    room = block(low, high, EDGE[0] + 2.4, EDGE[1] - 2.4, floor, 0) + block(high + 2.6, TOE - 2, 74.1, 106.4, floor, 0)
    room -= block(-100, 50, 83.0, 85.2, SOLE, 0) + block(-100, 50, 97.0, 99.2, SOLE, 0)  # ribs along the foot
    room -= block(X - 26, X - 22.4, 60, 120, SOLE, 0) + block(X + 22.4, X + 26, 60, 120, SOLE, 0)  # and across, at the ends of the saddle
    for a, z in ARM_BOLTS:
        room -= block(X + a - 4.7, X + a + 4.7, EDGE[0], EDGE[0] + INSERT.deep + 2.2, SOLE, 0) + block(X + a - 4.7, X + a + 4.7, EDGE[1] - INSERT.deep - 2.8, EDGE[1], SOLE, 0)
    for x, y in SOLE_BOLTS + COVER_BOLTS:
        room -= upright(x, y, 9.4, SOLE, DECK)
    for x, y in SOLE_BOLTS:  # joined to both ribs: a narrow slit beside a post is where the plate would crack
        room -= block(x - 4.7, x + 4.7, 84, 98, SOLE, DECK)
    shape -= room
    shape -= block(TOE - 2, 60, 60, 120, STEP, 0)
    for x, y in TOE_STUDS:
        shape += upright(x, y, 7, STEP - 1, STEP + 1.9)
    for a, z in ARM_BOLTS:
        shape -= across(a, z, INSERT.hole, EDGE[0] - 1, EDGE[0] + INSERT.deep + 0.4) + across(a, z, INSERT.hole, EDGE[1] - INSERT.deep - 0.4, EDGE[1] + 1)
        shape -= across(a, z, 3.4, EDGE[1] - INSERT.deep - 1.3, EDGE[1])  # the outer arm is thinner, so its screws reach further
    for x, y in SOLE_BOLTS:
        shape -= upright(x, y, INSERT.hole, SOLE - 1, 0)
    for x, y in COVER_BOLTS:
        shape -= upright(x, y, M3, SOLE - 1, 0) + upright(x, y, HEAD, SOLE - 1, SOLE + 2.5)
    x, y = COVER_BOLTS[2]
    shape -= block(x - 9, x + 5.2, y - 5.8, y + 5.8, DECK, 0)  # room in the saddle for the cover's rear post
    return shape


# ---------------------------------------------------------------- the soft sole
# Its outside keeps the size and the rounded bottom of the published sole: how deep below its flat top, where it begins
# and ends along the foot, half its width, and how much of each corner is cut off.
SOLE_OUTSIDE = [(0, -72.3, 29.1, 20.3, 4), (5.0, -70.6, 28.2, 14.0, 5), (7.3, -67.0, 25.9, 10.6, 6), (8.0, -64.0, 23.1, 8.0, 6)]
BOTTOM, SIDE, END = 1.6, 1.0, 0.6  # bottom, and the outer wall at the sides (measured level: 0.6 straight through) and at both ends
# y of each rib along the foot, the way its knee points, how thick it is, and how far its knee stands to the side. The
# outer two are two printed lines thick and only a little bent: they hold him steady while he stands, and buckle when the
# foot lands. The middle one only keeps the bottom from sagging while it prints.
RIBS = [(0, 1, 0.45, 2.8), (-7, -1, 0.8, 1.3), (7, 1, 0.8, 1.3)]
CONE = [(0, 0), (4.4, 0), (4.4, -1.5), (7.6, -3.95), (5.54, -6.4), (9.6, -6.4), (9.6, -8), (4.86, -8), (4.86, -6.4), (6.92, -3.95), (3.72, -1.6), (0, -1.6)]  # round each screw: radius, height


def boat(inset=0.0, ends=0.0, deep=8.0):
    """The outside of the sole, or the same moved inward at the sides and the ends, and only this deep."""
    depths = [down for down, *_ in SOLE_OUTSIDE if down < deep] + [deep]
    layers = []
    for down in depths:
        back, front, half, cut = (np.interp(down, [row[0] for row in SOLE_OUTSIDE], [row[k] for row in SOLE_OUTSIDE]) for k in (1, 2, 3, 4))
        x0, x1, h, c = SHIFT + back + ends, SHIFT + front - ends, half - inset, cut - 0.3 * (inset + ends)
        ring = [(x0 + c, -h), (x1 - c, -h), (x1, -h + c), (x1, h - c), (x1 - c, h), (x0 + c, h), (x0, h - c), (x0, -h + c)]
        layers.append(make_face(Polyline(*[(x, MIDDLE + y, SOLE - down) for x, y in ring], close=True)))
    return loft(layers, ruled=True)


def sole():
    """Of soft TPU (85A). Three thin ribs along the foot give way under a landing. The cells between them are open only to
    the foot plate, so no dirt gets in. A folded skin round each screw closes the bottom there too."""
    h = 8 - BOTTOM
    ribs = None
    for y, way, wide, aside in RIBS:
        line = [(y, 0.5), (y, 0), (y + way * aside, -h / 2), (y, -h), (y, -h - 0.5)]
        strip = Plane((-100, MIDDLE, SOLE), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * thick_line(line, wide)
        ribs = strip if ribs is None else ribs + strip
    shape = boat() - (boat(SIDE, END, h) - ribs)
    assert shape.volume > 4500, "the outer wall is missing"
    for x, y in SOLE_BOLTS:
        at = Pos(x, y, SOLE)
        shape -= at * lathe([(0, 1), (0, -9), (9.0, -9), (9.0, -6.6), (6.0, 1)]) & block(-200, 200, 0, 200, SOLE - 7.99, SOLE + 1)
        shape += at * lathe(CONE) & boat()
        shape -= upright(x, y, M3, SOLE - 9, SOLE + 1) + upright(x, y, HEAD, SOLE - 9, SOLE - 1.3)  # so high that the head never meets the floor
    return shape


def thick_line(points, thick):
    """A band round a bent line, extruded 200 along the foot."""
    half = thick / 2
    left, right = [], []
    for k, (y, z) in enumerate(points):
        ways = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(points[max(k - 1, 0) : k + 1], points[max(k, 1) if k else 1 : k + 2])] or [(0, -1)]
        normals = [(-dz / math.hypot(dy, dz), dy / math.hypot(dy, dz)) for dy, dz in ways]
        ny, nz = sum(n[0] for n in normals) / len(normals), sum(n[1] for n in normals) / len(normals)
        size = ny * ny + nz * nz
        left.append((y + ny / size * half, z + nz / size * half))
        right.append((y - ny / size * half, z - nz / size * half))
    return extrude(make_face(Polyline(*left, *right[::-1], close=True)), 200)


def lathe(points):
    """Turned round an upright axis: (radius, height) pairs."""
    return revolve(Plane.XZ * make_face(Polyline(*points, close=True)), Axis.Z)


# ---------------------------------------------------------------- the covers
TOE = SHIFT + 12.0  # x where the soft toe cap begins
STEP = -182.2  # the plate is lower under the toe cap's shelf
TOE_STUDS = [(SHIFT + 17.5, 79.5), (SHIFT + 17.5, 101.5)]
HULL = Hull(  # its lower edge is far below the foot, so what is left of it at the floor is only walls
    side=[(SHIFT + x, z) for x, z in ((37, -205), (37, -180.5), (-18, -180.5 + 55 * T15), (-66, -180.5 + 55 * T15), (-81, -180.5), (-81, -205))],
    top=[(SHIFT + x, MIDDLE + y) for x, y in ((37, -10), (21, -HALF), (-68, -HALF), (-81, -13), (-81, 13), (-68, HALF), (21, HALF), (37, 10))],
    front=[(MIDDLE + y, z) for y, z in ((-HALF, -205), (-HALF, -168), (6 - HALF, -162), (HALF - 6, -162), (HALF, -168), (HALF, -205))],
    bevel=2.2, mid=(SHIFT - 20, MIDDLE, -178),
)  # fmt: skip
RIM = -187.6  # height of the cover's lower edge


def foot_cover():
    """The white shell. It only covers: three screws from below hold it to the plate, and it holds the toe cap down."""
    shape = HULL.layer(-WALL, 0) & block(-300, TOE, -300, 300, RIM, 0)
    lip = HULL.layer(-WALL - 2.3, -WALL - 0.3) & block(TOE - 4, TOE + 11, -300, 300, STEP + 2.1, 0)
    shape = shape + lip + (HULL.layer(-WALL - 2.3, -1) & block(TOE - 4, TOE, -300, 300, STEP + 2.1, 0))
    for k in range(1, 5):  # it grows out of the wall in small steps, so it prints without support, standing on the heel
        shape += HULL.layer(-WALL - 0.46 * k, -1) & block(TOE - 6.4 + 0.48 * k, TOE - 3, -300, 300, STEP + 2.1, 0)
    inside = HULL(-1.0)
    for x, y in COVER_BOLTS[:2]:  # posts for the front screws, with a slope behind them so they print without support
        post = upright(x, y, 9.4, DECK + 0.1, -160) + block(x - 4.7, x, y - 4.7, y + 4.7, DECK + 0.1, -160)
        shape += post & inside
    shape -= block(X - 24, X + 24, SIDES[0] - 0.3, SIDES[1] + 0.3, -168.5, 0)  # the servo and the arms
    shape -= block(X - 26.4, X + 26.4, SIDES[0] - 0.3, SIDES[1] + 0.3, -190, -168.5)
    x, y = COVER_BOLTS[2]  # this post stands in a notch behind the servo's swing
    shape += block(x - 16, x + 4.8, y - 5.4, y + 5.4, DECK + 0.1, -172) & inside
    # Cut out round the horns, so the foot comes off its servo without opening the cover. Outside, the ankle cap fills that place
    shape -= across(0, Z, 2 * CAP + 0.8, MIDDLE, 140) + at_ankle(octagon(14.5), 50, MIDDLE)
    for x, y in COVER_BOLTS:
        shape -= upright(x, y, INSERT.hole, DECK - 1, DECK + 0.1 + INSERT.deep)
    return shape


def toe_cap():
    """The soft tip, of the sole's TPU (85A). Its shelf sits on two studs of the plate, under the cover's lip, so it needs no
    screw. Pushed in by 8 mm, it meets the plate."""
    shape = HULL.layer(-WALL, 0) & block(TOE + 0.5, 300, -300, 300, RIM, 0)
    shape += HULL(-1) & block(TOE + 0.5, 300, -300, 300, STEP + 0.1, STEP + 2.0)
    for x, y in TOE_STUDS:
        shape -= upright(x, y, 7.6, STEP - 1, STEP + 3)
    return shape


def ankle_cap():
    """Covers the plugs and the wires' turn upward, and looks like the knee's cap: a flat rim with six holes round a
    lower middle. The two lowest holes hold it. Open at the top, where the wires go to the shin."""
    start, flat_, high = SIDES[1] + 0.05, CAP - 2.0, CAP_TOP - start_of_cap()
    cap = turned([(0, 0), (CAP, 0), (CAP, high - 2.0), (flat_, high), (7.8, high), (6.6, high - 1.2), (0, high - 1.2)], start)
    swing = Pos(X, 0, Z) * plate([(0, 0, 0), *[(60 * math.sin(a), 60 * math.cos(a), 0) for a in np.radians(np.linspace(*SWING, 13))]], 0, 200)
    cap -= turned([(0, -1), (60, -1), (60, high - 3.0), (CAP - 1.4, high - 3.0), (CAP - 3.0, high - 1.8), (8.6, high - 1.8), (7.4, high - 2.9), (0, high - 2.9)], start) & swing
    cap -= turned([(0, -1), (11.0, -1), (11.0, high - 2.9), (0, high - 2.9)], start)
    for k in range(6):
        a, c = CAP_HOLES * math.sin(k * math.pi / 3), CAP_HOLES * math.cos(k * math.pi / 3)
        cap -= across(a, Z + c, 3.0, CAP_TOP - 0.8, 200)
    for a, c in CAP_BOLTS:
        cap -= across(a, Z + c, rules.CLEARANCE["M2"], 0, 200) + across(a, Z + c, 4.6, start + 1.9, 200)
    return cap


def start_of_cap():
    return SIDES[1] + 0.05


def turned(profile, start):
    """Round about the ankle's axis: (radius, height above y = start) pairs."""
    return Pos(X, start, Z) * Rot(-90, 0, 0) * revolve(Plane.XZ * make_face(Polyline(*[(r, h) for r, h in profile], close=True)), Axis.Z)


GUARD_SIDE = [(-11, -95), (-11, -138), (-20, -156), (-46, -156), (-58.5, -138.8), (-58.5, -95)]
GUARD_IN, GUARD_OUT = 118.5, 120.9  # y of its outer wall
GUARD_TOP = [(-60, 30, 0), (-60, -39, 0), (-14.4, -39, 0), (-9, -33.5, 0), (9, -33.5, 0), (14.4, -39, 0), (14.4, 30, 0)]  # above this its outer wall is cut off: one straight edge with cut corners


def shin_guard():
    """The white cover of the shin, held by two screws to the outer shin plate. It ends on circles round the knee and the ankle."""
    g = GUARD_OUT
    hull = Hull(side=GUARD_SIDE, top=[(100, 66), (100, g), (-160, g), (-160, 66)], front=[(66, -60), (66, -200), (g, -200), (g, -60)], extra=chamfer_ring(GUARD_SIDE, g, 9.7), bevel=2, mid=(-35, 93, -125))
    shape = hull.layer(-WALL, 0) - block(-200, -13.5, 0, 70, -300, 200) - block(-51.1, -19, 0, 115.2, -300, 200) - block(-47.6, -22.5, 0, GUARD_IN, -300, 200) - block(-200, 200, 0, 66.1, -300, 200)
    shape -= block(-200, -40, 0, 111.6, -300, 200)  # behind, only the facet that goes round the plate's edge
    shape = shape - wedge(-200, 200, [(60, -101.4), (125, -101.4 - 65 * T15), (125, 0), (60, 0)]) - block(-30, 200, 0, GUARD_IN, -200, -133.5)
    shape -= wedge(-200, 200, [(60, -90), (60, -110.2), (66, -110.2), (74, -102.2), (74, -90)])  # no point at the inner corner
    # and it ends in one straight cut, clear of the heel when the foot points down
    shape -= plate([(-70, -129.5, 0), (-59.5, -129.5, 0), (-47.5, -145.5, 0), (-47.5, -170, 0), (-70, -170, 0)], 100, 130)
    face = -legs.OUTER + legs.OUT_THICK
    for u, w in legs.GUARD:
        shape += across(u, legs.KNEE[1] + w, 7.0, face, GUARD_IN + 0.5)
    shape -= block(X - 7.7, X + 7.7, 100, GUARD_IN + 0.8, -200, -126)  # the wires come up from the cap here
    for u, w in legs.GUARD:
        shape -= across(u, legs.KNEE[1] + w, rules.CLEARANCE["M2"], 100, 130) + across(u, legs.KNEE[1] + w, 4.6, face + 2.3, 130)
    shape -= Pos(X, 0, legs.KNEE[1]) * plate(GUARD_TOP, 100, 140) + across(0, Z, 2 * CAP + 2.4, 60, 140)  # 1.2 mm round the ankle cap
    return shape


# These look nearly alike left and right, but don't fit on the other foot. So a face that is hidden later gets one shallow
# dot on the right part and two on the left one. Where a dot goes, moved sideways by d:
DOTS = {
    "foot_plate": lambda d: upright(SHIFT + 8 + d, 98, 2, SOLE - 1, SOLE + 0.4),
    "foot_outer_arm": lambda d: across(8 + d, -184, 2, EDGE[1] - 1, EDGE[1] + 0.4),
    "foot_inner_arm": lambda d: across(8 + d, -184, 2, EDGE[0] + 1, EDGE[0] - 0.4),
    "foot_shell": lambda d: upright(COVER_BOLTS[2][0] - 9, COVER_BOLTS[2][1] + d, 2, DECK - 1, DECK + 0.5),
    "ankle_cap": lambda d: across(d, Z, 2, CAP_TOP - 4, CAP_TOP - 2.5),
}


def dotted(name, solid, count):
    for d in ((0,), (-1.7, 1.7))[count - 1] if name in DOTS else ():
        solid -= DOTS[name](d)
    return solid


def parts():
    """Every part of both feet and the shin covers, in robot coordinates."""
    left = {"foot_plate": foot_plate(), "foot_outer_arm": arm(True), "foot_inner_arm": arm(False), "foot_shell": foot_cover(), "toe_cap": toe_cap(), "ankle_cap": ankle_cap(), "sole": sole(), "shin_guard": shin_guard()}
    left = {name: max(solid.solids(), key=lambda s: s.volume) for name, solid in left.items()}
    return {f"left_{name}": dotted(name, solid, 2) for name, solid in left.items()} | {f"right_{name}": flipped(dotted(name, solid, 1)) for name, solid in left.items()}


def main():
    out = HERE / "_out"
    out.mkdir(exist_ok=True)
    for name, solid in parts().items():
        assert solid.is_valid, name
        export_step(solid, str(out / f"{name}.step"))
        size = solid.bounding_box().size
        print(f"{name:24} {solid.volume / 1000:5.1f} cm3   {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm")


if __name__ == "__main__":
    main()
