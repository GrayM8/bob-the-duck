"""Checks that the wiring is complete, keeps to its own rules, and that its parts have room."""

import re
import sys
from itertools import combinations
from pathlib import Path

import pytest

import wiring
from parts.power_board import POWER_BOARD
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


def test_every_socket_of_the_board_is_used_once():
    used = [end.partition(".")[2] for wire in WIRES.values() for end in (wire.start, wire.end) if item(end) == "power_board"]
    ports = {p.name for p in POWER_BOARD.ports} - {"usb", "neck ground"}  # that cable comes with the head, and this wire isn't drawn yet
    assert sorted(used) == sorted(ports)


def test_wires_carry_what_their_sockets_do():
    for wire in WIRES.values():
        for end in (wire.start, wire.end):
            if "minus" in end or "ground" in end:
                assert wire.carries == "ground", wire.id
            if "plus" in end:
                assert wire.carries == "11.1 V", wire.id


def test_each_leg_has_two_cables_from_the_board():
    """One for the three hip servos, one for knee and ankle, and nothing between the two."""
    for side in ("left", "right"):
        near, far = WIRES[f"{side}_cable"], WIRES[f"{side}_knee_cable"]
        assert (near.start, item(near.end)) == (f"power_board.{side} hip", f"{side}_hip_yaw_servo")
        assert (far.start, item(far.end)) == (f"power_board.{side} knee", f"{side}_knee_servo")
        between = {(item(wire.start), item(wire.end)) for wire in robot("new").wires if item(wire.start).startswith(side)}
        assert between == {(f"{side}_{a}_servo", f"{side}_{b}_servo") for a, b in (("hip_yaw", "hip_roll"), ("hip_roll", "hip_pitch"), ("knee", "ankle"))}


def test_only_the_boards_own_wires_come_before_the_fuse():
    assert [w.id for w in WIRES.values() if "battery_plug_male.plus" in (w.start, w.end)] == ["board_plus"]
    assert WIRES["board_plus"].end == "power_board.battery plus"


def test_no_socket_with_12_volts_is_left_open():
    """An antenna's plug fits them all. The legs' last servos are too far away for its cable."""
    whole = robot()
    used = {end for wire in whole.wires for end in (wire.start, wire.end)}
    neck = {one.id for one in whole.items if one.part.id == "sts3215" and one.area in ("neck", "head")}
    free = {f"{id}.{port}" for id in neck for port in "ab"} - used
    assert free == {"head_roll_servo.a"}  # the blank plug is drawn for this one
    servo, plug = (next(one for one in whole.items if one.id == id) for id in ("head_roll_servo", wiring.BLANK))
    assert (plug.on, plug.at, plug.turn) == (servo.on, servo.at, servo.turn)


def test_added_capacitance_stays_small():
    sys.path.insert(0, str(Path(__file__).parents[1] / "power-board"))
    import design

    servo_side = [p for p in design.parts().values() if p.symbol.startswith("Device:C") and "VS" in p.pins.values()]
    values = [re.match(r"(\d+)u", p.value) for p in servo_side]
    assert len(values) == 4 and all(values) and sum(int(v[1]) for v in values) <= wiring.MOST_CAPACITANCE


def test_wires_bought_in_one_length_are_long_enough(places):
    for wire in WIRES.values():
        assert not wire.long or wiring.longest(wire, places) <= wire.long, wire.id


def test_the_new_parts_have_room(places):
    import check

    solids = [solid(i) for i in places.values() if i.part.kind != "wire"]
    pairs = [(a, b) for a, b in combinations(solids, 2) if MINE & {a.id, b.id}]
    cuts = [(c.a, c.b, round(c.gap, 2)) for c in check.at_rest(solids, pairs) if c.gap < 0]
    assert not cuts
