"""The hip bracket and the thigh plates: where the thigh's swing ends, and that the servo can go in."""

import sys

import fcl
import numpy as np
import pytest
from build123d import Box, Pos

import check
import joints
import shapes
from parts import motion
from robot import robot

sys.path.append(str(joints.TRAINING))
import sim

SPARE = 3  # degrees that every joint can turn past its limit before anything solid meets
# The hip swing servo's way out of the bracket, with the inner plate swung 40 degrees back: mm forward, mm up, and degrees of
# tilt round the middle of its case, front edge last.
WAY_OUT = [(0, 0, 0), (-2.5, -1, -6), (-5.5, -2.5, -12), (-8.5, -4.5, -18), (-11.5, -7.5, -24), (-14.5, -10.5, -30), (-17.5, -13.5, -36), (-20.5, -16.5, -42), (-23.5, -19.5, -48), (-25, -34, -60)]
RUB = 0.6  # mm. The servo is held without play, so on its way it may rub


@pytest.fixture(scope="module")
def solids():
    parts = {item.id: item for item in robot().items if item.on in ("left_bracket", "left_thigh") and item.part.kind != "wire"}
    return {id: check.Solid(id, shapes.build(item.part).bodies, item) for id, item in parts.items()}


def meet(a, b, move) -> bool:
    return bool(fcl.collide(fcl.CollisionObject(a.tree, fcl.Transform()), fcl.CollisionObject(b.tree, fcl.Transform(*move)), fcl.CollisionRequest(), fcl.CollisionResult()))


def touching(solids, swing: float) -> set[str]:
    """What of the thigh meets the bracket or its servo at this angle, in degrees."""
    places = joints.pose({"left_hip_pitch": swing})
    move = check.between(places["left_bracket"], places["left_thigh"])
    still = [solids["left_hip_bracket"], solids["left_hip_pitch_servo"], *(s for id, s in solids.items() if id.startswith("left_hip_pitch_servo_screw"))]
    turns = [s for id, s in solids.items() if s.item.on == "left_thigh" and "_horn" not in id]  # the horns sit on the servo
    return {b.id for a in still for b in turns if meet(a, b, move)}


def test_the_thigh_swings_past_its_limits_without_touching(solids):
    back, ahead = np.degrees(sim.LIMITS["left_hip_pitch"])
    for swing in (back - 2 * SPARE, back - SPARE, back, ahead, ahead + SPARE):
        assert touching(solids, swing) == set(), swing


def test_only_the_soft_pad_ends_the_swing_forward(solids):
    ahead = np.degrees(sim.LIMITS["left_hip_pitch"][1])
    for more in (4, 5.5, 7):  # the pad is half gone at the last one
        assert touching(solids, ahead + more) == {"left_hip_pad"}, more


def test_the_hip_swing_servo_comes_out_downward(solids):
    """With its horns, the inner thigh plate and the spacer, which can't be screwed on once it is in the bracket."""
    places = joints.pose({"left_hip_pitch": -40})
    swung = check.between(places["left_bracket"], places["left_thigh"])
    free = ("left_hip_pitch_horn", "left_hip_pitch_free_horn", "left_thigh_inner_plate", "left_thigh_spacer")
    goes = {id: swung for id in solids if id in free or id.startswith(("left_hip_pitch_free_horn_", "left_thigh_spacer_screw"))} | {"left_hip_pitch_servo": (np.eye(3), np.zeros(3))}
    middle = np.array([-15.0, 90.0, 0.0])
    for one, two in zip(WAY_OUT, WAY_OUT[1:]):
        for x, z, tilt in np.linspace(one, two, 7):
            a = np.radians(tilt)
            turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
            shift = middle - turn @ middle + (x, 0, z)
            for id, (R, t) in goes.items():
                move = turn @ R, turn @ t + shift
                if meet(solids["left_hip_bracket"], solids[id], move):
                    assert check.overlap(solids["left_hip_bracket"].whole, solids[id].whole, move)[0] < RUB, (id, x, z, tilt)


def test_left_and_right_can_be_told_apart():
    """One dot, 2 mm across and 0.4 deep, on the right part, and two on the left one."""
    made = {item.id: sum(body.volume for body in shapes.build(item.part).bodies) for item in robot().items if item.id.endswith(("hip_bracket", "thigh_outer_plate", "thigh_inner_plate"))}
    for name in ("hip_bracket", "thigh_outer_plate", "thigh_inner_plate"):
        assert made[f"right_{name}"] - made[f"left_{name}"] == pytest.approx(np.pi * 0.4, abs=0.3), name


def test_the_lower_hip_block_holds_the_servo_in_front_and_behind():
    """So a push from the ground doesn't pry at its small screws. The published block did, with up to 760 N."""
    parts = {item.id: item for item in robot().items}
    for side in ("left", "right"):
        block, servo = (check.Solid(id, shapes.build(parts[id].part).bodies, parts[id]) for id in (f"{side}_hip_lower", f"{side}_hip_roll_servo"))
        assert len([id for id in parts[block.id].held_by if "servo_screw" in id]) == 4
        for way in (0.3, -0.3):  # mm forward or back until it bites
            assert check.overlap(servo.whole, block.whole, (np.eye(3), np.array([way, 0, 0])))[0] > 0.2, (side, way)


@pytest.mark.parametrize("side, socket", [("left", "plug a"), ("right", "plug b")])
def test_the_neck_cover_never_touches_the_plugs_of_the_turn_servos(side, socket):
    """check.py lets it into the room for pulling them out, which takes an upright neck. The plug itself needs air at every angle."""
    items = {item.id: item for item in robot().items}
    servo, cover = items[f"{side}_hip_yaw_servo"], items[f"neck_yoke_{side}"]
    room = next(room for room in shapes.build(servo.part).rooms if room.name == socket)
    low, high = room.corners.min(0), room.corners.max(0)
    low[2] = high[2] - motion.PLUG_OUT - 1  # as far as it sticks out when it is in, and 1 mm for its wires
    plug = check.Solid("plug", [shapes.mesh_of("plug", Pos(*(low + high) / 2) * Box(*(high - low)), "#fff")], servo)
    cover = check.Solid(cover.id, shapes.build(cover.part).bodies, cover)
    for neck in np.linspace(*np.degrees(sim.LIMITS["neck_pitch"]), 12):
        places = joints.pose({"neck_pitch": neck})
        assert check.gap(plug, cover, check.between(places["trunk"], places[cover.item.on]))[0] > 2, neck
