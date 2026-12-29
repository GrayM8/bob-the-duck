"""The room that stays free inside the body whatever the legs and neck do.

    uv run swept_room.py                  writes _out/swept_room.npz
    uv run swept_room.py --step 2         coarser and quicker

For designing new frame parts without looking at the old ones: the file says how far each point is from the nearest
moving thing, and nothing about what that thing looks like. In it, `legs` and `neck` are grids of distances in mm (0 is
taken), `corner` is the place of the first point and `step` the distance between points. Order of the axes: x forward,
y to the robot's left, z up. Every joint goes through all of its range, in every combination, also ones the robot would
never use. Moving things grow by up to about 0.9 of a step for each joint above them, so the grid is on the safe side.

What turns on a bearing or a horn touches the body there, so the distance is 0 at those places. The head is left out:
its limits come from the shell and the software, because at both ends of all its joints it would reach into the body.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from scipy import ndimage

import joints
from find_room import dots
from robot import robot
from shapes import build, put

LOW, HIGH = np.array([-125, -65, -35]), np.array([45, 65, 120])  # the part of the body that is asked about
GROUPS = {"legs": ("left_hip", "right_hip"), "neck": ("neck_lower",)}  # the topmost bodies of each


def turns(joint: dict, away: np.ndarray, step: float) -> list[np.ndarray]:
    """Turns from one end of the joint to the other, so close that the farthest point moves one step at most."""
    axis = np.array(joint["axis"]) / np.linalg.norm(joint["axis"])
    reach = np.linalg.norm(away - np.outer(away @ axis, axis), axis=1).max()
    count = 2 + int(np.radians(joint["max"] - joint["min"]) * reach / step)
    return [joints.spin(axis, angle).T for angle in np.linspace(joint["min"], joint["max"], count)]


def swept(cells: np.ndarray, joint: dict, step: float, box=None) -> tuple[np.ndarray, np.ndarray]:
    """Everything the cells pass through when the joint turns, as a grid and its first cell. `box` limits it."""
    at = np.array(joint["at"])
    away = cells * step - at
    ways = turns(joint, away, step)
    if box is None:
        corners = np.array(list(product(*zip(away.min(0), away.max(0)))))
        ends = np.concatenate([corners @ way + at for way in ways]) / step
        box = np.floor(ends.min(0)).astype(int) - 2, np.ceil(ends.max(0)).astype(int) + 2
    first, size = box[0], box[1] - box[0] + 1
    grid = np.zeros(size, bool)
    for way in ways:
        there = np.round((away @ way + at) / step).astype(np.int32) - first
        there = there[((there >= 0) & (there < size)).all(1)]
        grid[tuple(there.T)] = True
    return grid, first


def cells_of(body: str, own: dict[str, np.ndarray], step: float) -> np.ndarray | None:
    """The outer layer of all a body and everything that hangs from it can fill, before its own joint turns."""
    pieces = [own[body]] if body in own else []
    for entry in joints.bodies():
        if entry["parent"] == body and (hanging := cells_of(entry["id"], own, step)) is not None:
            grid, first = swept(hanging, entry["joint"], step)
            pieces.append((np.argwhere(grid & ~ndimage.binary_erosion(grid)) + first).astype(np.int32))
    return np.unique(np.concatenate(pieces), axis=0) if pieces else None


def taken(top: str, step: float) -> np.ndarray:
    """Which cells of the asked box this body and everything that hangs from it can reach."""
    own = {}
    for item in robot().items:
        hangs_from = {entry["id"] for entry in joints.above(item.on)}
        if top in hangs_from and "head" not in hangs_from:
            shown = [1.0 * dots(put(item, body.corners), body.sides) for body in build(item.part).bodies]
            own.setdefault(item.on, []).extend(shown)
    own = {body: np.unique(np.round(np.concatenate(p) / step).astype(np.int32), axis=0) for body, p in own.items()}
    joint = next(entry["joint"] for entry in joints.bodies() if entry["id"] == top)
    box = np.round(LOW / step).astype(int), np.round(HIGH / step).astype(int)
    return ndimage.binary_fill_holes(swept(cells_of(top, own, step), joint, step, box)[0])


def free_room(step: float = 1.0) -> dict[str, np.ndarray]:
    answer = {"corner": np.round(LOW / step) * step, "step": np.array(step)}
    with ProcessPoolExecutor(3) as pool:
        jobs = {name: [pool.submit(taken, top, step) for top in tops] for name, tops in GROUPS.items()}
        for name, waiting in jobs.items():
            grid = np.any([job.result() for job in waiting], axis=0)
            answer[name] = (ndimage.distance_transform_edt(~grid) * step).astype(np.float32)
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--step", type=float, default=1.0, help="mm between points")
    room = free_room(parser.parse_args().step)
    out = Path(__file__).parent / "_out" / "swept_room.npz"
    np.savez_compressed(out, **room)
    for name in GROUPS:
        print(f"{name}: {100 * (room[name] > 0).mean():.0f}% of the box stays free")
    print("wrote", out)


if __name__ == "__main__":
    main()
