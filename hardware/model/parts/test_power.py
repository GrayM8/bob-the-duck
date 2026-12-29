"""Checks the power parts against the makers' numbers."""

import pytest
import trimesh
from build123d import Compound, Vertex
from parts import power


@pytest.fixture(scope="module", params=power.ALL, ids=lambda f: f.__name__)
def part(request):
    p = request.param()
    return p, p.bodies()


def size(bodies, only=None):
    b = Compound(children=[s for x in bodies if only is None or x.name in only for s in x.solid.solids()]).bounding_box()
    return b.size.X, b.size.Y, b.size.Z


def test_solids_are_closed_and_light(part):
    p, bodies = part
    triangles = 0
    for b in bodies:
        solids = b.solid.solids()
        assert solids, b.name
        for s in solids:
            assert s.is_valid and s.volume > 0, b.name
            points, faces = s.tessellate(0.05, 0.3)
            mesh = trimesh.Trimesh([tuple(v) for v in points], faces)
            mesh.merge_vertices(digits_vertex=5)
            mesh.update_faces(mesh.nondegenerate_faces())  # rounded corners leave a few flat ones
            assert mesh.is_watertight, b.name
            triangles += len(faces)
    assert triangles < 20000


def test_plugs_and_holes_are_on_the_part(part):
    p, bodies = part
    solids = [s for b in bodies for s in b.solid.solids()]
    for port in p.ports:
        assert min(s.distance_to(Vertex(*port.at)) for s in solids) < 2.9, port.name  # a hollow plug's middle is up to 2.85 from its rim
        assert abs(sum(c * c for c in port.out) - 1) < 1e-6
    for hole in p.holes:
        middle = Vertex(hole.at[0], hole.at[1], hole.at[2] - 0.7)
        assert min(s.distance_to(middle) for s in solids) == pytest.approx(hole.d / 2, abs=0.02)


def test_says_where_it_comes_from(part):
    p, _ = part
    assert p.shape.link.startswith("https://") and p.shape.tolerance
    assert p.purpose.endswith(".")


@pytest.mark.parametrize("make, only, want", [
    (power.battery, ("wrap",), (72, 58, 21)),
    (power.battery, None, (73, 58, 21)),  # 1 mm of wire sticks out
    (power.battery, ("cells",), (65.1, 55.7, 18.5)),
    (power.jack, None, (5.7 + 15.5, 10.8, 10.8)),
    (power.jack, ("threaded shell",), (5.7 + 2.5, 10.8, 10.8)),
    (power.jack_washer, None, (0.5, 10.9, 10.9)),
    (power.power_switch, ("board",), (20.32, 22.86, 1.57)),
    (power.power_switch, ("board", "slider", "switching transistors"), (20.32, 23.76, 1.57 + 2.4)),
    (power.regulator, ("board",), (25.4, 25.4, 1.57)),
    (power.regulator, None, (25.4, 25.4, 6.1 + 1.57 + 1.8)),
    (power.fuse, None, (10.9, 3.8, 8.8 + 7.5)),
    (power.xt30_female, None, (12.4, 10.2, 5.2)),
    (power.xt30_male, None, (13.7, 10.2, 5.2)),
    (power.fuse_holder, ("holder",), (56, 11, 18)),
    (power.charger, ("case",), (43.2, 71.2, 29)),
])
def test_size_matches_the_drawing(make, only, want):
    assert size(make().bodies(), only) == pytest.approx(want, abs=0.06)


def test_nut_is_10_8_from_corner_to_corner():
    _, y, z = size(power.jack_nut().bodies())
    assert max(y, z) == pytest.approx(10.8, abs=0.01)


def test_capacitor_cases():
    for make, height in ((power.servo_capacitor, 20), (power.antenna_capacitor, 16)):
        assert size(make().bodies(), ("sleeve", "top")) == pytest.approx((10, 10, height), abs=0.05)


def test_battery_plug_halves_join():
    female, male = power.xt30_female().bodies(), power.xt30_male().bodies()
    assert size(female + male) == pytest.approx((20.1, 10.2, 5.2), abs=0.01)
    overlap = sum((a.solid & b.solid).volume if (a.solid & b.solid) else 0 for a in female for b in male)
    assert overlap < 0.01


def test_fuse_fits_its_holder():
    from build123d import Pos
    for f in power.fuse().bodies():
        for h in power.fuse_holder().bodies():
            both = Pos(*power.FUSE_IN_HOLDER) * f.solid & h.solid
            assert not both or both.volume < 0.01, (f.name, h.name)


def test_charger_plug_fits_the_jack():
    """Plugged in all the way, the handle stops at the end of the thread and nothing overlaps."""
    from build123d import Pos
    for c in power.charger_plug().bodies():
        for j in power.jack().bodies():
            both = Pos(-power.JACK_THREAD_LENGTH - 0.05, 0, 0) * c.solid & j.solid
            assert not both or both.volume < 0.01, (c.name, j.name)


def test_the_printed_holder_fits_every_board_and_jack_the_drawings_allow():
    from design_rules import SHRINKS, SLIDE
    (width, depth, thick), (wide, deep, slot) = power.SWITCH_BOARD, power.SWITCH_GROOVE
    assert wide - (width + 0.3) >= 2 * SLIDE - 0.05
    assert deep - (depth + 0.3) >= SLIDE
    assert slot - thick >= 2 * SLIDE
    assert power.JACK_HOLE - SHRINKS[1] >= power.JACK_THREAD + 0.3
    assert power.JACK_THREAD_LENGTH - 0.2 - power.JACK_PLATE - power.JACK_WASHER - (power.JACK_NUT + 0.5) >= 0
