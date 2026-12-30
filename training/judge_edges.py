"""Does he get over rugs and door sills, and does he set off when he is told to? Two things a walk can be bad at although
its speeds, gears and shoves look fine.

    uv run judge_edges.py                              # the walk in use, on MuJoCo's soft floor, about 4 minutes
    uv run judge_edges.py a.onnx b.onnx --sole v2.1      # others, on springs like the drawn sole: 9 times slower

Every try is one call with one task, so that another program can use its own pool: gets_over() and sets_off_from().
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from math import radians
from pathlib import Path

import numpy as np

from judge import STRIPS, Setup, robot_for
from sim import TICK, WALK
from sole import SOLES

EDGES = [("rug", 6), ("rug", 8), ("sill", 6), ("sill", 10)]  # mm high. Rugs are 80 cm wide, sills 6
HUNG = 2.0  # s without getting 3 cm further
NEVER = 9.0  # s, for a start that didn't happen
WAYS = {  # to set off: ahead and left in m/s, turning left in rad/s
    "ahead 0.10": (0.1, 0, 0), "ahead 0.25": (0.25, 0, 0), "back 0.10": (-0.1, 0, 0), "left 0.10": (0, 0.1, 0),
    "right 0.10": (0, -0.1, 0), "turning left 0.5": (0, 0, 0.5), "turning right 0.5": (0, 0, -0.5),
}
BEFORE = {"stood": (0, 0, 0), "walked": (0.25, 0, 0), "turned": (0, 0, 0.8), "walked into a wall": (0.25, 0, 0)}
# No two robots are alike, and a walk may set off well with only one of them: friction in the gears matters most.
BODIES = ({}, {"friction": 1.3}, {"weight": 3, "volts": 10.5}, {"friction": 0.8, "volts": 12.4})
FROM_A_WALL = ("back 0.10", "turning left 0.5", "turning right 0.5")


def gets_over(task) -> tuple[bool, float]:
    """Walks at something that lies across his way. Whether he gets past it within 15 s, and the longest time in which he
    got no further, in s. He keeps his direction, like somebody who steers him with a camera."""
    setup, thing, speed, slanted, moment = task
    bob, angle = robot_for(replace(setup, floor=thing)), radians(slanted)
    bob.reset()
    long, tiles = STRIPS[thing[0]]
    end = 0.3 + long * tiles + 0.1
    furthest, since, longest = 0.0, 0.0, 0.0
    for tick in range(30 + moment + 750):
        if tick >= 30 + moment:
            bob.drive(speed, 0, np.clip(2 * (angle - bob.heading), -0.6, 0.6))
        bob.tick()
        if bob.fallen:
            return False, HUNG
        ahead = bob.position[0]
        if ahead > furthest + 0.03:
            furthest, since = ahead, 0.0
        elif ahead > 0.1:  # before that he is on his way to it
            since += TICK
            longest = max(longest, since)
        if ahead > end:
            return True, longest
    return False, longest


def sets_off_from(task) -> float:
    """From a pause of so many ticks: s until he went 5 cm, or turned 10 degrees, the way he was told. NEVER: not within 5 s, or he fell."""
    setup, way, before, moment, pause = task
    bob = robot_for(replace(setup, floor=("wall", 300) if "wall" in before else None))
    bob.reset()
    for tick in range(125 + 4 * moment):
        if tick == 25:
            bob.drive(*BEFORE[before])
        bob.tick()
    bob.drive()
    for _ in range(pause):
        bob.tick()
    ahead, left, turn = WAYS[way]
    start, facing, turned = bob.position[:2].copy(), bob.heading, 0.0
    c, s = np.cos(facing), np.sin(facing)
    along = np.array([c * ahead - s * left, s * ahead + c * left])
    for tick in range(250):
        bob.drive(ahead, left, turn)
        bob.tick()
        if bob.fallen:
            return NEVER
        turned += (bob.heading - facing + np.pi) % (2 * np.pi) - np.pi
        facing = bob.heading
        gone = (bob.position[:2] - start) @ along / np.hypot(ahead, left) if ahead or left else 0.0
        if gone > 0.05 or turned * np.sign(turn) > radians(10):
            return tick * TICK
    return NEVER


def edges(setup: Setup, pool, things=EDGES, others=False) -> dict:
    """For each of these things: in how many tries he got over it, and in how many he hung at it."""
    slants, moments = ((0, -12, 25, -40), (3, 9, 16, 22)) if others else ((0, 12, -25, 40), (0, 6, 12, 19))
    ways = [(v, a, m) for v in (0.10, 0.18, 0.25) for a in slants for m in moments]
    found = pool.map(gets_over, [(setup, thing, *way) for thing in things for way in ways], chunksize=2)
    found = np.array(list(found)).reshape(len(things), -1, 2)
    return {thing: {"tries": len(ways), "over": int(one[:, 0].sum()), "hung": int((one[:, 1] >= HUNG).sum())}
            for thing, one in zip(things, found, strict=True)}


def starts(setup: Setup, pool, others=False) -> dict:
    """For each of WAYS and BEFORE: how long he needs to set off, in s."""
    kinds = [(way, before) for before in BEFORE for way in WAYS if "wall" not in before or way in FROM_A_WALL]
    tries = [(replace(setup, **body), 7 * i + 2 * j + 3 * others, pause) for i, body in enumerate(BODIES) for j, pause in enumerate((0, 8, 25))]
    found = pool.map(sets_off_from, [(one, *kind, moment, pause) for kind in kinds for one, moment, pause in tries], chunksize=3)
    return dict(zip(kinds, np.array(list(found)).reshape(len(kinds), -1), strict=True))


def lines(setup: Setup, pool) -> list[str]:
    """Both, to print."""
    told = [f"   {kind} of {mm} mm: over it in {one['over']} of {one['tries']} tries, hung for 2 s in {one['hung']}"
            for (kind, mm), one in edges(setup, pool).items()]
    took = starts(setup, pool)
    slow = sum(int((times > HUNG).sum()) for times in took.values())
    told.append(f"   sets off: not within 2 s in {slow} of {sum(map(len, took.values()))} tries. s in the middle, and at worst after he")
    for way in WAYS:
        parts = [f"{before} {np.median(took[way, before]):.1f}, {took[way, before].max():.1f}" for before in BEFORE if (way, before) in took]
        told.append(f"      {way:18} {' | '.join(parts)}")
    return told


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walks", nargs="*", default=[str(WALK)], help=".onnx files")
    parser.add_argument("--sole", choices=list(SOLES))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    for file in args.walks:
        print(f"== {Path(file).name}, {f'sole {args.sole}' if args.sole else 'MuJoCo floor'}", flush=True)
        with ProcessPoolExecutor(args.jobs) as pool:
            print("\n".join(lines(Setup(file, None, servo="measured", sole=args.sole), pool)), flush=True)


if __name__ == "__main__":
    main()
