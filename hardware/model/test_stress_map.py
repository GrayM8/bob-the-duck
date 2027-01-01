"""The colors of the viewer's Stress button: does a map say what strength.py found, and does it notice when it's out of date?"""

import json
from types import SimpleNamespace

import numpy as np
import pytest

import check
import shapes
import stress_map
from robot import robot


@pytest.fixture
def bar():
    """A bar of 40 x 4 x 4 mm, cut into tetrahedra. Something touches its left end. The share used grows along it, from 0 to 1."""
    x, y, z = (np.arange(n) * 2.0 for n in (21, 3, 3))
    P = np.stack(np.meshgrid(x, y, z, indexing="ij"), -1).reshape(-1, 3)
    corner = lambda i, j, k: (i * 3 + j) * 3 + k  # noqa: E731
    cubes = [[corner(i + a, j + b, k + c) for a in (0, 1) for b in (0, 1) for c in (0, 1)] for i in range(20) for j in range(2) for k in range(2)]
    T = np.array([[cube[n] for n in one] for cube in cubes for one in ((0, 1, 3, 7), (0, 1, 5, 7), (0, 2, 3, 7), (0, 2, 6, 7), (0, 4, 5, 7), (0, 4, 6, 7))])
    gap = P[:, 0]  # mm from what touches it
    edges = np.array([(corner(0, j, k), corner(1, j, k)) for j in range(3) for k in range(3)])
    body = SimpleNamespace(P=P, T=T, gap=gap, rim=(edges, np.full(9, 0.5)), elsewhere=lambda used: None)
    return body, P[:, :1] / 40


def test_a_box_keeps_the_highest_value_in_it(bar):
    body, used = bar
    found, first = stress_map.in_boxes(body, used)
    along = found[0].max((1, 2))
    right = np.minimum((np.arange(len(along)) + 1 + first[0]) * stress_map.BOX, 40) / 40  # the value at each box's right side
    assert along == pytest.approx(right, abs=0.013) and (along <= right + 1e-6).all()


def test_beside_a_screw_there_are_no_values(bar):
    body, used = bar
    found, _ = stress_map.in_boxes(body, 1 - used)  # highest where something touches it
    assert found.max() == pytest.approx(1 - 1 / 40), "at 1 mm, where the values begin to count, and not at 0"


def test_the_edge_round_a_part_has_its_colors():
    steps = np.zeros((4, 3, 3, 3), np.uint8)
    steps[:, 1, 1, 1] = 50
    wide = stress_map.with_edge(steps)
    assert wide.shape == (4, 7, 7, 7) and wide[0, 3, 3, 1] == 50 and wide[0, 0, 0, 0] == 0


def test_a_small_red_spot_stays_red():
    steps = np.full((4, 5, 5, 5), 30, np.uint8)
    steps[:, 2, 2, 2] = 100
    wide = stress_map.with_edge(steps)
    assert wide[0, 4, 4, 5] == 100 and wide[0, 4, 4, 6] == 30, "its neighbors take it on, and theirs don't"


def test_the_other_leg_is_a_mirror_image():
    ids = {"left_shin_plate", "right_shin_plate", "neck_left_plate", "nod_cheek", "neck_head_link"}
    assert stress_map.shown_by("right_shin_plate", ids) == [("right_shin_plate", False), ("left_shin_plate", True)]
    assert stress_map.shown_by("neck_left_plate", ids) == [("neck_left_plate", False)]
    assert stress_map.shown_by("nod_link", ids) == [("neck_head_link", False), ("nod_cheek", False)]


def test_it_notices_a_part_that_looks_different():
    part = next(item for item in robot().items if item.id == "right_shin_plate")
    solid = check.Solid(part.id, shapes.build(part.part).bodies, part)
    points, sides = solid.pieces[0]
    skin = stress_map.skin(SimpleNamespace(P=points, tris=sides))
    assert not stress_map.another_shape(skin, [solid])
    assert stress_map.another_shape(skin + [0, 0, 1.5], [solid])


def test_another_computer_gets_the_same_mark():
    """Linux and Windows differ in the last digit of a sine, and where one gets 0 the other may get almost 0."""
    assert stress_map.short("(-5.836336673094982, 6.1e-17, 12)") == stress_map.short("(-5.836336673094983, -0.0, 12)")
    assert len({stress_map.short(text) for text in ("(-5.8363, 0.0, 12)", "(-5.8364, 0.0, 12)", "(-5.8363, 0.0, 13)", "(1000000.1, 0.0, 12)", "(1000000.2, 0.0, 12)")}) == 5


def test_every_part_in_the_maps_is_judged_and_in_the_robot():
    from judge_frame import PARTS

    items = {item.id for item in robot().items}
    assert {file.stem for file in stress_map.MAPS.glob("*.npz")} <= set(PARTS)
    assert all(stress_map.shown_by(part, items) for part in PARTS)


def test_it_tells_what_the_verdict_says():
    case = lambda margin, **more: {"margin": margin, "needs": 0, "at": "[1.0, 2.0, 3.0]", "hardest": margin, **more}  # noqa: E731
    verdict = {"steps": case(2.1), "walk": case(5), "getup": case(2.3), "stall": case(2.2), "fall": case(1.6, hardest=1.23), "worst": "fall", "singles": True}
    said = stress_map.told(verdict)
    assert said["worst"] == "fall" and said["kinds"]["fall"] == {"holds": 1.6, "needs": 1.5, "at": [1, 2, 3], "hardest": 1.23, "hardest_needs": 1.2}
    assert said["kinds"]["walk"]["holds"] == 2.1, "ordinary steps come nearer to their limit than the hardest one"


def test_a_selection_of_falls_gives_no_map(tmp_path):
    assert stress_map.write("turn_link", None, {"singles": False}, tmp_path) is None and not list(tmp_path.iterdir()), "it would look stronger than it is"
    assert all(json.loads(str(np.load(file)["about"])).get("all_events", True) for file in stress_map.MAPS.glob("*.npz")), "judge it again with every fall"
