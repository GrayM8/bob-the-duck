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
        assert sum(inside(part, p) for p in ring) >= 3, hole  # some are open on one side


@every_part
def test_ports_are_on_the_part_and_open(part):
    low, high = size(part.bodies())
    for port in part.ports:
        at, out = np.array(port.at), np.array(port.out)
        assert (at > low - .1).all() and (at < high + .1).all(), port
        assert not any(inside(part, at + d * out) for d in (.5, 3, 6)), port
        assert any(inside(part, at - d * out) for d in np.arange(0, 13, .5)), port


@every_part
def test_rooms_start_at_the_part(part):
    low, high = size(part.bodies())
    for room in part.rooms():
        box = room.solid.bounding_box()
        assert (np.array(tuple(box.max)) > low - .1).all() and (np.array(tuple(box.min)) < high + .1).all(), room.name


@pytest.mark.parametrize("part, wanted, spare", [
    (m.SERVO_CABLE, (9.9, 6.2, 168), .01), (m.SERVO_ADAPTER, (42, 34.35, 14.55), .1), (m.IMU, (25.4, 25.4, 4.6), .1), (m.WAGO_5, (29.9, 18.6, 8.3), .01),
    (m.XL330, (34, 20, 23), .1),
], ids=lambda v: getattr(v, "id", ""))
def test_outside_size(part, wanted, spare):
    low, high = size(part.bodies())
    assert high - low == pytest.approx(wanted, abs=spare)


def test_small_servos():
    """TowerPro: 22.8 and 12.6 for the case, 32.5 over the ears, 26.7 tall, 16 under the ears, 34.5 with an arm. ROBOTIS: 26 with the horn."""
    case = {b.name: b.solid.bounding_box() for b in m.SG92R.bodies()}
    upper, lower = case["case, upper half with ears"], case["case, lower half"]
    assert (lower.size.X, upper.size.Y, upper.size.X) == pytest.approx((22.8, 12.6, 32.5), abs=.01)
    assert (upper.max.Z - lower.min.Z, -lower.min.Z) == pytest.approx((26.7, 16), abs=.01)
    assert size(m.SG92R_ARM.bodies())[1][2] - lower.min.Z == pytest.approx(34.5)
    assert size(m.XL330_HORN.bodies())[1][2] - size(m.XL330.bodies())[0][2] == pytest.approx(26)


def test_board_holes():
    """The makers give the distance between the holes."""
    for holes, wide, deep in ((m.ADAPTER_HOLES, 37, 28), (m.IMU_HOLES, 20.32, 20.32)):
        assert np.ptp(holes, 0) == pytest.approx((wide, deep))


@pytest.mark.parametrize("part", [m.STS3215, m.STS3250, m.ST3235], ids=lambda p: p.id)
def test_servo_size(part):
    low, high = size(part.bodies())
    assert high - low == pytest.approx([45.23, 24.73, 36.5], abs=.02)
    assert low == pytest.approx([-10.11, -12.365, -18.6], abs=.02)
    case = {b.name: b.solid.bounding_box() for b in part.bodies()}
    assert case["case, drive side"].max.Z - case["case, back"].min.Z == pytest.approx(35, abs=.06)
    assert inside(part, (8.3 + 1.2, 10.25, 15.95)) and not inside(part, (8.3 + 1.2, 10.25, 16.05))
    assert inside(part, (-7, 0, 14.45)) and not inside(part, (-7, 0, 14.55))


def test_horns():
    for part, thick, flange, bore in ((m.DRIVE_HORN, 4.5, 2.5, 3.2), (m.FREE_HORN, 3.1, 2.1, 6.05)):
        low, high = size(part.bodies())
        assert high - low == pytest.approx([19.95, 19.95, thick], abs=.02)
        side = 1 if part is m.DRIVE_HORN else -1
        face = side * max(abs(low[2]), abs(high[2]))
        assert inside(part, (5.5, 5.5, face - side * (flange - .1))) and not inside(part, (5.5, 5.5, face - side * (flange + .1)))
        assert inside(part, (bore / 2 + .1, 0, face - side * .5)) and not inside(part, (bore / 2 - .1, 0, face - side * .5))


@pytest.mark.parametrize("part", [m.STS3215, m.STS3250], ids=lambda p: p.id)
def test_horns_fit_the_servo(part):
    servo = {b.name: b.solid for b in part.bodies()}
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


def test_plug_goes_into_every_servo_socket():
    """The wires keep their order: data to data, ground to ground."""
    x = {name: x for name, x, _ in m.WIRES}
    assert [x[name] for name in m.PLUG_PINS] == [-2.5, 0, 2.5]
    turn = m.Location((0, 0, 0), m.PLUG_TURN["servo"], m.Extrinsic.XYZ)
    for sx, sy in m.SOCKETS:
        plug = m.Pos(sx, sy, -m.FACE) * turn * m.servo_plug()
        for body in m.STS3215.bodies():
            cut = plug & body.solid
            assert not cut or cut.volume < .02, body.name
        ground = m.Pos(sx, sy, -m.FACE) * turn * m.Pos(x["GND"], 0, 0)
        assert ground.position.Y == pytest.approx(sy - 2.5)  # G is at the lower y on Feetech's drawing
    sockets = next(b.solid for b in m.STS3215.bodies() if b.name == "sockets").bounding_box()
    assert (sockets.min.X, sockets.max.X) == pytest.approx((11.5, 16.3), abs=.1)  # on the drawing 11.55 to 16.2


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
