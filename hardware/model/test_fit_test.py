import build123d as b
import pytest

import design_rules as r
import fit_test as f

PARTS = f.pieces()


@pytest.mark.parametrize("name", PARTS)
def test_every_piece_is_one_sound_solid_on_the_bed(name):
    piece = PARTS[name]
    assert piece.is_valid and len(piece.solids()) == 1 and piece.solids()[0].is_manifold
    assert piece.bounding_box().min.Z == pytest.approx(0, abs=1e-6)


def test_it_fits_a_small_bed_and_prints_within_the_hour():
    box = b.Compound(children=list(PARTS.values())).bounding_box()
    assert box.size.X <= 180 and box.size.Y <= 180
    assert f.minutes(PARTS) < 60


def test_pieces_are_apart():
    names = list(PARTS)
    for i, one in enumerate(names):
        for two in names[i + 1:]:
            assert PARTS[one].distance_to(PARTS[two]) > 1.9, (one, two)


def test_the_plate_is_exactly_as_long_as_the_page_says():
    assert PARTS["plate"].bounding_box().size.X == pytest.approx(100, abs=1e-6)


def test_every_rule_in_use_is_on_the_print():
    sizes = {(kind, size): sizes for groups in f.ROWS.values() for kind, size, sizes in groups}
    for size in ("M2", "M2.5", "M3"):
        assert r.CLEARANCE[size] in sizes["clearance", size] and r.PILOT[size] in sizes["pilot", size]
    assert r.INSERT["M3"].hole in sizes["insert", "M3"]
    assert {r.SNUG, r.SLIDE, r.FREE} <= set(sizes["slot", ""])
    assert r.BEARING["6804ZZ"].bore == pytest.approx(f.BORES[1]) and r.BEARING["6804ZZ"].pin == pytest.approx(f.PINS[1])


def test_the_holes_are_the_size_on_their_label():
    """Measured on the plate itself: a plug a little smaller fits, one a little bigger touches."""
    round_faces = [x for x in PARTS["plate"].faces().filter_by(b.GeomType.CYLINDER)]
    found = {round(2 * x.radius, 2) for x in round_faces}
    for groups in f.ROWS.values():
        for kind, _, sizes in groups:
            if kind in ("clearance", "pilot", "insert"):
                assert set(sizes) <= found, kind


def test_the_clip_goes_into_its_frame():
    clip, frame = f.snap_pair()
    arms, rails = clip.bounding_box(), frame.bounding_box()
    gap = 14 + 2 * r.SLIDE
    assert arms.size.X >= gap + 2 * f.CATCH - 2 * r.SLIDE - 0.01  # the hooks reach past the rails
    assert rails.size.Y < r.snap_length(f.CATCH, f.ARM) + 0.5  # and come out behind them


def test_the_page_quotes_the_numbers_in_use():
    page = (f.Path(f.__file__).parent / "FIT_TEST.md").read_text(encoding="utf-8")
    for table, name in ((r.CLEARANCE, "CLEARANCE"), (r.PILOT, "PILOT")):
        assert f"`{name}` " + " / ".join(f"{table[s]:.1f}" for s in ("M3", "M2.5", "M2")) in page
    for words in (f"`INSERT` {r.INSERT['M3'].hole:g}, wall {r.INSERT['M3'].wall:g}", f"`NUT_ROOM` {r.NUT_ROOM:g}", f"`SNUG` {r.SNUG:g}, `SLIDE` {r.SLIDE:g}, `FREE` {r.FREE:g}", f"`PILOT_SIDEWAYS` {r.PILOT_SIDEWAYS['M2.5']:g}", f"`BEARING_ROOM` {r.BEARING_ROOM:g}"):
        assert words in page, words
    assert ", ".join(f"{d:g}" for d in f.BORES) in page and ", ".join(f"{d:g}" for d in f.PINS[:2]) in page
