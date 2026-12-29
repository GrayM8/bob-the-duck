# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0", "scipy==1.18.1"]
# ///
"""Do the simple boxes in getup.py still match the robot's body? Run this when the body changes.

    uv run boxes.py          # how far the boxes are off
    uv run boxes.py --fit    # and new boxes that fit better, to paste into getup.py

It compares how far the boxes and the real shapes reach in 1500 directions. It leaves out the
feet, because those boxes also have to match the ones in walk.py. Works on Windows too.
"""

import argparse
import ast
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from sim_shapes import robot_shapes  # noqa: E402

PARTS = ("trunk", "head", "left_thigh", "left_shin")
LOOK = np.random.default_rng(0).normal(size=(1500, 3))
LOOK /= np.linalg.norm(LOOK, axis=1)[:, None]


def boxes_now() -> dict:
    """BOXES from getup.py, read as text because importing that file needs the training setup."""
    source = (HERE / "getup.py").read_text(encoding="utf-8")
    boxes = ast.literal_eval(re.search(r"^BOXES = (\{.*?^\})", source, re.M | re.S)[1])
    return {part: np.array([[*at, *size, tip] for at, size, tip in boxes[part]]) for part in PARTS}


def reach(boxes: np.ndarray) -> np.ndarray:
    """How far these boxes stick out in every direction. A box: middle, full size, degrees tipped."""
    out = []
    for x, y, z, long, wide, high, tip in boxes:
        sin, cos = np.sin(np.radians(tip)), np.cos(np.radians(tip))
        half = np.abs(LOOK @ [cos, 0, -sin]) * abs(long) + np.abs(LOOK[:, 1]) * abs(wide)
        half += np.abs(LOOK @ [sin, 0, cos]) * abs(high)
        out.append(LOOK @ [x, y, z] + half / 2)
    return np.max(out, 0)


def fit(task) -> np.ndarray:
    """The best of a few tries from random starts. The trunk and head stay symmetric."""
    part, count, points = task
    rng = np.random.default_rng(1)
    real = (LOOK @ points.T).max(1)
    low, high = points.min(0), points.max(0)
    middle = [1] if part in ("trunk", "head") else []

    def off(numbers):
        boxes = numbers.reshape(count, 7).copy()
        boxes[:, middle] = 0
        return reach(boxes) - real

    best = None
    for _ in range(6):
        at = (low + high) / 2 + rng.uniform(-0.25, 0.25, (count, 3)) * (high - low)
        size = (high - low) * rng.uniform(0.5, 1, (count, 3))
        start = np.c_[at, size, rng.uniform(-15, 15, count)]
        scale = np.tile([10, 10, 10, 20, 20, 20, 5], count)
        found = least_squares(off, start.ravel(), x_scale=scale, max_nfev=300)
        if best is None or found.cost < best.cost:
            best = found
    boxes = best.x.reshape(count, 7)
    boxes[:, middle] = 0
    boxes[:, 3:6] = np.abs(boxes[:, 3:6])
    return boxes


def describe(part: str, boxes: np.ndarray, points: np.ndarray):
    off = reach(boxes) - (LOOK @ points.T).max(1)
    print(
        f"{part:11} {len(boxes)} boxes, off by {np.abs(off).mean():.1f} mm on average,"
        f" at most {max(off.max(), 0):.1f} too far out and {max(-off.min(), 0):.1f} too far in"
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--fit", action="store_true")
    args = parser.parse_args()

    shapes = robot_shapes()
    points = {p: np.vstack([s.points for s in shapes if s.link == p]) for p in PARTS}
    now = boxes_now()
    for part, boxes in now.items():
        describe(part, boxes, points[part])
    if not args.fit:
        return
    print("\nFitted again, with as many boxes:")
    with ProcessPoolExecutor(len(PARTS)) as pool:
        tasks = [(part, len(now[part]), points[part]) for part in PARTS]
        for part, boxes in zip(PARTS, pool.map(fit, tasks), strict=True):
            describe(part, boxes, points[part])
            print(f'    "{part}": [')
            for box in boxes:
                at, size = box[:3].round().astype(int).tolist(), box[3:6].round().astype(int).tolist()
                print(f"        ({at}, {size}, {round(box[6], 1) + 0.0:.1f}),")
            print("    ],")


if __name__ == "__main__":
    main()
