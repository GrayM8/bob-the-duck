import numpy as np
import pytest

from sim import TICK, Duck


@pytest.fixture(scope="module")
def duck():
    return Duck()


def run(duck, seconds, **command):
    """Stand for a second, then drive. Returns distance forward, sideways, and turned."""
    duck.reset()
    for _ in range(int(1 / TICK)):
        duck.tick()
    start, turned, last = duck.position, 0.0, duck.heading
    duck.drive(**command)
    for _ in range(int(seconds / TICK)):
        duck.tick()
        assert not duck.fallen
        turned += (duck.heading - last + np.pi) % (2 * np.pi) - np.pi
        last = duck.heading
    return *(duck.position - start)[:2], turned


def test_stands_still(duck):
    forward, sideways, turned = run(duck, 5)
    assert abs(forward) < 0.05 and abs(sideways) < 0.05 and abs(turned) < 0.1


def test_walks_forward(duck):
    assert run(duck, 8, forward=0.15)[0] > 0.7


def test_walks_backward(duck):
    assert run(duck, 8, forward=-0.15)[0] < -0.25


def test_walks_sideways(duck):
    assert run(duck, 8, sideways=0.2)[1] > 0.6


def test_turns(duck):
    assert run(duck, 8, turn=1.0)[2] > np.pi


def test_survives_a_small_shove(duck):
    run(duck, 2, forward=0.15)
    duck.shove(sideways=0.3)
    for _ in range(int(3 / TICK)):
        duck.tick()
    assert not duck.fallen


def test_notices_a_fall(duck):
    duck.reset()
    duck.shove(forward=-2.0)
    for _ in range(int(2 / TICK)):
        duck.tick()
    assert duck.fallen
