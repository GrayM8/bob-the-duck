"""The shape of a wire between its points. Needs only numpy, so the checker and the simulator both use it."""

import numpy as np

STEPS = 6  # pieces between two points


def between(shapes, angle: float) -> np.ndarray:
    """The points of a loop at this angle of its joint. shapes: (angle, points) in rising order."""
    angles, points = [angle for angle, _ in shapes], np.array([points for _, points in shapes], float)
    k = int(np.clip(np.searchsorted(angles, angle) - 1, 0, len(angles) - 2))
    share = np.clip((angle - angles[k]) / (angles[k + 1] - angles[k]), 0, 1)
    return points[k] + share * (points[k + 1] - points[k])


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


def places(line: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Of each short bit between two points: how it is turned (x across, y through the thin side, z along), its middle and its length.

    A flat cable turns with its way, as in the viewer."""
    step = np.diff(line, axis=0)
    long = np.linalg.norm(step, axis=1)
    along = step / np.maximum(long, 1e-9)[:, None]
    up = np.array([0, 0, 1.0]) - along[0] * along[0][2]
    if up @ up < 0.05:
        up = np.array([1.0, 0, 0]) - along[0] * along[0][0]
    turns = []
    for way in along:
        up = up - way * (up @ way)
        up /= np.linalg.norm(up)
        turns.append(np.column_stack([np.cross(up, way), up, way]))
    return np.array(turns), (line[:-1] + line[1:]) / 2, long
