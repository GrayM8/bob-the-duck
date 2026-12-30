"""Checks the power board's shape against its own drawing."""

import pytest
import trimesh
from build123d import Compound, Vertex
from parts.power_board import LAYOUT, LOWEST, POWER_BOARD, THICK

BODIES = {b.name: b for b in POWER_BOARD.bodies()}


def box_of(*names):
    return Compound(children=[s for n in names or BODIES for s in BODIES[n].solid.solids()]).bounding_box()


def inside(x, y, z, *names):
    """Whether this place is inside one of these bodies."""
    return any(s.is_inside((x, y, z)) for n in names for s in BODIES[n].solid.solids())


def test_outside():
    sheet = box_of("board")
    assert (sheet.size.X, sheet.size.Y, sheet.size.Z) == pytest.approx((44, 84, THICK), abs=0.01)
    assert (sheet.max.X, sheet.max.Z) == pytest.approx((24, 0), abs=0.01) and LAYOUT["SIZE"] == (84, 44)
    parts = box_of()
    assert parts.max.Z == pytest.approx(19.5, abs=0.05)
    assert parts.min.Z == pytest.approx(-THICK - LOWEST, abs=0.05)
    assert parts.max.X <= 24.01 and abs(parts.min.X + 21.5) < 0.1  # the two sockets at the back stick out 1.5
    assert max(-parts.min.Y, parts.max.Y) <= 42.01
    assert box_of("contacts and wire ends").max.X < 23.5  # 2.4 mm in front of the board the frame has carbon in it, which conducts


def test_the_back_is_low_enough_for_the_tail_cover():
    for name, body in BODIES.items():
        for solid in body.solid.solids():
            where = solid.bounding_box()
            assert where.min.X > -12 or where.max.Z <= 13, name  # behind the robot's x = -97.5


def test_holes_are_where_the_body_expects_them():
    assert sorted(h.at[:2] for h in POWER_BOARD.holes) == [(-16.5, -21.5), (-16.5, 21.5), (16.5, -21.5), (16.5, 21.5)]
    for hole in POWER_BOARD.holes:
        middle = Vertex(hole.at[0], hole.at[1], -THICK / 2)
        assert min(s.distance_to(middle) for s in BODIES["board"].solid.solids()) == pytest.approx(1.6, abs=0.02)


def test_notches_leave_room_for_the_frames_screws():
    for side in (-1, 1):
        for y in (7, 13, 19):
            assert not inside(20.3, side * y, -0.8, "board") and inside(19.7, side * y, -0.8, "board")


def test_left_is_left_and_the_front_is_the_front():
    at = {p.name: p.at for p in POWER_BOARD.ports}
    assert at["left hip"][1] > 30 and at["left knee"][1] > 30 and at["right hip"][1] < -30 and at["right knee"][1] < -30
    assert at["left hip"][0] > at["left knee"][0] and at["neck"][0] > 15 and at["servo data"][0] > 15 and at["head plus"][0] < -20 and at["battery plus"][0] < -19
    switch = box_of("main switch")
    assert -7.8 < switch.min.X and switch.max.X < 12.8 and switch.max.Y < -4 and switch.min.Y > -28


def test_nothing_overlaps():
    """Two bodies may touch, but not sit in each other. Wire ends go through the board and into their parts."""
    names = [n for n in BODIES if n not in ("board", "contacts and wire ends", "cable tie", "fuse blades")]
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            for one in BODIES[a].solid.solids():
                for other in BODIES[b].solid.solids():
                    p, q = one.bounding_box(), other.bounding_box()
                    if min(p.max.X - q.min.X, q.max.X - p.min.X, p.max.Y - q.min.Y, q.max.Y - p.min.Y, p.max.Z - q.min.Z, q.max.Z - p.min.Z) > 0.05:
                        both = one & other
                        assert both is None or sum(s.volume for s in both.solids()) < 0.5, (a, b)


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
