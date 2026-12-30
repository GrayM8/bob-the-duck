"""Our own trunk frame in the robot: the right parts, and every screw sits where its hole is."""

from collections import Counter

import manifold3d
import numpy as np
import pytest

import check
import robot
import shapes
from core import turned
from parts import trunk


@pytest.fixture(scope="module")
def items():
    return {item.id: item for item in robot.robot(frame="new").items}


@pytest.fixture(scope="module")
def solid(items):
    built = {}

    def get(id):
        if id not in built:
            built[id] = check.Solid(id, shapes.build(items[id].part).bodies, items[id]).whole
        return built[id]

    return get


def tube(screw, near, far, inside, outside):
    """A ring round a screw, from `near` to `far` mm below its head."""
    ring = manifold3d.Manifold.cylinder(far - near, outside, circular_segments=48)
    if inside:
        ring -= manifold3d.Manifold.cylinder(far - near, inside, circular_segments=48)
    ring = ring.translate((0, 0, -far))
    return ring.transform(np.c_[turned(screw.turn), screw.at])


def our_screws(items):
    names = ("carrier_screw", "deck_screw", "neck_plate_screw", "cradle_screw", "power_board_screw", "motion_sensor_screw", "battery_bar_screw", "neck_pitch_servo_screw", "left_hip_yaw_servo_screw", "right_hip_yaw_servo_screw")
    return [item for id, item in items.items() if id.startswith(names)]


def test_todays_robot_stays_as_it_is():
    today = {item.id: item.part.id for item in robot.robot().items}
    assert not any(part.endswith("_new") for id, part in today.items() if id in trunk.PARTS)
    assert "neck_plate" not in today


def test_only_four_kinds_of_screws(items):
    assert Counter(item.part.name for item in our_screws(items)) == {"M3 x 16 screw": 8, "M3 x 10 screw": 7, "Servo case screw 2 x 6": 20, "M2.5 x 6 screw": 4}


def test_every_screw_has_a_hole_and_a_whole_ring_of_plastic_under_its_head(items, solid):
    """The owner once found a hole that ran into a cutout. This finds that."""
    for screw in our_screws(items):
        through = screw.may_touch[0]
        if through == "power_board" or through == "motion_sensor":
            continue
        thick, inside, outside = {"Servo case screw 2 x 6": (1.0, 1.0, 1.8), "M2.5 x 6 screw": (1.0, 1.25, 2.2)}.get(screw.part.name, (1.6, 1.5, 2.7))
        part = solid(through)
        assert (tube(screw, 0.05, 1.5, 0, inside) ^ part).volume() < 0.05, f"{screw.id} runs into {through}"
        room = 0.3 if inside > 1.2 else 0.35  # the hole is wider than the screw
        ring = tube(screw, 0.05, thick, inside + room, outside)
        assert (ring ^ part).volume() > 0.97 * ring.volume(), f"{screw.id}: the ring under its head is cut open"


def test_every_insert_has_its_hole(items, solid):
    for id, item in items.items():
        if item.part.id == "insert_m3" and item.held_by and item.held_by[0] in trunk.PARTS:
            around = tube(item, 0.1, 5.7, 2.2, 3.6)
            part = solid(item.held_by[0])
            assert (around ^ part).volume() > 0.95 * around.volume(), f"{id}: less than 1.5 mm of plastic round it"
            assert (tube(item, 0.1, 5.7, 0, 2.0) ^ part).volume() < 0.05, f"{id} has no hole"


def test_the_weights_match_the_shapes():
    for name, part in trunk.PARTS.items():
        assert part.grams == pytest.approx(trunk.shape(name).volume / 1000 * trunk.WEIGHT[part.material], rel=0.03), name


def test_no_carbon_under_the_power_board():
    """Carbon fiber conducts."""
    assert trunk.PARTS["trunk_top_back"].material == trunk.ASA
