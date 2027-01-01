"""What can be seen of a small plate behind a wall, from sides where the answer is plain."""

import os
import sys

import pytest
import trimesh

from seen_screws import shown


def box(size, at, number):
    mesh = trimesh.creation.box(size)
    return mesh.vertices + at, mesh.faces, number


@pytest.mark.skipif(sys.platform == "linux" and "DISPLAY" not in os.environ, reason="drawing needs graphics, and GitHub's computers have none")
def test_each_side_gets_a_picture_of_its_own():
    """A 10 x 6 mm plate stands 5 mm behind a wall that is higher and wider. Number 300 needs both color channels."""
    meshes = [box((1, 40, 40), (0, 0, 0), 0), box((1, 10, 6), (-5, 0, 0), 300)]
    front, behind, left = shown(meshes, [(0, 0), (0, 180), (0, 90)], size=800)
    assert front == {}
    assert behind == {300: pytest.approx(60, rel=0.03)}
    assert left == {300: pytest.approx(6, rel=0.08)}
