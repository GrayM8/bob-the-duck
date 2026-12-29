import sys
from pathlib import Path

import numpy as np
import pytest
import trimesh
from build123d import Vector

import parts.motion as m
from parts.motion import PARTS

DESIGN = Path(__file__).parents[2] / "body" / "design"
every_part = pytest.mark.parametrize("part", PARTS, ids=lambda p: p.id)


def size(bodies):
    boxes = [b.solid.bounding_box() for b in bodies]
    low = np.min([tuple(b.min) for b in boxes], 0)
    high = np.max([tuple(b.max) for b in boxes], 0)
    return low, high


def inside(part, point):
    return any(s.is_inside(Vector(*point)) for b in part.bodies() for s in b.solid.solids())


def across(out):
    """Two directions square to `out`."""
    out = np.array(out, float)
    a = np.cross(out, [0, 0, 1] if abs(out[2]) < .9 else [1, 0, 0])
    a /= np.linalg.norm(a)
    return a, np.cross(out, a)


@every_part
def test_solids_are_closed_and_light(part):
    total = 0
    for body in part.bodies():
        assert body.solid.is_valid, body.name
        for solid in body.solid.solids():
            v, f = solid.tessellate(.05, .3)
            mesh = trimesh.Trimesh([tuple(p) for p in v], f)
            mesh.merge_vertices(digits_vertex=5)
            assert mesh.is_watertight, body.name
            assert mesh.volume == pytest.approx(solid.volume, rel=.03, abs=.05), body.name
            total += len(f)
    assert total < 20000


@every_part
def test_holes_are_open_with_material_around(part):
    for hole in part.holes:
        at, out = np.array(hole.at), np.array(hole.out)
        assert not inside(part, at - .4 * out), hole
        ring = [at - .4 * out + s * d * (hole.d / 2 + .3) for d in across(out) for s in (-1, 1)]
        assert all(inside(part, p) for p in ring), hole


@every_part
def test_ports_are_on_the_part_and_open(part):
    low, high = size(part.bodies())
    for port in part.ports:
        at, out = np.array(port.at), np.array(port.out)
        assert (at > low - .1).all() and (at < high + .1).all(), port
        assert not any(inside(part, at + d * out) for d in (.5, 3, 6)), port
        assert any(inside(part, at - d * out) for d in np.arange(0, 5, .5)), port


@every_part
def test_rooms_start_at_the_part(part):
    low, high = size(part.bodies())
    for room in part.rooms():
        box = room.solid.bounding_box()
        assert (np.array(tuple(box.max)) > low - .1).all() and (np.array(tuple(box.min)) < high + .1).all(), room.name


def test_servo_size():
    low, high = size(m.STS3215.bodies())
    assert high - low == pytest.approx([45.23, 24.73, 36.5], abs=.02)
    assert low == pytest.approx([-10.11, -12.365, -18.6], abs=.02)
    case = {b.name: b.solid.bounding_box() for b in m.STS3215.bodies()}
    assert case["case, drive side"].max.Z - case["case, back"].min.Z == pytest.approx(35, abs=.06)
    assert inside(m.STS3215, (8.3 + 1.2, 10.25, 15.95)) and not inside(m.STS3215, (8.3 + 1.2, 10.25, 16.05))
    assert inside(m.STS3215, (-7, 0, 14.45)) and not inside(m.STS3215, (-7, 0, 14.55))


def test_horns():
    for part, thick, flange, bore in ((m.DRIVE_HORN, 4.5, 2.5, 3.2), (m.FREE_HORN, 3.1, 2.1, 6.05)):
        low, high = size(part.bodies())
        assert high - low == pytest.approx([19.95, 19.95, thick], abs=.02)
        side = 1 if part is m.DRIVE_HORN else -1
        face = side * max(abs(low[2]), abs(high[2]))
        assert inside(part, (5.5, 5.5, face - side * (flange - .1))) and not inside(part, (5.5, 5.5, face - side * (flange + .1)))
        assert inside(part, (bore / 2 + .1, 0, face - side * .5)) and not inside(part, (bore / 2 - .1, 0, face - side * .5))


def test_horns_fit_the_servo():
    servo = {b.name: b.solid for b in m.STS3215.bodies()}
    drive, free = m.DRIVE_HORN.bodies()[0].solid, m.FREE_HORN.bodies()[0].solid
    for horn in (drive, free):
        for name, solid in servo.items():
            cut = horn & solid
            assert not cut or cut.volume < .01, name


def test_plug_fits_the_socket():
    shell, pins = m.servo_socket()
    plug = m.servo_plug()
    cut = plug & shell
    assert not cut or cut.volume < .01
    box = plug.bounding_box()
    assert (box.size.X, box.size.Y, box.size.Z) == pytest.approx((9.9, 4.7, 9.0), abs=.01)


def test_servo_agrees_with_the_frame():
    """The printed frame is checked against hardware/body/design/frame_spec.py, so the two must say the same."""
    sys.path.insert(0, str(DESIGN))
    import frame_spec as spec
    assert {(x, z) for x, _, z in spec.CASE_HOLES["servo front"]} == set(m.FRONT_HOLES)
    assert {(x, z) for x, _, z in spec.CASE_HOLES["servo back"]} == set(m.BACK_HOLES)
    assert set(spec.HORN_HOLES) == set(m.HORN_HOLES)
    assert m.DRIVE_HORN_FACE == pytest.approx(spec.DRIVE_HORN, abs=.26)
    assert m.FREE_HORN_FACE == pytest.approx(-spec.PASSIVE_HORN, abs=.26)


def test_servo_agrees_with_the_stock_robot():
    """The stock robot's drawing of the case's middle slice."""
    mesh = trimesh.load(DESIGN.parents[2] / "training" / "open_duck" / "wj-wk00-0123middlecase_56.stl")
    long, _, wide = mesh.extents * 1000
    assert (long, wide) == pytest.approx((m.FAR - m.NEAR, 2 * m.SIDE), abs=.02)
