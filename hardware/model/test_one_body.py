"""Tests of the way finder for the cables inside one body."""

import numpy as np
from lead_wire import tightest
from one_body import _corner


def test_a_corner_joins_two_ends_with_one_round_bend():
    a, out, b, into = (np.array(v, float) for v in ((0, 0, 0), (1, 0, 0), (12, 0, 9), (0, 0, -1)))
    line = _corner(a, out, b, into, 5.0)
    assert np.allclose(line[0], a) and np.allclose(line[-1], b)
    assert abs(tightest(line) - 5) < 0.05
    assert line[:, 2].min() > -0.01 and line[:, 0].max() < 12.01  # it cuts the corner, and doesn't swing out
    assert _corner(a, out, b, into, 9.5) is None  # no room for so wide a bend
