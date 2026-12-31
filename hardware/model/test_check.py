"""The checker has to catch these made-up mistakes, and stay quiet about what is fine."""

from dataclasses import replace
from functools import partial

import numpy as np
import pytest

import check
import close_parts
import joints
from core import Body, Item, Part, Port, Question, Robot, Room, Shape, Step, Wire


def boxes(*blocks):
    """Bodies from (size, middle) pairs."""
    from build123d import Box, Pos

    return [Body("block", Pos(*middle) * Box(*size), "#888888") for size, middle in blocks]


def room(size, middle, name="a plug"):
    from build123d import Box, Pos

    return [Room(name, Pos(*middle) * Box(*size))]


def part(*blocks, id="block", kind="printed", **more):
    name = f"test_{id}_{abs(hash((blocks, id)))}"
    return Part(name, "Block", kind, "frame", "", partial(boxes, *blocks), Shape("placeholder"), 1, **more)


def cube(size, middle=(0, 0, 0), **more):
    return part(((size,) * 3, middle), **more)


def look(*items, wires=()):
    return [clash for clash in check.check(Robot(list(items), list(wires))) if not clash.ok]


def test_overlap_is_measured():
    (clash,) = look(Item("a", cube(10), "trunk", "body"), Item("b", cube(10), "trunk", "body", at=(8, 0, 0)))
    assert clash.gap == pytest.approx(-2, abs=0.01)
    assert clash.at == pytest.approx((4, 0, 0), abs=0.01)


def test_small_gaps_are_reported_and_bigger_ones_are_not():
    a = Item("a", cube(10), "trunk", "body")
    (clash,) = look(a, Item("b", cube(10), "trunk", "body", at=(10.6, 0, 0)))
    assert clash.gap == pytest.approx(0.6, abs=0.01)
    assert clash.at[0] == pytest.approx(5.3, abs=0.01)
    assert not look(a, Item("b", cube(10), "trunk", "body", at=(11.1, 0, 0)))


def test_a_gap_is_fine_only_with_a_reason_and_only_down_to_what_that_allows(monkeypatch):
    def told(gap):
        return look(Item("left_a", cube(10), "trunk", "body"), Item("left_b", cube(10), "trunk", "body", at=(10 + gap, 0, 0)))

    monkeypatch.setattr(close_parts, "CLOSE", (close_parts.Close("*_b", "*_a", 0.5, "One screw holds both of them."),))
    assert not told(0.5) and not told(0.8)
    assert told(0.3)[0].gap == pytest.approx(0.3, abs=0.01)
    assert told(-0.1)[0].gap < 0, "an overlap is never excused"
    assert close_parts.row("left_a", "right_b", 0.8) is None, "a row speaks of one side"
    assert [row.a for row in close_parts.unused([("left_a", "left_c")])] == ["*_b"] and not close_parts.unused([("left_a", "left_b")])


def test_an_excuse_counts_for_parts_that_move_too(monkeypatch):
    """The neck turns past a block beside it, always 0.5 mm away."""
    neck, beside = Item("a", cube(10), "neck_lower", "neck", at=(1, 0, 150)), Item("b", cube(10), "trunk", "body", at=(1, 10.5, 150))
    for least, reported in ((0.4, 0), (0.6, 1)):
        monkeypatch.setattr(close_parts, "CLOSE", (close_parts.Close("a", "b", least, "Its bearing guides it there."),))
        assert len(look(neck, beside)) == reported


def test_every_excuse_has_a_real_reason():
    for row in close_parts.CLOSE:
        assert 0 < row.least < check.NEAR and len(row.why) > 25 and row.why.endswith("."), row


def test_turn_counts():
    a = Item("a", part(((20, 4, 4), (0, 0, 0))), "trunk", "body")
    b = part(((20, 4, 4), (0, 0, 0)), id="other")
    assert not look(a, Item("b", b, "trunk", "body", at=(0, 8, 0)))
    assert look(a, Item("b", b, "trunk", "body", at=(0, 8, 0), turn=(0, 0, 90)))


def test_a_part_hidden_inside_another_is_found():
    (clash,) = look(Item("a", cube(20), "trunk", "body"), Item("b", cube(4, id="small"), "trunk", "body"))
    assert clash.gap == pytest.approx(-4, abs=0.01)


def test_a_part_in_a_hollow_is_fine():
    walls = part(((20, 20, 2), (0, 0, 9)), ((20, 20, 2), (0, 0, -9)), id="walls")
    assert not look(Item("a", walls, "trunk", "body"), Item("b", cube(10), "trunk", "body"))


def test_parts_that_may_touch_can_touch_but_not_sink_in():
    a = Item("a", cube(10), "trunk", "body", may_touch=("b",))
    assert not look(a, Item("b", cube(10), "trunk", "body", at=(10, 0, 0)))
    assert not look(a, Item("b", cube(10), "trunk", "body", at=(9.8, 0, 0)))
    assert look(a, Item("b", cube(10), "trunk", "body", at=(9, 0, 0)))


def test_a_clash_only_while_moving_is_found():
    """The neck leans back 33 degrees about y at (1, 90): a block above it swings onto one behind."""
    neck = next(body["joint"] for body in joints.bodies() if body["id"] == "neck_lower")
    above = Item("above", cube(10), "neck_lower", "neck", at=(1, 0, 150))
    angle = np.radians(neck["max"])
    behind = (1 - 60 * np.sin(angle), 0, 90 + 60 * np.cos(angle))
    (clash,) = look(above, Item("behind", cube(10), "trunk", "body", at=behind))
    assert clash.gap < -5
    assert clash.pose["neck_pitch"] > 20
    assert clash.at == pytest.approx(behind, abs=5)  # in the robot frame, with the neck turned
    assert not look(above, Item("front", cube(10), "trunk", "body", at=(75, 0, 90)))


def test_something_in_the_way_of_a_plug():
    socket = cube(10, id="socket", rooms=partial(room, (10, 4, 4), (10, 0, 0)))
    a = Item("a", socket, "trunk", "body")
    (clash,) = look(a, Item("b", cube(4), "trunk", "body", at=(14, 0, 0)))
    assert "a plug" in clash.note
    assert not look(a, Item("b", cube(4), "trunk", "body", at=(14, 6, 0)))


def test_a_port_facing_a_wall():
    board = cube(10, id="board", ports=(Port("usb", (5, 0, 0), (1, 0, 0), "USB-C"),))
    a = Item("a", board, "trunk", "body")
    (clash,) = look(a, Item("wall", cube(10), "trunk", "body", at=(20, 0, 0)))
    assert "usb" in clash.note
    assert not look(a, Item("wall", cube(10), "trunk", "body", at=(-20, 0, 0)))


def test_what_belongs_in_a_room_is_not_in_the_way():
    plug = cube(10, id="plug", rooms=partial(room, (20, 10, 10), (15, 0, 0), "other half on its way in"))
    other = cube(10, id="other")
    assert look(Item("plug", plug, "trunk", "body"), Item("other", other, "trunk", "body", at=(12, 0, 0)))
    assert not look(Item("plug", plug, "trunk", "body", may_touch=("other",)), Item("other", other, "trunk", "body", at=(12, 0, 0)))


def test_levers_only_need_room_until_the_next_part_goes_on():
    lever = cube(10, id="lever", rooms=partial(room, (10, 10, 20), (0, 0, 15), "levers open"))
    for order, bad in ((1, False), (3, True)):  # the lid comes off first, or last
        assert bool(look(Item("lever", lever, "trunk", "body", order=2), Item("lid", cube(10, id="lid"), "trunk", "body", at=(0, 0, 12), order=order))) == bad


def screw():
    block = part(((3, 3, 10), (0, 0, 0)), id="screw", kind="screw")
    return Part(**{**vars(block), "id": "screw_" + block.id})


def test_a_screw_the_screwdriver_cannot_reach():
    bolt = Item("screw", screw(), "trunk", "body")
    roof = Item("roof", cube(10), "trunk", "body", at=(0, 0, 40))

    def build(items, *steps):
        return [clash.note for clash in check.check(Robot(list(items), [], [Step("", "", adds, "", *more) for adds, *more in steps]))]

    assert build((bolt, roof), (("roof",), ""), (("screw",), "")) == ["In the way of the screwdriver."]
    assert not build((bolt, roof), (("screw",), ""), (("roof",), ""))  # the screw goes in first
    assert not build((bolt, roof), (("roof",), "leg"), (("screw",), "body"))  # they are not together yet
    assert build((bolt, roof), (("roof",), "leg"), ((), "body"), (("screw",), ""))  # now they are
    assert not build((bolt, roof), (("roof",), "leg"), ((), "body"), (("screw",), "", "leg"))  # but the leg isn't at its place yet
    assert not build((bolt, Item("roof", cube(10), "trunk", "body", at=(0, 0, 120))), (("roof",), ""), (("screw",), ""))


def test_a_joint_may_turn_to_make_room_for_the_screwdriver():
    bolt = Item("screw", screw(), "trunk", "body", at=(1, 0, 100))
    head = Item("head", cube(10), "neck_lower", "neck", at=(1, 0, 180))
    steps = [Step("", "", ("head",)), Step("", "", ("screw",))]
    assert not check.check(Robot([bolt, head], [], steps))
    assert check.check(Robot([bolt, Item(**{**vars(head), "on": "trunk"})], [], steps))


def wired(via, **more):
    a = Item("a", cube(10, ports=(Port("out", (5, 0, 0), (1, 0, 0)),)), "trunk", "body")
    b = Item("b", cube(10, id="b", ports=(Port("in", (-5, 0, 0), (-1, 0, 0)),)), "trunk", "body", at=(100, 0, 0))
    return look(a, b, wires=[Wire("w", "Wire", "a.out", "b.in", via, **more)])


def test_wires_that_bend_too_sharply_or_are_too_short():
    assert not wired((), d=2)
    assert "radius" in wired((("trunk", (50, 0, 0)), ("trunk", (50, 0, 6)), ("trunk", (56, 0, 6))), d=3)[0].note
    assert "too short" in wired((), d=2, long=80)[0].note
    assert not wired((), d=2, long=95)


def test_a_bend_that_moves_has_to_be_wider_than_one_that_lies_still():
    def around(radius, on):
        """From a block on the trunk a quarter turn upward to one on another body, for a wire 2 mm thick."""
        turn = np.linspace(0, np.pi / 2, 7)
        points = np.stack([20 + radius * np.sin(turn), 0 * turn, radius - radius * np.cos(turn)], 1)
        a = Item("a", cube(10, ports=(Port("out", (5, 0, 0), (1, 0, 0)),)), "trunk", "body")
        b = Item("b", cube(10, id="b", ports=(Port("in", (0, 0, -5), (0, 0, -1)),)), on, "body", at=(20 + radius, 0, 60))
        return [clash.note for clash in look(a, b, wires=[Wire("w", "Wire", "a.out", "b.in", tuple(("trunk" if k < 3 else on, tuple(point)) for k, point in enumerate(points)), d=2)]) if "radius" in clash.note]

    assert not around(7, "trunk")
    assert "needs 6.0" in around(5, "trunk")[0]
    assert "needs 8.0" in around(7, "left_hip")[0]


def test_an_open_question_is_asked_instead_of_called_a_clash():
    horn, plate = cube(10, id="horn"), cube(10, id="plate")

    def ask(x):
        robot = Robot([Item("horn", horn, "trunk", "body"), Item("plate", plate, "trunk", "body", at=(x, 0, 0))], questions={horn.id: Question("How far out?", "It slides.", 0.9)})
        found = check.check(robot)
        return [clash.about for clash in found], check.report(found, {"horn": "Horn", "plate": "Plate"}, check.questions(robot, found))

    about, text = ask(9.5)
    assert about == [horn.id] and "OPEN QUESTION: How far out?" in text and "Horn and Plate: -0.5 mm" in text
    assert text.startswith("Everything fits.")
    about, text = ask(8)  # more than the horn can slide, so it is a clash whatever the answer
    assert about == [""] and "overlap by 2.0 mm" in text


def test_plugs_swing_with_their_servo():
    """As the knee bends, the shin turns under the knee servo's plugs: a round end passes them, a square corner doesn't."""
    x, _, z = next(body["joint"]["at"] for body in joints.bodies() if body["id"] == "right_shin")
    servo = Item("servo", cube(4, (0, 20, 0), id="servo", rooms=partial(room, (20, 5, 5), (0, 0, 14), "plug a")), "right_thigh", "right leg", at=(x, -110, z))
    narrow = Item("shin", part(((14, 5, 14), (0, 0, 0)), id="narrow"), "right_shin", "right leg", at=(x, -118, z))
    assert not look(servo, narrow)
    wide = replace(narrow, part=part(((26, 5, 22), (0, 9, 0)), id="wide"))
    (clash,) = look(servo, wide)
    assert (clash.a, clash.b) == ("servo", "shin") and "plug a" in clash.note
    assert clash.gap < -1 and abs(clash.pose["right_knee"]) > 5


def test_the_legs_are_only_tried_where_the_software_lets_them():
    """By rein_in() in training/sim.py: knee and ankle together, and how far a foot turns when the leg leans or swings."""
    from sim import KNEE_AND_ANKLE

    bent = [pose["left_knee"] + pose["left_ankle"] for pose in check.poses(check.chain("left_thigh", "left_foot"))]
    assert max(bent) == pytest.approx(KNEE_AND_ANKLE, abs=0.05)  # it does go to the very end
    turned = [pose for pose in check.poses(check.chain("trunk", "right_bracket")) if pose["right_hip_roll"] > 20]
    assert max(pose["right_hip_yaw"] for pose in turned) < 5


def test_only_a_real_overlap_is_an_error():
    clash = lambda gap, **more: check.Clash("a", "b", gap, (0, 0, 0), **more)
    fine = [clash(0.3), clash(0), clash(-0.04), clash(-2, ok=True), clash(-2, about="a question"), clash(-2, wire="a wire")]
    assert check.inside(fine) == []
    assert check.inside([*fine, clash(-0.1)]) == [clash(-0.1)]
