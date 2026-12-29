import numpy as np
import pytest

from core import turn_for, turned


def test_turn_is_about_fixed_axes_x_then_y_then_z():
    # A part's own x axis: the turn about x leaves it, the turn about y sends it down, and the
    # turn about the fixed z then can't move it. About its own axes it would end up along y.
    assert turned((90, 90, 90)) @ [1, 0, 0] == pytest.approx([0, 0, -1])
    assert turned((90, 0, 90)) @ [0, 1, 0] == pytest.approx([0, 0, 1])
    assert turned((90, 90, 0)) @ [0, 1, 0] == pytest.approx([1, 0, 0])


def test_turn_matches_build123d():
    from build123d import Extrinsic, Location, Vertex

    turn = (20, -35, 70)
    placed = Vertex(1, 2, 3).moved(Location((4, 5, 6), turn, Extrinsic.XYZ))
    assert tuple(placed.center()) == pytest.approx(turned(turn) @ [1, 2, 3] + [4, 5, 6])


@pytest.mark.parametrize("turn", [(0, 0, 0), (10, 20, 30), (-90, 0, 180), (170, -60, -45), (30, 90, 0), (30, -90, 0)])
def test_turn_for_undoes_turned(turn):
    matrix = turned(turn)
    assert turned(turn_for(matrix[:, 0], matrix[:, 1])) == pytest.approx(matrix, abs=1e-6)
