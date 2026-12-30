"""Holds the head's rear bearing. In millimeters, robot coordinates.

    uv run --project ../../model bearing.py       writes a STEP file into _out/

One flat piece round the bearing, as wide at the top as the two screws that come down through the back of the new
head. It prints lying on its back, so the bore comes out round and no load pulls its layers apart. It could be part
of the head's back, but then a bore that comes out too tight would cost a new back instead of these 6 grams.
"""

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]

import design_rules as rules  # noqa: E402
import frame_spec as spec  # noqa: E402
from build123d import Axis, Box, Cone, Cylinder, Plane, Polyline, Pos, Rot, chamfer, export_step, extrude, make_face  # noqa: E402
from outline import rounded  # noqa: E402

SEAT = next(seat for seat in spec.SEATS if seat.part == "bearing_mount")
X, Y, Z = SEAT.at  # the shoulder the bearing rests on, and the middle of the bearing
BORE, OPENING = SEAT.bearing["bore"][1], SEAT.bearing["opening"][1]  # the opening is behind the bearing: only its outer ring may be touched
FRONT = X + SEAT.bearing["wide"]  # the head's link is just in front
SCREWS = [(screw.at[0], screw.at[1]) for screw in spec.SCREWS if screw.id in ("B1", "B2")]
TOP = 214.6  # where the posts of the head's back rest
WALL = 2.6  # round the bearing
LIP = 2.0  # behind it
INSERT = rules.INSERT["M3"]
BACK = SCREWS[0][0] - INSERT.hole / 2 - INSERT.wall  # the brass inserts need this much plastic behind them. The speaker is 2.5 further back
DEEP = 8.6  # of the holes for the inserts: the screws reach 7.6 down
TIES = [(s * 18.0, 205.0) for s in (1, -1)]  # y, z of two holes for 2.5 mm cable ties: they hold the USB cables against the front


def along(d, x0, x1):
    """A rod on the bearing's axis."""
    return Pos((x0 + x1) / 2, Y, Z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0)


def bearing_mount():
    out = BORE / 2 + WALL
    ear = 23.5 + 5.0
    half = [(8.0, -out, 0), (out, -9.0, 0), (out, 5.0, 8), (ear, 12.0, 4), (ear, TOP - Z, 0), (15.0, TOP - Z, 1.5), (11.0, out + 0.5, 0)]  # between the screws the top dips to the ring
    outline = [*half, *[(-a, b, r) for a, b, r in reversed(half)]]
    face = Plane((BACK, 0, Z), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    shape = extrude(face * rounded([(a, b, r) for a, b, r in outline]), FRONT - BACK)
    shape = chamfer(shape.edges().group_by(Axis.X)[0], 0.6)  # the first layers spread a little
    for s in (1, -1):  # the USB cables turn round these edges, so each slopes away over 5 mm
        shape -= extrude(Pos(0, 0, Z) * make_face(Polyline((FRONT, s * (ear - 5)), (FRONT + 1, s * (ear - 5)), (FRONT + 1, s * (ear + 1)), (FRONT - 2.4, s * (ear + 1)), close=True)), 60, both=True)
    shape -= along(OPENING, BACK - 1, FRONT) + along(BORE, X, FRONT + 1)
    shape -= Pos(FRONT - 0.3, Y, Z) * Rot(0, 90, 0) * Cone(BORE / 2, BORE / 2 + 0.6, 0.6)  # leads the bearing in
    deep = X - LIP - BACK  # behind the lip nothing touches the bearing, so there the hole widens at 45 degrees and prints without supports
    shape -= Pos(BACK + deep / 2, Y, Z) * Rot(0, 90, 0) * Cone(OPENING / 2 + deep, OPENING / 2, deep)
    for x, y in SCREWS:
        shape -= Pos(x, y, TOP - DEEP / 2) * Cylinder(INSERT.hole / 2, DEEP)
    for y, z in TIES:  # each goes over the top, and in a groove down the back: the speaker is close there
        shape -= Pos(0, y, z) * Box(200, 3.2, 1.8) + Pos(BACK, y, (z + TOP) / 2) * Box(2.6, 3.2, TOP - z + 1)
    return shape


def main():
    out = HERE / "_out"
    out.mkdir(exist_ok=True)
    shape = bearing_mount()
    assert shape.is_valid and len(shape.solids()) == 1
    export_step(shape, str(out / "bearing_mount.step"))
    size = shape.bounding_box().size
    print(f"bearing_mount {shape.volume / 1000:.1f} cm3   {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm")


if __name__ == "__main__":
    main()
