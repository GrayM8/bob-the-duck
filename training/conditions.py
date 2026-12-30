"""What a walk copes with: other weights, soles, floors, batteries and delays, one after the other. Shoves, speed and hits on the gears.

    uv run conditions.py                      # walk.onnx on the newest sole
    uv run conditions.py new.onnx --every 4   # a quick look with a quarter of the shoves
    uv run conditions.py --sole none          # on MuJoCo's own floor, faster but kinder
    uv run conditions.py --only "10 % heavier" "slippery floor"

`judge.py` tells more about one condition at a time, with the same numbers in its options. The table "What it copes with"
in README.md was made like this. With all 288 shoves it takes an hour with 4 --jobs on the sole, and a quarter of that without.
"""

import argparse
import os
from dataclasses import replace
from itertools import product
from math import pi

import numpy as np

from judge import SHOVES, Setup, run_all, survives, walk
from sim import WALK
from sole import SOLES

CONDITIONS = {
    "as drawn": {},
    "sole half as stiff": {"sole_stiffness": 0.5},
    "sole twice as stiff": {"sole_stiffness": 2.0},
    "sole with less damping": {"sole_damping": 0.5},
    "head 150 g heavier": {"head": 150},
    "head 100 g lighter": {"head": -100},
    "10 % heavier": {"weight": 10},
    "10 % lighter": {"weight": -10},
    "feet 2 mm forward": {"foot": 2},
    "feet 2 mm back": {"foot": -2},
    "motors 40 % heavier to turn": {"inertia": 40},
    "motors 40 % lighter to turn": {"inertia": -40},
    "slippery floor": {"grip": 0.3},
    "grippy floor": {"grip": 1.0},
    "sensors 20 ms late": {"delay": 20},
    "battery empty, 9.6 V": {"volts": 9.6},
    "battery full, 12.6 V": {"volts": 12.6},
    "40 % more friction in the servos": {"friction": 1.4},
    "heavy head, heavier, late and slippery": {"head": 150, "weight": 10, "delay": 20, "grip": 0.3},
}
WAYS = ["forward 0.25", "backward 0.10", "turn left 0.5"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("policy", nargs="?", default=str(WALK))
    parser.add_argument("--sole", default=list(SOLES)[-1], choices=[*SOLES, "none"], help="a version from sole.py, or none")
    parser.add_argument("--only", nargs="+", choices=list(CONDITIONS), metavar="CONDITION", default=list(CONDITIONS))
    parser.add_argument("--every", type=int, default=1, help="take only every such shove")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()
    base = Setup(args.policy, None, servo="measured", sole=None if args.sole == "none" else args.sole)
    shoves = list(product(np.arange(8) * pi / 4, SHOVES, range(0, 27, 3)))[:: args.every]

    print(f"{'':40}shoves survived    m/s asked for 0.25    hits on the gears a minute: {', '.join(WAYS)}", flush=True)
    for name in args.only:
        if "sole" in name and not base.sole:
            continue
        setup = replace(base, **CONDITIONS[name])
        stood = sum(ok for ok, _ in run_all(survives, [(setup, *shove) for shove in shoves], args.jobs))
        found = run_all(walk, [(setup, way) for way in WAYS], args.jobs)
        hits = ", ".join("fell" if "fell" in one else str(one["hits"]) for one in found)
        print(f"{name:40}{stood:7} of {len(shoves):3} {'fell' if 'fell' in found[0] else format(found[0]['forward'], '.2f'):>17} {'':11}{hits}", flush=True)


if __name__ == "__main__":
    main()
