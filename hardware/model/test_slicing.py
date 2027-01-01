"""Our settings for the slicer have to be the ones the strength was calculated for, and the covers weigh what it says. None of this needs the slicer."""

import math
import re

import pytest

import printing
import slicing
from layers import HEIGHT, Layers
from parts.plastics import ASA, FILAMENT, WEIGHT, sliced
from strength import Print

AGAIN = "Slice it: uv run slicing.py --get, once, and then uv run slicing.py"


def test_settings_are_what_the_strength_was_calculated_for():
    for name, loops, infill in (("Bob solid", 5, 1.0), ("Bob cover", Print.walls, Print.infill)):
        own = slicing.ours(name)
        assert (int(own["wall_loops"]), float(own["sparse_infill_density"].rstrip("%")) / 100, float(own["layer_height"])) == (loops, infill, HEIGHT)
        if infill < 1:
            for end in ("top", "bottom"):
                assert float(own[f"{end}_shell_layers"]) * HEIGHT == pytest.approx(Print.lids)
    assert {printing.settings(item) for item in printing.items().values()} == {(5, 1.0), (4, 0.4)}


def test_the_slicers_window_can_import_them():
    """It leaves out a file without a version or without the field that says what kind it is, and says nothing."""
    for file in slicing.SETTINGS.glob("Bob *.json"):
        own = slicing.ours(file.stem)
        assert own["name"] == file.stem and own["version"].startswith(slicing.VERSION) and own["inherits"] and own["from"] == "User"
        assert {"process": "print_settings_id", "filament": "filament_settings_id"}[own["type"]] in own


def test_filaments_are_the_ones_in_our_lists():
    for plastic, name in slicing.FILAMENT.items():
        own, how = slicing.ours(name), printing.PLASTICS[plastic].how
        assert float(own["filament_density"][0]) == FILAMENT[plastic]
        for degrees in own.get("nozzle_temperature", ()):
            assert re.search(rf"\b{degrees} °C", how), name


def test_every_cover_weighs_what_the_slicer_says():
    page = dict(line.rsplit(" ", 1) for line in printing.PAGE.read_text(encoding="utf-8").partition(printing.MARK)[2].partition(" -->")[0].split(", "))
    for id, item in printing.items().items():
        if printing.settings(item)[1] == 1:
            continue
        assert id in sliced(), f"the slicer hasn't seen {id}. {AGAIN}"
        assert sliced()[id]["volume"] == pytest.approx(float(page[id]), rel=0.02, abs=0.05), f"{id} has changed. {AGAIN}"
        assert item.part.grams == pytest.approx(sliced()[id]["grams"], abs=0.06), id


def test_solid_parts_weigh_what_the_slicer_says():
    """Within a few percent, as long as they are still the same shape: a frame part may change without being sliced again."""
    for id, item in printing.items().items():
        one = sliced().get(id)
        if one and printing.settings(item)[1] == 1 and one["volume"] > 0.5:
            assert one["volume"] * WEIGHT[item.part.material] == pytest.approx(one["grams"], rel=0.05, abs=0.1), id


def test_the_slicer_leaves_nothing_out():
    for id, one in sliced().items():
        assert not one["missing"] and not one["in_air"], id
        if one["warns"] and id in printing.items():
            assert printing.way(printing.items()[id]).note, f"the slicer has a warning about the shape of {id}. Find out what hangs over, and say it in printing.py"


def gcode(y: float) -> str:
    """Two layers of a box, 4 x 1 mm, in two lines. In the second layer the upper line is at y."""
    head = "; extruder_offset = 0x2\n"
    line = "; FEATURE: Outer wall\n; LINE_WIDTH: 0.5\nG1 X{} Y{} E-.8 F1\nG1 X{} Y{} E.1\n"
    low = line.format(126.25, 125.75, 129.75, 125.75)
    return head + "; Z_HEIGHT: 0.2\n" + low + line.format(126.25, 126.25, 129.75, 126.25) + "; Z_HEIGHT: 0.4\n" + low + line.format(126.25, y, 129.75, y)


def box():
    import manifold3d

    return Layers(manifold3d.Manifold.cube([4, 1, 0.4]), (0, 0, 1))


def test_it_reads_the_lines_and_finds_nothing_wrong():
    lines, used = slicing.read(gcode(126.25))
    assert len(lines) == 2 and used == {"Outer wall": pytest.approx(0.4)}
    assert slicing.drawn(lines[0]["Outer wall"]).area() == pytest.approx(4 * 1, rel=0.08)
    assert slicing.compare(box(), lines) == ([], [])


def test_it_finds_what_starts_in_the_air():
    _, air = slicing.compare(box(), slicing.read(gcode(130.0))[0])
    assert [one["area"] for one in air] == [pytest.approx(1.95, abs=0.1)]


def test_it_finds_a_wall_that_is_left_out():
    import manifold3d

    tall = Layers(manifold3d.Manifold.cube([4, 1, 1.0]), (0, 0, 1))
    whole, half = gcode(126.25).split("; Z_HEIGHT: 0.2\n")[1].split("; Z_HEIGHT")[0], "; FEATURE: Outer wall\n; LINE_WIDTH: 0.5\nG1 X126.25 Y125.75\nG1 X129.75 Y125.75 E.1\n"
    lines, _ = slicing.read("; extruder_offset = 0x2\n" + "".join(f"; Z_HEIGHT: {(k + 1) / 5}\n" + layer for k, layer in enumerate((whole, whole, whole, half, half))))
    missing, air = slicing.compare(tall, lines)
    assert [(one["from"], one["to"]) for one in missing] == [(0.6, 1.0)] and not air


def test_a_plastic_keeps_its_name():
    assert slicing.process(printing.items()["head_hood"]) == "Bob cover" and slicing.process(printing.items()["trunk_top_back"]) == "Bob solid"
    assert printing.items()["trunk_top_back"].part.material == ASA


def test_no_screws_head_sits_on_rings_laid_in_the_air():
    """printing.py closes the hole over such a pocket with a skin, and then the slicer lays straight lines across."""
    fine = {"button_housing",  # the hole for the button's shaft: nothing presses on its rim
            "new_left_shin_guard", "new_right_shin_guard"}  # the wall round its small bosses is laid in rings, and the innermost one lies just inside the pocket. The skin spans the rest
    assert {id for id, one in sliced().items() if one["rings"]} <= fine


def test_it_finds_a_ring_that_is_laid_in_the_air():
    import manifold3d

    def loop(corners, stretch):
        return [(*one, *two, 0.5, stretch) for one, two in zip(corners, corners[1:] + corners[:1])]

    def around(radius, stretch):
        return loop([(10 + radius * math.cos(k * math.pi / 12), 10 + radius * math.sin(k * math.pi / 12)) for k in range(24)], stretch)

    edge, plate = loop([(0.25, 0.25), (19.75, 0.25), (19.75, 19.75), (0.25, 19.75)], 1), manifold3d.Manifold.cube([20, 20, 0.4])
    hole = manifold3d.Manifold.cylinder(1, 1.7, circular_segments=48).translate((10, 10, 0))
    for under, rings in ((3.3, 1), (1.7, 0)):  # a pocket below the hole, or none
        part = Layers(plate - hole - manifold3d.Manifold.cylinder(0.2, under, circular_segments=48).translate((10, 10, 0)), (0, 0, 1))
        lines = {0: {"Outer wall": edge + around(under + 0.25, 2)}, 1: {"Outer wall": edge + around(1.95, 3)}}
        assert len(slicing.hanging(part, lines)) == rings
