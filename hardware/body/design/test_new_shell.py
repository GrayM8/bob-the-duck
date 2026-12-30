# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""Tests of the outside of the next body, thigh covers and neck cover (design.py --new), on freshly drawn parts.

uv run test_new_shell.py
"""

import math

import check_new_head as c  # first: it knows where hardware/model is

import numpy as np
from parts import printed
from robot import robot

import check
import shapes

DESIGN = printed._design()
THIGH, EDGE = DESIGN["THIGH"], DESIGN["THIGH_EDGE"]
LEAST = 2.0  # mm from anything on a face to the face's edges


def solids(shell):
    items = [item for item in robot(shell=shell).items if item.part.layer == "shell" and item.on in ("trunk", "neck_lower", "left_thigh", "left_bracket")]
    return {item.id: check.Solid(item.id, shapes.build(item.part).bodies, item) for item in items}


def to_edges(x, z):
    """How far a point of the thigh cover's flat outer face is from the nearest edge of that face."""
    found, points = [], DESIGN["ccw"](THIGH)
    for (x0, z0), (x1, z1) in zip(points, points[1:] + points[:1]):
        found.append(((x1 - x0) * (z - z0) - (z1 - z0) * (x - x0)) / math.hypot(x1 - x0, z1 - z0) - EDGE)
    return min(found)


def test_the_hip_ring_and_the_screws_stay_on_their_flat_face():
    new, today = solids("new"), solids("today")
    reach = lambda parts: min(to_edges(x, z) for x, _, z in np.vstack([p for p, _ in parts["left_hip_ring"].pieces]))
    assert reach(new) > LEAST and reach(today) < 0
    x, z = np.array(DESIGN["THIGH_SCREWS"]).T
    rear, front = (to_edges(a, b) - 3.15 for a, b in zip(x, z))
    assert min(rear, front) > LEAST and abs(rear - front) < 0.3


def test_nothing_runs_over_an_edge_of_the_thigh_cover():
    hull = DESIGN["thigh_hull"]()
    # The outer face with its bevel down to the lip round the knee (y 118.4), and the whole bevel above the opening for the shin
    outside = lambda p: (p[:, 1] > 118.5) | (p[:, 1] > 110) & (p[:, 2] > -46)
    faces = {"left_thigh_shell": (0, outside)}
    assert c.folded(solids("new"), hull, faces) == []
    assert c.folded(solids("today"), hull, faces) != []


def test_the_front_panel_of_the_thigh_cover_stays_off_its_open_edge():
    from manifold3d import Manifold

    cover = solids("new")["left_thigh_shell"].whole
    for z, inner in ((13.5, 88.5), (8, 83), (-15, 83), (-37.5, 88.5)):  # where the panel's outline starts at that height
        front = cover ^ Manifold.cube([40, 200, 0.2]).translate([-12, 0, z])
        assert inner - front.bounding_box()[1] > LEAST, z


def test_nothing_new_runs_over_an_edge_of_the_body():
    hull, up = DESIGN["TRUNK"], lambda p: p[:, 2] > 50  # the side vents and the chest cover, above the hip opening
    faces = {"trunk_front": (0, lambda p: up(p) & (p[:, 0] > DESIGN["XF"] + 1)), "trunk_tail": (0, lambda p: up(p) & (p[:, 0] < DESIGN["XT"] - 1))}
    before, after = c.folded(solids("today"), hull, faces), c.folded(solids("new"), hull, faces)
    assert len(after) <= len(before), after


def main():
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name[5:].replace("_", " "))


if __name__ == "__main__":
    main()
