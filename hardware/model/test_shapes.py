"""Triangles from other computers differ in the last digit. They have to be joined the same way everywhere."""

import numpy as np

import shapes


def test_points_that_differ_in_the_last_digit_are_joined():
    # A tetrahedron with corners half a step off the grid, each side with corners of its own, a hair apart.
    corners = np.array([[0.0005, 0, 0], [4.1495, 0.0025, 0], [0, 3.0015, 0], [0, 0, 2.0005]])
    sides = np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [0, 3, 2]])
    hair = np.random.default_rng(0).uniform(-1e-12, 1e-12, (12, 3))
    points, faces = shapes.sew(corners[sides].reshape(-1, 3) + hair, np.arange(12).reshape(-1, 3))
    assert len(points) == 4 and shapes.is_closed(faces)


def test_the_computers_cooler_leaves_every_socket_free():
    """It has two pins and would fit the other way round too, but then it would sit on the camera sockets."""
    from parts import head

    solids = {body.name: body.solid for body in head.raspberry_pi_5().bodies()}
    for cooler in ("cooler plate", "fins", "fan case"):
        for other in ("white sockets", "metal sockets", "USB sockets", "power button", "header", "chips"):
            both = solids[cooler] & solids[other]
            assert not both or both.volume < 0.01, f"{cooler} runs through {other}"
