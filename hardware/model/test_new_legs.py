"""Our own lower legs: the servo fits both ways round, and the numbers written down match the drawings."""

import json
import sys
import tomllib

import numpy as np
import pytest

import joints
import new_legs
import robot
import shapes
from core import turned
from parts import new_legs as drawn

HERE = shapes.HERE
sys.path.append(str(drawn.FRAME))  # the drawings: legs.py, feet.py, bearing.py and wires.py


@pytest.fixture(scope="module")
def items():
    return {item.id: item for item in robot.robot().items}


def flip(points):
    return points * [1, -1, 1]


@pytest.mark.parametrize("joint", ["knee", "ankle"])
def test_a_servo_turned_half_round_sits_like_the_mirror_image_of_the_right_one(items, joint):
    """Shaft, horns, screws and sockets of the real part, not of a mirrored one, which nobody sells."""
    left, right = items[f"left_{joint}_servo"], items[f"right_{joint}_servo"]
    assert left.part.id == right.part.id
    ways = turned(left.turn), turned(right.turn)
    assert np.linalg.det(ways[0]) == pytest.approx(1)  # turned, not mirrored

    def places(item, way, spots):
        return np.round([way @ spot + item.at for spot in spots], 2)

    for what in ("holes", "ports"):
        here = places(left, ways[0], [spot.at for spot in getattr(left.part, what)])
        there = flip(places(right, ways[1], [spot.at for spot in getattr(right.part, what)]))
        for spot in here:  # each has a partner, maybe under another number: the two sockets change places
            assert np.linalg.norm(there - spot, axis=1).min() < 0.02, (what, spot)
    for horn in ("horn", "free_horn"):
        a, b = items[f"left_{joint}_{horn}"], items[f"right_{joint}_{horn}"]
        here = places(a, turned(a.turn), [hole.at for hole in a.part.holes])
        there = flip(places(b, turned(b.turn), [hole.at for hole in b.part.holes]))
        assert all(np.linalg.norm(there - spot, axis=1).min() < 0.02 for spot in here), horn


@pytest.mark.parametrize("joint", ["knee", "ankle"])
def test_the_turned_servos_outside_is_the_mirror_image_too(items, joint):
    """So whatever clears the right servo over the whole range of the joint clears the left one as well."""
    import check

    solid = {side: check.Solid(side, [body for body in shapes.build(items[f"{side}_{joint}_servo"].part).bodies if "case" in body.name or body.name == "sockets"], items[f"{side}_{joint}_servo"]).whole for side in ("left", "right")}
    mirrored = solid["right"].scale((1, -1, 1))
    different = ((solid["left"] - mirrored).volume() + (mirrored - solid["left"]).volume()) / mirrored.volume()
    assert different < 0.01


def test_the_joints_turn_equally_far_on_both_sides():
    limits = {body["joint"]["name"]: (body["joint"]["min"], body["joint"]["max"]) for body in joints.bodies() if body["joint"]}
    for joint in ("knee", "ankle"):
        assert limits[f"left_{joint}"] == limits[f"right_{joint}"]


def test_the_servo_directions_in_shared_are_the_models():
    """shared/servos.json is what the robot's software reads."""
    said = json.loads((HERE.parents[1] / "shared" / "servos.json").read_text(encoding="utf-8"))
    assert said["directions"] == robot.directions()
    for joint in ("knee", "ankle"):  # one mirrors the other
        assert said["directions"][f"left_{joint}"] != said["directions"][f"right_{joint}"]


def test_the_robots_list_of_joints_calls_them_the_same():
    """robot/joints.toml has the names the page and servo_numbers.py say, and the build steps are ours."""
    said = tomllib.loads((HERE.parents[1] / "robot" / "joints.toml").read_text(encoding="utf-8"))["joints"]
    assert {joint: about["called"] for joint, about in said.items()} == {joint: robot.joint_name(joint) for joint in robot.SERVOS}


def test_the_robots_program_knows_how_its_motion_sensor_hangs(items):
    """robot/pins.toml says which of the sensor's own axes point ahead, left and up."""
    said = tomllib.loads((HERE.parents[1] / "robot" / "pins.toml").read_text(encoding="utf-8"))["motion_sensor"]["axes"]
    on_its_board = np.diag([-1, -1, 1])  # its x points to the board's -x and its y to -y, says SparkFun's drawing
    way = np.round(turned(items["motion_sensor"].turn) @ on_its_board)
    assert said == [f"{'+' if row.sum() > 0 else '-'}{'xyz'[np.abs(row).argmax()]}" for row in way]


def test_the_loop_at_the_knee_stays_soft_and_under_the_cover():
    """Over the knee's whole travel: no tighter than 4 times the wire's thickness, and never past the cover's inside."""
    import wires

    for knee in range(-42, 91, 4):
        points = wires.loop(knee)
        assert wires.tightest(points) >= 4 * wires.WIRE, knee
        assert np.hypot(*points.T).max() < wires.REACH + 0.3, knee
        assert np.linalg.norm(np.diff(points, axis=0), axis=1).sum() == pytest.approx(wires.LOOP)
        a = np.radians(knee)
        mouth = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) @ wires.END
        assert np.linalg.norm(points[-1] - mouth) < 0.7, knee


def cable_at(knee):
    """The middle line of the ankle's cable at a knee angle, in (u, w, h) as the thigh sees it: the loose loop bent
    as it really bends, the rest turned with the shin."""
    import wires

    a = np.radians(knee)
    turn = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    flat = wires.loop(knee)
    return np.array([[*(flat[k] if k <= wires.PIECES else turn @ point[:2]), point[2]] for k, (_, point) in enumerate(wires.cable())]), turn


@pytest.mark.parametrize("side", ["right", "left"])
def test_the_ankles_cable_never_goes_through_anything(items, side):
    """As wide and as thick as it is, against every solid of thigh and shin over the knee's whole travel."""
    import check
    import manifold3d

    import wires

    s = -1 if side == "right" else 1
    x, _, z = joints.above(f"{side}_shin")[-1]["joint"]["at"]
    solids = {on: [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in items.values() if item.on == f"{side}_{on}" and item.part.kind != "wire"] for on in ("thigh", "shin")}
    hits = set()
    for knee in range(-42, 91, 12):
        line, turn = cable_at(knee)
        ahead = np.gradient(line, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1)[:, None]
        across = np.cross(ahead, [0, 0, 1.0])
        long = np.linalg.norm(across, axis=1)[:, None]
        across = np.where(long > 0.2, across / np.maximum(long, 1e-9), [1.0, 0, 0])
        up = np.cross(across, ahead)
        rims = np.stack([line + i * across * 2.2 + j * up * 0.7 for i in (-1, 1) for j in (-1, 1)], 1)  # 4.6 x 1.5, less a hair
        for on in ("thigh", "shin"):
            seen = rims.copy()
            if on == "shin":
                seen[..., :2] = rims[..., :2] @ turn
            places = np.stack([x + seen[..., 0], s * seen[..., 2], z + seen[..., 1]], -1)
            for k in range(2, len(places) - 3):  # not inside the plugs
                piece = manifold3d.Manifold.hull_points(places[k : k + 2].reshape(-1, 3))
                hits |= {(on, solid.id, knee, k, round(depth, 2)) for solid, depth, _ in check.in_the_way(piece, solids[on]) if depth > 0.15 and "plug" not in solid.id}
    assert not hits, sorted(hits, key=lambda hit: -hit[-1])[:8]


def test_every_part_is_one_piece():
    """A cover that a small change has cut in two still looks right in a picture."""
    import bearing
    import feet
    import legs

    for name, solid in (legs.parts() | legs.spare() | feet.parts() | {"bearing_mount": bearing.bearing_mount()}).items():
        assert len(solid.solids()) == 1 and solid.is_valid, name


def test_left_and_right_can_be_told_apart():
    """One dot, 2 mm across and 0.4 deep, on the right part, and two on the left one."""
    import feet

    made = feet.parts()
    for name in feet.DOTS:
        assert made[f"right_{name}"].volume - made[f"left_{name}"].volume == pytest.approx(np.pi * 0.4, abs=0.15), name


def test_weights_are_the_drawings(items):
    for side in ("left", "right"):
        for name, (_, _, _, _, volume) in drawn.PARTS.items():
            real = sum(body.volume for body in shapes.build(items[f"{side}_{name}"].part).bodies) / 1000
            assert real == pytest.approx(volume, abs=0.15), name


def test_every_screw_bites_deep_enough_and_no_deeper(items):
    """An M3 needs 4.5 mm or more of its insert. In a horn it may reach 2 mm or more, and in the free one no more than 2.7."""
    for name, long, _, _, _, _, grip, _, _ in new_legs.JOINTS:
        assert 4.5 <= long - grip <= 8, name
    for horn, (_, plastic, long) in new_legs.ON_HORNS.items():
        assert 2.0 <= long - plastic - new_legs.WASHER <= (2.7 if "free" in horn else 3.5), horn


@pytest.mark.parametrize("side", ["right", "left"])
@pytest.mark.parametrize("limit, past", [(-42.4, -1), (90.0, 1)])
def test_the_knee_ends_on_its_soft_pads(items, side, limit, past):
    """A fall pushes the knee past its limit. Nothing touches for the first 3 degrees. Then the inner shin plate meets a
    pad, and 5 degrees past the limit everything else is still apart."""
    import check

    on_the_horns = ("knee_servo", "knee_horn", "knee_free_horn")  # these touch the other side for good
    solids = {
        on: [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in items.values()
             if item.on == f"{side}_{on}" and item.part.kind != "wire" and not item.id.removeprefix(f"{side}_").startswith(on_the_horns)]
        for on in ("thigh", "shin")
    }  # fmt: skip

    def closest(degrees):
        """The gap for each pair of parts at so many degrees past the limit, smallest first."""
        places = joints.pose({f"{side}_knee": limit + past * degrees})
        move = check.between(places[f"{side}_thigh"], places[f"{side}_shin"])
        return sorted((float(check.gap(a, b, move)[0]), a.id, b.id) for a in solids["thigh"] for b in solids["shin"])

    assert closest(3)[0][0] > 0, closest(3)[:2]
    later = closest(5)
    assert later[0][0] == 0 and "pad" in later[0][1] and later[0][2] == f"{side}_shin_inner_plate", later[:3]
    others = [row for row in later if "pad" not in row[1]]
    assert others[0][0] > 0, others[:3]
