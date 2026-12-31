"""The two hand moves of the head's floor that the building steps ask for: over the neck, and soldering its regulator."""

import fcl
import numpy as np
import pytest

import check
import joints
import shapes
import wire_check
from core import turned
from robot import robot

HIGH = 140  # mm above its place it is clear of everything
LOW = 60  # mm under its place it lies on the body
# forward, up, chin down in degrees. In between it moves evenly
OVER = ((0, HIGH, 0), (57.6, 48.8, 27.6), (7.6, 4.3, 36.4), (-7.4, 3.4, 32.7), (-4.2, -17, 4.7), (0, -40, 0), (0, -LOW, 0))
TURNS_ABOUT = np.array([10.0, 0, 185])


class Bench:
    def __init__(self):
        self.robot = robot()
        self.items = {item.id: item for item in self.robot.items}
        self.solids, self.poses = {}, joints.pose({})

    def when(self, title: str) -> set[str]:
        """What is on the robot when this step begins."""
        there = set()
        for step in self.robot.steps:
            if step.title == title:
                return there
            there |= set(step.adds)
        raise AssertionError(title)

    def step(self, title: str) -> set[str]:
        return set(next(step for step in self.robot.steps if step.title == title).adds)

    def things(self, ids, turn=np.eye(3), move=(0, 0, 0)) -> list[tuple[str, fcl.CollisionObject]]:
        """These parts at their places, or all moved together. The inserts sit inside other parts."""
        found = []
        for id in sorted(ids & set(self.items)):
            item = self.items[id]
            if item.part.id.startswith("insert"):
                continue
            if id not in self.solids:
                self.solids[id] = check.Solid(id, shapes.build(item.part).bodies, item)
            own, at = self.poses[item.on]
            found.append((id, fcl.CollisionObject(self.solids[id].tree, fcl.Transform(turn @ own, turn @ at + np.array(move, float)))))
        return found


@pytest.fixture(scope="module")
def bench():
    return Bench()


def hits(ones, others) -> set[tuple[str, str]]:
    touch = lambda a, b: fcl.collide(a, b, fcl.CollisionRequest(), fcl.CollisionResult())
    return {(one, other) for one, a in ones for other, b in others if touch(a, b)}


def lowered(forward: float, up: float, chin: float) -> dict:
    a = np.radians(chin)
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    return {"turn": turn, "move": TURNS_ABOUT + (forward, 0, up) - turn @ TURNS_ABOUT}


def test_the_floor_goes_over_the_neck_only_before_the_deck(bench):
    floor = bench.step("Head's power")
    neck = bench.things(bench.when("Head floor over the neck") - floor)
    for a, b in zip(np.array(OVER), np.array(OVER)[1:]):
        for part in np.linspace(0, 1, int(np.linalg.norm(b - a) / 3) + 2):
            at = a + (b - a) * part
            assert not hits(bench.things(floor, **lowered(*at)), neck), at.round(1)
    deck = bench.things(bench.step("Head deck"))
    assert any(hits(bench.things(floor, **lowered(*at)), deck) for at in OVER)


def test_the_floor_goes_straight_up_round_the_deck(bench):
    floor = bench.step("Head's power")
    there = bench.things(bench.when("Head floor") - floor)
    for low in (LOW, 45, 30, 20, 10, 6):  # above that the boards are in its grooves
        assert not hits(bench.things(floor, move=(0, 0, -low)), there), low


def test_an_iron_reaches_the_regulator_from_behind(bench):
    """Tip 1.5 mm thick, from 40 mm behind its end a handle of 20 mm, from 20 or more sides for each of the four joints."""
    there = bench.when("Head floor")
    parts = [thing for _, thing in bench.things(there)]
    wires = []
    for wire in bench.robot.wires:
        if wire.id in there:
            line = wire_check.curve(check.path(wire, bench.items, {}, bench.poses))
            wires.append((line, wire_check.strands(wire)))
    manager = fcl.DynamicAABBTreeCollisionManager()
    manager.registerObjects(parts)
    manager.setup()
    item = bench.items["regulator"]
    turn = turned(item.turn)
    for port in item.part.ports:
        if port.name not in ("in 1", "in 2", "ground_in 1", "ground_in 2"):
            continue
        joint = turn @ np.array([port.at[0], port.at[1], 0.7]) + item.at  # on the side of the coil, away from the wires
        free = 0
        for up in range(-20, 91, 10):
            for side in range(-80, 81, 10):
                u, s = np.radians([up, side])
                way = np.array([-np.cos(u) * np.cos(s), np.cos(u) * np.sin(s), np.sin(u)])
                free += not any(blocked(manager, wires, joint + way * a, joint + way * b, r) for a, b, r in ((1, 40, 0.75), (40, 160, 10)))
        assert free >= 20, port.name


def blocked(manager, wires, a, b, radius) -> bool:
    long = np.linalg.norm(b - a)
    z = (b - a) / long
    x = np.cross(z, (0, 1, 0) if abs(z[1]) < 0.9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    met = fcl.CollisionData()
    manager.collide(fcl.CollisionObject(fcl.Cylinder(radius, long), fcl.Transform(np.column_stack([x, np.cross(z, x), z]), (a + b) / 2)), met, fcl.defaultCollisionCallback)
    if met.result.is_collision:
        return True
    for line, (thick, sides) in wires:
        along = np.clip((line - a) @ z, 0, long)
        if np.linalg.norm(line - a - along[:, None] * z, axis=1).min() < radius + max(np.abs(sides)) + thick / 2:
            return True
    return False
