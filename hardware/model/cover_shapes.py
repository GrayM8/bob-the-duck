"""Writes the shapes that cover_strength.py calculates with, as STEP files.

    uv run cover_shapes.py FOLDER

Besides each cover alone, groups that hold each other up in a fall: the front half is chest and front belly, joined by the chest's
two lower screws. The back half is tail, middle and rear belly, joined where their edges lean on each other. When the floor hits the
tail, its lower edge leans on the belly's lip. When it hits the belly, that lip moves away from the tail and nothing joins them there:
back_half_apart is for that. behind.npz has the frame parts behind them as triangles, for cover_break.py.
"""

import sys
from pathlib import Path

import numpy as np
from build123d import Box, Circle, GeomType, Plane, Pos, export_step, extrude

from robot import robot

COVERS = "trunk_front", "trunk_mid", "trunk_tail", "battery_latch", "pan_front", "pan_rear", "pan_edge", "neck_collar"
BEHIND = "battery_cradle", "trunk_top_back"
STEEP = np.array((0.9659, 0, -0.2588))  # the way the chest's lower screws point
RIM = -62.0  # x of the tail's front edge. The middle's edge is 0.4 mm in front of it


def one_piece(shape):
    return max(shape.solids(), key=lambda solid: solid.volume)


def front_half(solid):
    joined = solid["trunk_front"].fuse(solid["pan_front"])
    for side in (1, -1):
        seat = np.array((59.55, 35 * side, 53))
        joined = joined.fuse(extrude(Plane(tuple(seat - 8 * STEEP), z_dir=tuple(STEEP)) * Circle(2.2), 8.3), extrude(Plane(tuple(seat - 3 * STEEP), z_dir=tuple(STEEP)) * Circle(4), 0.9))
    return one_piece(joined)


def back_half(solid, leans=True):
    tail = solid["trunk_tail"]
    rim = [face for face in tail.faces() if face.geom_type == GeomType.PLANE and abs(face.center().X - RIM) < 0.05 and face.normal_at().X > 0.9]
    touch = [Pos(-122, side * 45.6, 9.6) * Box(18, 3, 1) for side in (1, -1)]  # tail on the rear belly: its sides
    if leans:
        touch.append(Pos(-147.45, 0, 4.1) * Box(0.7, 70, 2.2))  # and its lower edge, on the belly's lip
    return one_piece(tail.fuse(*[extrude(face, 0.5, dir=(1, 0, 0)) for face in rim]).fuse(solid["trunk_mid"]).fuse(solid["pan_rear"], *touch))


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    items = {item.id: item for item in robot().items}
    solid = {id: items[id].part.bodies()[0].solid for id in COVERS}
    for name, shape in {**solid, "front_half": front_half(solid), "back_half": back_half(solid), "back_half_apart": back_half(solid, leans=False)}.items():
        export_step(shape, str(folder / f"{name}.step"))
        print(f"{name}: {shape.volume / 1000:.1f} cm3")
    triangles = {}
    for id in BEHIND:
        points, corners = items[id].part.bodies()[0].solid.tessellate(0.05)
        triangles |= {f"{id}|v": np.array([tuple(p) for p in points]), f"{id}|f": np.array(corners)}
    np.savez(folder / "behind.npz", **triangles)


if __name__ == "__main__":
    main()
