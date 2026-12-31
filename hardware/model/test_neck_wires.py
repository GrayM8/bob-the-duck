"""The wires in the neck and at the joint where the head tilts, in small steps (wire_check.py)."""

import joints
import neck_cables
import wire_check
from robot import robot

# The poses in test_wire_check.py are far apart. Between them a loop may change over from one shape to another, and what lies in between can
# go through anything. So where many wires share a tight place, every small step counts.
FOUR = {"regulator_plus", "regulator_minus", "servo_link", "sensor_cable"}


def near(plan, low, high):
    """The parts that are in this box when he stands straight, as wire_check.hits() wants them."""
    moved, found = joints.pose({}), []
    for part in wire_check.solids(plan):
        turn, shift = moved[part.item.on]
        corners = part.corners @ turn.T + shift
        if (corners.max(0) > low).all() and (corners.min(0) < high).all():
            found.append(part)
    return found


def test_the_wires_at_the_tilt_joint_stay_apart_at_every_angle():
    """12 V and signals pass there side by side, so they may not even touch."""
    plan, at = robot(), wire_check.tilts()
    wires = [wire for wire in plan.wires if wire.id in FOUR | {*neck_cables.STILL, "neck_ground", "head_yaw_servo_cable", "head_roll_servo_cable"}]
    touching = [str(one) for one in wire_check.crossings(plan, wires, at=at) if FOUR & set(one.wires) or one.sure]
    assert not touching, "\n".join(touching)
    parts = near(plan, (-50, -90, 140), (100, 50, 225))
    cut = [str(hit) for hit in wire_check.hits(plan, [wire for wire in wires if wire.id not in neck_cables.STILL], at=at, parts=parts) if hit.sure]
    assert not cut, "\n".join(cut)


def test_the_wires_up_the_neck_stay_clear_at_every_lean_and_nod():
    """The outer ones of the bundle and its thin top layer, so the others lie between them."""
    plan = robot()
    wires = [wire for wire in plan.wires if wire.id in ("head_yaw_servo_cable", "regulator_plus", "servo_link")]
    cut = [str(hit) for hit in wire_check.hits(plan, wires, at=wire_check.leans(), parts=near(plan, (-60, -30, 75), (40, 30, 160))) if hit.sure]
    assert not cut, "\n".join(cut)
