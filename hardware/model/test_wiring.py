"""Checks that the wiring is complete, keeps to its own rules, and that its parts have room."""

import re
import sys
from itertools import combinations, product
from pathlib import Path

import numpy as np
import pytest

import board_cables
import head_cables
import hip_cables
import joints
import neck_cables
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
    used.remove("ground")  # the jack and the button share it
    assert sorted(used) == sorted(p.name for p in POWER_BOARD.ports)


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
        between = {(item(wire.start), item(wire.end)) for wire in robot().wires if item(wire.start).startswith(side) and "antenna" not in wire.id}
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
    sys.path.insert(0, str(Path(__file__).parents[1] / "power-board-v3"))
    import design

    servo_side = [p for p in design.parts().values() if p.symbol.startswith("Device:C") and {"VS", design.GND} == set(p.pins.values())]
    values = [re.match(r"(\d+)u", p.value) for p in servo_side]
    assert len(values) == 2 and all(values) and sum(int(v[1]) for v in values) <= wiring.MOST_CAPACITANCE


def test_wires_bought_in_one_length_are_long_enough(places):
    for wire in WIRES.values():
        assert not wire.long or wiring.longest(wire, places) <= wire.long, wire.id


def test_the_new_parts_have_room(places):
    import check

    solids = [solid(i) for i in places.values() if i.part.kind != "wire"]
    pairs = [(a, b) for a, b in combinations(solids, 2) if MINE & {a.id, b.id}]
    cuts = [(c.a, c.b, round(c.gap, 2)) for c in check.at_rest(solids, pairs) if c.gap < 0]
    assert not cuts


LOOSE = [(cables, name) for cables in (hip_cables, neck_cables) for name, one in hip_cables.read(cables.FILE).items() if "joints" in one]


@pytest.mark.parametrize("cables, name", LOOSE, ids=[name for _, name in LOOSE])
def test_a_loose_loop_bends_softly_and_reaches_as_far_as_its_joints(cables, name):
    """In every pose the software allows, and its length stays the same: a wire neither stretches nor shrinks."""
    from check import length
    from lead_wire import tightest

    one = hip_cables.read(cables.FILE)[name]
    ends = {body["joint"]["name"]: (body["joint"]["min"], body["joint"]["max"]) for body in joints.bodies() if body["joint"]}
    for joint, angles in zip(one["joints"], one["angles"]):
        assert np.allclose((angles[0], angles[-1]), ends[joint], atol=0.1), joint
    poses = np.stack(np.meshgrid(*one["angles"], indexing="ij"), -1).reshape(-1, len(one["joints"]))
    shapes = [np.array(shape) for shape, pose in zip(one["points"], poses) if joints.may(dict(zip(one["joints"], pose.tolist())))]
    thin = name.endswith(("servo_link", "sensor_cable"))
    assert min(map(tightest, shapes)) > (5.0 if thin else 5.6)  # mm. 4 times the thickness of the fine wire, and the thin ones take more care than they need
    assert np.ptp([length(shape) for shape in shapes]) < (5.5 if name in neck_cables.RIDES else 2.0)  # mm. Those that ride along slide a little in their ties


@pytest.mark.parametrize("cables, name", [(cables, name) for cables in (hip_cables, neck_cables) for name in cables.LOOPS])
def test_a_loose_loop_begins_and_ends_where_it_is_held(cables, name):
    """At every angle. Else the drawn wire would jump there."""
    from check import between

    one, known = cables.LOOPS[name], hip_cables.read(cables.FILE)[name]
    for at, shape in zip(product(*known["angles"]), known["points"]):
        moved = joints.pose(dict(zip(known["joints"], map(float, at))))
        for (body, place, _), here in ((one.start, shape[0]), (one.end, shape[-1])):
            turn, shift = between(moved[known["on"]], moved[body])
            assert np.linalg.norm(turn @ np.array(place, float) + shift - here) < 0.05, f"at {at}"  # mm


STILL = [(cables, name) for cables in (board_cables, head_cables) for name in cables.WAYS]


@pytest.mark.parametrize("cables, name", STILL, ids=[f"{cables.__name__}, {name}" for cables, name in STILL])
def test_a_wire_that_lies_still_isnt_bent_too_sharply(cables, name):
    """In the head each keeps 4 times its own thickness. In the body the battery's soft wires have the least room, behind their plug, and a servo cable is stiffer."""
    from lead_wire import tightest

    one = cables.WAYS[name]
    known = hip_cables.read(cables.FILE)[name]
    assert tightest(np.array(known["points"][0])) > (4 * one.d if cables is head_cables else 5.9 if one.half > 1.5 else 3.2)  # mm


def test_the_list_counts_the_wires_that_are_drawn():
    """It reads their number from what a cable carries, and once counted "on and off for the lamp" as two."""
    import head_wires

    for wire in head_wires.wires():
        if "flat cable" not in wire.gauge:
            assert wiring.many(wire) == (round(wire.flat[0] / wire.flat[1]) if wire.flat else 1), f"{wire.name} carries {wire.carries}"
