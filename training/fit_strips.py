# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "scipy", "mujoco==4.2.0"]
# ///
"""How hard each strip of the simulated sole pushes back: makes STRIPS in sole.py from what squeeze_sole.py prints.

    cd ../hardware/body/frame
    uv run squeeze_sole.py whole --pitch 0 --most 3 > flat.txt     # and the same with 4, 8 and -8. A quarter of an hour each
    cd ../../../training
    uv run fit_strips.py ../hardware/body/frame/flat.txt ...       # all of them

The sole hangs together, the springs don't. So one number for each strip and depth can't fit every angle. Flat on the floor
the sum has to be right, tilted it should be close, and otherwise each strip stays near what it carries when the sole is
flat. The runs with 15 degrees may be given as well. They count little, because he hardly loads a foot like that.
"""

import re
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import lsq_linear

from sole import IN_USE, ROWS, SOLES, Springs

DEEPEST = 3.0  # mm. Beyond that the ribs lie on each other, which squeeze_sole.py's whole sole doesn't know
NEAR = 0.2  # how much it counts that a strip stays near its flat number
COUNTS = {4: 1.0, 8: 0.8, 15: 0.1}  # how much the runs at each angle count
FLAT = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])
OUT = ROWS // 2  # strips from the middle to either end
MANY = np.array([1] + [2] * OUT)  # how many strips there are of each kind


def read(path: str) -> tuple[float, np.ndarray]:
    """The angle, and for every depth: mm, N, and N on each strip."""
    text = Path(path).read_text(encoding="utf-8")
    rows = [[float(x) for x in re.findall(r"[\d.]+", line)] for line in text.splitlines() if re.match(r"\s+[\d.]+ mm", line)]
    return float(re.search(r"and (-?[\d.]+) along", text)[1]), np.array([[0.0] * (ROWS + 2)] + [[*row[:2], *row[3:]] for row in rows])


def shares(mm: float, pitch: float, knots: np.ndarray) -> np.ndarray:
    """How much of each strip's force at each knot is in the push of a sole that is tilted like this and this deep."""
    a = np.radians(pitch)
    up = FLAT.T @ [-np.sin(a), 0, np.cos(a)]
    heights = (np.asarray(Springs(SOLES[IN_USE]).places) @ up).reshape(-1, 2 * ROWS).min(0)
    out = np.zeros((OUT + 1, len(knots)))
    for spring, deep in enumerate(np.minimum(mm - 1000 * (heights - heights.min()), knots[-1])):
        if deep > 0:
            strip, k = abs(spring // 2 - OUT), int(np.searchsorted(knots, deep))
            before = knots[k - 1] if k else 0.0
            share = (deep - before) / (knots[k] - before)
            out[strip, k] += share / 2  # a strip has two springs
            if k:
                out[strip, k - 1] += (1 - share) / 2
    return out


def main():
    runs = [read(path) for path in sys.argv[1:]]
    flat = next(run for pitch, run in runs if pitch == 0)
    mm, newtons = np.array(SOLES[IN_USE].mm), np.array(SOLES[IN_USE].newtons, float)
    last = int(np.flatnonzero(mm == DEEPEST)[0])
    knots, whole = mm[1 : last + 1], newtons[1 : last + 1]
    fine = np.mean(whole / np.interp(knots, flat[:, 0], flat[:, 1]))  # the known curve is from a finer mesh
    both = [(flat[:, 2 + OUT - i] + flat[:, 2 + OUT + i]) / 2 for i in range(OUT + 1)]
    own = np.stack([np.interp(knots, flat[:, 0], strip) for strip in both])
    own *= whole / (MANY @ own)

    rows, goals = [], []

    def ask(what, goal, counts=1.0):
        rows.append(counts * np.ravel(what) / goal)
        goals.append(counts)

    one = np.eye(own.size).reshape(-1, *own.shape)
    for k in range(len(knots)):
        ask(sum(MANY[i] * one[i * len(knots) + k] for i in range(OUT + 1)), whole[k], 50)
    for pitch, run in runs:
        for deep in np.arange(0.5, min(DEEPEST, run[-1, 0]) + 0.01, 0.25) if pitch else ():
            goal = fine * np.interp(deep, run[:, 0], run[:, 1])
            ask(shares(deep, abs(pitch), knots), goal, COUNTS[abs(round(pitch))] * (1 if deep > 0.9 else 0.5))
    for i, unit in enumerate(one):
        mean = whole[i % len(knots)] / ROWS
        rows.append(NEAR * unit.ravel() / mean)
        goals.append(NEAR * own.ravel()[i] / mean)

    grow = np.kron(np.eye(OUT + 1), np.tril(np.ones((len(knots),) * 2)))  # a strip never pushes less when it is squeezed more
    found = (grow @ lsq_linear(np.array(rows) @ grow, np.array(goals), bounds=(0, np.inf)).x).reshape(own.shape)
    found *= whole / (MANY @ found)
    more = found[:, -1:] + (newtons[last + 1 :] - newtons[last]) / ROWS
    print("STRIPS = (", *("    (0, " + ", ".join(f"{x:.1f}" for x in strip) + ")," for strip in np.hstack([found, more])), ")", sep="\n")
    for pitch, run in runs:
        depths = np.arange(0.5, min(DEEPEST, run[-1, 0]) + 0.01, 0.5)
        pushes = [(shares(deep, abs(pitch), knots) * found).sum() / (fine * np.interp(deep, run[:, 0], run[:, 1])) for deep in depths]
        print(f"{pitch:5g} degrees, times the calculated sole at", ", ".join(f"{deep:g} mm: {push:.2f}" for deep, push in zip(depths, pushes, strict=True)))


if __name__ == "__main__":
    main()
