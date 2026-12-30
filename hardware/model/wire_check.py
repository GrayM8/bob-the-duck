"""Does every wire have a real way? Looks for wires that go through solid parts, standing and while the robot moves.

    uv run wire_check.py                          today's body and legs
    uv run wire_check.py --shell new --legs new   the next ones
    uv run wire_check.py --only neck --poses 200  wires with "neck" in their id, in more poses

A wire is the tube that the web viewer draws, with its real thickness, and also the straight lines between its points
that the simulator draws. Neither may touch a part, except the one it is plugged into, close to that plug. It ends with
an error if one does. Poses keep to the rules the robot keeps to: the joints' limits and those in training/sim.py.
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

PLUG = 9.0  # mm from a socket that belong to its plug
STEPS = 6  # pieces between two points of a wire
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
    low, high = np.array([(-60, 60) if "antenna" in joint["name"] else (joint["min"], joint["max"]) for joint in every], float).T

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
def curve(points: np.ndarray) -> np.ndarray:
    """The soft line through the points that hardware/viewer/src/wire.ts draws."""
    before, after = np.vstack([points[:1], points[:-1]]), np.vstack([points[1:], points[-1:]])
    slope, gap = after - before, np.linalg.norm(np.diff(points, axis=0), axis=1)
    near = np.minimum(np.r_[np.inf, gap], np.r_[gap, np.inf])
    long = np.maximum(np.linalg.norm(slope, axis=1), 1e-9)
    slope = slope * (np.minimum(near, long / 2) / long)[:, None]
    s = (np.arange(STEPS) / STEPS)[None, :, None]
    a, b, m, n = (x[:, None] for x in (points[:-1], points[1:], slope[:-1], slope[1:]))
    line = (2 * s**3 - 3 * s**2 + 1) * a + (s**3 - 2 * s**2 + s) * m + (3 * s**2 - 2 * s**3) * b + (s**3 - s**2) * n
    return np.vstack([line.reshape(-1, 3), points[-1:]])


def piece(wide: float, thick: float, long: float):
    """A short bit of wire: a box, or a capsule if it is round."""
    return fcl.Capsule(thick / 2, long) if wide == thick else fcl.Box(wide, thick, long)


def places(line: np.ndarray) -> tuple[list[fcl.Transform], np.ndarray]:
    """Where each bit of wire between two points sits, and how far along the wire each starts and ends. A flat cable turns with its way, as in the viewer."""
    step = np.diff(line, axis=0)
    long = np.linalg.norm(step, axis=1)
    far = np.r_[0, np.cumsum(long)]
    along = step / np.maximum(long, 1e-9)[:, None]
    up = np.array([0, 0, 1.0]) - along[0] * along[0][2]
    if up @ up < 0.05:
        up = np.array([1.0, 0, 0]) - along[0] * along[0][0]
    found = []
    for a, b, way in zip(line, line[1:], along):
        up = up - way * (up @ way)
        up /= np.linalg.norm(up)
        found.append(fcl.Transform(np.column_stack([np.cross(up, way), up, way]), (a + b) / 2))
    return found, np.c_[far[:-1], far[1:]]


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
    drawn: bool = False  # in the viewer. If not, only the simulator's straight lines cut the corner

    def __str__(self):
        when = "always" if len(self.poses) == self.tried else f"in {len(self.poses)} of {self.tried} poses"
        bent = {name: angle for name, angle in self.poses[0].items() if name in self.joints and abs(angle) >= 1}
        return (f"{self.wire} {'goes through' if self.through else 'cuts into' if self.sure else 'grazes'} {self.part} {when}, at {np.round(self.at).astype(int).tolist()}"
                f"{f', such as {check.told(bent)}' if bent else ''}{'' if self.drawn else ' (only in the simulator)'}")  # fmt: skip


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
            points = check.path(wire, items, moved)
            wide, thick = wire.flat or (wire.d, wire.d)
            for line, more, drawn in ((curve(points), wide - thick, True), (points, 0.0, False)):
                size = thick + 2 * (room + EDGE)
                bits, far = places(line)
                low, high = (np.minimum(line[:-1], line[1:]) - (size + more) / 2, np.maximum(line[:-1], line[1:]) + (size + more) / 2)
                near = (low[:, None] < highs).all(2) & (high[:, None] > lows).all(2)
                for k in np.flatnonzero(near.any(0)):
                    part = parts[k]
                    if on[k] not in fresh:
                        continue
                    for b in np.flatnonzero(near[:, k]):
                        if wire.start.partition(".")[0] == part.id and far[b, 0] < PLUG or wire.end.partition(".")[0] == part.id and far[b, 1] > far[-1, 1] - PLUG:
                            continue
                        long, result = far[b, 1] - far[b, 0], fcl.CollisionResult()
                        if not fcl.collide(fcl.CollisionObject(piece(size + more, size, long), bits[b]), there[k], fcl.CollisionRequest(enable_contact=True), result):
                            continue
                        hit = found.setdefault((wire.id, part.id), Hit(wire.id, part.id, between[wire.id, on[k]]))
                        if not hit.poses or hit.poses[-1] is not pose:
                            hit.poses.append(pose)
                        if hit.at is None:
                            hit.at = np.array(result.contacts[0].pos)
                        hit.drawn |= drawn
                        for word, less in (("sure", 2 * EDGE), ("through", size - 0.1)):
                            if not getattr(hit, word):
                                thin = fcl.CollisionObject(piece(max(size + more - less, 0.1), size - less, long), bits[b])
                                setattr(hit, word, bool(fcl.collide(thin, there[k], fcl.CollisionRequest(), fcl.CollisionResult())))
    for hit in found.values():
        hit.tried = len(tried[hit.wire, items[hit.part].on])
    return list(found.values())


def main():
    from robot import LEGS, SHELLS, robot

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shell", choices=SHELLS, default="today")
    parser.add_argument("--legs", choices=LEGS, default="today")
    parser.add_argument("--only", default="", help="part of a wire's id")
    parser.add_argument("--poses", type=int, default=64)
    parser.add_argument("--room", type=float, default=0.0, help="mm that must stay free round every wire")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    plan = robot(args.shell, args.legs)
    wires = [wire for wire in plan.wires if args.only in wire.id]
    found = hits(plan, wires, args.poses, args.room)
    for wire in wires:
        mine = sorted((hit for hit in found if hit.wire == wire.id), key=lambda hit: (not hit.through, -len(hit.poses)))
        for hit in mine:
            print(hit)
    bad = {hit.wire for hit in found}
    print(f"{len(bad)} of {len(wires)} wires go into a part somewhere: {len(found)} pairs, {sum(hit.through for hit in found)} of them with the wire's middle. {len(poses(args.poses))} poses.")
    raise SystemExit(bool(found))


if __name__ == "__main__":
    main()
