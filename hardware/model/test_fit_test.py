import build123d as b
import pytest

import design_rules as r
import fit_test as f

PRINTS = {plastic: f.pieces(plastic) for plastic in ("nylon", "asa")}
PAGE = (f.Path(f.__file__).parent / "FIT_TEST.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("plastic", PRINTS)
def test_every_piece_is_one_sound_solid_on_the_bed(plastic):
    for name, piece in PRINTS[plastic].items():
        assert piece.is_valid and len(piece.solids()) == 1 and piece.solids()[0].is_manifold, name
        assert piece.bounding_box().min.Z == pytest.approx(0, abs=1e-6), name


@pytest.mark.parametrize("plastic", PRINTS)
def test_it_is_small_and_the_pieces_are_apart(plastic):
    parts = PRINTS[plastic]
    box = b.Compound(children=[b.Part(piece.wrapped) for piece in parts.values()]).bounding_box()
    assert box.size.X <= 105 and box.size.Y <= 105
    assert sum(piece.volume for piece in parts.values()) < 5000  # mm3, about 5 g
    names = list(parts)
    for i, one in enumerate(names):
        for two in names[i + 1 :]:
            assert parts[one].distance_to(parts[two]) > 1.9, (one, two)


def test_the_strip_is_exactly_as_long_as_the_page_says():
    assert all(parts["strip"].bounding_box().size.X == pytest.approx(100, abs=1e-6) for parts in PRINTS.values())


def widths(piece) -> set[float]:
    return {round(2 * face.radius, 2) for face in piece.faces().filter_by(b.GeomType.CYLINDER)}


def test_every_size_in_use_is_on_the_print():
    for plastic, screw, bearing in (("nylon", r.PILOT_TAPPING["M2"], "6804ZZ"), ("asa", r.PILOT["M2"], "6704ZZ")):
        parts = PRINTS[plastic]
        assert {r.INSERT["M3"].hole, screw, r.CLEARANCE["M3"], f.HEAD_POCKET} <= widths(parts["strip"])
        assert {r.INSERT["M3"].hole, f.LYING[plastic]} <= widths(parts["sideways"])
        assert round(r.BEARING[bearing].bore, 2) in widths(parts["ring"])
    assert 19.95 in widths(PRINTS["nylon"]["pin"])


def test_the_screw_hole_over_the_pocket_is_closed_by_one_layer():
    """As in the print files of the robot's parts: test_printing.py has those."""
    post, holes = f.head_pocket()
    solid = post - holes
    middle = [solid.is_inside(b.Vector(0, 0, z)) for z in (1.0, 1.95, 2.05, 2.15, 2.25, 3.9)]
    assert middle == [False, False, True, True, False, False]


def test_the_page_quotes_the_numbers_in_use():
    for words in (f"`INSERT` {r.INSERT['M3'].hole:g}", f"`PILOT_TAPPING` {r.PILOT_TAPPING['M2']:g}", f"`PILOT` {r.PILOT['M2']:g}", f"`BEARING_ROOM` {r.BEARING_ROOM:g}", f"`SNUG` {r.SNUG:g}",
                  ", ".join(f"{d:g}" for d in f.INSERTS), ", ".join(f"{d:g}" for d in f.SCREWS["asa"]), ", ".join(f.name(d) for d in f.SCREWS["nylon"]), f"{f.BEARING_STEP:g} mm deep"):  # fmt: skip
        assert words in PAGE, words
