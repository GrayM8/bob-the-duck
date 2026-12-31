"""No wire may go through a part (wire_check.py), and the check itself, on shapes whose answer is plain."""

import numpy as np
import pytest
from build123d import Box, Cylinder, Pos

import check
import joints
import neck_cables
import wire_check
import wire_shape
from core import Item, Part, Port, Robot, Shape, Wire
from robot import robot
from shapes import mesh_of

# Wires that still go through parts: the wire, then the parts. It is empty, and may only get shorter: lead a wire another
# way instead, or give the part a real opening that its plug fits through.
KNOWN = ""


def test_no_wire_goes_through_a_part_except_the_known_ones():
    """Over the range of all joints."""
    known, wire = set(), ""
    for word in KNOWN.split():
        if word.endswith(":"):
            wire = word[:-1]
        else:
            known.add((wire, word))
    plan = robot()
    found = {(hit.wire, hit.part): hit for hit in wire_check.hits(plan, plan.wires, 32)}
    new = [str(hit) for pair, hit in found.items() if hit.sure and pair not in known]
    assert not new, "These wires go through a part now, and didn't before:\n" + "\n".join(new)
    gone = [f"{wire}: {part}" for wire, part in sorted(known - set(found))]
    assert not gone, "Well done, these are fixed. Take them out of KNOWN:\n" + "\n".join(gone)


# Pairs of cables whose ways still go through each other. It is empty, and may only get shorter, like KNOWN
CROSSED = set()


def test_no_wire_goes_through_another():
    """They may lean on each other, for they are soft, but not by more than half a wire."""
    plan = robot()
    found = {one.wires: one for one in wire_check.crossings(plan, plan.wires, 32) if one.sure}
    new = [str(one) for wires, one in found.items() if wires not in CROSSED]
    assert not new, "These wires go through each other now, and didn't before:\n" + "\n".join(new)
    assert not CROSSED - set(found), f"Well done. Take them out of CROSSED: {sorted(CROSSED - set(found))}"


# The poses above are far apart. Between them a loop may change over from one shape to another, and what lies in between can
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


def test_two_wires_that_cross_are_told_from_two_that_only_touch():
    """One along x, the other along y and higher by `up`."""
    def ends(id, at, out):
        return Item(id, Part(id, id, "printed", "frame", "", list, Shape("estimated"), 1, ports=(Port("p", (0, 0, 0), out),)), "trunk", "body", at)

    def crossed(up):
        items = [ends("a", (-40, 0, 0), (1, 0, 0)), ends("b", (40, 0, 0), (-1, 0, 0)), ends("c", (0, -40, up), (0, 1, 0)), ends("d", (0, 40, up), (0, -1, 0))]
        wires = [Wire(id, id, start, end, (("trunk", at),), d=2) for id, start, end, at in (("one", "a.p", "b.p", (0, 0, 0)), ("two", "c.p", "d.p", (0, 0, up)))]
        return [one.sure for one in wire_check.crossings(Robot(items, wires), wires, 1)]

    assert crossed(0) == [True] and crossed(1.5) == [False] and crossed(2.2) == []


def met(wall, wire: dict, on="trunk", way=((0, 0, 0),), thin=None, **more):
    """The hits of one wire along x, from a block at x -40 to one at x 40, with a wall between them."""
    def item(id, on, at=(0, 0, 0), ports=()):
        return Item(id, Part(id, id, "printed", "frame", "", list, Shape("estimated"), 1, ports=ports), on, "body", at)

    items = [*(item(id, on, (-45 * s, 0, 0), (Port("p", (5 * s, 0, 0), (s, 0, 0)),)) for id, s in (("a", 1), ("b", -1))), item("wall", "trunk")]
    robot = Robot(items, [Wire("w", "w", "a.p", "b.p", tuple((on, at, thin) if thin else (on, at) for at in way), **wire)])
    shapes = {"wall": wall}  # built here, because the cache in shapes.py goes by a part's name
    parts = [check.Solid(item.id, [mesh_of(item.id, shapes.get(item.id, Box(10, 10, 10)), "#fff")], item) for item in items]
    return {hit.part: hit for hit in wire_check.hits(robot, robot.wires, 1, parts=parts, **more)}


ROUND, FLAT = {"d": 2.0}, {"d": 1.5, "flat": (4.6, 1.5)}


@pytest.mark.parametrize("wire", [ROUND, FLAT])
def test_a_wire_through_a_wall_is_found(wire):
    assert met(Box(3, 60, 60), wire)["wall"].through


def test_a_wire_through_a_hole_is_fine_if_the_hole_is_big_enough():
    assert not met(Box(3, 60, 60) - Cylinder(1.3, 10, rotation=(0, 90, 0)), ROUND)
    tight = met(Box(3, 60, 60) - Cylinder(0.7, 10, rotation=(0, 90, 0)), ROUND)["wall"]
    assert tight.sure and not tight.through


def test_a_flat_cable_needs_its_full_width():
    """It lies flat along x, so 4.6 across y and 1.5 across z."""
    assert not met(Box(3, 60, 60) - Box(9, 5, 2), FLAT)
    assert met(Box(3, 60, 60) - Box(9, 2, 5), FLAT)["wall"].sure


def test_the_room_round_a_wire_counts_when_it_is_asked_for():
    beside = Pos(0, 0, 3) * Box(20, 20, 2)  # 1 mm over the wire
    assert not met(beside, ROUND)
    assert met(beside, ROUND, room=1.5)["wall"].sure


def test_the_part_it_is_plugged_into_only_counts_away_from_the_plug():
    assert not met(Pos(0, 0, 50) * Box(1, 1, 1), ROUND)
    assert met(Pos(0, 0, 50) * Box(1, 1, 1), ROUND, way=((0, 0, 0), (-20, 20, 0), (-45, 20, 0), (-45, 0, 0), (0, -20, 0)))["a"].through


def test_a_wire_on_the_head_is_tried_while_the_head_moves():
    """Clear when straight, but the wall is in the way when the neck leans."""
    poses = wire_check.poses(1)
    assert {name for pose in poses for name, angle in pose.items() if angle} >= {"neck_pitch", "head_yaw", "left_knee"}
    hit = met(Pos(0, 0, 8) * Box(200, 60, 2), ROUND, on="head")["wall"]
    assert 0 < len(hit.poses) < hit.tried and any(hit.poses[0].values())


def test_the_soft_line_goes_through_every_point():
    points = np.array([(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 5)], float)
    assert np.allclose(wire_shape.curve(points)[:: wire_shape.STEPS], points)


def test_a_flat_cable_twists_to_where_its_thin_side_should_face():
    """It starts flat (thin side up) and is laid on edge in the middle: there it needs a tall gap, not a wide one."""
    wall, way = Box(3, 60, 60) - Box(9, 2.2, 5.4), ((-6, 0, 0), (0, 0, 0), (6, 0, 0))
    assert met(wall, FLAT, way=way)["wall"].sure
    assert not met(wall, FLAT, way=way, thin=(0, 1, 0))


def test_a_loop_is_a_mix_of_the_shapes_nearest_to_its_joints_angles():
    """The same numbers as in hardware/viewer/test/wire.test.ts."""
    one = [[(number, 0, 0)] for number in range(3)]
    assert wire_shape.between([(-10, 0, 10)], one, [5]) == pytest.approx(np.array([(1.5, 0, 0)]))
    assert wire_shape.between([(-10, 0, 10)], one, [99]) == pytest.approx(np.array([(2, 0, 0)]))
    two = [[(number, 0, 0)] for number in range(6)]
    assert wire_shape.between([(0, 10), (0, 10, 20)], two, [10, 15]) == pytest.approx(np.array([(4.5, 0, 0)]))
