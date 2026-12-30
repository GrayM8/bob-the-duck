"""The formula that keeps the head level, on its own. training/test_sim.py has it on the robot."""

import numpy as np
import pytest

from steady import TICK, Settings, Steady, steady

FULLY = Settings(1.0, 1.0, 1.0, 0.0)
AHEAD = np.zeros(4)


def turn(axis, angle):
    """Turns about the body's x, y or z axis: forward, left, up."""
    c, s = np.cos(angle), np.sin(angle)
    one, other = [(1, 2), (2, 0), (0, 1)][axis]
    matrix = np.eye(3)
    matrix[one, one] = matrix[other, other] = c
    matrix[one, other], matrix[other, one] = -s, s
    return matrix


def head(neck):
    """How the head is turned, seen from the body."""
    lean, side, tilt = neck[0] + neck[1], neck[2], neck[3]
    return turn(1, -lean) @ turn(2, side) @ turn(0, -tilt)


def felt(right, forward):
    """The body, leaning this much, and which way is down for it."""
    body = turn(1, forward) @ turn(0, right)
    return body, -body[2]


def test_does_nothing_while_the_body_is_upright():
    look = np.array([0.1, -0.3, 0.8, 0.2])
    assert steady(look, np.array([0, 0, -1.0]), np.zeros(3), 0.0) == pytest.approx(look)


@pytest.mark.parametrize("side", [-50, -20, 0, 35, 50])
def test_keeps_the_head_level_wherever_it_looks(side):
    look = np.radians([0, -15, side, 0])
    for right in np.radians([-8, 0, 8]):
        for forward in np.radians([-5, 0, 5]):
            body, down = felt(right, forward)
            off = body @ head(steady(look, down, np.zeros(3), 0.0, FULLY)) - head(look)
            moved = body @ head(look) - head(look)
            assert np.abs(off).max() < 0.02 + 0.1 * np.abs(moved).max()


def test_counters_a_share():
    _, down = felt(np.radians(10), 0)
    half = steady(AHEAD, down, np.zeros(3), 0.0, Settings(0.5, 0.5, 0.5, 0.0))
    assert np.degrees(half) == pytest.approx([0, 0, 0, 5], abs=0.1)


def test_aims_for_where_the_body_will_be():
    turning = np.array([1.0, 0, 0])
    soon = steady(AHEAD, np.array([0, 0, -1.0]), turning, 0.0, Settings(1, 1, 1, 0.1))
    assert soon == pytest.approx([0, 0, 0, 0.1], abs=1e-3)


def test_stays_within_the_shells_and_never_jumps():
    rng = np.random.default_rng(0)
    many = 20000
    neck, tilt = rng.uniform(-0.349, 0.5, many), rng.uniform(-0.5, 0.5, many)
    tip = np.degrees(np.abs(tilt))
    lean = np.radians(rng.uniform(2 * tip - 55, 30 - tip / 2))
    look = np.stack([neck, lean - neck, rng.uniform(-1.9, 1.9, many), tilt], axis=-1)
    look = look[np.degrees(np.abs(look[:, 1])) + tip < 45]
    down = rng.normal(0, 0.2, (len(look), 3)) - [0, 0, 1]
    down /= np.linalg.norm(down, axis=1)[:, None]
    turning = rng.normal(0, 2, (len(look), 3))
    out = steady(look, down, turning, turning[:, 2] * 0.1, FULLY)
    lean, nod, side, tip = np.degrees([out[:, 0] + out[:, 1], out[:, 1], out[:, 2], abs(out[:, 3])])
    assert (lean > 2 * tip - 55 - 0.1).all() and (lean < 30 - tip / 2 + 0.1).all()
    assert (np.abs(nod) + tip < 60.1).all() and (tip < 30.1).all()
    assert (np.abs(side) < 109).all()

    nearby = down + rng.normal(0, 1e-4, down.shape)
    nearby /= np.linalg.norm(nearby, axis=1)[:, None]
    again = steady(look, nearby, turning, turning[:, 2] * 0.1, FULLY)
    assert np.abs(again - out).max() < 1e-4 * 40


def test_lets_go_when_it_falls():
    look = np.array([0, -0.2, 0.4, 0])
    _, down = felt(np.radians(40), 0)
    assert steady(look, down, np.ones(3), 0.3) == pytest.approx(look)


def test_looks_ahead_when_the_body_always_leans_back():
    keeper = Steady()
    back, turning = felt(0, np.radians(-6))[1], np.zeros(3)
    nods = [np.degrees(keeper.step(AHEAD, back, turning, asked=0.0)[1]) for _ in range(round(10 / TICK))]
    assert nods[-1] == pytest.approx(-6, abs=0.2)  # down again
    assert np.abs(np.diff(nods)).max() < 0.15  # slowly, so that nobody sees it
    keeper.reset()
    assert abs(keeper.step(AHEAD, back, turning, asked=0.0)[1]) < np.radians(0.1)


def test_starts_gently_and_follows_a_turn():
    down, turning = felt(np.radians(8), 0)[1], np.array([0, 0, 1.0])
    keeper = Steady(Settings(1, 1, 1, 0.1))
    first = keeper.step(AHEAD, down, turning, asked=1.0)
    assert np.abs(first).max() < np.radians(0.5)
    for _ in range(round(1 / TICK)):
        neck = keeper.step(AHEAD, down, turning, asked=1.0)
    assert np.degrees(neck) == pytest.approx([0, 0, 0, 8], abs=0.1)
    neck = keeper.step(AHEAD, down, np.array([0, 0, 1.5]), asked=1.0)
    assert neck[2] < -0.04  # the body swung further than asked, so the head turns back
