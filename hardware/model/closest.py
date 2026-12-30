"""How close two parts of the robot come to each other, over every angle of the joints between them.

    uv run closest.py left_hip_bracket trunk_bottom            the least and the most, in which pose, and where on both
    uv run closest.py nod_cheek/head_yoke wire_tray/head_deck  several pairs

check.py does this for all parts and only names those that come too close. This one tells the gap of any pair, for a change
you are thinking about. Two parts that move against each other through many joints are tried in some hundred poses.
"""

import argparse
import sys

import fcl
import numpy as np

import check
import joints
import shapes
from robot import robot


def nearest(a: check.Solid, b: check.Solid, move) -> tuple[float, np.ndarray, np.ndarray]:
    """The gap, and the nearest point on each, in the frame of the first one."""
    found = fcl.DistanceResult()
    gap = fcl.distance(check.placed(a), check.placed(b, move), fcl.DistanceRequest(enable_nearest_points=True), found)
    return (gap, *(np.array(point) for point in found.nearest_points))


def over_all_poses(a: check.Solid, b: check.Solid) -> list[tuple]:
    """(gap, pose, point on a, point on b), the closest first. Both points are where they are on the robot at rest."""
    one, two = a.item.on, b.item.on
    chain, rows = check.chain(one, two), []
    for pose in check.poses(chain) if chain else [{}]:
        placed = joints.pose(pose, (one, two)) if chain else None
        move = check.between(placed[one], placed[two]) if chain else check.STILL
        gap, on_a, on_b = nearest(a, b, move)
        rows.append((gap, pose, on_a, (on_b - move[1]) @ move[0]))
    return sorted(rows, key=lambda row: row[0])


def main():
    parser = argparse.ArgumentParser(description="How close two parts come to each other in any pose.")
    parser.add_argument("parts", nargs="+", help="two ids from robot.py, or any number of pairs like one/other")
    a = parser.parse_args()
    pairs = [tuple(pair.split("/")) for pair in a.parts] if "/" in a.parts[0] else [tuple(a.parts)]
    items = {item.id: item for item in robot().items}
    for pair in pairs:
        if len(pair) != 2 or set(pair) - set(items):
            sys.exit(f"{' '.join(pair)}? Give two ids from robot.py")
        solids = [check.Solid(id, shapes.build(items[id].part).bodies, items[id]) for id in pair]
        rows = over_all_poses(*solids)
        gap, pose, on_a, on_b = rows[0]
        when = check.told(pose) if pose else "always, they don't move against each other"
        print(f"{pair[0]} and {pair[1]}: {gap:.2f} mm at the closest ({when}), {rows[-1][0]:.2f} at most. At {on_a.round(1).tolist()} on the first, {on_b.round(1).tolist()} on the second", flush=True)


if __name__ == "__main__":
    main()
