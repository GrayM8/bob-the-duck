"""Every building step works in the order robot.py gives, and the check notices when one doesn't."""

import pytest

import build_order
from robot import robot


@pytest.fixture(scope="module")
def building():
    return build_order.Building(robot())


def wrong(building, *titles: str) -> dict[str, list[str]]:
    plugs, found = build_order.sockets(building.model), {}
    for step, there, new, brought in build_order.plan(building.model):
        if step.title in titles or not titles and not step.title.startswith("Right "):  # the right leg is the left one's mirror image
            found[step.title] = build_order.look(building, step.title, there, new, brought, plugs.get(step.title, ()))[0]
    return {title: lines for title, lines in found.items() if lines}


def test_every_step_works_in_its_order(building):
    assert not wrong(building)


def test_a_ring_that_should_have_been_on_the_neck_before_the_head(building, monkeypatch):
    monkeypatch.setattr(build_order, "EARLY", {})
    assert any(line.startswith("neck_collar: up: head_tray") for line in wrong(building, "Middle and collar")["Middle and collar"])


def test_middle_screws_that_are_in_too_early(building, monkeypatch):
    """With the horns' middle screws in, the hip bracket's arms don't get past them."""
    monkeypatch.setattr(build_order, "EARLY", {**build_order.EARLY, "left_hip_roll_horn_center_screw": "Hip side servos"})
    found = {step.title: (there, new, brought) for step, there, new, brought in build_order.plan(building.model)}
    there, new, brought = found["Legs onto the hips"]
    screw = {"left_hip_roll_horn_center_screw"}
    assert any("left_ankle" in line for line in build_order.look(building, "Legs onto the hips", there | screw, new - screw, brought)[0])


def test_a_plug_behind_a_cap(building):
    """The outer ankle cap hides the ankle servo's plug, so the plug goes in first."""
    leg = {id for id in building.solids if id.startswith("left_") and "ankle" in id}
    assert building.plug_meets("left_ankle_servo", "b", leg) == {"left_ankle_cap"}
    assert not building.plug_meets("left_ankle_servo", "b", leg - {"left_ankle_cap"})
