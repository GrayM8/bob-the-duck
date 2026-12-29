"""The shapes other tools measure must be whole, in the right place, and move with the joints."""

import numpy as np

from sim_shapes import BODIES, Mover, robot_shapes, straight
from sim import build_model, our_robot

MODEL = build_model(our_robot())
SHAPES = robot_shapes(MODEL)


def test_every_link_has_a_shape():
    assert {shape.link for shape in SHAPES} == set(BODIES)
    assert {shape.kind for shape in SHAPES} == {"shell", "frame", "servo", "electronics"}


def test_electronics_are_where_the_file_says():
    for part in our_robot()["part"]:
        points = next(shape.points for shape in SHAPES if shape.name == part["name"])
        assert np.allclose((points.min(0) + points.max(0)) / 2, part["at"], atol=0.01)
        assert np.allclose(np.ptp(points, axis=0), part["size"], atol=0.01)


def test_shapes_follow_their_joints():
    mover = Mover(MODEL)
    for turn, shift in mover(straight(MODEL)).values():
        assert np.allclose(turn, np.eye(3)) and np.allclose(shift, 0)

    places = mover(straight(MODEL, left_knee=1.0))
    assert np.allclose(places["left_thigh"][0], np.eye(3))
    turned = np.degrees(np.arccos((np.trace(places["left_foot"][0]) - 1) / 2))
    assert np.isclose(turned, np.degrees(1.0))
    knee = straight(MODEL).joint("left_knee").xanchor - straight(MODEL).body("base").xpos
    turn, shift = places["left_shin"]
    assert np.allclose(turn @ (knee * 1000) + shift, knee * 1000)
