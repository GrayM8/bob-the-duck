# SPDX-License-Identifier: Apache-2.0
"""Printed parts of the published Open Duck Mini v2 that we changed. By Antoine Pirrone and others,
github.com/apirrone/Open_Duck_Mini, Apache-2.0. The published files in training/open_duck stay as they are: the changes are
made here, by cutting and adding shapes in robot coordinates. Each function says what it changes."""

from functools import partial

import numpy as np

from core import Body, Part, Shape
from parts.printed import BLACK, OPEN_DUCK, STOCK
from parts.printed import _design as design
from parts.printed import SOURCES as DESIGNED

SOURCES = (*DESIGNED, *(STOCK / f"{name}.stl" for name in ("neck_left_sheet", "neck_right_sheet", "roll_motor_top", "roll_motor_bottom")))


def published(file: str, at):
    """A published part as a solid, in robot coordinates."""
    import manifold3d
    import trimesh

    mesh = trimesh.load(STOCK / f"{file}.stl")
    solid = manifold3d.Manifold(manifold3d.Mesh(np.array(mesh.vertices * 1000 + at, np.float32), np.array(mesh.faces, np.uint32)))
    assert solid.status() == manifold3d.Error.NoError, f"{file} isn't a closed shape"
    return solid


def ours(shape):
    """One of our own build123d shapes, ready to add or cut."""
    import manifold3d

    import shapes

    mesh = shapes.mesh_of("", shape)
    solid = manifold3d.Manifold(manifold3d.Mesh(mesh.corners.astype(np.float32), mesh.sides.astype(np.uint32)))
    assert solid.status() == manifold3d.Error.NoError
    return solid


def _bodies(change, file, at, *more) -> list[Body]:
    solid = change(published(file, at), *more).to_mesh()
    return [Body(file, (solid.vert_properties[:, :3].astype(float), solid.tri_verts.astype(int)), BLACK)]


def _part(id: str, name: str, purpose: str, grams: float, note: str, change, file: str, at, *more) -> Part:
    return Part(id=id, name=name, kind="printed", layer="frame", purpose=purpose, bodies=partial(_bodies, change, file, at, *more), grams=grams, material="PLA",
                shape=Shape("maker file", OPEN_DUCK, 0.2, f"The published Open Duck Mini v2 part, changed: {note} Weight estimated from its volume."))  # fmt: skip


# ---------------------------------------------------------------- neck plates
def _with_cover_hole(solid, side: str):
    d = design()
    return solid - ours(d["disc"]("side", d["NECK_SCREW"], 2.1, *((10, 30) if side == "left" else (-30, -10))))


def neck_plate(side: str) -> Part:
    """Changed: a hole for a brass insert, which the screw of the neck cover goes into."""
    return _part(f"neck_{side}_plate_drilled", f"{side.capitalize()} neck plate", "One of two arms that carry the head from the body.", {"left": 6.0, "right": 5.6}[side],
                 "a hole for the insert that holds the neck cover.", _with_cover_hole, f"neck_{side}_sheet", (-19, 0.1, 64.89), side)  # fmt: skip


# ---------------------------------------------------------------- hip blocks
# Both are the same on the left and on the right, only moved over. Seen from the axis the leg turns about: x -19, y 35 on the left.
HIP_SCREWS = [(-36.5, y, 8.22) for y in (24.75, 45.25)]  # where the lower block is screwed to the back of the hip side servo


def _with_cut_corners(solid, side: str):
    """Four slim wedges, 1.6 mm deep and 4.7 long, off the corners that swing past the inside of the body."""
    import manifold3d

    over = 0 if side == "left" else -70
    for ahead in (1, -1):
        for out in (1, -1):
            corner = [(9, 14.5), (14.3, 14.5), (19.2, 12.72), (19.2, 9), (24, 9), (24, 20), (9, 20)]
            points = np.array([(-19 + ahead * a, 35 + over + out * b) for a, b in corner], np.float32)
            wedge = manifold3d.CrossSection([points[:: ahead * out]]).extrude(40).translate((0, 0, 20))
            solid -= wedge
    return solid


def hip_upper(side: str) -> Part:
    """Changed: its corners are cut off at a slant, so it stays 1.2 mm away from the body when the leg turns. It was 0.1 mm."""
    return _part(f"{side}_hip_upper_cut", f"{side.capitalize()} upper hip block", "Hangs the leg from the servo that turns it.", 7.3,
                 "slanted corners, so it doesn't touch the body when the leg turns.", _with_cut_corners, "roll_motor_top", (-19, 0 if side == "left" else -70, 64.99), side)  # fmt: skip


def _with_sunk_screws(solid, side: str):
    import manifold3d

    for x, y, z in HIP_SCREWS:
        cone = manifold3d.Manifold.cylinder(3, 2.0 + 1, 2.0 - 2, 48).rotate((0, 90, 0)).translate((x - 1, y + (0 if side == "left" else -70), z))
        solid -= cone
    return solid


def hip_lower(side: str) -> Part:
    """Changed: countersunk holes for the two screws behind, so their heads don't rub on the hip bracket."""
    return _part(f"{side}_hip_lower_sunk", f"{side.capitalize()} lower hip block", "Holds the leg in the hip bearing.", 7.3,
                 "countersunk holes, so that the screws' heads don't rub on the hip bracket.", _with_sunk_screws, "roll_motor_bottom", (-19, 0 if side == "left" else -70, 64.99), side)  # fmt: skip
