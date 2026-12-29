"""The lower leg: two shin plates, the spacer between them, and thin shims. In millimeters.

    uv run --project ../../model legs.py       writes STEP files into _out/

Everything is drawn once, for the right leg, and mirrored for the left one. The outer plate sits on the knee
servo's free horn and carries the ankle's wires on its outside. The inner plate sits on the driving horn and
takes the knee's whole twist, so it is the strong one. FRAME.md says what both have to do.
"""

import sys
from pathlib import Path

from build123d import Pos, export_step

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]

import design_rules as rules  # noqa: E402
import frame_spec as spec  # noqa: E402
from outline import arc, both, box, flipped, plate, rod, wedge  # noqa: E402

# ---------------------------------------------------------------- where things are, seen from the knee's axis
KNEE = (-35.06, -78.72)  # x and z of the axis
ANKLE = -78.65  # w of the ankle's axis
WIDE = 37.2  # between the two plates: the length of the spacer. See horn_fit()
INNER = -72.15  # y of the plane where the inner plate meets the knee's driving horn and the spacer
OUTER = INNER - WIDE
SERVO = -91.3  # y of the middle of the ankle servo
HORN = [(7, 0), (-7, 0), (0, 7), (0, -7)]
TIES = [(8, -20.33), (-8, -20.33)]  # the spacer's screws
TOP_END = ANKLE + 35.11  # upper end of the ankle servo
HALF = 12.365  # half the servo's width
ROOM = 0.2  # beside the servo

# ---------------------------------------------------------------- how thick, and how deep the screws go
THICK = 5.4
GRIP = THICK  # under the horn screws' heads: M3 x 8 then reaches 2.6 into a horn
GRIP_CASE = 2.65  # under the heads of the servo's own 2 x 6 screws
BOTTOM = -58.8  # w of the plates' lower end
# ---------------------------------------------------------------- the way of the wires on the outer plate
WAY = 9.8  # wide: two servo cables side by side
WAY_FLOOR = 4.3  # how far the bottom of the channel is from the plane
STRAP = -28.0  # w of the cable tie


def horn_fit(drive, free):
    """How far apart the outer faces of a servo's two horns can be: with the free horn pushed in, and slid all the way out."""
    return drive + free, drive + free + 0.9


def cup(step):
    """What holds the ankle servo's upper end: two pads its case is screwed against, a lip over its end and a wall on
    each side. The lip and the walls take the hard knocks, so the small screws only have to hold it together."""
    side, lip, deep = HALF + ROOM, TOP_END + ROOM, step + 5.5
    shape = box(-side, side, -step, 0.1, BOTTOM, lip) + box(-side - 2, side + 2, -deep, 0.1, lip, lip + 2.4)
    shape += wedge(-side - 2, side + 2, [(-deep, lip + 2.4), (0.1, lip + 2.4), (0.1, lip + 6)])
    return shape + both(lambda s: box(*sorted((s * side, s * (side + 2))), -deep, THICK, lip - 11, lip + 2.4))


def case_screws(step, up, thick=THICK):
    """Two holes for the servo's own 2 x 6 screws. up: how far above the ankle's axis they are."""
    return both(lambda s: rod(s * 10.25, ANKLE + up, rules.CLEARANCE["M2"], -step - 1, thick + 1) + rod(s * 10.25, ANKLE + up, 4.8, GRIP_CASE - step, thick + 20))


def screw_holes(spots, seat, thick=THICK):
    """M3 holes with a flat seat for a round head."""
    head = rules.BUTTON["M3"].d + rules.HEAD_ROOM
    return sum((rod(u, w, rules.CLEARANCE["M3"], -20, 20) + rod(u, w, head, seat, thick + 20) for u, w in spots[1:]), rod(*spots[0], rules.CLEARANCE["M3"], -20, 20) + rod(*spots[0], head, seat, thick + 20))


def outer():
    """On the free horn. Narrow and round at the top, because the knee servo's two plugs swing past it."""
    step = -OUTER + SERVO - spec.LAND
    outline = [*arc(11.1, -84, 132), (14.0, -14.3, 5), (17.5, -20, 6), (17.5, -28, 8), (15.2, -36, 10), (15.2, BOTTOM, 3), (-15.0, BOTTOM, 3),
               (-15.0, -31, 6), (-12.2, -23.6, 4), (-17.0, -19.0, 4), (-24.2, -7.4, 4)]  # fmt: skip
    shape = plate(outline, 0, THICK) + cup(step) + both(lambda s: guard_post(s))
    shape -= box(-9.7, 9.7, -9, 0.3, BOTTOM - 1, ANKLE + 30.0)  # the servo's raised rear cover
    # the wires: a channel with a mouth at each end, over the edge at the bottom, and slots for cable ties
    h = WAY / 2
    shape -= plate([(h + 5, -11, 0), (h, -17, 6), (h, -50, 6), (h + 4, BOTTOM - 1, 0), (-h - 4, BOTTOM - 1, 0), (-h, -50, 6), (-h, -17, 6), (-h - 9, -11, 0)], WAY_FLOOR, THICK + 1)
    for w in (STRAP,):
        shape -= both(lambda s: box(*sorted((s * (h + 0.3), s * (h + 2.2))), -9, 9, w - 1.7, w + 1.7))
    shape -= screw_holes(HORN, GRIP) + screw_holes(TIES, 3.6) + case_screws(step, 32.75)
    shape -= rod(0, 0, 8.2, -1, 2.6)  # the end of the servo's rear shaft and its screw
    shape -= both(lambda s: guard_hole(s))
    return shape


GUARD = [(10.4, -34.0), (-10.4, -34.0)]  # the shin cover's two screws


def guard_post(s):
    """A post behind the plate, deep enough for a brass insert."""
    u, w = GUARD[0 if s > 0 else 1]
    return rod(u, w, 9.2, 5.5 - rules.INSERT["M3"].deep - 1.6, 0.1)


def guard_hole(s):
    u, w = GUARD[0 if s > 0 else 1]
    return rod(u, w, rules.INSERT["M3"].hole, THICK - rules.INSERT["M3"].deep, THICK + 1)


def inner(thick=THICK):
    """On the driving horn. It fans out just below the knee, where the leg bends hardest."""
    step = 3.15
    outline = [(-13, 11.2, 7), (13, 11.2, 7), (14.5, -1, 10), (17.8, -6, 6), (17.6, -14, 6), (20.5, -22, 6), (19, -28, 8), (15.2, -38, 10),
               (15.2, BOTTOM, 3), (-15.0, BOTTOM, 3), (-15.0, -31, 6), (-12.2, -23.6, 4), (-17.0, -19.0, 4), (-24.2, -7.5, 4), (-21, 1, 6), (-13.5, 4, 6)]  # fmt: skip
    shape = plate(outline, 0, thick) + cup(step)
    shape -= box(-7.5, 7.5, -9, -1.7, BOTTOM - 1, TOP_END + ROOM)  # the servo's raised label
    shape -= both(lambda s: box(*sorted((s * 7.4, s * 13)), -step - 1, -step + 1.4, ANKLE + 30.4, TOP_END + ROOM))  # and its case screws
    return shape - screw_holes(HORN, GRIP) - screw_holes(TIES, GRIP) - case_screws(step, 29.0) - rod(0, 0, 7, -1, 2.6)


def spacer(long=WIDE):
    """Holds the two plates apart, with a brass insert for each screw. Print it in the length that fits your servos."""
    shape = box(-13, 13, 0, long, -25.7, -16.6)
    for u, w in TIES:
        shape -= rod(u, w, rules.INSERT["M3"].hole, -1, 7.5) + rod(u, w, rules.INSERT["M3"].hole, long - 7.5, long + 1)
    return shape


def place(solid, plane, out):
    """From the leg's frame to the robot's right leg: plane is its y, out the way t points."""
    return Pos(KNEE[0], plane, KNEE[1]) * (solid if out > 0 else flipped(solid))


def parts():
    """Every part of both lower legs, in robot coordinates."""
    right = {
        "shin_plate": place(outer(), OUTER, -1),
        "shin_inner_plate": place(inner(), INNER, 1),
        "shin_spacer": place(spacer(), INNER, -1),
    }
    return {f"right_{name}": solid for name, solid in right.items()} | {f"left_{name}": flipped(solid) for name, solid in right.items()}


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
