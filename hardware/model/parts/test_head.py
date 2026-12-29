"""Each head part against the numbers in its maker's drawing."""

import pytest

from core import Part
from parts import head

# outside size in the part's own frame: smallest and largest x, y and z. None where nobody publishes it.
SIZES = {
    "raspberry_pi_5": (head.raspberry_pi_5, (-43.5, 45.5), (-29.66, 28), (-3.35, 16.4)),
}


def solids(part):
    return [(b.name, s) for b in part.bodies() for s in b.solid.solids()]


def bounds(part):
    boxes = [s.bounding_box() for _, s in solids(part)]
    return [(min(getattr(b.min, a) for b in boxes), max(getattr(b.max, a) for b in boxes)) for a in "XYZ"]


@pytest.mark.parametrize("name", SIZES)
def test_outside_size(name):
    make, *want = SIZES[name]
    for axis, got, expected in zip("xyz", bounds(make()), want):
        assert got == pytest.approx(expected, abs=0.06), axis


@pytest.mark.parametrize("name", SIZES)
def test_solids_are_whole(name):
    part = SIZES[name][0]()
    assert isinstance(part, Part) and part.shape.link and part.purpose
    for body, solid in solids(part):
        assert solid.is_valid and solid.volume > 0, body


@pytest.mark.parametrize("name", SIZES)
def test_ports_and_holes_are_on_the_part(name):
    part = SIZES[name][0]()
    size = bounds(part)
    for thing in (*part.ports, *part.holes):
        for value, (low, high) in zip(thing.at, size):
            assert low - 0.6 <= value <= high + 0.6, thing
    for hole in part.holes:
        spot = head.post(*hole.at[:2], -0.5, -0.1, hole.d - 0.1)  # nothing may fill the hole
        assert not any((spot & s).volume > 0.01 for _, s in solids(part) if (spot & s)), hole


@pytest.mark.parametrize("name", SIZES)
def test_light_enough_to_draw(name):
    count = sum(len(s.tessellate(0.05, 0.3)[1]) for _, s in solids(SIZES[name][0]()))
    assert count < 20_000


def test_header_pins():
    assert len(head.PI_PINS) == 40
    assert head.PI_PINS[0] == "3.3 V" and head.PI_PINS[1] == head.PI_PINS[3] == "5 V" and head.PI_PINS[7] == "GPIO14 TX"
