"""Finds a real way for a wire past everything solid: tools for whoever leads the wires. The ways found go into wiring_ways.py.

A Field says how far each place is from the nearest solid, as one moving body sees it. Whatever moves past that body
counts wherever it gets to. find() gives the shortest way that keeps some room, and rod() bends a strand of a given
length between two held ends as little as it can, without touching anything. wire_check.py has the last word: it takes
the wire's true shape and every part's.
"""

from functools import cached_property

import numpy as np
from scipy import ndimage
from scipy.optimize import minimize
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

import check
import joints
import shapes
import wire_check
from core import Robot


# ---------------------------------------------------------------- where there is room
class Field:
    """How far it is to the nearest solid, in mm, on a grid from low to high in the robot's frame."""

    def __init__(self, robot: Robot, body: str, low, high, skip=(), step: float = 0.5, count: int = 24, still: bool = False):
        """body: whose view it is. skip: parts to leave out. count: of random poses. still: leave out what moves past it."""
        self.low, self.step = np.array(low, float), step
        size = np.ceil((np.array(high) - self.low) / step).astype(int) + 1
        taken = np.zeros(size, bool)
        named = {name: [joint["name"] for joint in check.chain(body, name)] for name in {item.on for item in robot.items}}
        for item in robot.items:
            if item.id in skip or item.part.kind == "wire" or (still and named[item.on]):
                continue
            places, seen = [], set()
            for pose in wire_check.poses(count) if named[item.on] else ({},):
                angles = tuple(pose.get(name, 0.0) for name in named[item.on])
                if angles not in seen:
                    seen.add(angles)
                    moved = joints.pose(pose)
                    places.append(check.between(moved[body], moved[item.on]))
            for mesh in shapes.build(item.part).bodies:
                points = shapes.put(item, mesh.corners)
                ends = np.concatenate([points @ turn.T + shift for turn, shift in places])
                if (ends.max(0) < low).any() or (ends.min(0) > np.array(high)).any():
                    continue
                for number, (turn, shift) in enumerate(places):
                    there = points @ turn.T + shift
                    if (there.max(0) < low).any() or (there.min(0) > np.array(high)).any():
                        continue
                    self._mark(taken, there, mesh.sides, solid=number == 0)
        self.far = (ndimage.distance_transform_edt(~taken) * step - 0.35 * step).astype(np.float32)

    def _mark(self, taken, points, faces, solid):
        """Every cell the surface touches, and the inside of parts too."""
        a, b, c = (points[faces[:, k]] for k in range(3))
        long = np.max([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1), np.linalg.norm(c - b, axis=1)], 0)
        rows = np.ceil(long / (0.7 * self.step)).astype(int) + 1
        cells = []
        for n in np.unique(rows):
            some = rows == n
            u, v = np.meshgrid(np.arange(n + 1) / n, np.arange(n + 1) / n)
            inside = u + v <= 1 + 1e-9
            u, v = u[inside][None, :, None], v[inside][None, :, None]
            for part in np.array_split(np.flatnonzero(some), max(1, some.sum() * len(u[0]) // 2_000_000)):
                spots = a[part][:, None] + u * (b - a)[part][:, None] + v * (c - a)[part][:, None]
                cells.append(np.unique(np.round((spots.reshape(-1, 3) - self.low) / self.step).astype(np.int32), axis=0))
        cells = np.vstack(cells)
        first, last = cells.min(0), cells.max(0)
        alone = np.zeros(last - first + 1, bool)
        alone[tuple((cells - first).T)] = True
        if solid:
            alone = ndimage.binary_fill_holes(alone)
        from_, to = np.maximum(first, 0), np.minimum(last + 1, taken.shape)
        if (from_ < to).all():
            taken[tuple(map(slice, from_, to))] |= alone[tuple(map(slice, from_ - first, to - first))]

    @cached_property
    def slopes(self) -> list[np.ndarray]:
        return [slope.astype(np.float32) for slope in np.gradient(self.far, self.step)]

    def at(self, points: np.ndarray) -> np.ndarray:
        """Distances there. Outside the grid counts as free."""
        return ndimage.map_coordinates(self.far, ((points - self.low) / self.step).T, order=1, mode="constant", cval=99)

    def slope(self, points: np.ndarray) -> np.ndarray:
        cells = ((points - self.low) / self.step).T
        return np.column_stack([ndimage.map_coordinates(slope, cells, order=1, mode="constant", cval=0) for slope in self.slopes])


# ---------------------------------------------------------------- the shortest way
def find(field: Field, start, end, room: float, every: int = 2, shy: float = 6.0) -> np.ndarray | None:
    """The shortest way from start to end that stays `room` mm off everything, and likes to stay farther off."""
    far = field.far[::every, ::every, ::every]
    step, size = field.step * every, far.shape
    free, number = far > room, np.arange(far.size).reshape(size)
    rows, columns, cost = [], [], []
    for way in np.argwhere(np.ones((3, 3, 3))) - 1:
        if tuple(way) <= (0, 0, 0):
            continue
        here = tuple(slice(max(0, -d), n - max(0, d)) for d, n in zip(way, size))
        there = tuple(slice(max(0, d), n + min(0, d)) for d, n in zip(way, size))
        good = free[here] & free[there]
        rows.append(number[here][good])
        columns.append(number[there][good])
        cost.append(np.linalg.norm(way) * step * (1 + shy / np.minimum(far[here][good], far[there][good]) ** 2))
    graph = coo_matrix((np.concatenate(cost), (np.concatenate(rows), np.concatenate(columns))), (far.size,) * 2).tocsr()
    spots = np.argwhere(free)

    def nearest(point):
        cell = spots[np.linalg.norm(spots * step + field.low - point, axis=1).argmin()]
        return number[tuple(cell)]

    first, last = nearest(np.array(start)), nearest(np.array(end))
    long, before = dijkstra(graph, directed=False, indices=first, return_predecessors=True)
    if not np.isfinite(long[last]):
        return None
    path = [last]
    while path[-1] != first:
        path.append(before[path[-1]])
    return np.column_stack(np.unravel_index(path[::-1], size)) * step + field.low


# ---------------------------------------------------------------- a strand that is free between its ends
def spread(points: np.ndarray, count: int) -> np.ndarray:
    """The same line with evenly spaced points."""
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return np.column_stack([np.interp(np.linspace(0, far[-1], count), far, column) for column in points.T])


def rod(guess: np.ndarray, first, last, long: float | None, room: float, views, tight: float = 0.0, rounds=((50, 20), (500, 100), (3000, 300))) -> np.ndarray:
    """The least bent strand near the guess. first, last: its headings at both ends. long: its length in mm, or None for as short as it likes.

    views: (field, turn, shift) for each body whose solids count: a point p of the strand is at turn @ p + shift there."""
    p, n = guess.copy(), len(guess)
    piece = (long or check.length(guess)) / (n - 1)
    first, last = (np.array(way, float) / np.linalg.norm(way) for way in (first, last))
    p[1], p[-2] = p[0] + piece * first, p[-1] - piece * last
    free = np.arange(2, n - 2)

    def cost(x, hold, push):
        p[free] = x.reshape(-1, 3)
        slope = np.zeros_like(p)
        bent = (p[:-2] - 2 * p[1:-1] + p[2:]) / piece**2 * 9
        total = 20 * (bent**2).sum()
        pull = 40 * bent / piece**2 * 9
        slope[:-2] += pull
        slope[1:-1] -= 2 * pull
        slope[2:] += pull
        step = np.diff(p, axis=0)
        size = np.maximum(np.linalg.norm(step, axis=1), 1e-9)
        off = size - piece
        if long is None:  # only keeps the points evenly apart, and pulls a little
            off = size - size.mean()
            total += tight * size.sum()
            slope[1:] += tight * step / size[:, None]
            slope[:-1] -= tight * step / size[:, None]
        total += hold * (off**2).sum()
        pull = (2 * hold * off / size)[:, None] * step
        slope[1:] += pull
        slope[:-1] -= pull
        for field, turn, shift in views:
            there = p @ turn.T + shift
            lack = np.maximum(room - field.at(there), 0)
            total += push * (lack**2).sum()
            slope -= (2 * push * lack)[:, None] * (field.slope(there) @ turn)
        return total, slope[free].ravel()

    for hold, push in rounds:
        p[free] = minimize(cost, p[free].ravel(), args=(hold, push), jac=True, method="L-BFGS-B", options={"maxiter": 1500, "maxfun": 3000}).x.reshape(-1, 3)
    return p


def tightest(points: np.ndarray) -> float:
    """The smallest bending radius along the strand."""
    step = np.diff(points, axis=0)
    size = np.linalg.norm(step, axis=1)
    turn = np.arccos(np.clip((step[:-1] * step[1:]).sum(1) / size[:-1] / size[1:], -1, 1))
    return float(((size[:-1] + size[1:]) / 2 / np.maximum(turn, 1e-9)).min())
