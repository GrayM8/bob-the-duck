"""How close do the two lower legs come to each other while Bob really walks, is driven about and gets up?

    uv run feet_apart.py               today's legs and our own, over the same motions
    uv run feet_apart.py --minutes 4   longer random drives

The motions come from the simulation in training/, with the policies that are there now: record them again after a new
walk is trained. Its feet are simpler shapes than ours, and they push each other apart when they touch. So this tells
whether our feet are close to rubbing, not what happens once they do.
"""

import argparse
import sys

import fcl
import numpy as np

import check
import joints
import shapes
from leg_room import lump
from robot import LEGS, robot

sys.path.append(str(joints.TRAINING))
ENOUGH = 3.0  # mm
LOWER = ("shin", "foot")


def record(minutes: float) -> dict[str, np.ndarray]:
    """Joint angles in degrees, 50 a second, for four kinds of motion."""
    import sim

    bob, rng = sim.Bob(), np.random.default_rng(0)
    names = {name: k for k, name in enumerate(sim.JOINTS)}
    angles = lambda: np.degrees(bob.data.qpos[bob.qpos][[names[name] for name in LEG_JOINTS]])
    found = {"straight on, sideways and turning": [], "random drives": [], "shoved while walking": [], "falling and getting up": []}
    top = bob.TOP_SPEED

    def run(kind, seconds, each=None):
        for tick in range(int(seconds / sim.TICK)):
            if each:
                each(tick)
            bob.tick()
            found[kind].append(angles())

    for way in [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]:
        bob.reset()
        bob.drive(*(top * way))
        run("straight on, sideways and turning", 6)
    bob.reset()

    def wander(tick):
        if tick % 25 == 0 and rng.random() < 0.5:  # a new command every second or so, often from one end to the other
            bob.drive(*(top * rng.choice([-1, -0.5, 0, 0.5, 1], 3)))

    run("random drives", 60 * minutes, wander)
    for _ in range(24):
        bob.reset()
        bob.drive(*(top * rng.uniform(-1, 1, 3)))
        run("shoved while walking", 1.5)
        bob.shove(*rng.uniform(-0.5, 0.5, 2))
        run("shoved while walking", 2.5)
    for _ in range(12):
        bob.reset()
        bob.shove(*(rng.choice([-1, 1], 2) * rng.uniform(0.8, 1.6, 2)))
        run("falling and getting up", 8)
    return {kind: np.array(rows) for kind, rows in found.items()}


LEG_JOINTS = [f"{side}_{joint}" for side in ("left", "right") for joint in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")]


def closest(motion: np.ndarray, legs: dict, count: int = 4000) -> list[tuple[float, str, str, dict]]:
    """The smallest gap for each pair of lower-leg sections, tried on the moments when their middles are closest."""
    pairs = [(f"left_{a}", f"right_{b}") for a in LOWER for b in LOWER]
    middles = {name: solid[1] for name, solid in legs.items()}
    poses = [dict(zip(LEG_JOINTS, map(float, row))) for row in motion[np.linspace(0, len(motion) - 1, min(len(motion), count)).astype(int)]]
    best = {pair: (np.inf, {}) for pair in pairs}
    for pose in poses:
        moved = joints.pose(pose, tuple(legs))
        for pair in pairs:
            (turn, shift), a, b = check.between(moved[pair[0]], moved[pair[1]]), *(legs[name] for name in pair)
            if np.linalg.norm(turn @ middles[pair[1]] + shift - middles[pair[0]]) - a[2] - b[2] > best[pair][0]:
                continue
            one, two = fcl.CollisionObject(a[0], fcl.Transform()), fcl.CollisionObject(b[0], fcl.Transform(turn, shift))
            hit = fcl.collide(one, two, fcl.CollisionRequest(), fcl.CollisionResult())
            gap = 0.0 if hit else fcl.distance(one, two, fcl.DistanceRequest(), fcl.DistanceResult())
            if gap < best[pair][0]:
                best[pair] = gap, pose
    return sorted((gap, *pair, pose) for pair, (gap, pose) in best.items())


def solids(layout: str) -> dict:
    """Each lower-leg section as one shape, with its middle and how far it reaches from there."""
    found = {}
    for item in robot(legs=layout).items:
        if item.on.endswith(LOWER) and item.part.kind != "wire":
            found.setdefault(item.on, []).append(check.Solid(item.id, shapes.build(item.part).bodies, item))
    sections = {}
    for name, parts in found.items():
        points = np.vstack([p for part in parts for p, _ in part.pieces])
        middle = (points.min(0) + points.max(0)) / 2
        sections[name] = lump(parts), middle, float(np.linalg.norm(points - middle, axis=1).max())
    return sections


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minutes", type=float, default=2, help="of random driving")
    motions = record(parser.parse_args().minutes)
    for layout in LEGS:
        legs = solids(layout)
        print(f"\n{layout} legs, smallest gaps in mm:")
        for kind, motion in motions.items():
            gap, a, b, pose = closest(motion, legs)[0]
            at = ", ".join(f"{name.replace('_', ' ')} {angle:.0f}" for name, angle in pose.items() if "yaw" in name or "roll" in name)
            print(f"  {gap:5.1f}  {kind}: {a.replace('_', ' ')} and {b.replace('_', ' ')}, with {at}")


if __name__ == "__main__":
    main()
