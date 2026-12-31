import pytest

from check import Solid
from core import Body, Item, Part, Shape
from pull_out import gone_before, stopped_by
from shapes import build


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("shapes.CACHE", tmp_path)
    monkeypatch.setattr("shapes._built", {})


def thing(id, solid, layer="frame", area="body", **more):
    part = Part(id, id, "bought", layer, "", lambda: [Body(id, solid(), "#123456")], Shape("placeholder"), 0)
    item = Item(id, part, "trunk", area, **more)
    return Solid(id, build(part).bodies, item)


def drawer():
    """Open in front."""
    from build123d import Box, Pos

    return Box(30, 30, 30) - Pos(3, 0, 0) * Box(30, 24, 24)


def brick():
    from build123d import Box

    return Box(20, 20, 20)


def test_it_comes_out_of_the_open_side_only():
    box = thing("box", drawer)
    assert stopped_by(thing("brick", brick, pull=(1, 0, 0)), [box]) is None
    other, far, _ = stopped_by(thing("brick", brick, pull=(0, 0, 1)), [box])
    assert other.id == "box" and far <= 3


def test_what_is_gone_before_its_turn():
    shell = thing("shell", brick, "shell", order=5).item
    lid = thing("lid", brick, order=1).item
    screw = thing("screw", brick, order=9).item
    gear = thing("gear", brick, order=3, held_by=("screw",)).item
    pin = thing("pin", brick, order=8, held_by=("gear",)).item
    far = thing("far", brick, area="head").item
    rest = thing("rest", brick, order=7).item
    insert = thing("insert_m3", brick, order=8, held_by=("rest",)).item
    items = [shell, lid, screw, gear, pin, far, rest, insert]
    assert gone_before(gear, items) == {"shell", "lid", "screw", "gear", "pin", "far"}
    assert gone_before(shell, items) == {"lid", "gear", "shell"}
    assert gone_before(insert, items) == {item.id for item in items}  # it was in before anything else
