"""Which of two walks is steadier? Both get the same hard shoves, rugs and uneven floors, and it counts where only one of them made it.

    uv run compare.py new.onnx                               # against walk.onnx
    uv run compare.py walk.onnx walk.onnx,level=None         # the same walk with the neck held still
    uv run compare.py walk.onnx,sole=v2 walk.onnx,sole=v2,volts=9.6,grip=0.3
    uv run compare.py walk.onnx --rugs 4 6 8 --uneven --shoves   # only these rugs, against nothing
    uv run compare.py new.onnx --every 5                     # a quick look with a fifth of the tries

judge.py says how a walk does in everything. It has 24 tries for each floor, too few to tell 20 from 23. This has 170, and
576 shoves. After a comma goes anything that `Setup` in judge.py knows. Takes about ten minutes with 4 --jobs, and with a
sole several times that.
"""

import argparse
import ast
import os
from dataclasses import fields, replace
from itertools import product
from math import comb, pi

import numpy as np

from judge import Setup, crosses, run_all, survives
from sim import WALK

RUGS, UNEVEN = (12, 14, 16), (18, 20)  # mm: what today's walks only just get over, or don't
SHOVES = (0.4, 0.5, 0.6, 0.7)  # m/s
STARTS = list(product(np.linspace(-0.3, 0.3, 10).tolist(), range(0, 50, 3)))  # which way it walks, and the moment of the step


def setup_from(words: str) -> Setup:
    file, *changes = words.split(",")
    changes = dict(change.split("=", 1) for change in changes)
    if unknown := set(changes) - {field.name for field in fields(Setup)}:
        raise SystemExit(f"Setup in judge.py has no {', '.join(unknown)}.")

    def value(text):
        try:
            return ast.literal_eval(text)
        except (ValueError, SyntaxError):
            return text

    return replace(Setup(file, None), **{name: value(text) for name, text in changes.items()})


def chance(one: int, other: int) -> float:
    """How often two equal walks would differ by this much or more, if only luck decided each try that they don't share."""
    many = one + other
    return min(1.0, 2 * sum(comb(many, k) for k in range(max(one, other), many + 1)) / 2**many)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("one")
    parser.add_argument("other", nargs="?", help="walk.onnx if left out")
    parser.add_argument("--rugs", type=float, nargs="*", default=RUGS, metavar="MM")
    parser.add_argument("--uneven", type=float, nargs="*", default=UNEVEN, metavar="MM", help="tiles up to this high")
    parser.add_argument("--shoves", type=float, nargs="*", default=SHOVES, metavar="M/S")
    parser.add_argument("--speed", type=float, default=0.25, help="m/s over rugs and tiles")
    parser.add_argument("--every", type=int, default=1, help="take only every such try")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()
    setups = [setup_from(args.one), setup_from(args.other or str(WALK))]

    trials = []  # name, job, tries for one setup
    if args.shoves:
        tries = list(product(np.arange(16) * pi / 8, args.shoves, np.linspace(0, 25, 9, endpoint=False).round().astype(int).tolist()))
        trials.append(("shoves", survives, [(None, *one) for one in tries]))
    for kind, mm in [("rug edge", mm) for mm in args.rugs] + [("uneven", mm) for mm in args.uneven]:
        trials.append((f"{kind} {mm:g} mm", crosses, [((kind, mm), args.speed, 0, *start) for start in STARTS]))

    print(f"one:   {args.one}\nother: {args.other or WALK.name}\n{'':16} tries    one  other | only one  only other | luck alone does that in", flush=True)
    sums = np.zeros((2, 5), int)  # shoves, floors
    for name, job, tries in trials:
        tries = tries[:: args.every]
        done = [run_all(job, [(replace(setup, floor=floor), *rest) for floor, *rest in tries], args.jobs) for setup in setups]
        one, other = (np.array([ok[0] if isinstance(ok, tuple) else ok for ok in all_of], bool) for all_of in done)
        row = [len(tries), one.sum(), other.sum(), (one & ~other).sum(), (other & ~one).sum()]
        sums[int(job is crosses)] += row
        show(name, row)
    if len(args.rugs) + len(args.uneven) > 1:
        show("all floors", sums[1])


def show(name: str, row):
    print(f"{name:16} {row[0]:5} {row[1]:6} {row[2]:6} | {row[3]:8} {row[4]:11} | {chance(int(row[3]), int(row[4])):.0%}", flush=True)


if __name__ == "__main__":
    main()
