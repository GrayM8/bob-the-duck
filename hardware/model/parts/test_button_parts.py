"""The power button's bought parts against their drawings."""

import pytest

from parts import button_parts


def size(part, *names):
    boxes = [body.solid.bounding_box() for body in part.bodies() if body.name in names]
    return [max(getattr(b.max, axis) for b in boxes) - min(getattr(b.min, axis) for b in boxes) for axis in "XYZ"]


@pytest.mark.parametrize(("part", "names", "wanted"), [
    (button_parts.switch, ("case",), (7, 7, 7)),
    (button_parts.switch, ("case", "plunger"), (7, 7, 11.5)),  # 12.5 when it is off
    (button_parts.light, ("lens",), (3.8, 3.8, 5.3)),
    (button_parts.board, ("board",), (14, 17, 1.6)),
])
def test_sizes(part, names, wanted):
    assert size(part(), *names) == pytest.approx(wanted, abs=0.15)


def test_the_pins_fit_their_holes():
    board = next(body.solid for body in button_parts.board().bodies() if body.name == "board")
    legs = next(body.solid for body in button_parts.light().bodies() if body.name == "legs")
    both = board & legs
    assert not both or both.volume < 1e-6
