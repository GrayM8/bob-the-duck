import math

import pytest
from course import TICK, Course


class Walk:
    """A walk that turns as fast as it is asked, plus what it drifts and swings."""

    def __init__(self, drifts=0.0, swings=0.0):
        self.course, self.drifts, self.swings = Course(), drifts, swings
        self.looks, self.turning, self.time = 0.0, 0.0, 0.0

    def go(self, seconds, told=0.0, by_hand=None) -> list[float]:
        """by_hand: rad/s that somebody turns it. Returns everything the walk was asked."""
        asked = []
        for _ in range(round(seconds / TICK)):
            asked.append(self.course.step(told, self.turning))
            swing = self.swings * math.sin(2 * math.pi * self.time / 0.5)
            self.turning = asked[-1] + self.drifts + swing if by_hand is None else by_hand
            self.looks += self.turning * TICK
            self.time += TICK
        return asked


@pytest.mark.parametrize("drifts", [-0.12, 0.12])
def test_a_walk_that_drifts_goes_straight(drifts):
    bob = Walk(drifts)
    bob.go(10)
    early = bob.looks
    bob.go(10)
    assert bob.looks == pytest.approx(early, abs=math.radians(0.5))
    assert abs(bob.looks) < math.radians(9)


def test_swinging_with_every_step_changes_nothing():
    asked = Walk(swings=1.0).go(10)
    assert max(map(abs, asked[len(asked) // 2 :])) < 0.02


def test_does_nothing_while_he_is_told_to_turn():
    assert set(Walk(drifts=0.1).go(5, told=0.5)) == {0.5}


@pytest.mark.parametrize("told, by_hand", [(0.8, None), (0.0, 1.0), (0.0, -0.6)])
def test_goes_on_from_where_he_looks_after_a_turn(told, by_hand):
    bob = Walk()
    bob.go(3)
    bob.go(2, told, by_hand)
    after = bob.looks
    bob.go(10)
    assert bob.looks == pytest.approx(after, abs=math.radians(3))


def test_turned_slowly_by_hand_he_turns_back_a_little_at_most():
    bob = Walk()
    bob.go(20, by_hand=0.3)
    after = bob.looks
    bob.go(20)
    assert 0 < after - bob.looks < math.radians(14)


def test_does_not_turn_harder_and_harder_when_something_holds_him():
    assert max(Walk().go(30, by_hand=-0.2)) <= Course.MOST
