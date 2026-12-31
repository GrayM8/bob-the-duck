"""How long do the wires last? Every bend back and forth tires the copper, until one strand after the other breaks.

    uv run wire_life.py                   hours of walking and looks to the side for each cable
    uv run wire_life.py --strand 0.06     with other strands, in mm

The movements come from steps.npz, which training/record_joints.py writes. Run that after every new walk.

For every bit of every wire: how its bend changes over time, in the wire's own frame. The outside of a copper strand
stretches by half its diameter times that change. Each swing counts by its size (rainflow count, then Miner's rule), with
two curves for how many swings copper takes:
- LOW: annealed copper in one piece, pulled and pushed (Hatanaka 1990). Too strict for thin strands, which slip.
- HIGH: 0.08 mm wire of a copper alloy, bent left and right round a rod (US patent 11,545,277). Soft copper takes less.
By another patent (US 6,103,976), soft 0.08 mm wire takes about 15,000 of these bends at 5 mm radius, near HIGH. The truth
for our wires lies between them. Twisting isn't counted: by our estimate it adds 0.03 percent at most. Neither curve knows about corrosion, sharp edges or a strand hurt while crimping.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

import check
import joints
from core import Loop

LOW = np.array([(0.01544, 646), (0.01037, 1698), (0.00517, 3840), (0.00435, 5749), (0.00307, 17171), (0.00215, 33463), (0.00100, 800583), (0.00072, 5803840)])  # stretch to each side, and swings back and forth
HIGH = np.array([(0.0079, 13968), (0.0040, 82064)])
STEPS = Path(__file__).with_name("steps.npz")
LOOK_TIME = 8.0  # s, as in training/record_joints.py
FINE = 0.05  # mm, a strand of the wire chosen for the cables that bend: 22 AWG with 168 strands, see bending_wire.md
ORDINARY = 0.08  # the same for ordinary silicone wire, with 60 strands
THIN = 0.04  # the same for the 29 AWG wire of the signals up the neck. It only comes with these
SMALL = 2e-4  # swings below this don't count: far under what copper takes for ever


def swings(stretch: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How many swings of this size it takes, by the stricter curve and by the milder one: lines through the tables' points
    in a double-log plot, straight on beyond. Below 0.07 percent HIGH is the stricter one."""
    found = []
    for table in (LOW, HIGH):
        x, y = np.log(table[::-1, 0]), np.log(table[::-1, 1])
        at = np.log(np.maximum(stretch, 1e-9))
        k = np.clip(np.searchsorted(x, at) - 1, 0, len(x) - 2)
        found.append(np.exp(y[k] + (at - x[k]) * (y[k + 1] - y[k]) / (x[k + 1] - x[k])))
    return np.minimum(*found), np.maximum(*found)


def rainflow(line: np.ndarray) -> tuple[list[float], list[float]]:
    """The swings in a line of numbers: how far each goes, and 1 for a whole one or 0.5 for a half."""
    line = line[np.r_[True, np.diff(line) != 0]]  # a stop at a turning point must not hide it
    turn = np.flatnonzero(np.diff(np.sign(np.diff(line))) != 0) + 1
    stack, size, count = [], [], []
    for value in line[np.r_[0, turn, len(line) - 1]]:
        stack.append(float(value))
        while len(stack) > 2 and abs(stack[-1] - stack[-2]) >= abs(stack[-2] - stack[-3]):
            size.append(abs(stack[-2] - stack[-3]))
            if len(stack) == 3:
                count.append(0.5)
                stack.pop(0)
            else:
                count.append(1.0)
                del stack[-3:-1]
    size += [abs(b - a) for a, b in zip(stack, stack[1:])]
    return size, count + [0.5] * (len(size) - len(count))


def _along(side: np.ndarray, ways: np.ndarray) -> np.ndarray:
    """A direction across a wire, taken along its bits without twisting. side: across the first one."""
    found = [side]
    for a, b in zip(ways, ways[1:]):
        side = side - b * (side @ b) if a @ b > 0.999999 else side - (a + b) * (side @ b) / (1 + a @ b)
        found.append(side / np.linalg.norm(side))
    return np.array(found)


def _tied(wire) -> list[bool]:
    """For each point of a wire whether it is held on a part, not in a loose loop. The two ends are plugs."""
    held = [True, True]
    for point in wire.via:
        held += [False] * len(point.shapes[0]) if isinstance(point, Loop) else [True]
    return held + [True, True]


def bends(wire, items: dict, poses: list[dict], moved: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """1/mm at every point between the ends, in two directions across the wire, for every pose. And where the points are in the last one.

    The directions stay with the copper: where the wire is tied to a part they turn with that part. A loose bit between
    two ties shares out the twist that the two ends have against each other."""
    on, held = [body for body, _ in check.way_points(wire, items)], _tied(wire)
    fixed = [held[k] and held[k + 1] and on[k] == on[k + 1] for k in range(len(on) - 1)]  # bits that can't change
    runs, start = [], None  # loose bits: the fixed bit before and the one after
    for k, still in enumerate(fixed):
        if still:
            if start is not None and k > start + 1:
                runs.append((start, k))
            start = k
    found, first = [], None
    for pose, place in zip([{}, *poses], [joints.pose({}), *moved]):
        points = check.path(wire, items, pose, place)
        step = np.diff(points, axis=0)
        long = np.linalg.norm(step, axis=1)
        way = step / long[:, None]
        if first is None:  # at rest: any direction, taken along the whole wire
            side = np.cross(way[0], (0, 0, 1) if abs(way[0][2]) < 0.9 else (1, 0, 0))
            first = place, _along(side / np.linalg.norm(side), way)
            continue
        sides = first[1].copy()
        for k in np.flatnonzero(fixed):
            sides[k] = place[on[k]][0] @ first[0][on[k]][0].T @ first[1][k]
        for a, b in runs:
            loose = _along(sides[a], way[a : b + 1])
            off = np.arctan2(np.cross(loose[-1], sides[b]) @ way[b], loose[-1] @ sides[b])
            angle = (off * np.cumsum(long[a : b + 1]) / long[a : b + 1].sum())[:, None]
            sides[a + 1 : b] = (np.cos(angle) * loose + np.sin(angle) * np.cross(way[a : b + 1], loose))[1:-1]
        change = np.diff(way, axis=0) / ((long[1:] + long[:-1]) / 2)[:, None]
        found.append(np.stack([(change * sides[:-1]).sum(1), (change * np.cross(way, sides)[:-1]).sum(1)], 1))
    assert np.isfinite(found).all(), f"{wire.id} turns back on itself somewhere, so its way is wrong"
    return np.array(found), points[1:-1]


def worn(change: np.ndarray, strand: float) -> np.ndarray:
    """The share of its life each point has used up after these movements, by the stricter curve and by the milder one."""
    used = np.zeros((2, change.shape[1]))
    for angle in np.radians((0, 45, 90, 135)):  # round the strand
        stretch = strand / 2 * (change @ (np.cos(angle), np.sin(angle)))
        for point in np.flatnonzero(np.ptp(stretch, axis=0) > 2 * SMALL):
            size, count = map(np.array, rainflow(stretch[:, point]))
            big = size > 2 * SMALL
            used[:, point] = np.maximum(used[:, point], [(count[big] / many).sum() for many in swings(size[big] / 2)])
    return used


def life(robot, wires, angles: np.ndarray, names: list[str], strand: float) -> list[tuple]:
    """For each wire: the share of its life it uses up in these movements, by the stricter and the milder curve, how far its strands stretch to each side, and where."""
    items = {item.id: item for item in robot.items}
    moves = {name for name, turned in zip(names, np.ptp(angles, axis=0)) if turned > 1}  # degrees
    poses = [dict(zip(names, map(float, row))) for row in angles]
    moved, told = [joints.pose(pose) for pose in poses], []
    for wire in wires:
        bodies = list(dict.fromkeys(body for body, _ in check.way_points(wire, items)))
        if not moves & {joint["name"] for body in bodies for joint in check.chain(bodies[0], body)}:
            continue  # nothing moves it
        change, at = bends(wire, items, poses, moved)
        one = THIN if wire.gauge == "29 AWG" else strand
        strict, mild = worn(change, one)
        k = int(strict.argmax())
        told.append((wire.id, strict[k], mild.max(), one / 4 * np.ptp(change[:, k], axis=0).max(), at[k]))
    return sorted(told, key=lambda one: -one[1])


def lasts(robot, wires, strand: float, movements=("straight", "curves", "look")) -> dict[str, dict[str, tuple]]:
    """For each movement in STEPS and each wire that it moves: how long the wire lasts, at least and at most, the stretch and
    the place. In hours of walking, or for "look" in looks to both sides. Endless if it bends too little to tire."""
    known, found = np.load(STEPS), {}
    for name in movements:
        angles = known[name]
        seconds = len(angles) / float(known["rate"])
        much = seconds / LOOK_TIME if name == "look" else seconds / 3600
        found[name] = {id: (much / most if most else np.inf, much / least if least else np.inf, stretch, at) for id, most, least, stretch, at in life(robot, wires, angles, known["names"].tolist(), strand)}
    return found


def main():
    from robot import robot

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--strand", type=float, nargs="+", default=[FINE, ORDINARY], help="mm, one copper strand")
    parser.add_argument("--only", default="", help="part of a wire's id")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    plan = robot()
    for strand in args.strand:
        for name, wires in lasts(plan, [wire for wire in plan.wires if args.only in wire.id], strand).items():
            print(f"\n{name}, strands of {strand} mm")
            for id, (low, high, stretch, at) in wires.items():
                long = "doesn't tire" if low == np.inf else f"{low:,.0f} to {high:,.0f} {'looks' if name == 'look' else 'hours'}" if high < np.inf else f"{low:,.0f} {'looks' if name == 'look' else 'hours'} or more"
                print(f"  {id:32} {long:28} stretch {100 * stretch:.2f} percent to each side, at {np.round(at).astype(int).tolist()}")


if __name__ == "__main__":
    main()
