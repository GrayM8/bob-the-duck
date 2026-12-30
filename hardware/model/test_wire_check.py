"""No wire may go through a part (wire_check.py), and the check itself, on shapes whose answer is plain."""

import numpy as np
import pytest
from build123d import Box, Cylinder, Pos

import check
import wire_check
import wire_shape
from core import Item, Part, Port, Robot, Shape, Wire
from robot import robot
from shapes import mesh_of

# Wires that still go through parts: the wire, then the parts. This list may only get shorter. Never add to it: lead the
# wire another way, or give the part a real opening that its plug fits through.
KNOWN = """
right_hip_roll_servo_cable: battery battery_cradle trunk_mid trunk_top_back trunk_top_front
right_hip_pitch_servo_cable: battery battery_cradle pan_rear right_hip_bracket right_hip_lower right_hip_roll_free_horn right_hip_roll_servo
    right_hip_roll_servo_screw_6 trunk_bottom trunk_mid trunk_tail
right_knee_servo_cable: right_hip_bracket right_knee_cap right_knee_servo right_thigh_inner_plate right_thigh_outer_plate right_thigh_shell trunk_bottom
left_hip_roll_servo_cable: battery battery_cradle trunk_mid trunk_top_back trunk_top_front
left_hip_pitch_servo_cable: battery battery_cradle left_hip_bracket left_hip_lower left_hip_roll_free_horn left_hip_roll_servo
    left_hip_roll_servo_screw_5 pan_rear trunk_bottom trunk_mid trunk_tail
left_knee_servo_cable: left_hip_bracket left_knee_cap left_knee_servo left_thigh_inner_plate left_thigh_outer_plate left_thigh_shell trunk_bottom
head_pitch_servo_cable: neck_collar neck_yoke_right trunk_mid
head_yaw_servo_cable: head_pitch_free_horn head_pitch_free_horn_center_screw head_pitch_free_horn_screw_1 head_pitch_free_horn_screw_2
    head_pitch_free_horn_screw_3 head_pitch_free_horn_screw_4 head_pitch_horn head_pitch_horn_center_screw head_pitch_servo head_pitch_servo_screw_2
    head_pitch_servo_screw_3 head_tray neck_collar neck_head_link neck_left_plate neck_right_plate neck_yoke_left neck_yoke_right trunk_mid
head_roll_servo_cable: depth_camera head_pitch_free_horn head_pitch_free_horn_center_screw head_pitch_free_horn_screw_3 head_pitch_free_horn_screw_4
    head_pitch_horn head_pitch_horn_center_screw head_pitch_horn_screw_2 head_pitch_horn_screw_3 head_pitch_horn_screw_4 head_pitch_servo head_tray
    neck_head_link neck_yoke_left neck_yoke_right
battery_plus: battery_bar
battery_minus: battery_bar
board_plus: battery_cradle
board_minus: battery_cradle
jack_sense: power_board trunk_top_back
switch_in: battery_cradle power_switch
switch_ground: battery_cradle trunk_tail
switch_out: battery_cradle power_switch trunk_top_back
left_cable: neck_yoke_left
right_cable: neck_yoke_right
neck_cable: neck_right_plate neck_yoke_left neck_yoke_right trunk_top_front
left_ankle_cable: left_thigh_shell pan_rear power_board trunk_top_back
right_ankle_cable: battery battery_cradle pan_rear power_board right_thigh_shell trunk_mid trunk_tail
regulator_plus: head_neck_link head_tray neck_head_link neck_left_plate neck_yoke_left neck_yoke_right trunk_top_back
regulator_minus: neck_collar neck_left_plate neck_yoke_left neck_yoke_right trunk_mid
sensor_cable: power_board_screw_3 trunk_top_back
"""


def test_no_wire_goes_through_a_part_except_the_known_ones():
    """Over the range of all joints, with our own trunk frame."""
    known, wire = set(), ""
    for word in KNOWN.split():
        if word.endswith(":"):
            wire = word[:-1]
        else:
            known.add((wire, word))
    plan = robot("new")
    found = {(hit.wire, hit.part): hit for hit in wire_check.hits(plan, plan.wires, 32)}
    new = [str(hit) for pair, hit in found.items() if hit.sure and pair not in known]
    assert not new, "These wires go through a part now, and didn't before:\n" + "\n".join(new)
    gone = [f"{wire}: {part}" for wire, part in sorted(known - set(found))]
    assert not gone, "Well done, these are fixed. Take them out of KNOWN:\n" + "\n".join(gone)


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
