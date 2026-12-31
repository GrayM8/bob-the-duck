"""The body's covers: real screws hold them, a key reaches each one, and they don't come loose. The hooks and tongues are drawn by mounts() in
hardware/body/design/design.py, and cover_strength.py knows how much they hold."""

import itertools

import numpy as np
import pytest

import build_order
import held
import joints
from robot import robot

UP, DOWN, FRONT, BACK = np.array((0, 0, 1.0)), np.array((0, 0, -1.0)), np.array((1.0, 0, 0)), np.array((-1.0, 0, 0))


@pytest.fixture(scope="module")
def building():
    return build_order.Building(robot())


def goes(building, id, way, far, there) -> bool:
    """Whether a part can go that way for so many mm."""
    return not any(building.meets({id}, there - {id}, (np.eye(3), way * step), 0.15) for step in np.arange(0.5, far + 0.1, 0.5))


def without(building, *ids) -> set[str]:
    """The robot without these parts and what rides on them."""
    return {id for id in building.solids if id not in ids and building.items[id].rides not in ids}


def test_something_real_holds_every_part(building):
    assert held.loose(building) == []


def test_a_part_that_only_lies_there_is_found(building):
    """As the covers were until December 2026."""
    screws = {id for id in building.screws if id.startswith(("chest_screw", "belly_screw"))}
    bare = build_order.Building(building.model)
    bare.screws = building.screws - screws
    found = " ".join(held.loose(bare))
    assert "trunk_front" in found and "pan_front" in found and "pan_rear" in found


def test_the_middle_snaps_onto_the_deck(building):
    there = without(building, "trunk_front", "trunk_tail", "neck_collar", "chest_screw_side_left", "chest_screw_side_right")
    assert not goes(building, "trunk_mid", UP, 1, there) and not goes(building, "trunk_mid", DOWN, 1, there)


def test_the_chest_keeps_the_collar_in(building):
    assert not any(goes(building, "neck_collar", way, 1, set(building.solids)) for way in (UP, DOWN, FRONT, BACK))
    there = without(building, "trunk_front")
    assert not goes(building, "neck_collar", UP, 1, there)
    assert goes(building, "neck_collar", FRONT, 4, there)


def limits(*names) -> list[tuple]:
    found = {body["joint"]["name"]: (body["joint"]["min"], body["joint"]["max"]) for body in joints.bodies() if body["joint"]}
    return [found[name] for name in names]


def test_a_key_reaches_the_tails_screw_however_the_head_hangs(building):
    """In every pose that the software allows. Without power the head can hang a little lower: then it stands in the way in 4 of 525 poses, and a hand lifts it."""
    names = "neck_pitch", "head_pitch", "head_yaw", "head_roll"
    looked = 0
    try:
        for angles in itertools.product(*[np.linspace(low, high, count) for (low, high), count in zip(limits(*names), (4, 5, 5, 3))]):
            lean, nod, _, tilt = map(float, angles)
            if not joints.head_may(lean, nod, tilt):
                continue
            pose = dict(zip(names, map(float, angles)))
            building.turn_to(pose)
            assert building.key("tail_screw", set(building.solids)), pose
            looked += 1
    finally:
        building.turn_to({})
    assert looked > 50


def test_a_key_reaches_the_other_covers_screws_with_the_legs_on(building):
    names = [f"{side}_{joint}" for side in ("left", "right") for joint in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")]
    some = np.random.default_rng(1)
    try:
        for turn in range(12):
            pose = {name: float(some.uniform(low, high)) for name, (low, high) in zip(names, limits(*names))} if turn else {}
            building.turn_to(pose)
            for id in building.screws:
                if id.startswith(("chest_screw", "belly_screw")):
                    assert building.key(id, set(building.solids)), (id, pose)
    finally:
        building.turn_to({})


def test_the_tails_screw_and_washer_stay_in_it(building):
    """Turned out, the screw's tip still sticks in the washer and in its hole, so neither can fall out while the tail is off."""
    tail = {"trunk_tail", "tail_screw", "tail_washer"}
    back = build_order.WAYS["tail_screw"][0][0]
    moves = [(np.eye(3), np.array((back, 0, 0)) + way * far) for way in (UP, DOWN, np.array((0, 1.0, 0)), np.array((0, -1.0, 0))) for far in (2.0, 3.0)]
    assert all(building.meets({"tail_screw"}, tail - {"tail_screw"}, move, 0.15) for move in moves)


def test_nothing_in_the_tails_way_is_the_battery(building):
    """In a fall on his back the tail's wall bends in by up to 4 mm."""
    solid = building.solids["trunk_tail"].whole
    for id in ("battery", "battery_plug_male", "battery_plug_female", "charging_jack", "button_board", "button_switch"):
        assert held.check.overlap(building.solids[id].whole, solid, (np.eye(3), np.array((4.0, 0, 0))))[0] == 0, id
