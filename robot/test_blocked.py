"""Does it notice that it gets nowhere? Without a simulator: speeds are just numbers here."""

import math

import numpy as np
import pytest

from blocked import TICK, Blocked

AHEAD = np.array([0.25, 0.0, 0.0])


class Walk:
    """Somebody who asks for walks, and a floor that gives a share of them."""

    def __init__(self):
        self.rule, self.told, self.now = Blocked(), np.zeros(3), 0.0

    def run(self, seconds, walk, gets, facing=0.0):
        """gets: a share of the walk, or how fast it really goes. Returns when it stopped, or None."""
        start = self.now
        for _ in range(round(seconds / TICK)):
            self.now += TICK
            going = np.array(gets) if np.ndim(gets) else self.told[:2] * gets
            self.told = self.rule.limit(np.array(walk, float), self.told, going, facing)
            if self.rule.way is not None:
                return self.now - start
        return None


@pytest.fixture
def walk():
    return Walk()


@pytest.mark.parametrize("way", [(0.25, 0, 0), (0.1, 0, 0), (-0.1, 0, 0), (0, 0.15, 0), (0.2, -0.1, 0.4)])
def test_stops_when_it_gets_nowhere(walk, way):
    assert walk.run(5, way, 0.9) is None
    assert 1.0 < walk.run(5, way, 0.0) < 1.7
    assert walk.told.tolist() == [0, 0, way[2]]  # it may still turn
    assert walk.rule.way == pytest.approx(math.atan2(way[1], way[0]))


def test_sideways_its_feet_slide_and_count_as_steps(walk):
    assert walk.run(5, (0, 0.15, 0), 0.9) is None
    assert walk.run(5, (0, 0.15, 0), 0.35) > 1
    assert walk.rule.way == pytest.approx(math.pi / 2)


def test_a_stumble_is_no_reason(walk):
    walk.run(3, AHEAD, 0.9)
    for _ in range(5):
        assert walk.run(0.9, AHEAD, 0.0) is None
        assert walk.run(1.5, AHEAD, 0.9) is None


def test_slow_is_not_stuck(walk):
    assert walk.run(20, AHEAD, 0.5) is None
    assert walk.run(20, (0, 0, 0.8), 0.0) is None  # turning on the spot
    assert walk.run(20, (0.03, 0, 0), 0.0) is None


def test_needs_a_moment_to_set_off(walk):
    for _ in range(5):
        assert walk.run(0.7, AHEAD, 0.0) is None
        assert walk.run(0.7, -0.4 * AHEAD, 0.0) is None  # the other way starts over


def test_waits_for_a_new_command_or_another_direction(walk):
    walk.run(5, AHEAD, 0.0)
    for tilted in ((0.25, 0.1, 0), (0.1, 0, 0), (0.3, -0.1, 0.8)):  # still the same way
        assert not walk.rule.limit(np.array(tilted), walk.told, (0, 0), 0.0)[:2].any()
    assert walk.rule.limit(np.zeros(3), walk.told, (0, 0), 0.0).tolist() == [0, 0, 0]
    assert walk.rule.limit(AHEAD, walk.told, (0, 0), 0.0)[0] == 0.25  # let go, and tried again
    assert walk.run(5, AHEAD, 0.0) > 1  # it is still there

    assert walk.rule.limit(np.array([-0.1, 0, 0]), walk.told, (0, 0), 0.0)[0] == -0.1
    walk.run(5, AHEAD, 0.0)
    assert not walk.rule.limit(AHEAD, walk.told, (0, 0), math.radians(40))[:2].any()
    assert walk.rule.limit(AHEAD, walk.told, (0, 0), math.radians(80))[0] == 0.25  # turned away


def test_knows_on_which_side_the_wall_is(walk):
    walk.run(5, AHEAD, (0.05, -0.08), facing=1.0)  # it slides along it to the right
    assert walk.rule.way == pytest.approx(1.0 + math.atan2(0.08, 0.20), abs=0.02)
