import math
import sys
from pathlib import Path

import build123d as b
import pytest

import design_rules as r

SIZES = ["M2", "M2.5", "M3", "M4"]
BLOCK = b.Pos(0, 0, -15) * b.Box(60, 60, 30)  # its top is z = 0


def solid(shape, x, y, z):
    return any(s.is_inside(b.Vector(x, y, z)) for s in shape.solids())


def test_every_number_says_where_it_comes_from():
    skip = {"WHY", "FASTEN", "JAKE", "FORUM", "PRUSA", "FLORIDA", "SNAPS", "QIDI", "HUBS", "PRESSFIT"}
    assert {n for n in vars(r) if n.isupper()} - skip == set(r.WHY)
    for name, why in r.WHY.items():
        assert why.links or "Our choice" in why.text or name == "THREAD", name
        assert all(link.startswith("https://") for link in why.links), name


@pytest.mark.parametrize("size", SIZES)
def test_screws_fit_even_when_the_hole_prints_small(size):
    assert r.CLEARANCE[size] - max(r.SHRINKS) > r.THREAD[size]


@pytest.mark.parametrize("size", SIZES)
def test_pilot_holes_give_the_thread_something_to_bite(size):
    core = {"M2": 1.57, "M2.5": 2.01, "M3": 2.46, "M4": 3.24}[size]  # ISO 724: inner thread's smallest width
    assert core < r.PILOT[size] < r.PILOT_SIDEWAYS[size] <= r.THREAD[size] + 0.1
    assert r.PILOT_SIDEWAYS[size] - max(r.SHRINKS) < r.THREAD[size]


def test_pilot_holes_stay_near_the_published_ones():
    """The guide's figures (PETG, PLA) for a hole upright on the printer and one on its side: see WHY["PILOT"]."""
    upright = {"M2": (1.74, 1.84), "M2.5": (2.20, 2.30), "M3": (2.72, 2.72), "M4": (3.55, 3.55)}
    sideways = {"M2": 2.10, "M2.5": 2.50, "M3": 2.90, "M4": 3.75}
    for size, (low, high) in upright.items():
        assert low - 0.021 <= r.PILOT[size] <= high and r.PILOT_SIDEWAYS[size] == sideways[size]
    for size, (low, high) in {"M2": (1.65, 1.80), "M2.5": (2.05, 2.20), "M3": (2.40, 2.55)}.items():
        assert low <= r.PILOT_TAPPING[size] <= high


def test_the_frame_uses_the_same_numbers():
    """hardware/body/design/frame_spec.py has its own table. If this fails, the two have drifted apart."""
    sys.path.insert(0, str(Path(__file__).parents[1] / "body" / "design"))
    import frame_spec as f

    m3, own, m25 = f.SCREW["M3"], f.SCREW["PA2"], f.SCREW["M2.5"]
    assert m3["hole"][1] == r.CLEARANCE["M3"] and m3["room"] == pytest.approx(r.SOCKET["M3"].d + r.HEAD_ROOM)
    assert own["hole"][1] == r.CLEARANCE["M2"] and own["room"] == pytest.approx(r.SOCKET["M2"].d + r.HEAD_ROOM)
    assert m25["hole"][0] <= r.PILOT["M2.5"] <= m25["hole"][2] and m25["wall"] == r.PILOT_WALL["M2.5"]
    assert m25["deep"] == r.BITE * r.THREAD["M2.5"]
    i = r.INSERT["M3"]
    assert (f.INSERT["hole"][1], f.INSERT["deep"], f.INSERT["wall"]) == (i.hole, pytest.approx(i.deep), i.wall)
    for own, k in ((f.BEARING, r.BEARING["6804ZZ"]), (f.HEAD_BEARING, r.BEARING["6704ZZ"])):
        assert (own["inside"], own["outside"], own["wide"]) == (k.inside, k.outside, k.wide)
        assert (own["bore"][1], own["opening"][1]) == (pytest.approx(k.bore), k.opening)
    assert (f.WALL, f.FIT, f.TURN) == (r.WALL, r.SNUG, r.TURNING)


def test_snap_arm_against_the_guides_worked_example():
    """Bayer's guide, example 1: polycarbonate at 2% stretch, 19 long, 9.5 wide, 2.4 deep, 3.28 thick at the root, 32.5 N."""
    r.PLASTIC["PC in the guide"] = r.Plastic(0.02, 1, 1815, 0)
    try:
        assert r.snap_reach(19, 3.28, "PC in the guide", often=False) == pytest.approx(2.4, rel=0.01)
        assert r.snap_length(2.4, 3.28, "PC in the guide", often=False) == pytest.approx(19, rel=0.01)
        assert r.snap_force(19, 3.28, 9.5, 2.4, "PC in the guide") == pytest.approx(32.5, rel=0.02)
    finally:
        del r.PLASTIC["PC in the guide"]


def test_plastics_stretch_less_when_used_often_or_printed_upright():
    for name, p in r.PLASTIC.items():
        assert 0.005 < p.strain() < p.strain(often=False) < 0.04, name
        assert p.strain(upright=True) < p.strain(), name


@pytest.mark.parametrize("d", [1.8, 3.4, 4.2, 32.15])
@pytest.mark.parametrize("up", [(0, 1), (1, 0), (-1, -1)])
def test_a_sideways_hole_gets_a_roof_that_prints(d, up):
    cut = r.hole(d, 8, up)
    assert cut.is_valid and len(cut.solids()) == 1
    n = math.hypot(*up)
    ux, uy = up[0] / n, up[1] / n
    top = max(v.X * ux + v.Y * uy for v in cut.vertices())
    assert d / 2 + 0.09 < top <= d / 2 * math.sqrt(2)
    assert solid(cut, ux * (top - 0.02), uy * (top - 0.02), -4)
    assert not solid(cut, -ux * (d / 2 + 0.05), -uy * (d / 2 + 0.05), -4)
    flat = [e.length for e in cut.edges() if all(abs(v.X * ux + v.Y * uy - top) < 1e-3 for v in e.vertices()) and abs(e.vertices()[0].Z - e.vertices()[1].Z) < 1e-3]
    assert flat and max(flat) <= 1.51


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("up", [None, (0, 1)])
def test_holes_cut_cleanly(size, up):
    cuts = [r.screw_hole(size, 12, h, up=up) for h in ("socket", "flat", None)] + [r.pilot_hole(size, up=up), r.pilot_hole(size, up=up, tapping=size in r.PILOT_TAPPING), r.insert_pocket(size, up=up)]
    for cut in cuts:
        left = BLOCK - cut
        assert left.is_valid and len(left.solids()) == 1 and left.volume < BLOCK.volume


def test_counterbore_and_pocket_sizes():
    m3 = r.screw_hole("M3", 12)
    assert solid(m3, 3.0, 0, -2.9) and not solid(m3, 3.0, 0, -3.1) and solid(m3, 1.65, 0, -11.9)
    pocket = r.insert_pocket("M3")
    assert pocket.bounding_box().min.Z == pytest.approx(-6.7) and pocket.bounding_box().size.X == pytest.approx(5.2, abs=0.01)
    nut = r.nut_pocket("M3")
    assert min(nut.bounding_box().size.X, nut.bounding_box().size.Y) == pytest.approx(5.7, abs=0.01)
    assert r.nut_pocket("M3", slot=10).bounding_box().max.X == pytest.approx(10)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("into", ["insert", "plastic"])
def test_bosses_keep_their_wall(size, into):
    post = r.boss(size, 12, into)
    hole = r.INSERT[size].hole if into == "insert" else r.PILOT[size]
    wall = r.INSERT[size].wall if into == "insert" else r.PILOT_WALL[size]
    assert post.is_valid and len(post.solids()) == 1 and post.bounding_box().size.Z == pytest.approx(12)
    assert (r.boss_width(size, into) - hole) / 2 >= wall - 1e-6
    assert (r.boss_width(size, into, least=True) - hole) / 2 == pytest.approx(wall)
    assert not solid(post, 0, 0, 11) and solid(post, 0, 0, 1)


def test_bearing_seat_holds_only_the_outer_ring():
    left = BLOCK - r.bearing_seat("6804ZZ", deep=5)
    assert left.is_valid and len(left.solids()) == 1
    assert not solid(left, 16.05, 0, -3) and solid(left, 16.1, 0, -3) and solid(left, 13.1, 0, -5.1) and not solid(left, 12.9, 0, -5.1)


def test_snap_hook_and_channel():
    length = r.snap_length(1.0, 2.0)
    hook = r.snap_hook(length, 2.0, 6, 1.0)
    assert hook.is_valid and len(hook.solids()) == 1
    box = hook.bounding_box()
    assert box.size.Y == pytest.approx(6) and box.max.X >= 3 and box.min.Z == pytest.approx(0, abs=1e-6)
    assert solid(hook, 2.2, 0, 0.2)  # the rounded root
    groove = r.cable_channel(1.5, 30, 2)
    assert groove.is_valid and tuple(round(x, 2) for x in groove.bounding_box().size) == (30, 3.5, 2)
