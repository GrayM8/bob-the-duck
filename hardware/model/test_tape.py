"""Tests of the flat cables' ways."""

import numpy as np
import pytest
from tape import FOLD, Turn, lay

X, Y, Z = np.eye(3)


def test_a_bend_and_a_fold_end_where_they_should():
    """Forward, bent up with a radius of 3, folded to the left."""
    way = lay((0, 0, 0), X, Z, [Turn(None, tuple(Z), 3), Turn(None, tuple(Y), FOLD)], (13, 20, 23))
    assert np.allclose(way.points[-1], (13, 20, 23))
    assert way.long == pytest.approx(10 + 3 * np.pi / 2 + 20 + 20, abs=0.05)
    assert way.turns[1] == pytest.approx(10 + 3 * np.pi / 2 + 20, abs=0.1)
    along = np.gradient(way.points, axis=0)
    straight = np.abs((along * way.thin).sum(1)) < 0.35 * np.linalg.norm(along, axis=1)
    assert straight.all()  # its face always looks to the side of where it runs


def test_it_cant_curve_within_its_plane():
    with pytest.raises(AssertionError, match="within its plane"):
        lay((0, 0, 0), X, Z, [Turn(None, tuple(Y), 3)], (10, 10, 0))
    with pytest.raises(AssertionError, match="has to be bent"):
        lay((0, 0, 0), X, Z, [Turn(None, tuple(Z), FOLD)], (10, 0, 10))


def test_a_fold_turns_its_face_round():
    """Contacts that looked up look down after one fold: that decides which way round the plug goes in."""
    way = lay((0, 0, 0), X, Z, [Turn(None, tuple(Y), FOLD)], (10, 10, 0))
    assert np.allclose(way.face, -Z)


def test_too_little_said_about_a_way_is_an_error():
    """Two lengths left open along the same line: any split would do, and that isn't a way."""
    with pytest.raises(AssertionError, match="too many"):
        lay((0, 0, 0), X, Z, [Turn(None, tuple(Z), 3), Turn(5, tuple(X), 3), Turn(None, tuple(Z), 3)], (30, 0, 20))


def test_a_fold_is_drawn_round_enough_for_the_viewer():
    from lead_wire import tightest

    way = lay((0, 0, 0), X, Z, [Turn(None, tuple(Y), FOLD)], (20, 20, 0))
    assert tightest(way.points) > 1.9 and way.long == pytest.approx(40)


@pytest.mark.parametrize("name, sockets, inside, face", [
    ("camera_ribbon", ("CAMERA", "COMPUTER"), 8, (-1, 0, 0)),  # its face looks toward the USB sockets there, so contact 1 ends up nearest to the pins
    ("microphone_ribbon", ("RING", "EARS"), 5, (0, 1, 0)),
])  # fmt: skip
def test_a_cable_laid_by_hand_reaches_from_socket_to_socket(name, sockets, inside, face):
    """inside: mm of the bought cable that are in its sockets and not drawn."""
    import check
    import head_cables
    from lead_wire import tightest
    from robot import robot

    laid, plan = head_cables.TAPES[name][0](), robot()
    items, wire = {item.id: item for item in plan.items}, next(wire for wire in plan.wires if wire.id == name)
    points = [point for _, point in check.way_points(wire, items)]
    for point, socket in zip((points[0], points[-1]), sockets):
        assert np.allclose(point, getattr(head_cables, socket), atol=0.05), "the sockets moved"
    assert laid.long <= wire.long - inside
    assert tightest(laid.points) > 4 * wire.flat[1]
    assert np.allclose(laid.face, face)
