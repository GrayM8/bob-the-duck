"""Checks the power board's shape against its own drawing."""

import pytest
import trimesh
from build123d import Compound, Vertex
from parts.power_board import HOLDER, LAYOUT, LOWEST, POWER_BOARD, THICK

BODIES = {b.name: b for b in POWER_BOARD.bodies()}


def box_of(*names):
    return Compound(children=[s for n in names or BODIES for s in BODIES[n].solid.solids()]).bounding_box()


def test_outside():
    sheet = box_of("board")
    assert (sheet.size.X, sheet.size.Y, sheet.size.Z) == pytest.approx((40, 50, THICK), abs=0.01)
    assert LAYOUT["SIZE"] == (50, 40)
    parts = box_of(*[n for n in BODIES if "wire" not in n])
    assert parts.max.Z == pytest.approx(HOLDER[2] + 8.8, abs=0.05)  # the fuse is the tallest
    assert parts.min.Z == pytest.approx(-THICK - LOWEST, abs=0.05)
    assert parts.max.X <= 20.01 and abs(parts.min.X + 21.5) < 0.1  # the two sockets at the back stick out 1.5
    assert max(-parts.min.Y, parts.max.Y) <= 25.01


def test_holes_are_where_the_body_expects_them():
    assert sorted(h.at[:2] for h in POWER_BOARD.holes) == [(-16.5, -21.5), (-16.5, 21.5), (16.5, -21.5), (16.5, 21.5)]
    for hole in POWER_BOARD.holes:
        middle = Vertex(hole.at[0], hole.at[1], -THICK / 2)
        assert min(s.distance_to(middle) for s in BODIES["board"].solid.solids()) == pytest.approx(1.6, abs=0.02)


def test_left_is_left_and_the_front_is_the_front():
    at = {p.name: p.at for p in POWER_BOARD.ports}
    assert at["left hip"][1] > 15 and at["left ankle"][1] > 15 and at["right hip"][1] < -15 and at["right ankle"][1] < -15
    assert at["left hip"][0] > at["left ankle"][0] and at["neck"][0] > 10 and at["head plus 1"][0] < -20 and at["battery plus"][0] < -10
    assert at["plug sensor"][1] >= 8.2  # the slide switch stands behind the middle of the board


def test_every_part_has_a_shape():
    assert len(BODIES["chips"].solid.solids()) >= 15 and len(BODIES["small parts"].solid.solids()) >= 40


def test_solids_are_closed_and_light():
    triangles = 0
    for body in BODIES.values():
        for solid in body.solid.solids():
            assert solid.is_valid and solid.volume > 0, body.name
            points, faces = solid.tessellate(0.05, 0.3)
            mesh = trimesh.Trimesh([tuple(v) for v in points], faces)
            mesh.merge_vertices(digits_vertex=5)
            mesh.update_faces(mesh.nondegenerate_faces())
            assert mesh.is_watertight, body.name
            triangles += len(faces)
    assert triangles < 20000


def test_plugs_are_on_the_part():
    solids = [s for b in BODIES.values() for s in b.solid.solids()]
    for port in POWER_BOARD.ports:
        assert min(s.distance_to(Vertex(*port.at)) for s in solids) < 2.9, port.name
