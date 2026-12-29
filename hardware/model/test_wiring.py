"""Checks that the wiring is complete, keeps to its own rules, and that its parts have room."""

import re
from functools import partial
from itertools import combinations

import pytest

import wiring
from robot import robot

WIRES = {w.id: w for w in wiring.wires()}
MINE = {item.id for item in wiring.items()}


@pytest.fixture(scope="module")
def places():
    return {item.id: item for item in wiring.fit_into(robot().items)}


def item(end: str) -> str:
    return end.partition(".")[0]


def solid(placed):
    import check
    import shapes

    return check.Solid(placed.id, shapes.build(placed.part).bodies, placed)


def test_every_wire_ends_at_a_real_port(places):
    for wire in WIRES.values():
        for end in (wire.start, wire.end):
            name, _, port = end.partition(".")
            assert port in [p.name for p in places[name].part.ports], end


def test_lever_connectors_hold_one_wire_in_each_place():
    ends = [end for wire in WIRES.values() for end in (wire.start, wire.end) if "_connector_" in end or end.startswith("data_connector")]
    assert len(ends) == len(set(ends))


def test_plus_ground_and_data_never_meet():
    holds = {"plus_connector": "11.1 V", "minus_connector": "ground", "data_connector": "servo data"}
    for wire in WIRES.values():
        for end in (wire.start, wire.end):
            for name, carries in holds.items():
                assert not end.startswith(name) or wire.carries == carries, wire.id


def test_only_data_goes_through_the_servo_board():
    for wire in WIRES.values():
        if "servo_adapter.servo" in wire.start + wire.end:
            assert wire.carries == "servo data"


def test_each_leg_is_fed_at_both_ends_from_different_connectors():
    for side in ("left", "right"):
        for sign in ("plus", "minus"):
            near, far = WIRES[f"{side}_{sign}"], WIRES[f"{side}_ankle_{sign}"]
            assert item(near.start) == f"{side}_hip_yaw_servo" and item(far.end) == f"{side}_ankle_servo"
            assert item(near.end) != item(far.start)


def test_each_chain_has_its_own_data_resistor():
    for chain in ("left", "right", "neck"):
        assert WIRES[f"{chain}_data"].end == f"{chain}_data_resistor.out"
        assert f"{chain}_data_resistor" in MINE


def test_the_fuse_comes_right_after_the_plug():
    assert [w.id for w in WIRES.values() if "battery_plug_male.plus" in (w.start, w.end)] == ["plug_to_fuse"]


def test_added_capacitance_stays_small():
    makers = [i.part.maker for i in wiring.items() if "capacitor" in i.part.id]
    assert makers and sum(int(re.search(r"(\d+) uF", m)[1]) for m in makers) <= wiring.MOST_CAPACITANCE


def test_wires_bought_in_one_length_are_long_enough(places):
    for wire in WIRES.values():
        assert not wire.long or wiring.longest(wire, places) <= wire.long, wire.id


def test_the_new_parts_have_room(places):
    import check

    solids = [solid(i) for i in places.values() if i.part.kind != "wire"]
    pairs = [(a, b) for a, b in combinations(solids, 2) if MINE & {a.id, b.id}]
    cuts = [(c.a, c.b, round(c.gap, 2)) for c in check.at_rest(solids, pairs) if c.gap < 0]
    assert not cuts


def test_the_later_power_board_has_room(places):
    import check
    from build123d import Box

    from core import Body, Item, Part, Shape

    at, size = wiring.POWER_BOARD
    room = Part("power_board", "Power board", "bought", "electronics", "Room for it.", partial(lambda: [Body("room", Box(*size), wiring.RED)]), Shape("placeholder"), 0)
    board = solid(Item("power_board", room, "trunk", "body", at))
    others = [i for i in places.values() if i.on == "trunk" and i.part.kind != "wire" and not re.search("_connector|_resistor|servo_capacitor", i.id)]
    for other in map(solid, others):
        assert check.gap(board, other)[0] >= 1, other.id
