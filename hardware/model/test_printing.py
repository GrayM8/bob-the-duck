"""The checks of every part on the printer, on shapes whose answer is known, and whether PRINTING.md is up to date."""

import numpy as np
import pytest
from manifold3d import CrossSection, Manifold

import printing
from closest import over_all_poses
from frame_parts import ALL
from layers import HEIGHT, Layers, turn_up
from overhangs import overhangs
from thin_walls import thin_skins, thin_walls

UP = (0, 0, 1)


def block(x, y, z, at=(0, 0, 0)) -> Manifold:
    return Manifold.cube((x, y, z)).translate(at)


# ---------------------------------------------------------------- walls


def test_a_wall_too_thin_to_print_is_found():
    two = block(10, 10, 5) + block(10, 10, 5, (20, 0, 0)) + block(12, 0.3, 5, (9, 5, 0))  # joined by a wall of 0.3 mm
    (one,) = thin_walls(Layers(two, UP))
    assert one.kind == "wall" and one.wide == pytest.approx(0.3, abs=0.02) and one.long == pytest.approx(10, abs=0.6) and one.above_bed == pytest.approx((0, 5))
    assert one.at[1] == pytest.approx(5.15, abs=0.2) and 9 < one.at[0] < 21
    assert not thin_walls(Layers(block(10, 0.5, 5), UP))
    assert thin_walls(Layers(block(10, 0.5, 5), UP), under=0.8)[0].kind == "loose"


def test_a_knife_edge_is_no_wall_and_a_corner_is_nothing():
    knife = Manifold.extrude(__import__("manifold3d").CrossSection([np.array([(0, 0), (20, 0), (0, 3)], float)]), 5)
    (one,) = thin_walls(Layers(knife, UP))
    assert one.kind == "edge" and one.at[0] > 16
    assert not thin_walls(Layers(block(10, 10, 5).rotate((0, 0, 20)), UP))


def test_a_skin_is_found_whichever_way_it_lies():
    plate = block(20, 20, 5) - block(10, 10, 4.8, (5, 5, 0))
    (one,) = thin_skins(Layers(plate, UP))
    assert one.kind == "skin" and one.area == pytest.approx(100, rel=0.02) and one.at == pytest.approx((10, 10, 4.9), abs=5.2)
    assert not thin_skins(Layers(plate, (1, 0, 0))) and thin_walls(Layers(plate, (1, 0, 0)))


# ---------------------------------------------------------------- what hangs in the air


def test_a_table_needs_support_and_a_bridge_does_not():
    table = block(4, 10, 10) + block(24, 10, 2, (0, 0, 10))
    found = overhangs(Layers(table, UP))
    assert found.area == pytest.approx(190, abs=12) and found.support == pytest.approx(20 * 10 * 10 / 1000, rel=0.05)  # all but the first millimeter
    assert found.hangs[0].above_bed == pytest.approx(10) and found.hangs[0].far == pytest.approx(20, abs=1)
    gate = table + block(4, 10, 10, (20, 0, 0))
    found = overhangs(Layers(gate, UP))
    assert not found.area and found.bridge == pytest.approx(16, abs=0.5)
    assert not overhangs(Layers(table, (0, 0, -1))).area  # upside down it stands


def test_slopes():
    wedge = lambda degrees: Manifold.hull(block(10, 10, 0.2) + block(10 + 10 * np.tan(np.radians(degrees)), 10, 0.2, (0, 0, 10)))
    assert not overhangs(Layers(wedge(45), UP)).area
    assert overhangs(Layers(wedge(72), UP)).area > 200


def test_what_starts_on_nothing():
    hook = block(4, 10, 20) + block(20, 10, 4, (0, 0, 16)) + block(4, 10, 8, (16, 0, 10))
    assert {hang.kind for hang in overhangs(Layers(hook, UP)).hangs if hang.above_bed == pytest.approx(10)} == {"starts in the air"}


# ---------------------------------------------------------------- the gap of two parts


def test_the_gap_of_two_parts():
    import check
    from core import Item, Part, Shape
    from shapes import mesh_of

    def solid(id, at):
        from build123d import Box

        part = Part(id, id, "printed", "frame", "", list, Shape("estimated"), 1)
        return check.Solid(id, [mesh_of(id, Box(10, 10, 10))], Item(id, part, "trunk", "body", at))

    ((gap, pose, on_a, on_b),) = over_all_poses(solid("a", (0, 0, 0)), solid("b", (17, 0, 0)))
    assert gap == pytest.approx(7) and not pose and on_a[0] == pytest.approx(5) and on_b[0] == pytest.approx(12)


# ---------------------------------------------------------------- our parts

# Each part whose strength was calculated, and what of it is printed by itself
JUDGED = {
    "trunk_bottom": ["trunk_bottom"], "trunk_top": ["trunk_top_front", "neck_plate"], "trunk_top_back": ["trunk_top_back"], "battery_cradle": ["battery_cradle"],
    "nod_link": ["neck_head_link", "nod_cheek"], "neck_left_plate": ["neck_left_plate"], "neck_right_plate": ["neck_right_plate"], "head_servo_mount": ["head_servo_mount"],
    "left_hip_upper": ["left_hip_upper"], "left_hip_bracket": ["new_left_hip_bracket"], "left_hip_lower": ["new_left_hip_lower"], "bearing_mount": ["bearing_mount"],
    **{name: [f"new_{name}"] for name in ("right_thigh_outer_plate", "right_thigh_inner_plate", "right_shin_plate", "right_shin_inner_plate", "right_foot_outer_arm", "right_foot_inner_arm", "right_foot_plate")},
}  # fmt: skip


@pytest.mark.parametrize("judged", JUDGED)
def test_parts_lie_the_way_their_strength_was_calculated(judged):
    """Upside down is as good, because the layers lie the same."""
    for id in JUDGED[judged]:
        up = np.array(printing.way_up(printing.items()[id]))
        assert abs(up / np.linalg.norm(up) @ ALL[judged].how.up) == pytest.approx(1, abs=1e-3), f"{id} stands on another side in printing.py than in frame_parts.py"


def test_the_turn_link_stands_tilted():
    """Its file has it turned already. The yoke that is calculated with it lies flat instead, and holds 6.7 in a fall that way: `print_ways.py turn_link --only=-60,21.9,-40,40,180,206 --up 0,0,1`."""
    from build123d import Rot, Vector

    up = (Rot(225, 0, 0) * __import__("build123d").Pos(*ALL["turn_link"].how.up)).position
    assert (up - Vector(0, 0, 1)).length < 1e-3


def test_every_judged_part_is_compared():
    from judge_frame import PARTS

    assert set(PARTS) - {"turn_link"} == set(JUDGED)


def test_every_part_has_a_way_up():
    assert not [id for id in printing.items() if printing.plain(id) not in printing.WAY], "say in printing.py which way is up for them"


@pytest.mark.parametrize("id", ["head_neck_link", "new_right_shin_plate", "head_pad_left", "soft_pad", "trunk_bottom"])
def test_the_print_file_is_what_was_checked(id):
    """The same size, standing on the bed."""
    item = printing.items()[id]
    box, size = printing.print_file(item).bounding_box(), printing.lying(item).size
    assert box.min.Z == pytest.approx(0, abs=1e-3) and (box.size.X, box.size.Y, box.size.Z) == pytest.approx(tuple(size), abs=0.1)


def test_a_screw_hole_over_a_pocket_is_closed_and_nothing_else_is():
    """Only for one layer, and only where a screw's head sits."""
    item = printing.items()["trunk_bottom"]
    before, after, holes = printing.drawn(item), printing.lying(item), printing.skins(item)
    assert sorted(hole.screw for hole in holes) == [f"carrier_screw_{k}" for k in (1, 2, 3, 4)]
    for hole in holes:
        pen = CrossSection.circle(1.5, 24).translate(hole.spot)
        layer = round(hole.low / HEIGHT)
        for part, closed in ((before, (0, 0, 0)), (after, (0, 1, 0))):
            assert [round((pen ^ part.cuts[layer + k]).area() / pen.area()) for k in (-1, 0, 1)] == list(closed)
    assert after.solid.volume() - before.solid.volume() == pytest.approx(4 * 0.2 * np.pi * 1.7**2, rel=0.1)
    assert not printing.skins(printing.items()["trunk_top_front"])  # holes, but no pocket below them
    button = printing.items()["button_housing"]
    assert [hole.screw for hole in printing.pockets(button, printing.drawn(button))] == [""]  # its shaft goes through this one


def test_the_page_is_up_to_date():
    assert not printing.out_of_date(), "run `uv run printing.py` and commit PRINTING.md"


def test_turning_keeps_the_shape():
    for up in ((0, 0, -1), (1, 0, 0), (0.6, -0.8, 0)):
        turn = turn_up(up)
        assert turn @ turn.T == pytest.approx(np.eye(3)) and np.linalg.det(turn) == pytest.approx(1) and turn @ up == pytest.approx((0, 0, 1))
