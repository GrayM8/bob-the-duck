"""Does it notice falls, and only falls?"""

import math

import numpy as np
import pytest

from falling import AGAIN, LEAN, Falling, lean, tipping


def leaning(angle: float, way: float) -> np.ndarray:
    """Which way is down for a body that leans this far. way: 0 is forward, 90 degrees is left."""
    side = math.sin(angle)
    return np.array([side * math.cos(way), side * math.sin(way), -math.cos(angle)])


def turning(rate: float, way: float) -> np.ndarray:
    """What the gyro says while the lean grows this fast."""
    return np.array([-rate * math.sin(way), rate * math.cos(way), 0.0])


@pytest.mark.parametrize("way", np.radians(range(0, 360, 45)))
def test_lean_and_tipping_every_way(way):
    assert lean(leaning(0.6, way)) == pytest.approx(0.6)
    assert tipping(leaning(0.6, way), turning(2.0, way)) == pytest.approx(2.0)
    assert tipping(leaning(0.6, way), turning(-2.0, way)) == pytest.approx(-2.0)
    # Turning around while it leans doesn't make it lean more.
    spinning = 3.0 * -leaning(0.6, way)
    assert tipping(leaning(0.6, way), spinning) == pytest.approx(0, abs=1e-9)
    # And it is how the lean really changes: down seen from the body turns against the gyro.
    down, spin = leaning(0.6, way), turning(2.0, way) + spinning
    later = down - np.cross(spin, down) * 1e-5
    assert lean(later) - lean(down) == pytest.approx(2.0e-5, rel=1e-3)


def notices(angle, rate, times=AGAIN):
    fall = Falling()
    return any([fall.step(leaning(angle, 1.0), turning(rate, 1.0)) for _ in range(times)])


def test_lets_go_only_when_it_is_going_over():
    assert not notices(LEAN - 0.05, 9.0)  # a hard shove, still nearly upright
    assert not notices(LEAN + 0.1, -1.0)  # far over, but coming back
    assert notices(LEAN + 0.1, 4.0)
    assert notices(math.radians(80), 0.1)


def test_one_bad_reading_is_not_a_fall():
    assert not notices(LEAN + 0.2, 6.0, times=AGAIN - 1)
    fall = Falling()
    for _ in range(20):
        assert not fall.step(leaning(LEAN + 0.2, 0), turning(6.0, 0))
        assert not fall.step(leaning(0.1, 0), turning(0.0, 0))


def test_upside_down_and_no_reading_at_all():
    assert notices(math.radians(179), 0.5)
    assert not notices(0.0, 0.0)
    assert Falling().step(np.zeros(3), np.zeros(3)) is False
