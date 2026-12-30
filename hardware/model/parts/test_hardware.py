import math

import build123d as b
import pytest

import design_rules as rules
from parts import hardware as h

ALL = h.everything()


def size(part):
    box = b.Compound(children=[x.solid for x in part.bodies()]).bounding_box()
    return tuple(round(v, 2) for v in (box.size.X, box.size.Y, box.size.Z)), box


def test_ids_are_different():
    assert len({p.id for p in ALL}) == len(ALL)


@pytest.mark.parametrize("part", ALL, ids=lambda p: p.id)
def test_every_part_is_sound(part):
    count = 0
    for body in part.bodies():
        assert body.solid.is_valid and body.solid.solids() and all(s.is_manifold and s.volume > 0 for s in body.solid.solids()), body.name
        count += len(body.solid.tessellate(0.05, 0.3)[1])
    assert count < 20000
    assert part.grams > 0 and part.purpose.endswith(".") and part.shape.tolerance
    assert part.shape.link or part.shape.truth in ("estimated", "placeholder")
    assert part.shape.note
    box = b.Compound(children=[x.solid for x in part.bodies()]).bounding_box()
    for port in part.ports:  # every port sits on the part and points away from it
        assert all(lo - 0.01 <= v <= hi + 0.01 for lo, v, hi in zip(tuple(box.min), port.at, tuple(box.max)))
        assert math.hypot(*port.out) == pytest.approx(1)


@pytest.mark.parametrize("part", [p for p in ALL if len(p.bodies()) > 1], ids=lambda p: p.id)
def test_pieces_of_a_part_do_not_overlap(part):
    bodies = part.bodies()
    for i, one in enumerate(bodies):
        for two in bodies[i + 1:]:
            both = one.solid & two.solid
            assert not both or sum(s.volume for s in b.Compound(children=list(both) if isinstance(both, list) else [both]).solids()) < 0.02, (one.name, two.name)


def test_screws_match_their_standards():
    for name, table in (("socket", rules.SOCKET), ("button", rules.BUTTON)):
        for s, head in table.items():
            dims, box = size(h.screw(s, 12, name))
            assert dims == (head.d, head.d, 12 + head.h) and box.min.Z == pytest.approx(-12)
    dims, box = size(h.screw("M3", 12, "flat"))
    assert dims == (5.54, 5.54, 12) and box.max.Z == pytest.approx(0)
    assert h.screw("M3", 10).grams == pytest.approx(1.0, abs=0.15)


def test_a_screw_fits_its_hole_and_insert():
    cut = b.Pos(0, 0, -10) * b.Box(20, 20, 20) - b.Pos(0, 0, 0) * rules.screw_hole("M3", 25)
    screw = h.screw("M3", 12).bodies()[0].solid.moved(b.Pos(0, 0, -3))
    assert not (cut & screw)
    i = rules.INSERT["M3"]
    dims, box = size(h.insert("M3"))
    assert dims == (i.d, i.d, i.length) and box.max.Z == pytest.approx(0) and i.deep > i.length


@pytest.mark.parametrize("name, dims", [
    (h.nut("M3"), (6.35, 5.5, 2.4)), (h.washer("M3"), (7, 7, 0.5)), (h.bearing(), (32, 32, 7)), (h.bearing("6704ZZ"), (27, 27, 4)), (h.standoff("M2.5", 10), (5.77, 5, 10)),
    (h.jst("SH", 4), (7, 2.8, 5)), (h.jst("GH", 6), (8.75, 4.15, 5.7)), (h.jst("PH", 2), (5.8, 4.5, 6.85)), (h.jst("XH", 3), (9.8, 5.7, 7.75)), (h.jst("EH", 3), (9.5, 3.8, 6.5)),
    (h.dupont(4), (10.16, 2.54, 14)), (h.ribbon(200, 15, 22, 1.0, 0.5), (200, 16, 0.34)), (h.ferrule("18 AWG"), (2.8, 2.8, 14)),
], ids=lambda v: getattr(v, "id", ""))
def test_outside_sizes(name, dims):
    assert size(name)[0] == pytest.approx(dims, abs=0.02)


def test_servo_plug():
    dims, box = size(h.molex_5264())
    assert dims[0] == pytest.approx(9.9, abs=0.02) and dims[2] == 9 and box.min.Z == pytest.approx(-8)


def test_usb_c():
    shell = h.usb_c_plug().bodies()[0].solid.bounding_box()
    assert (round(shell.size.X, 2), round(shell.size.Y, 2), round(shell.size.Z, 2)) == (8.25, 2.4, 6.65)
    grip = h.usb_c_plug("flat").bodies()[2].solid.bounding_box()
    assert grip.size.X == pytest.approx(12.55) and grip.max.Z == pytest.approx(20)
