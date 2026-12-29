import re

import pytest

import cut
from check import Solid
from core import Body, Item, Part, Shape
from shapes import build


def thing(id, solid, at=(0, 0, 0), **more):
    part = Part(id, id, "bought", "frame", "", lambda: [Body(id, solid(), "#123456")], Shape("placeholder"), 0)
    item = Item(id, part, "trunk", "body", at, **more)
    return Solid(id, build(part).bodies, item)


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("shapes.CACHE", tmp_path)
    monkeypatch.setattr("shapes._built", {})


def cube(size=10):
    from build123d import Box

    return Box(size, size, size)


def corners(path: str):
    return [tuple(map(float, point)) for point in re.findall(r"(-?[\d.]+) (-?[\d.]+)", path)]


def test_forward_is_left_and_up_is_up_from_the_side():
    picture = cut.draw([thing("one", cube, (20, 0, 30))], cut.VIEWS["side"], 0, {})
    points = corners(re.search(r'<path d="([^"]+)" fill="#123456"', picture)[1])
    assert sorted(points) == [(-25, -35), (-25, -25), (-15, -35), (-15, -25)]


def test_only_real_overlaps_are_marked(capsys):
    a, b, c = thing("a", cube), thing("b", cube, (9, 0, 0)), thing("c", cube, (19, 0, 0))
    picture = cut.draw([a, b, c], cut.VIEWS["top"], 0, {})
    assert "a and b overlap by 10.0 square mm" in capsys.readouterr().out
    assert "b and c overlap" not in picture


def test_parts_that_may_touch_are_not_marked():
    a, b = thing("a", cube), thing("b", cube, (9, 0, 0), may_touch=("a",))
    assert "overlap" not in cut.draw([a, b], cut.VIEWS["top"], 0, {})


def test_an_empty_place_says_so():
    with pytest.raises(SystemExit):
        cut.draw([thing("one", cube)], cut.VIEWS["front"], 50, {})
