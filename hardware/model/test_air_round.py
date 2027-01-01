"""The air round a part: the same gaps as the exact check finds, and what is inside another part counts as less than nothing."""

import numpy as np
import pytest

import check
import closest
import shapes
from air_round import REACH, Air, surface
from robot import robot


@pytest.fixture(scope="module")
def items():
    return {item.id: item for item in robot().items}


@pytest.fixture(scope="module")
def bracket(items):
    return check.Solid("left_hip_bracket", shapes.build(items["left_hip_bracket"].part).bodies, items["left_hip_bracket"])


@pytest.mark.parametrize("other", ["battery_cradle", "left_hip_bearing"])
def test_it_finds_the_same_gap_as_the_exact_check(items, bracket, other):
    """Both move past the bracket, with two joints between them."""
    gap, _, spot, _ = closest.over_all_poses(bracket, check.Solid(other, shapes.build(items[other].part).bodies, items[other]))[0]
    points = surface(bracket.pieces)
    (name, found, _), = Air(items["left_hip_bracket"], points[(abs(points - spot) < 4).all(1)], {other}).closest()
    assert name == other and gap - 0.02 <= found <= gap + 0.1


def test_inside_a_part_there_is_less_than_no_air(items):
    """In the round pin of the lower hip block, 1 mm above its end, then 2 mm below it, and far away."""
    end = check.Solid("block", shapes.build(items["left_hip_lower"].part).bodies, items["left_hip_lower"]).low[2]
    gap = Air(items["left_hip_upper"], np.array([[-19, 35, end + up] for up in (1, -2, -50)]), {"left_hip_lower"}).gap
    assert gap == pytest.approx([-1, 2, REACH], abs=0.02)


def test_it_sees_the_wires(items):
    """The knee's cable passes close behind the rear arm. That was once missed."""
    spots = np.array([[x, 51.0, 11.0] for x in np.arange(-56, -50, 0.5)])
    found = Air(items["left_hip_bracket"], spots, {"left_knee_cable"}).closest()
    assert found and found[0][0] == "left_knee_cable" and found[0][1] < 1
