"""How much room the left leg has beside the body, with every hip and knee angle combined. The right leg is its mirror image.

    uv run leg_room.py               every pose the rules allow
    uv run leg_room.py --free        every angle each joint can reach alone, also those the rules in training/sim.py forbid

check.py only spreads 250 poses over joints like these, and names only the worst pair of each two moving bodies. This tries
some 100,000 and names every pair. The foot turns to the very ends the rules leave it, because that is where it gets tight.
"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor

import fcl
import numpy as np

import check
import joints
import shapes
from robot import robot

sys.path.append(str(joints.TRAINING))
ENOUGH = 3.0  # mm between leg and body, as in design.py
PARTS = ("bracket", "thigh", "shin", "foot")
KNEES = np.array([-42.4, -30, -15, 0, 20, 40, 60, 68, 75, 82, 90])
SOLIDS: dict[str, list[check.Solid]] = {}
LUMPS: dict[str, fcl.BVHModel] = {}


def lump(solids: list[check.Solid]) -> fcl.BVHModel:
    """Many parts as one, to find out quickly whether anything is near."""
    pieces = [piece for solid in solids for piece in solid.pieces]
    start = np.cumsum([0] + [len(points) for points, _ in pieces])
    points, sides = np.vstack([p for p, _ in pieces]), np.vstack([f + n for (_, f), n in zip(pieces, start)])
    tree = fcl.BVHModel()
    tree.beginModel(len(points), len(sides))
    tree.addSubModel(points, sides)
    tree.endModel()
    return tree


def load():
    for item in robot().items:
        name = item.on.removeprefix("left_")
        if name in ("trunk", *PARTS) and item.part.kind != "wire":
            SOLIDS.setdefault(name, []).append(check.Solid(item.id, shapes.build(item.part).bodies, item))
    LUMPS.update({name: lump(solids) for name, solids in SOLIDS.items()})


def distance(a, b, move) -> float:
    one, two = fcl.CollisionObject(a, fcl.Transform()), fcl.CollisionObject(b, fcl.Transform(*move))
    if fcl.collide(one, two, fcl.CollisionRequest(), fcl.CollisionResult()):
        return 0.0
    return max(fcl.distance(one, two, fcl.DistanceRequest(), fcl.DistanceResult()), 0.0)


def bends(name: str, free: bool) -> list[tuple[float, float]]:
    """The knee and ankle angles to try for a part of the leg. The foot reaches furthest with the ankle at an end, as far
    as the rules let it go there."""
    if name not in ("shin", "foot"):
        return [(0.0, 0.0)]
    if name == "shin":
        return [(float(knee), 0.0) for knee in KNEES]
    import sim

    low, high = np.degrees(sim.LIMITS["left_ankle"])
    return [(float(knee), float(ankle)) for knee in KNEES for ankle in (low, 0, high if free else min(high, sim.KNEE_AND_ANKLE - knee))]


def look(task, parts=PARTS) -> tuple[int, list]:
    """All poses for one lean and one swing: how many, and every pair of parts closer than ENOUGH."""
    import sim

    lean, swing, free = task
    toe_in, toe_out = (20.05, 20.05) if free else sim.most_turn(-lean, -swing)
    count, found = 0, []
    for turn in np.linspace(-toe_in, toe_out, 9):
        for name in parts:
            if name == "bracket" and swing != 0:
                continue
            for knee, ankle in bends(name, free):
                count += 1
                pose = {"left_hip_yaw": float(turn), "left_hip_roll": float(lean), "left_hip_pitch": float(swing), "left_knee": knee, "left_ankle": ankle}
                move = joints.pose(pose, (f"left_{name}",))[f"left_{name}"]
                if distance(LUMPS["trunk"], LUMPS[name], move) >= ENOUGH:
                    continue
                for a in SOLIDS["trunk"]:
                    if distance(a.tree, LUMPS[name], move) >= ENOUGH:
                        continue
                    for b in SOLIDS[name]:
                        gap = distance(a.tree, b.tree, move)
                        if gap == 0:
                            gap = -check.overlap(a.whole, b.whole, move)[0]
                        if gap < ENOUGH:
                            found.append((round(float(gap), 2), a.id, b.id, tuple(round(v) for v in pose.values())))
    return count, found


def sweep(free: bool, workers: int = 5) -> tuple[int, list]:
    leans, swings = np.linspace(-20.05, 20.05, 11), np.append(np.linspace(-70, 12, 22), 0)
    tasks = [(lean, swing, free) for lean in leans for swing in swings]
    for item in robot().items:
        shapes.build(item.part)  # draw what is new once, before the others all try to
    with ProcessPoolExecutor(workers, initializer=load) as pool:
        results = list(pool.map(look, tasks))
    return sum(n for n, _ in results), [row for _, rows in results for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--free", action="store_true", help="without the rules")
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    count, found = sweep(args.free, args.jobs)
    pairs: dict[tuple, list] = {}
    for gap, a, b, pose in found:
        pairs.setdefault((a, b), []).append((gap, pose))
    print(f"{count} poses. Pairs closer than {ENOUGH:g} mm, worst first; below 0 they overlap:")
    for (a, b), rows in sorted(pairs.items(), key=lambda pair: min(pair[1])):
        gap, pose = min(rows)
        print(f"{gap:6.1f} mm in {len(rows):4} poses  {a}, {b}: turn {pose[0]}, lean {pose[1]}, swing {pose[2]}, knee {pose[3]}, ankle {pose[4]}")
    if not pairs:
        print("   none")


if __name__ == "__main__":
    main()
