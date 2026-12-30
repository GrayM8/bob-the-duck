"""judge_edges.py has to see the difference between getting over something and hanging at it."""

import pytest

import judge_edges
from judge import Setup, height_at, heights
from sim import WALK

SETUP = Setup(str(WALK), None, servo="measured")


@pytest.mark.parametrize("thing, last", [(("rug", 8), 1.1), (("sill", 10), 0.36), (("wall", 300), 0.4)])
def test_lies_across_his_way(thing, last):
    high = heights(thing)
    assert [float(height_at(x, 0.5, high)) for x in (0.29, 0.31, last - 0.01, last + 0.01)] == [0, thing[1], thing[1], 0]


def test_gets_over_what_is_nothing_and_hangs_at_a_wall():
    over, longest = judge_edges.gets_over((SETUP, ("rug", 1), 0.25, 0, 0))
    assert over and longest < 1
    over, longest = judge_edges.gets_over((SETUP, ("wall", 300), 0.25, 0, 0))
    assert not over and longest > judge_edges.HUNG


def test_sets_off_and_a_wall_stops_him():
    assert judge_edges.sets_off_from((SETUP, "back 0.10", "walked", 0, 15)) < 1.5
    assert judge_edges.sets_off_from((SETUP, "ahead 0.10", "walked into a wall", 0, 15)) == judge_edges.NEVER
    assert judge_edges.sets_off_from((SETUP, "turning left 0.5", "stood", 5, 20)) < 1.5
