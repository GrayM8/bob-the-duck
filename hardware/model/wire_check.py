"""Does every wire have a real way? Looks for wires that go through solid parts, standing and while the robot moves.

    uv run wire_check.py                          the coming robot: our own legs and trunk frame
    uv run wire_check.py --only neck --poses 200  wires with "neck" in their id, in more poses

A wire has its real thickness here, and the way that the web viewer and the simulator draw. A flat cable is its wires side
by side. It may not touch a part, except the one it is plugged into, close to that plug. This ends with an error if one
does. Poses keep to the rules the robot keeps to: the joints' limits and those in training/sim.py.
"""

import argparse
import sys
from dataclasses import dataclass, field
from functools import lru_cache

import fcl
import numpy as np

import check
import joints
import shapes
from core import Robot, Wire
from wire_shape import STEPS, curve, places

PLUG = 9.0  # mm from a socket that belong to its plug
EDGE = 0.1  # mm. Less than this could be either way


# ---------------------------------------------------------------- poses
@lru_cache
def poses(count: int = 64) -> tuple[dict, ...]:
    """Straight, standing, every joint at both of its ends, and a spread of poses with all joints turned at once."""
    from scipy.stats import qmc

    sys.path.append(str(joints.TRAINING))
    import sim

    every = [body["joint"] for body in joints.bodies() if body["joint"]]
    names = [joint["name"] for joint in every]
    low, high = np.array([(joint["min"], joint["max"]) for joint in every], float).T

    def keep(pose: dict) -> dict:
        """The nearest pose the software allows."""
        turned = sim.rein_in(np.radians([pose.get(name, 0.0) for name in sim.JOINTS]))
        kept = {**pose, **dict(zip(sim.JOINTS, map(float, np.degrees(turned))))}
        kept["head_pitch"] = float(np.degrees(sim.keep_head(*(np.radians(np.array(kept[name])) for name in ("neck_pitch", "head_pitch", "head_roll")))))
        return {name: round(kept.get(name, 0.0), 2) for name in names}

    spread = qmc.scale(qmc.Sobol(len(names), scramble=True, seed=1).random(count), low, high)
    ends = [{name: float(end)} for name, two in zip(names, zip(low, high)) for end in two]
    stand = {joint["name"]: joint["stand"] for joint in every}
    return tuple(keep(pose) for pose in ({}, stand, *ends, *(dict(zip(names, map(float, row))) for row in spread)))


# ---------------------------------------------------------------- the shape of a wire
def strands(wire: Wire) -> tuple[float, list[float]]:
    """How thick each round wire of a cable is, and how far to the side it lies. A flat cable is its wires side by side."""
    if not wire.flat:
        return wire.d, [0.0]
    wide, thick = wire.flat
    return thick, list(np.linspace(thick - wide, wide - thick, round(wide / thick)) / 2)


# ---------------------------------------------------------------- wires against parts
@dataclass
class Hit:
    """One wire that goes into one part."""

    wire: str
    part: str
    joints: list[str]  # that move the two against each other
    poses: list[dict] = field(default_factory=list)  # in which it does
    tried: int = 0
    at: np.ndarray | None = None  # where, in the first of them
    sure: bool = False  # by more than EDGE
    through: bool = False  # its middle too, not only its edge

    def __str__(self):
        when = "always" if len(self.poses) == self.tried else f"in {len(self.poses)} of {self.tried} poses"
        bent = {name: angle for name, angle in self.poses[0].items() if name in self.joints and abs(angle) >= 1}
        return (f"{self.wire} {'goes through' if self.through else 'cuts into' if self.sure else 'grazes'} {self.part} {when}, at {np.round(self.at).astype(int).tolist()}"
                f"{f', such as {check.told(bent)}' if bent else ''}")  # fmt: skip


def solids(robot: Robot) -> list[check.Solid]:
    return [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in robot.items if item.part.kind != "wire"]


def hits(robot: Robot, wires: list[Wire], count: int = 64, room: float = 0.0, parts: list[check.Solid] | None = None) -> list[Hit]:
    """Every wire and part that meet. room: mm that must stay free round the wire."""
    items, parts = {item.id: item for item in robot.items}, parts or solids(robot)
    corners = np.array([part.corners for part in parts])
    on = [part.item.on for part in parts]
    bodies = {wire.id: {body for body, _ in check.way_points(wire, items)} for wire in wires}
    between = {(wire.id, body): sorted({joint["name"] for own in bodies[wire.id] for joint in check.chain(own, body)}) for wire in wires for body in set(on)}
    found: dict[tuple[str, str], Hit] = {}
    tried: dict[tuple[str, str], set] = {}
    for pose in poses(count):
        moved = joints.pose(pose)
        turns, shifts = (np.array([moved[body][k] for body in on]) for k in (0, 1))
        placed = np.einsum("pij,pcj->pci", turns, corners) + shifts[:, None]
        lows, highs = placed.min(1), placed.max(1)
        there = [fcl.CollisionObject(part.tree, fcl.Transform(turn, shift)) for part, turn, shift in zip(parts, turns, shifts)]
        for wire in wires:
            fresh = set()  # bodies that haven't been in this place before, seen from the wire
            for body in set(on):
                angles, seen = tuple(pose[name] for name in between[wire.id, body]), tried.setdefault((wire.id, body), set())
                if angles not in seen:
                    seen.add(angles)
                    fresh.add(body)
            thick, sides = strands(wire)
            line = curve(check.path(wire, items, pose, moved))
            turned, middle, long = places(line, [(number * STEPS, side) for number, side in check.thin_sides(wire, items, moved)])
            far, size = np.cumsum(long), thick + 2 * (room + EDGE)
            reach = sides[-1] + size / 2
            low, high = np.minimum(line[:-1], line[1:]) - reach, np.maximum(line[:-1], line[1:]) + reach
            near = (low[:, None] < highs).all(2) & (high[:, None] > lows).all(2)

            def touches(k, b, d):
                """Where this bit of the wire, d thick, meets the part, or None."""
                around = fcl.CollisionObject(fcl.Capsule(sides[-1] + d / 2, long[b]), fcl.Transform(turned[b], middle[b]))
                if len(sides) > 1 and not fcl.collide(around, there[k], fcl.CollisionRequest(), fcl.CollisionResult()):
                    return None
                for side in sides:
                    bit = fcl.CollisionObject(fcl.Capsule(d / 2, long[b]), fcl.Transform(turned[b], middle[b] + side * turned[b][:, 0]))
                    result = fcl.CollisionResult()
                    if fcl.collide(bit, there[k], fcl.CollisionRequest(enable_contact=True), result):
                        return np.array(result.contacts[0].pos)

            for k in np.flatnonzero(near.any(0)):
                part = parts[k]
                if on[k] not in fresh:
                    continue
                for b in np.flatnonzero(near[:, k]):
                    if wire.start.partition(".")[0] == part.id and far[b] - long[b] < PLUG or wire.end.partition(".")[0] == part.id and far[b] > far[-1] - PLUG:
                        continue
                    at = touches(k, b, size)
                    if at is None:
                        continue
                    hit = found.setdefault((wire.id, part.id), Hit(wire.id, part.id, between[wire.id, on[k]], at=at))
                    if not hit.poses or hit.poses[-1] is not pose:
                        hit.poses.append(pose)
                    hit.sure = hit.sure or touches(k, b, size - 4 * EDGE) is not None
                    hit.through = hit.through or touches(k, b, 0.1) is not None
    for hit in found.values():
        hit.tried = len(tried[hit.wire, items[hit.part].on])
    return list(found.values())


def main():
    from robot import FRAMES, LEGS, robot

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--legs", choices=LEGS, default="new")
    parser.add_argument("--frame", choices=FRAMES, default="new")
    parser.add_argument("--only", default="", help="part of a wire's id")
    parser.add_argument("--poses", type=int, default=64)
    parser.add_argument("--room", type=float, default=0.0, help="mm that must stay free round every wire")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    plan = robot(args.legs, args.frame)
    wires = [wire for wire in plan.wires if args.only in wire.id]
    found = hits(plan, wires, args.poses, args.room)
    for wire in wires:
        mine = sorted((hit for hit in found if hit.wire == wire.id), key=lambda hit: (not hit.through, -len(hit.poses)))
        for hit in mine:
            print(hit)
    bad = {hit.wire for hit in found}
    print(f"{len(bad)} of {len(wires)} wires go into a part somewhere: {len(found)} pairs, {sum(hit.through for hit in found)} of them with the wire's middle. {len(poses(args.poses))} poses.")
    raise SystemExit(any(hit.sure for hit in found))


if __name__ == "__main__":
    main()
