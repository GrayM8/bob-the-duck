"""The shape of a wire between its points. Needs only numpy, so the checker and the simulator both use it."""

import math

import numpy as np

STEPS = 6  # pieces between two points
_READ: dict[int, tuple] = {}


def _as_numbers(shapes) -> np.ndarray:
    """The same shapes are asked for in every pose, so they are only read once."""
    if id(shapes) not in _READ:
        _READ[id(shapes)] = shapes, np.array(shapes, float)  # keeps the shapes too, so that nothing else gets their id
    return _READ[id(shapes)][1]


def between(known, shapes, now) -> np.ndarray:
    """The points of a loop at these angles of its joints. known, shapes: the angles and shapes of a Loop in core.py."""
    points = _as_numbers(shapes).reshape(*map(len, known), -1, 3)
    for angles, angle in zip(known, now):
        k = int(np.clip(np.searchsorted(angles, angle) - 1, 0, len(angles) - 2))
        share = np.clip((angle - angles[k]) / (angles[k + 1] - angles[k]), 0, 1)
        points = points[k] + share * (points[k + 1] - points[k])
    return points


def curve(points: np.ndarray, steps: int = STEPS) -> np.ndarray:
    """The soft line through the points that hardware/viewer/src/wire.ts draws."""
    before, after = np.vstack([points[:1], points[:-1]]), np.vstack([points[1:], points[-1:]])
    slope, gap = after - before, np.linalg.norm(np.diff(points, axis=0), axis=1)
    near = np.minimum(np.r_[np.inf, gap], np.r_[gap, np.inf])
    long = np.maximum(np.linalg.norm(slope, axis=1), 1e-9)
    slope = slope * (np.minimum(near, long / 2) / long)[:, None]
    s = (np.arange(steps) / steps)[None, :, None]
    a, b, m, n = (x[:, None] for x in (points[:-1], points[1:], slope[:-1], slope[1:]))
    line = (2 * s**3 - 3 * s**2 + 1) * a + (s**3 - 2 * s**2 + s) * m + (3 * s**2 - 2 * s**3) * b + (s**3 - s**2) * n
    return np.vstack([line.reshape(-1, 3), points[-1:]])


def places(line: np.ndarray, thin=()) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Of each short bit between two points: how it is turned (x across, y through the thin side, z along), its middle and its length.

    thin: (number of the point, the way a flat cable's thin side faces there), in order. In between it twists evenly;
    without any it turns with its way. The viewer does the same."""
    step = np.diff(line, axis=0)
    long = np.linalg.norm(step, axis=1)
    along = step / np.maximum(long, 1e-9)[:, None]
    up = np.array([0, 0, 1.0]) - along[0] * along[0][2]
    if up @ up < 0.05:
        up = np.array([1.0, 0, 0]) - along[0] * along[0][0]
    ups, (a, b, c) = [], up.tolist()
    for x, y, z in along.tolist():  # plain numbers: a wire has hundreds of bits, and numpy is slow with three at a time
        off = a * x + b * y + c * z
        a, b, c = a - off * x, b - off * y, c - off * z
        size = math.sqrt(a * a + b * b + c * c)
        a, b, c = a / size, b / size, c / size
        ups.append((a, b, c))
    turns = np.stack([np.cross(ups, along), ups, along], axis=2)
    if len(thin):
        far, spots, angles = np.r_[0, np.cumsum(long)], [], []
        for number, side in thin:
            across, up = turns[min(number, len(turns) - 1)].T[:2]
            angle = np.arctan2(side @ across, side @ up)
            last = angles[-1] if angles else 0.0  # both faces are the same, so half a turn doesn't count
            angles.append(angle + np.pi * np.round((last - angle) / np.pi))
            spots.append(far[number])
        twist = np.interp((far[:-1] + far[1:]) / 2, spots, angles)[:, None]
        across, up = turns[:, :, 0].copy(), turns[:, :, 1].copy()
        turns[:, :, 0] = np.cos(twist) * across - np.sin(twist) * up
        turns[:, :, 1] = np.cos(twist) * up + np.sin(twist) * across
    return turns, (line[:-1] + line[1:]) / 2, long
