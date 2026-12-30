"""Tests of the way finder for the cables inside one body."""

import numpy as np
from lead_wire import tightest
from one_body import Room, _corner


def test_a_corner_joins_two_ends_with_one_round_bend():
    a, out, b, into = (np.array(v, float) for v in ((0, 0, 0), (1, 0, 0), (12, 0, 9), (0, 0, -1)))
    line = _corner(a, out, b, into, 5.0)
    assert np.allclose(line[0], a) and np.allclose(line[-1], b)
    assert abs(tightest(line) - 5) < 0.05
    assert line[:, 2].min() > -0.01 and line[:, 0].max() < 12.01  # it cuts the corner, and doesn't swing out
    assert _corner(a, out, b, into, 9.5) is None  # no room for so wide a bend


def test_a_wire_that_leaves_the_room_is_noticed():
    """What lies outside counts as free there, so a cable once made a loop straight through the back of the head."""
    from types import SimpleNamespace

    room = Room.__new__(Room)
    room.field = SimpleNamespace(low=np.array([0, 0, 0.0]), step=0.5, far=np.zeros((21, 21, 21)))  # 10 mm each way
    line = np.array([(5, 5, 5), (9.9, 5, 5), (10.4, 5, 5), (5, -0.1, 5.0)])
    assert np.allclose(room.outside(line), line[2:])
