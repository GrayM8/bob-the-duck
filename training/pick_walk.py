"""Is a walk good enough for the robot, and which state of a training is the best? All the tests that a walk has to pass,
in one go, so that nothing turns up late. A training saves many states, and they differ more than one would think.
learn/export.py makes the .onnx files.

    uv run pick_walk.py                          # the walk in use
    uv run pick_walk.py a.onnx b.onnx --jobs 16  # others, 5 to 10 minutes each
    uv run pick_walk.py a.onnx --short           # without shoves and get-ups, for a first look

Each walk gets 13 ways to go, within the limits of robot/control.py, on the drawn sole and with the measured
servo: as drawn, 3 % heavier and lighter, on a softer and a harder sole and on one that swallows half as much.
A few hits on the gears come and go right at the limit, so one condition alone would pick by chance. Then 288
shoves, 100 get-ups after he was pushed over, and on MuJoCo's plain floor, which drive.py and the robot's tests
use: does he go straight, get over rugs and door sills, and set off when he is told to? GATES has what it takes.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path

import numpy as np

from judge import COMMANDS, SHOVES, Setup, get_up, survives, walk
from judge_edges import HUNG, edges, starts
from sim import GETUP, WALK
from sole import IN_USE

WAYS = {
    "forward 0.10": (0.1, 0, 0),
    "forward 0.25": (0.25, 0, 0),
    "forward 0.30": (0.3, 0, 0),
    "backward 0.05": (-0.05, 0, 0),
    "backward 0.10": (-0.1, 0, 0),
    "left 0.08": (0, 0.08, 0),
    "left 0.15": (0, 0.15, 0),
    "right 0.15": (0, -0.15, 0),
    "turn left 0.5": (0, 0, 0.5),
    "turn left 0.8": (0, 0, 0.8),
    "turn right 0.8": (0, 0, -0.8),
    "curve": (0.2, 0, 0.7),
    "stop and go": (0.25, 0, 0),
}
COMMANDS |= WAYS
CHANGES = [{}, {"weight": 3}, {"weight": -3}, {"sole_stiffness": 0.8}, {"sole_stiffness": 1.25}, {"sole_damping": 0.5}]
AHEAD = ["forward 0.10", "forward 0.25", "forward 0.30"]
STRAIGHT = [*AHEAD, "backward 0.10"]

# What a walk has to reach. The last four are what walk v2 does.
GATES = {
    "shoves survived, of 288": (">=", 260),
    "share of the asked speed, slowest way": (">=", 0.8),
    "hits a minute, worst way": ("<=", 60),
    "hardest landing, N": ("<=", 90),
    "sway ahead, degrees": ("<=", 7),
    "head up or down, degrees": ("<=", 2),
    "turns by itself, degrees a second": ("<=", 3),
    "got up after a push, of 100": (">=", 95),
    "hung at a rug of 6 mm, of 48": ("<=", 4),
    "hung at a rug of 8 mm, of 48": ("<=", 8),
    "hung at a sill of 6 mm, of 48": ("<=", 4),
    "hung at a sill of 10 mm, of 48": ("<=", 13),
    "didn't set off within 2 s, of 192": ("<=", 0),
}


def judge(file: str, jobs: int, short: bool):
    setup = Setup(file, str(GETUP), servo="measured", sole=IN_USE)
    plain, found = replace(setup, sole=None), {}
    # New workers for every walk, because they keep about 300 MB each time.
    with ProcessPoolExecutor(jobs) as pool:
        got = list(pool.map(walk, [(replace(setup, **change), way) for way in WAYS for change in CHANGES]))
        on_plain = list(pool.map(walk, [(plain, way) for way in STRAIGHT]))
        took = starts(plain, pool)
        found |= {f"hung at a {thing} of {mm} mm, of 48": one["hung"] for (thing, mm), one in edges(plain, pool).items()}
        found["didn't set off within 2 s, of 192"] = sum(int((times > HUNG).sum()) for times in took.values())
        if not short:
            shoves = product([setup], np.arange(8) * np.pi / 4, SHOVES, range(0, 27, 3))
            found["shoves survived, of 288"] = sum(stands for stands, _ in pool.map(survives, shoves, chunksize=2))
            fallen = [one for one in pool.map(get_up, [(setup, "shove", 10_000 + i, True) for i in range(100)]) if one]
            found["got up after a push, of 100"] = 100 - sum(not one.get("walks off") for one in fallen)

    print(f"== {Path(file).name}")
    every, hits, shares = dict.fromkeys(WAYS), {}, []
    for way, first in zip(WAYS, range(0, len(got), len(CHANGES)), strict=True):
        fine = [one for one in got[first:first + len(CHANGES)] if "fell" not in one]
        if not fine:
            print(f"   {way:14} falls")
            hits[way], every[way] = np.inf, None
            continue
        one = {key: np.mean([one[key] for one in fine])
               for key in ("forward", "sideways", "turn", "roll", "lift", "body up", "head up")}
        one["landing"] = max((newton for each in fine for _, _, newton in each["landings"]), default=0)
        every[way], row = one, [each["hits"] for each in fine]
        hits[way] = np.mean(row) if len(fine) == len(CHANGES) else np.inf
        if way != "stop and go":
            asked = np.array(WAYS[way])
            shares.append((one["forward"] * asked[0] + one["sideways"] * asked[1]) / (asked[:2] @ asked[:2])
                          if asked[:2].any() else one["turn"] / asked[2])
        print(f"   {way:14} hits {' '.join(f'{hit:4.0f}' for hit in row)} | {one['forward']:+.2f} {one['sideways']:+.2f} m/s "
              f"{one['turn']:+.2f} rad/s, sways {one['roll']:.1f} degrees, lifts {one['lift']:.0f} mm, lands with "
              f"{one['landing']:.0f} N at most, body {one['body up']:+.1f} and head {one['head up']:+.1f} degrees up")
    for (way, before), times in took.items():
        if np.max(times) > 1.5:
            print(f"   sets off slowly: {way} after he {before}, {np.median(times):.1f} s, {np.max(times):.1f} at worst")

    walks = [one for one in every.values() if one]
    straight = [one for one in on_plain if "fell" not in one] + [every[way] for way in STRAIGHT if every[way]]
    fell = len(walks) < len(WAYS) or any("fell" in one for one in [*got, *on_plain])
    found |= {
        "share of the asked speed, slowest way": min(shares),
        "hits a minute, worst way": max(hits.values()),
        "hardest landing, N": max(one["landing"] for one in walks),
        "sway ahead, degrees": max(every[way]["roll"] for way in AHEAD if every[way]),
        "head up or down, degrees": max(abs(one["head up"]) for one in walks),
        "turns by itself, degrees a second": max(abs(np.degrees(one["turn"])) for one in straight),
    }
    missed = ["never falls by himself"] if fell else []
    for name, (sign, goal) in GATES.items():
        if name in found:
            good = found[name] >= goal if sign == ">=" else found[name] <= goal
            missed += [] if good else [name]
            print(f"   {'ok    ' if good else 'MISSED'} {name}: {found[name]:.3g} (goal {sign} {goal})")
    print(f"   {'misses ' + str(len(missed)) + ' gates' if missed else 'passes all gates' + ' of the short test' * short}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walks", nargs="*", default=[str(WALK)], help=".onnx files")
    parser.add_argument("--short", action="store_true", help="without shoves and get-ups")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()
    for file in args.walks:
        judge(file, args.jobs, args.short)


if __name__ == "__main__":
    main()
