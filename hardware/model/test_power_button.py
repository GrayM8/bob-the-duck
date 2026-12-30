"""The power button: the key moves freely, can't fall out, and a hard push lands on the switch's case."""

import numpy as np
import pytest

import check
import shapes
from robot import robot

OUT = np.array([-1, 0, 1]) / 2**0.5  # straight out of the tail's sloped face
OFF, DEEPEST = 1.0, -0.8  # mm from where the key is while the robot is on: the switch's own travel, from its data sheet


@pytest.fixture(scope="module")
def solids():
    ids = ("button_key", "button_housing", "button_switch", "button_board", "button_light", "trunk_tail", "light_bar", "battery_cradle")
    return {item.id: check.Solid(item.id, shapes.build(item.part).bodies, item) for item in robot().items if item.id in ids}


def moved(mm):
    return np.eye(3), OUT * mm


def bite(solids, a, b, mm):
    """How deep `a`, moved out by mm, cuts into `b`."""
    return check.overlap(solids[b].whole, solids[a].whole, moved(mm))[0]


@pytest.mark.parametrize("mm", np.linspace(DEEPEST, OFF, 7).round(2))
@pytest.mark.parametrize("other", ["button_housing", "trunk_tail", "light_bar"])
def test_the_key_moves_freely(solids, other, mm):
    assert bite(solids, "button_key", other, mm) == 0


def test_it_has_air_all_round(solids):
    """0.2 mm in its guide and more in the tail, so it touches the guide first."""
    for right, up in ((0.15, 0), (-0.15, 0), (0, 0.15), (0, -0.15)):
        way = np.array([0, -1, 0]) * right + np.array([1, 0, 1]) / 2**0.5 * up
        assert check.overlap(solids["button_housing"].whole, solids["button_key"].whole, (np.eye(3), way))[0] == 0
        assert check.overlap(solids["trunk_tail"].whole, solids["button_key"].whole, (np.eye(3), 2 * way))[0] == 0


def test_it_cannot_fall_out(solids):
    assert bite(solids, "button_key", "button_housing", OFF + 0.5) > 0.2


def test_a_hard_push_lands_on_the_switch_case(solids):
    """Not on the works inside it: the rim gets there 0.2 mm after the switch's own end."""
    case = check.Solid("case", [body for body in shapes.build(solids["button_switch"].item.part).bodies if body.name == "case"], solids["button_switch"].item)
    assert check.overlap(case.whole, solids["button_key"].whole, moved(DEEPEST - 0.1))[0] == 0
    assert check.overlap(case.whole, solids["button_key"].whole, moved(DEEPEST - 0.5))[0] > 0.1


def test_the_tail_comes_off_over_it(solids):
    for mm in (0.5, 1, 2, 4, 8, 16):
        for part in ("button_key", "button_housing", "button_light"):
            for off in (0, OFF):
                assert check.overlap(solids["trunk_tail"].whole, solids[part].whole, moved((off if part == "button_key" else 0) - mm))[0] == 0, (part, mm)


def test_no_flat_floor_presses_it(solids):
    """While he is on, the key is no further out than the face round it."""
    key, tail = (shapes.build(solids[id].item.part).corners @ OUT for id in ("button_key", "trunk_tail"))
    assert key.max() <= tail.max() + 0.01
