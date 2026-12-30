"""The two thigh plates. In millimeters.

    uv run --project ../../model thighs.py       writes STEP files into _out/

Drawn once, for the right leg, and mirrored for the left one, like the shins in legs.py. The outer plate sits on the
driving horn of the hip swing servo and takes the leg's whole twist, so it is the strong one. It also carries the
thigh cover. The inner plate sits on the free horn, in the 4 mm between that and the hip bracket.
Here u is forward and w up from the hip's swing axis, and t points out of the plate, away from the servos.
"""

import sys
from pathlib import Path

from build123d import Box, Cylinder, Polyline, Pos, Rot, export_step, loft, make_face

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]

import design_rules as rules  # noqa: E402
import legs  # noqa: E402
from legs import BOTTOM, HORN, TIES, WIDE, both, box, case_screws, cup, flipped, octagon, plate, rod, screw_holes  # noqa: E402

# ---------------------------------------------------------------- where things are
HIP = (-35.065, -0.07)  # x and z of the swing axis. The knee is as far below it as the ankle is below the knee
OUTER = -109.2  # y of the plane where the outer plate meets the driving horn and the spacer
INNER = OUTER + WIDE
SERVO = -91.2  # y of the middle of the knee servo
FACE = 16.0  # from there to each of its mounting faces
COVER = [(-21.435, -33.93), (25.465, -33.93)]  # the thigh cover's two screws, at x -56.5 and -9.6: THIGH_SCREWS in design.py
COVER_AT = 119.8  # how far out the cover rests on their posts
# ---------------------------------------------------------------- how thick, and how deep the screws go
THICK = 5.4  # outer
GRIP = THICK - 0.5  # under washers, so M3 x 8 reaches 2.6 into the driving horn
THIN = 6.1  # inner: 0.9 less than what is between the free horn and the bracket
GRIP_THIN = 2.35  # so M3 x 5 reaches 2.6 through the free horn, 0.5 off the servo, and its head stays below the face


# ---------------------------------------------------------------- soft pads where the joints end, so that plastic never meets plastic
PEG, DEEP, APART = 3.0, 4.5, 5.0  # the holes for a pad's two pegs
HIP_PAD = (20.0, -21.7)  # on the outer plate's front edge: the leg swung forward ends on the hip bracket. Backward it meets nothing
KNEE_PADS = [(-16.9, -64.23), (8.07, -58.03)]  # under the inner plate: the stretched knee ends on the first, the bent one on the second
# ---------------------------------------------------------------- cables
TIE = (2.1, -42.0), 7.2, 30  # where a cable tie holds the two cables to the knee, how far out they lie there, and how far their way leans forward


def cable_seat():
    """A raised pad for the two cables on the outer plate, and what to take off for a cable tie: a curved tunnel under them."""
    (u, w), top, lean = TIE
    turn = Pos(u, 0, w) * Rot(0, -lean, 0)  # its own z runs along the cables
    pad = turn * Pos(0, (THICK + top) / 2 - 0.5, 0) * Box(13.0, top - THICK + 1, 8.0)
    tunnel = turn * Pos(0, top + 0.9, 0) * (Cylinder(5.0, 3.2) - Cylinder(3.4, 4))
    return pad, tunnel


def peg_holes(u, w, t, down):
    """Two holes for a pad's pegs, into a face that looks down or forward."""
    hole = Cylinder(PEG / 2, DEEP + 1)
    return both(lambda s: Pos(u + s * APART / 2, t, w + DEEP / 2 - 0.5) * hole if down else Pos(u - DEEP / 2 + 0.5, t, w + s * APART / 2) * Rot(0, 90, 0) * hole)


def outer():
    """Its edge under the hip bracket's outer wall is round. Further out it is wide, down to the knee servo."""
    step = -OUTER + SERVO - FACE
    wide = [(-9, 13, 0), (9, 13, 0), (13.5, 8.5, 0), (13.5, 1, 4), (18, -9, 5), (20, -15.5, 3), (20, -28, 4), (15.2, -33, 5), (15.2, BOTTOM + 3, 0), (12.2, BOTTOM, 0),
            (-12.2, BOTTOM, 0), (-15.2, BOTTOM + 3, 0), (-15.2, -40, 5), (-20, -28, 0), (-22, -14, 0), (-22, -8, 0), (-13.5, 2, 4), (-13.5, 8.5, 0)]  # fmt: skip
    shape = plate(wide, 1.5, THICK) + (plate(wide, 0, 1.6) & (rod(0, 0, 20.2, -1, 3) + box(-40, 40, -1, 3, -80, -8.5)))
    shape += cup(step)
    # arms out to the cover's screws, and a post on each
    (rear, w), (front, _) = COVER
    shape += plate([(rear - 4.5, w - 3, 0), (rear - 4.5, w + 3, 0), (rear - 1.5, w + 6, 0), (-10, w + 10, 0), (-10, w - 8, 0), (rear - 1.5, w - 6, 0)], THICK - 3.6, THICK)
    shape += plate([(front + 4.5, w - 3, 0), (front + 4.5, w + 3, 0), (front + 1.5, w + 6, 0), (10, w + 9.5, 0), (10, w - 9, 0), (front + 1.5, w - 6, 0)], THICK - 3.6, THICK)
    post = COVER_AT + OUTER
    for u, v in COVER:
        shape += rod(u, v, 8.4, THICK - 0.1, post)
        shape -= rod(u, v, rules.INSERT["M3"].hole, post - rules.INSERT["M3"].deep, post + 1)
    shape -= box(-9.7, 9.7, -9, 0.3, BOTTOM - 1, legs.ANKLE + 30.0)  # the servo's raised rear cover
    shape -= peg_holes(*HIP_PAD, THICK / 2, down=False)
    seat, tunnel = cable_seat()
    shape = shape + seat - tunnel
    return shape - screw_holes(HORN, GRIP, legs.WASHER) - screw_holes(TIES, 4.4) - case_screws(step, 32.75, THICK) - rod(0, 0, 7, -1, 2.6)


def behind():
    """What the body needs behind the inner plate, most between the hip and the knee: three planes that lean the same way.
    Each is the u where it leaves the plate at the height w -12, and how much u falls for each mm further up. The last
    millimeter toward the spacer stays upright, or the edge would be as sharp as a knife."""
    low, high, slope = -90, 20, 1.67  # slope: mm of u for each mm into the plate
    wedge = box(-90, 40, -1, THIN + 1, low, high)
    for u, climb in ((-8.5, 0), (8.8, -0.67), (-7.0, 0.45)):
        ends = []
        for w in (low, high):
            at = u - climb * (w + 12)
            ends.append(make_face(Polyline((at - slope * (THIN - 1), -1, w), (at - slope * (THIN - 1), 1, w), (at + slope, THIN + 1, w), (-200, THIN + 1, w), (-200, -1, w), close=True)))
        wedge &= loft(ends, ruled=True)
    return wedge


def inner():
    """In front it leaves room for the hip swing servo's plug, which passes the horn when the thigh swings, and for the hip bracket.
    Behind, its edge slopes, because the body comes near when the leg is swung back with the foot turned out."""
    step = abs(SERVO + FACE - INNER)
    (rear, low), (front, high) = KNEE_PADS
    outline = [*octagon(11.1, -45, 90), (10.2, -3.8, 0), (10.6, -6.4, 2), (14.8, -7.6, 1), (13.7, -14.0, 4), (16.1, -19.2, 3), (18, -23.0, 4), (18, -29, 4), (15.2, -33, 4), (15.2, high + 3.5, 0), (front + 5.2, high, 0), (front - 5.2, high, 0), (front - 6, BOTTOM, 0),
               (rear + 6, BOTTOM, 3), (rear + 5.3, low, 0), (rear - 5.3, low, 0), (rear - 5.3, low + 9, 6), (-20, -36, 6), (-22, -18, 0), (-21, -8, 6), (-14.5, 2.5, 5)]  # fmt: skip
    shape = plate(outline, 0, THIN) + (cup(step) & box(-40, 40, -30, THIN, -80, 20))
    shape -= box(-7.5, 7.5, -9, -1.7, BOTTOM - 1, legs.TOP_END + legs.ROOM)  # the servo's raised label
    shape -= behind()
    for pad in KNEE_PADS:
        shape -= peg_holes(*pad, 2.55, down=True)
    return shape - screw_holes(HORN, GRIP_THIN, thick=THIN) - screw_holes(TIES, THIN - 1.75, thick=THIN) - case_screws(step, 29.0, THIN) - rod(0, 0, 7.6, -1, 2.7)


def spacer():
    """The shin's, without its upper edges: they would meet the hip swing servo before the soft pad has given way."""
    return legs.spacer() - both(lambda s: Pos(s * 13, WIDE / 2, legs.TIES[0][1] + 3.73) * Rot(0, 45, 0) * Box(4.3, WIDE + 2, 4.3))


def dotted(solid, count):
    """Left and right look nearly alike, so the face toward the spacer gets one shallow dot on the right leg and two on the left one."""
    for d in ((0,), (-1.7, 1.7))[count - 1]:
        solid -= rod(d, -14.5, 2, -1, 0.4)
    return solid


def place(solid, plane, out):
    """From the leg's frame to the robot's right leg: plane is its y, out the way t points."""
    return Pos(HIP[0], plane, HIP[1]) * (solid if out > 0 else flipped(solid))


def parts():
    """Every part of both thighs, in robot coordinates."""
    found = {}
    for side, count in (("right", 1), ("left", 2)):
        drawn = {"thigh_outer_plate": place(dotted(outer(), count), OUTER, -1), "thigh_inner_plate": place(dotted(inner(), count), INNER, 1), "thigh_spacer": place(spacer(), INNER, -1)}
        found |= {f"{side}_{name}": solid if side == "right" else flipped(solid) for name, solid in drawn.items()}
    return found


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
