"""The lower leg: two shin plates, the spacer between them, and thin shims. In millimeters.

    uv run --project ../../model legs.py       writes STEP files into _out/

Everything is drawn once, for the right leg, and mirrored for the left one. The outer plate sits on the knee
servo's free horn and carries the ankle's cable on its outside. The inner plate sits on the driving horn and
takes the knee's whole twist, so it is the strong one. FRAME.md says what both have to do.
"""

import sys
from pathlib import Path

from build123d import Axis, Box, Cylinder, ExportDXF, Pos, Rot, Unit, export_step

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]

import design_rules as rules  # noqa: E402
import frame_spec as spec  # noqa: E402
from outline import both, box, flipped, octagon, plate, rod, wedge  # noqa: E402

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
GRIP = THICK - 0.5  # under the horn screws' washers, so M3 x 8 reaches 2.6 into a horn
OUT_THICK = 6.0  # the outer plate
SKIN = 0.2  # one printed layer
SUNK = 3.4  # under its horn screws' washers: M3 x 6 reaches 2.1, as deep as the free horn's thread, and the heads lie below the face, so the wires can't rub on them
WASHER = 7.6  # width of the washers' seats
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


def screw_holes(spots, seat, head=rules.BUTTON["M3"].d + rules.HEAD_ROOM, thick=THICK):
    """M3 holes with a flat seat for a round head."""
    return sum((rod(u, w, rules.CLEARANCE["M3"], -20, 20) + rod(u, w, head, seat, thick + 20) for u, w in spots[1:]), rod(*spots[0], rules.CLEARANCE["M3"], -20, 20) + rod(*spots[0], head, seat, thick + 20))


def outer(for_printing=False):
    """On the free horn. An eight-sided head on a narrow neck, because the knee servo's two plugs swing past it. All
    its edges are straight, at 45 degrees where they turn, like the rest of the body."""
    step = -OUTER + SERVO - spec.LAND
    outline = [*octagon(11.1, -90, 135), (8.6, -8.6, 3), (17.5, -17.5, 0), (17.5, -28.0, 0), (15.2, -30.3, 3), (15.2, BOTTOM + 3, 0), (12.2, BOTTOM, 0), (-12.0, BOTTOM, 0),
               (-15.0, BOTTOM + 3, 0), (-15.0, -30.5, 0), (-12.2, -27.7, 4), (-12.2, -23.3, 4), (-21.7, -13.8, 0), (-21.7, -11.8, 0), (-11.1, -1.2, 3)]  # fmt: skip
    shape = plate(outline, 0, OUT_THICK) + cup(step)
    shape -= box(-9.7, 9.7, -9, 0.3, BOTTOM - 1, ANKLE + 30.0)  # the servo's raised rear cover
    # the wires: a channel with a mouth at each end, over the edge at the bottom, and slots for cable ties
    h = WAY / 2
    shape -= plate([(h, -13, 0), (h, -46, 6), (h + 3, BOTTOM - 1, 0), (-h - 3, BOTTOM - 1, 0), (-h, -46, 6), (-h, -18, 6), (-h - 4.5, -13, 0)], WAY_FLOOR, OUT_THICK + 1)
    shape -= Pos(-2.2, OUT_THICK, -13) * Rot(45, 0, 0) * Box(WAY + 4.5, 1.4, 1.4)  # no sharp rim where the cable's loop comes in
    for w in (STRAP,):
        shape -= both(lambda s: box(*sorted((s * (h - 0.5), s * (h + 2.2))), -9, 9, w - 1.7, w + 1.7))
    shape -= screw_holes(HORN, SUNK, WASHER) + screw_holes(TIES, 4.4) + case_screws(step, 32.75)
    for u, w in HORN:  # the washers' seats are open to the sides: the wall left there would be thinner than paper
        out = [side * 8 for side in (u / 7, w / 7)]
        if w >= 0:
            shape -= box(*sorted((u - WASHER / 2 * abs(w / 7), u + out[0] + WASHER / 2 * abs(w / 7))), SUNK, OUT_THICK + 1, *sorted((w - WASHER / 2 * abs(u / 7), w + out[1] + WASHER / 2 * abs(u / 7))))
    if for_printing:  # a skin of one layer closes each horn hole, so the seat over it needs no support. A screw breaks it
        for u, w in HORN:
            shape += rod(u, w, 5, SUNK - SKIN, SUNK)
    for u, w, long, turn in ((-21.7, -12.8, 9, 0), (-16.95, -18.55, 14, -45), (-16.4, -6.5, 14, 45)):  # bevels where it passes the thigh cover's edge
        shape -= Pos(u, OUT_THICK, w) * Rot(0, turn, 0) * Rot(0, 0, 45) * Box(1.7, 1.7, long)
    shape -= rod(0, 0, 8.2, -1, OUT_THICK + 1)  # the end of the servo's rear shaft and its screw
    for u, w in GUARD:
        shape -= rod(u, w, rules.PILOT_TAPPING["M2"], OUT_THICK - 5, OUT_THICK + 1)
    return shape


GUARD = [(10.9, -52.0), (-10.9, -52.0)]  # the shin cover's two screws: more of the servo's own 2 x 6


# Its edges at (17.8, -4.3) to (17.05, -16.5) and (-24.5, -8) to (-13, 3.5) land flat on the soft pads of the inner thigh plate
# when a fall pushes the knee some 4 degrees past its limits.
FAN = [(-9, 11.2, 0), (9, 11.2, 0), (13, 7.2, 0), (13, 0.5, 4), (17.8, -4.3, 0), (17.05, -16.5, 6), (20.5, -19.95, 0), (20.5, -26.0, 0), (15.2, -31.3, 5), (15.2, BOTTOM + 3, 0), (12.2, BOTTOM, 0),
       (-12.0, BOTTOM, 0), (-15.0, BOTTOM + 3, 0), (-15.0, -33.5, 6), (-20.5, -28.0, 0), (-24.5, -13.0, 0), (-24.5, -8.0, 0), (-13, 3.5, 4), (-13, 7.2, 0)]  # fmt: skip


def inner(thick=THICK):
    """On the driving horn. It fans out just below the knee, where the leg bends hardest."""
    step = 3.15
    shape = plate(FAN, 0, thick) + cup(step)
    shape -= box(-7.5, 7.5, -9, -1.7, BOTTOM - 1, TOP_END + ROOM)  # the servo's raised label
    return shape - screw_holes(HORN, GRIP, WASHER) - screw_holes(TIES, 4.4) - case_screws(step, 29.0) - rod(0, 0, 7, -1, 2.6)


METAL = 1.6  # 0.063 inch, a stock size. Then 2 x 8 screws reach 3.25 into the servo; through 2 mm they would reach too little


def metal_plate():
    """The inner plate cut from 6061-T6 aluminum, if carbon nylon should disappoint. Takes M3 x 5 on the horn, M3 x 8
    into the spacer and 2 x 8 into the servo."""
    shape = plate(FAN, 0, METAL) - rod(0, 0, 7, -1, 9)
    for u, w in HORN + TIES:
        shape -= rod(u, w, rules.CLEARANCE["M3"], -1, 9)
    return shape - both(lambda s: rod(s * 10.25, ANKLE + 29.0, rules.CLEARANCE["M2"], -1, 9))


def metal_pad():
    """What the metal plate lacks: the printed cup that holds the ankle servo's end, 3.15 thick."""
    return inner() & box(-60, 60, -20, 0, -100, 60)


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


def shim(thick=0.4):
    """Goes between a free horn and its plate or arm, if the horns of the real servos stand closer together than we think."""
    return rod(0, 0, 20, 0, thick) - rod(0, 0, 8.2, -1, 9) - sum((rod(u, w, rules.CLEARANCE["M3"], -1, 9) for u, w in HORN[1:]), rod(*HORN[0], rules.CLEARANCE["M3"], -1, 9))


def knee_pad():
    """A soft stop for the ends of the knee's travel, of TPU. Two of them click into the inner thigh plate, where the
    inner shin plate's edge arrives 3.5 degrees past each limit. Drawn with its pegs up."""
    return box(-4.5, 4.5, 0, THICK, -2.5, 0) + both(lambda s: Pos(s * 2.5, THICK / 2, 1.9) * Cylinder(1.55, 4.2))


def spare():
    """What isn't on the robot: the outer plate as it goes to the printer, the aluminum version of the inner plate, and a
    shim. The left metal plate is the right one turned over."""
    right = {"shin_plate_for_printing": place(outer(for_printing=True), OUTER, -1), "shin_metal_plate": place(metal_plate(), INNER, 1), "shin_metal_pad": place(metal_pad(), INNER, 1)}
    return {"horn_shim": shim(), "knee_pad": knee_pad()} | {f"right_{name}": solid for name, solid in right.items()} | {f"left_{name}": flipped(solid) for name, solid in right.items()}


def main():
    out = HERE / "_out"
    out.mkdir(exist_ok=True)
    sheet = ExportDXF(unit=Unit.MM)  # for a laser cutter, such as SendCutSend
    face = (Rot(90, 0, 0) * metal_plate()).faces().sort_by(Axis.Z)[-1]
    sheet.add_shape(Pos(0, 0, -face.center().Z) * face)
    sheet.write(out / "shin_metal_plate.dxf")
    for name, solid in (parts() | spare()).items():
        assert solid.is_valid and len(solid.solids()) == 1, name
        export_step(solid, str(out / f"{name}.step"))
        size = solid.bounding_box().size
        print(f"{name:24} {solid.volume / 1000:5.1f} cm3   {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm")


if __name__ == "__main__":
    main()
