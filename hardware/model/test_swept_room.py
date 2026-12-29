"""The sweep against shapes whose room can be worked out by hand."""

import numpy as np

from swept_room import swept

JOINT = {"at": [0, 0, 0], "axis": [0, 0, 1], "min": -30.0, "max": 30.0}


def test_a_turning_point_leaves_an_arc_without_gaps():
    grid, first = swept(np.array([[40, 0, 5]]), JOINT, 1.0)
    cells = np.argwhere(grid) + first
    assert np.abs(np.linalg.norm(cells[:, :2], axis=1) - 40).max() < 0.75
    assert set(cells[:, 2]) == {5}
    assert set(range(-20, 21)) == set(cells[:, 1])  # 40 * sin(30 degrees)


def test_only_what_is_in_the_box_counts():
    box = np.array([30, 0, 0]), np.array([45, 10, 10])
    grid, first = swept(np.array([[40, 0, 5], [40, 0, 50]]), JOINT, 1.0, box)
    assert grid.shape == (16, 11, 11) and tuple(first) == (30, 0, 0)
    assert grid.any() and not grid[:, :, 6:].any()


def test_a_finer_step_gives_the_same_room():
    coarse, a = swept(np.array([[20, 0, 0]]), JOINT, 2.0)
    fine, b = swept(np.array([[40, 0, 0]]), JOINT, 1.0)
    assert np.allclose((np.argwhere(coarse) + a).max(0) * 2.0, (np.argwhere(fine) + b).max(0), atol=2)
