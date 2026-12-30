"""Each head part against the numbers in its maker's drawing."""

import pytest

from core import Part
from parts import head, head_shell

# outside size in the part's own frame: smallest and largest x, y and z. None where nobody publishes it.
SIZES = {
    "raspberry_pi_5": (head.raspberry_pi_5, (-43.5, 45.5), (-29.66, 28), (-3.35, 16.4)),
    "wide_camera": (head.wide_camera, (-12.5, 12.5), (-14.4, 9.46), (-3.87, 8.13)),
    "depth_camera": (head.depth_camera, (-47.5, 47.5), (-16, 16), (-3, 7.2)),
    "ears_board": (head.ears_board, (-35.25, 35.25), (-28.1, 26.1), (-1.51, 8.7)),
    "microphone_ring": (head.microphone_ring, (-36.25, 36.25), (-36.25, 36.25), (-1.51, 2.05)),
    "speaker": (head.speaker, (-41.75, 41.75), (-16.5, 16.5), (-17.8, 0)),
    "amoled_eye": (head.amoled_eye, (-18.25, 18.28), (-18.72, 18.97), (-11.3, 0.02)),
    "headlamp": (head.headlamp, (-10.75, 10.75), (-10, 10), (-1.5, 5.1)),
    "reflector": (head.reflector, (-9.85, 10.35), (-9.85, 9.85), (0, 9.9)),
    "usb_hub": (head.usb_hub, (-15.8, 16.4), (-10.2, 10.2), (-1.6, 3.2)),
    "raspberry_pi_4": (head.raspberry_pi_4, (-44.9, 45.5), (-30.5, 28), (-2.9, 16.0)),
    "compute_module_5": (head.compute_module_5, (-29.1, 28), (-23, 22.4), (-19.2, 9.5)),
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
        x, y, z = hole.at
        z -= 0.3 * hole.out[2]  # just inside the hole, which must be empty
        spot = head.post(x, y, z - 0.2, z + 0.2, hole.d - 0.1)
        assert not any((spot & s).volume > 0.01 for _, s in solids(part) if (spot & s)), hole


@pytest.mark.parametrize("name", SIZES)
def test_light_enough_to_draw(name):
    count = sum(len(s.tessellate(0.05, 0.3)[1]) for _, s in solids(SIZES[name][0]()))
    assert count < 20_000


def test_header_pins():
    assert len(head.PI_PINS) == 40
    assert head.PI_PINS[0] == "3.3 V" and head.PI_PINS[1] == head.PI_PINS[3] == "5 V" and head.PI_PINS[7] == "GPIO14 TX"


def test_the_reflector_stays_off_the_led():
    """Its metal coat would short the LED's legs."""
    assert head_shell.REFLECTOR - (head_shell.LAMP[0] + head.LEGS) >= 1
