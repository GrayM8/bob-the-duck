"""The hip bracket, which joins the servo that leans the leg to the one that swings it, and the lower hip block. In millimeters, robot coordinates.

    uv run --project ../../model hips.py       writes STEP files into _out/

Drawn for the left leg and mirrored for the right one. Two arms reach round the hip side servo, to its driving horn in
front and its free horn behind. A thick wall joins them, and in front of it a box holds the hip swing servo. The black
frame that shows round the hip is part of the wall.

The hip swing servo goes in from below, front edge first, and swings up under the roof. Its plug sits in a recess of the
wall, open upward through a gap in the roof. The cable from the power board to the knee comes from behind, goes outward
over the roof under two cable ties, and down round the end of the roof into the thigh.

It prints upside down, lying on the roof: then the only support is a low one under the two arms.

After a change run three checks in ../../model: check.py, leg_room.py, because the covers need 3 mm of air in every pose, and wire_check.py,
because the knee's cable passes close behind the rear arm.
"""

import sys
from math import asin, atan2, ceil, cos, degrees, hypot, radians, sin, sqrt
from pathlib import Path

from build123d import Cone, Cylinder, Plane, Polyline, Pos, Rot, export_step, extrude, make_face

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]

from outline import box, flipped, rod  # noqa: E402

# ---------------------------------------------------------------- where things are
LEAN = 35.0, -0.075  # y and z of the axis the leg leans about
SWING = -35.06, -0.07  # x and z of the axis the thigh swings about
FRONT, REAR = 0.05, -36.8  # x of the faces of the hip side servo's two horns
BACK, FACE = 73.95, 106.1  # y of the hip swing servo's back and of the face its screws go into
LOWER_FACE = 104.7  # beside its horn that face is 1.5 mm lower
CASE_SCREWS = [(-26.76, 10.18), (-6.06, 10.18), (-6.06, -10.32)]  # x and z. The fourth hole is behind the thigh
CASE_GRIP = 2.2, 2.6, 2.6  # plastic under each head. The outer thigh plate swings past the first one, 0.5 mm away. The 2 x 6 screws reach 3.4 or more into the case
# ---------------------------------------------------------------- the bracket
BASE, TOP = -19.0, 19.0  # lowest and highest z
HIGH = 15.3  # z of the arms' upper edge
ARM = 7.5  # thickness of the arms at the horns
GRIP = 5.2  # plastic under the heads of the horns' screws, M3 x 8
WALL = 55.0, 65.0  # y of the wall's two faces
NECK, NECK_TOP = 15.0, 13.9  # the hollow corner between the rear arm and the roof: its radius, and z where the round ends
TIP = -44.5, 1.2, 0.3  # the small round at its lower end: x from where on outward it is large, its radius there, and farther in
PLUGS, PLUG_AIR = [(48.33, 7.4), (50.01, 12.0)], 0.72  # y and z of the corner of the hip side servo's plug at the furthest lean, below and above, and how much air it gets
RING = 10.75  # radius of the plastic round the free horn, above the arm
BEHIND = [(-44.3, 41.0), (-48.0, 44.7), (-51.0, 48.9), (-51.0, 54.4), (-46.1, 59.3)]  # x and y of the rear arm's outside, thicker toward the wall. The knee's cable passes it
BELOW = [(-44.3, 41.0), (-48.0, 44.7), (-55.0, 48.7), (-54.9, 50.2), (-53.2, 52.0), (-51.6, 54.0), (-46.1, 59.5)]  # the same farther down, where the cable is farther out. The covers get 3 mm in every pose
CABLE = [(-40, 12.0), (-50.5, 12.0), (-55.2, 4.0), (-55.2, -20), (-40, -20)]  # x and z: the slant between the two
SLOPE = [(REAR + 1.1, -9.35), (REAR, -11.0), (REAR - 2, -14.0), (REAR - 2, -25), (REAR + 1.1, -25)]  # x and z of what the hip carrier's bearing ring takes off the rear arm's inner edge
CORNER = [(-0.1, 53.2), (0.3, 53.9), (1.1, 54.7), (2.2, 55.05)]  # the round inside corner between the front arm and the wall: how far off the arm, and y
REAR_CORNER = [(-0.1, 52.3), (0.04, 52.85), (0.35, 53.45), (0.8, 53.95), (1.45, 54.4), (2.3, 54.75), (3.3, 54.95), (4.5, 55.05)]  # fuller behind, 0.5 mm from the lower hip block
SHAFT = -27.0, -17.0, 61.6  # behind the wall, where the cable goes down to the servo's plug: x of its sides, and y of the wall there
CLIP = -23.0, 11.0, 14.0  # x of the cable's middle in its clip, and the clip's lower and upper end. Above it the loose loop begins
BLOCK = -16.8  # x where the solid block between the wall and the servo ends
END = 113.6  # y of the outer end
RIM = [(-41.6, -19), (4.7, -19), (9.2, -14.5), (9.2, 14.5), (4.7, 19), (-41.6, 19), (-46.1, 14.5), (-46.1, -14.5)]  # the black frame
# ---------------------------------------------------------------- cables and the end of the swing
TIES = [(-39, 83, 33), (-28, 100, 50)]  # x and y of the cable ties on the roof, and how far off straight outward the cable runs there
STOP, PAD = 15.5, (22.5, -21.7)  # degrees forward where the thigh ends, 3.5 past the joint's limit, and the middle of the soft pad's face then, from the swing axis


def across(corners, x0, x1):
    """A plate standing across the robot: corners are (y, z), from x0 to x1."""
    return extrude(Plane((x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * make_face(Polyline(*corners, close=True)), x1 - x0)


def along(corners, y0, y1):
    """A plate standing along the robot: corners are (x, z), from y0 to y1."""
    return extrude(Plane((0, y0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * make_face(Polyline(*corners, close=True)), y1 - y0, dir=(0, 1, 0))


def flat(corners, z0, z1):
    """A plate lying level: corners are (x, y), from z0 to z1."""
    return extrude(Plane((0, 0, z0)) * make_face(Polyline(*corners, close=True)), z1 - z0)


def bar(y, z, d, x0, x1):
    """A round bar along the robot."""
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0)


def ring(r, a0, a1, step):
    """Points on a circle round the lean axis, as (y, z)."""
    return [(LEAN[0] + r * cos(radians(a)), LEAN[1] + r * sin(radians(a))) for a in range(a0, a1 + 1, step)]


def bend(middle, r, a, b, n):
    """Points on a circle from one angle to another, in radians, as (y, z)."""
    return [(middle[0] + r * cos(a + (b - a) * k / n), middle[1] + r * sin(a + (b - a) * k / n)) for k in range(n + 1)]


def horn_holes(face, out):
    """Four screws into a horn, with round seats for their heads, and in the middle a hole that lets the horn's own screw through, head and
    all: that one goes in last, because the arms can't pass over its head."""
    y, z = LEAN
    far = face + out * 20
    cut = bar(y, z, 7.6, *sorted((face - out, far)))
    for dy, dz in ((7, 0), (-7, 0), (0, 7), (0, -7)):
        cut += bar(y + dy, z + dz, 3.2, *sorted((face - out, far))) + bar(y + dy, z + dz, 6.5, *sorted((face + out * GRIP, far)))
    return cut


def shaft_way():
    """The hip side servo's rear shaft, 6 mm thick, stands 0.8 mm out of its horn. This groove lets it pass while the leg goes on, from outside
    and below at 45 degrees, right between two of the horn's screws."""
    y, z = LEAN
    side, long = 3.3 * cos(radians(45)), 14 * cos(radians(45))
    return across([(y - side, z - side), (y + side, z + side), (y + side - long, z + side + long), (y - side - long, z - side + long)], REAR - 1.1, REAR + 0.1)


def hollow(tip):
    """The hollow corner's outline as (y, z): a large round that passes the plug's corner as closely as it may, and a small one, tip, where it
    meets the ring round the horn. The small one touches the large one from inside and the ring from outside."""
    (y0, z0), (y1, z1) = PLUGS
    half = hypot(y1 - y0, z1 - z0) / 2
    far = sqrt((NECK - PLUG_AIR) ** 2 - half**2)
    big = (y0 + y1) / 2 - far * (z1 - z0) / 2 / half, (z0 + z1) / 2 + far * (y1 - y0) / 2 / half  # the middle of the large round
    away = hypot(big[0] - LEAN[0], big[1] - LEAN[1])
    ahead = (away**2 + (RING + tip) ** 2 - (NECK - tip) ** 2) / 2 / away
    aside = sqrt((RING + tip) ** 2 - ahead**2)
    y, z = (big[0] - LEAN[0]) / away, (big[1] - LEAN[1]) / away
    small = LEAN[0] + y * ahead + z * aside, LEAN[1] + z * ahead - y * aside
    turn, end = atan2(small[1] - big[1], small[0] - big[0]), atan2(LEAN[1] - small[1], LEAN[0] - small[0])
    corner = bend(big, NECK, asin((NECK_TOP - big[1]) / NECK), turn, 16) + bend(small, tip, turn, end, 8)[1:]
    first = ceil(degrees(atan2(small[1] - LEAN[1], small[0] - LEAN[0]))) + 1
    return [*ring(RING, first, 163, 2), (0, 14), (0, 40), (52.6, 40), (corner[0][0] + 1.7, NECK_TOP + 1.7), *corner]  # above it the servo's case passes


def plug_way():
    """Room behind the rear arm for the two plugs of the hip side servo while the leg leans, and for their cables going up. When he gets up
    or walks backward, the arm's pull goes round this hollow corner up to the roof and tears at the layers there, the most at the arm's inner
    face. There a round at the lower end would only bring the pull closer. Behind the plugs the end would be a notch in the arm's outside."""
    behind, tip, sharp = TIP
    return across(hollow(sharp), behind, REAR + 0.01) + across(hollow(tip), -60, behind)


def bevel(face, out, start, deep, lean):
    """Takes the inner edge off an arm's end, where it passes the rim of the hip carrier's bearing seat. lean: mm sideways for each mm deep."""
    y, z = LEAN
    keep = Pos(face + out * (deep + 1) / 2, y, z) * Rot(0, 90 * out, 0) * Cone(start, start + lean * (deep + 1), deep + 1)
    return box(*sorted((face - out, face + out * deep)), 15, 56, -24, -3) - keep


def rounding(y, way, x0, x1, r=5.0):
    """What to take off for a round upper edge along the robot. way: 1 if the solid ends at y, -1 if it begins there."""
    return box(x0, x1, *sorted((y - way * r, y + way * 0.2)), TOP - r, TOP + 0.2) - bar(y - way * r, TOP - r, 2 * r, x0 - 1, x1 + 1)


def arms():
    side = across([(50.5, HIGH), *ring(10.9, 110, 240, 5), (52.6, BASE), (110, BASE), (110, HIGH)], -60, 20)
    front = [(FRONT, 20), (FRONT + ARM, 20), (FRONT + ARM, 65), (FRONT, 65)]
    rear = [(REAR, 20), (REAR - ARM, 20), *BEHIND, (-46.1, 65), (REAR, 65)]
    low = [(REAR, 20), (REAR - ARM, 20), *BELOW, (-46.1, 65), (REAR, 65)]
    return side & (flat(front, BASE, HIGH) + flat(rear, BASE, HIGH) + (flat(low, BASE, HIGH) & along(CABLE, 20, 65)))


def wall():
    """Below z -1.5 it slopes back, because the rim of the hip carrier's bearing seat passes there when the leg leans in. It meets
    the arms in a round, and further down in corners as full as that rim leaves them."""
    inner, outer = WALL
    shape = across([(inner, HIGH + 0.5), (inner, -1.5), (60.4, -6.0), (61.4, -9.0), (63.0, -12.5), (63.0, BASE), (outer, BASE), (outer, TOP), (inner + 3.7, TOP)], RIM[-1][0], FRONT + ARM)
    lower = {REAR: [(-0.1, 54.7), (3.3, 57.7), (6.3, 59.7), (9.3, 61.4), (12.3, 62.4), (14.8, 63.0)], FRONT: [(-0.1, 52.2), (3.5, 56.2), (6.5, 58.8), (9.5, 60.6), (12.5, 62.0), (16.0, 63.0)]}
    for (x, corner), way in zip(lower.items(), (1, -1)):
        shape += flat([*((x + way * dx, y) for dx, y in corner), (x + way * corner[-1][0], 63.1), (x - way * 0.1, 63.1)], BASE, -1.5)
    shape += flat([(FRONT - dx, y) for dx, y in [*CORNER, (-0.1, 55.1)]], -4.3, HIGH)
    shape += flat([(REAR + dx, y) for dx, y in [*REAR_CORNER, (-0.1, 55.1)]], -5, HIGH) & across([(50, HIGH), (50, -6.55), (55.05, -1.5), (55.2, -1.5), (55.2, HIGH)], -40, -30)  # it runs out where the wall slopes back
    return shape & along(RIM, 50, outer)


def housing():
    """What holds the hip swing servo: a block against its back, a roof, a front, a bit of floor, and the outer plate it is screwed to."""
    front = [(FRONT + 0.1, BASE), (2.4, BASE), (5.8, -10.5), (5.8, 14.4), (2.4, TOP), (FRONT + 0.1, TOP)]
    shape = along([(BLOCK, HIGH), (BLOCK, -8.5), (BLOCK + 10.5, BASE), *front, (BLOCK, TOP)], WALL[1] - 0.1, BACK)
    shape += along([(-46, 12.5), (-46, TOP - 3), (-43, TOP), *front[::-1], (-8.0, BASE), (-8.0, -12.5), (FRONT, -12.5), (FRONT, 12.5)], BACK - 0.1, FACE + 0.1)
    shape += along([(-46, TOP - 3), (-46, 10.7), (-30.3, 10.7), (-30.3, TOP), (-43, TOP)], LOWER_FACE, 108.6)  # a lip that holds the servo beside its horn
    # the outer plate, in two steps, because the thigh swings past behind it
    shape += along([(-32, TOP), (-32, 10.8), (-20.5, -0.7), (-14.5, -3.8), (-10.8, -9.0), (-8.5, -15.4), (-8.5, BASE), *front], FACE, 110.1)
    shape += along([(-28.5, TOP), (-28.5, 15.0), (-24.5, 13.3), (-19.5, 8.0), (-16.5, 1.0), (-13.0, -4.0), (-9.7, -8.4), (-9.7, -14.0), (-8.5, -15.4), (-8.5, BASE), *front], 110.0, END)  # stop() cuts its lower edge, close by a screw's pocket
    # a foot under the thin web beside the lower screw. The thigh plate swings past in front of it, and along its slanted edge the servo's raised face goes in
    shape += along([(-10.0, -8.5), (-14.0, -10.6), (-14.0, -12.5), (-11.1, -15.4), (-8.4, -15.4), (-8.4, -8.5)], FACE, 107.95)
    return shape


def stop():
    """Behind this flat face the thigh is free to swing. Forward, the soft pad on its plate's front edge ends here."""
    c, s = cos(radians(STOP)), sin(radians(STOP))
    x, z = SWING[0] + PAD[0] * c - PAD[1] * s, SWING[1] + PAD[0] * s + PAD[1] * c
    at = lambda up, ahead: (x - up * s + ahead * c, z + up * c + ahead * s)
    way = along([at(-20, 0), at(9, 0), at(20, -8), at(20, -40), at(-20, -40)], 108.6, 120)
    return way + across([(110.8, BASE - 1), (110.8, -17.5), (112.0, -16.3), (120, -16.3), (120, BASE - 1)], -10, 10)  # the plate's arm to the cover's front screw comes in under it


def room():
    """What the servo, its plugs, cables and screws need inside the housing."""
    # a relief along the servo's upper and lower outer edge, so that no sharp inside corner starts a crack
    cut = bar(FACE - 0.55, 12.75, 1.6, -30.3, FRONT) + bar(FACE - 0.55, -12.75, 1.6, -8.6, FRONT)
    cut += along([(BLOCK - 1, 9.3), (-4.9, 9.3), (-3.0, 0), (-3.0, BASE - 1), (BLOCK - 1, BASE - 1)], 72.0, BACK + 0.5)  # its raised back, open below, where it comes in
    cut += box(-26.3, FRONT, FACE - 0.1, 108.2, -7.8, 7.4) + rod(*SWING, 21.2, FACE - 1, 120)  # its raised face with the label, which comes in from below, and its horn
    # the cable from the hip side servo comes down behind the wall and into the servo's upper socket. The lower one stays empty
    low, high, y = SHAFT
    r = TOP - CLIP[2]  # the wall's upper edge is round, down to where the clip holds the cable
    bend = [(y - r + r * sin(radians(a)), TOP - r + r * cos(radians(a))) for a in range(0, 91, 10)]
    cut += across([(BACK, 40), (y - r, 40), *bend, (y, -1.0), (BACK, -1.0)], low, high)
    cut += box(-40, BLOCK - 6, WALL[1], 73.0, 12, 40)  # the gap in the roof
    return cut


def clip():
    """Holds the cable flat on the back of the wall. Its three wires go in one after the other, between two lips."""
    low, high, wall = SHAFT
    x, z0, z1 = CLIP
    wide, deep, gap, thick = 5.2, 1.8, 2.2, 1.4  # the cable's room, the opening between the lips, and how thick they are
    shape = box(low - 0.1, high + 0.1, wall - 0.1, wall + deep + thick, z0, z1)
    shape -= box(x - wide / 2, x + wide / 2, wall - 1, wall + deep, z0 - 1, z1 + 1)
    out = wall + deep + thick
    c = 0.6  # the lips' edges are bevelled, so that no wire rubs on a sharp one
    shape -= flat([(x - gap / 2, wall), (x - gap / 2, out - c), (x - gap / 2 - c, out + 0.1), (x + gap / 2 + c, out + 0.1), (x + gap / 2, out - c), (x + gap / 2, wall)], z0 - 1, z1 + 1)
    for z, way in ((z1, 1), (z0, -1)):  # and wider at both ends
        funnel = [(x - wide / 2 - c, z + way * 0.1), (x - wide / 2, z - way * c), (x + wide / 2, z - way * c), (x + wide / 2 + c, z + way * 0.1)]
        shape -= along(funnel, wall, wall + deep)
        shape -= along([(x - gap / 2 - c, z + way * 0.1), (x - gap / 2, z - way * c), (x + gap / 2, z - way * c), (x + gap / 2 + c, z + way * 0.1)], wall, out + 0.1)
    return shape


def bracket():
    """The left one."""
    shape = arms() + wall()
    shape -= box(-60, 20, 58, WALL[1] + 1, BASE - 1, HIGH + 5) - along(RIM, 57, WALL[1] + 2) - box(-60, -46.1, 57, 59.4, -14.5, 14.5)
    shape += along(RIM, 63.1, WALL[1]) + housing()
    shape -= stop() + room()
    shape += clip()
    # no sharp corner where the roof leaves the block
    shape += flat([(BLOCK - 6.1, BACK), (BLOCK - 6.1, 73.0), (BLOCK, 67.0), (BLOCK + 1, 67.0), (BLOCK + 1, BACK)], 11.0, TOP)
    shape += flat([(-25.8 + 5 * sin(radians(a)), BACK - 5.1 + 5 * cos(radians(a))) for a in range(0, 46, 9)] + [(BLOCK - 4, BACK), (-25.8, BACK)], 11.8, TOP - 4.6)
    # round edges where the cable lies, and curved tunnels for its ties
    shape -= rounding(BACK - 0.1, -1, -40.0, BLOCK - 0.2) + rounding(END, 1, -40, 20)
    for x, y, off in TIES:
        shape -= Pos(x, y, TOP + 0.9) * Rot(0, 0, -off) * Rot(90, 0, 0) * (Cylinder(5.0, 3.2) - Cylinder(3.4, 4))
    for (x, z), grip in zip(CASE_SCREWS, CASE_GRIP):
        shape -= rod(x, z, 2.5, FACE - 1, 120) + rod(x, z, 4.0, FACE + grip, 120)
    return shape - horn_holes(FRONT, 1) - horn_holes(REAR, -1) - shaft_way() - plug_way() - (bevel(REAR, -1, 10.6, 1.8, 1.55) & along(SLOPE, 10, 60)) - bevel(FRONT, 1, 11.8, 0.8, 2.0)


# ---------------------------------------------------------------- the lower hip block
SERVO = -35.0, -3.0, 24.94, -10.18  # the hip side servo's back and front face, its width with some room, and z of its lower end
BLOCK_SIDE, BLOCK_BELOW = 2.9, -13.3  # thickness of the side walls, and z of the floor's lower face
TABS = -36.3, -0.75  # x of the outer faces behind and in front. The bracket's arms swing past 0.5 and 0.8 mm away
AXLE = 9.97, -20.18  # radius and lower end of the stub in the hip bearing, whose middle is at x -19
BLOCK_SCREWS = [(x, side * 10.25, 8.22) for x in TABS for side in (-1, 1)]  # x of the head's face, y from the lean axis, z


def lower_block():
    """The left one; the right one is the same, 70 mm further right. A cup round the lower end of the hip side servo, with a stub that turns in the hip
    bearing. It holds the servo in front and behind, so that a push from the ground goes straight into the servo's case and not into two small screws."""
    y, z = LEAN
    back, front, width, end = SERVO
    side = width / 2 + BLOCK_SIDE
    c = 2.6
    cup = across([(y - side, 11.2), (y - side, BLOCK_BELOW + c), (y - side + c, BLOCK_BELOW), (y + side - c, BLOCK_BELOW), (y + side, BLOCK_BELOW + c), (y + side, 11.2)], *TABS)
    cup -= box(back, front, y - width / 2, y + width / 2, end, 20)
    for x0, x1 in ((TABS[0] - 1, back + 0.1), (front - 0.1, TABS[1] + 1)):  # both horns turn in here, and the servo's shaft goes past on its way in
        cup -= bar(y, z, 21.2, x0, x1) + box(x0, x1, y - 7.4, y + 7.4, 0, 20)
    for way in (-1, 1):  # in front its lower corners are cut a little more, because the bracket's wall comes down beside them when the leg leans
        corner = [(y + way * side, BLOCK_BELOW + 3.8), (y + way * (side - 3.8), BLOCK_BELOW), (y + way * side, BLOCK_BELOW)]
        cup -= across(corner, front + 0.1, TABS[1] + 0.1)
        cup -= flat([(TABS[0], y + way * side), (TABS[0] + 0.8, y + way * side), (TABS[0], y + way * (side - 0.8))], -20, 20)
    for x, dy, up in BLOCK_SCREWS:
        way = 1 if x < -19 else -1
        cup -= bar(y + dy, up, 2.5, *sorted((x - way, x + way * 5)))
        cup -= Pos(x + way * 0.5, y + dy, up) * Rot(0, way * 90, 0) * Cone(3.0, 0.0, 3.0)
    return cup + Pos(-19, y, (AXLE[1] + BLOCK_BELOW) / 2) * Cylinder(AXLE[0], BLOCK_BELOW - AXLE[1])


def parts():
    """Both brackets and lower blocks, in robot coordinates. A bracket's wall behind the thigh has two shallow dots on the left one and one on the right one."""
    left, block = bracket(), lower_block()
    dot = lambda x: rod(x, -11, 2, WALL[1] - 0.4, WALL[1] + 1)
    return {"left_hip_bracket": left - dot(-34.7) - dot(-31.3), "right_hip_bracket": flipped(left - dot(-33)), "left_hip_lower": block, "right_hip_lower": flipped(block)}


def main():
    out = HERE / "_out"
    out.mkdir(exist_ok=True)
    for name, solid in parts().items():
        assert solid.is_valid and len(solid.solids()) == 1, name
        export_step(solid, str(out / f"{name}.step"))
        size = solid.bounding_box().size
        print(f"{name:24} {solid.volume / 1000:5.1f} cm3   {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm")


if __name__ == "__main__":
    main()
