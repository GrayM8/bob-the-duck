"""When does a hand topple him? It pushes steadily for half a second, from 8 sides, at the trunk or at the head, while
he stands and while he walks. The shoves in training/judge.py are sudden instead, and only while he walks.

    uv run judge_push.py                                   # the walk in use, 5 minutes with 8 jobs
    uv run judge_push.py --walk new.onnx --newtons 2 3 4
    uv run judge_push.py --seconds 0.2 --soles "four times as stiff"   # a tap, on a hard sole
    uv run judge_push.py --newtons 3 --every 3 --speed 0.1  # 72 pushes each instead of 24, and he walks slowly
"""

import argparse
from collections import Counter
from functools import partial
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from judge_soles import HARD, PLANNED, put_on

import judge
import sole
from sim import GETUP, TICK, WALK

SPEEDS = {"standing": 0.0, "walking": 0.25}  # m/s
PLACES = {"trunk": "trunk_assembly", "head": "head_assembly"}  # at its middle of mass
SIDES, MOMENTS = range(8), range(0, 25, 9)  # eighths of a turn, and ticks into a step
WATCH = 3.5  # s


def wear(kind: str):
    put_on(kind)
    judge.STEPS = sole.STEPS


def topples(walk: str, kind: str, seconds: float, one: tuple, speed: float = SPEEDS["walking"]) -> bool:
    doing, place, newtons, side, moment = one
    robot = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole=kind))
    robot.reset()
    for i in range(60 + moment):
        if i == 30:
            robot.drive(speed if doing == "walking" else 0.0)
        robot.tick()
    body = robot.model.body(PLACES[place]).id
    for i in range(round(WATCH / TICK)):
        way = robot.heading + side * np.pi / 4  # the hand turns with him
        push = newtons * np.array([np.cos(way), np.sin(way), 0.0]) * (i * TICK < seconds)
        robot.push_at(body, robot.data.xipos[body].copy(), push)
        robot.tick()
        if robot.fallen:
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--walk", default=str(WALK), help="another walk than the one in use")
    parser.add_argument("--newtons", nargs="+", type=float, default=(2, 3, 5, 8, 12))
    parser.add_argument("--seconds", type=float, default=0.5, help="how long it pushes")
    parser.add_argument("--speed", type=float, default=SPEEDS["walking"], help="m/s he is told while he walks")
    parser.add_argument("--every", type=int, default=MOMENTS.step, help="ticks from one moment of a step to the next. Fewer are more pushes")
    parser.add_argument("--soles", nargs="+", choices=(PLANNED, *HARD), default=(PLANNED,))
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()

    moments = range(0, MOMENTS.stop, args.every)
    tries = list(product(SPEEDS, PLACES, args.newtons, SIDES, moments))
    each = len(SIDES) * len(moments)
    for kind in args.soles:
        ask = partial(topples, str(Path(args.walk).resolve()), kind, args.seconds, speed=args.speed)
        with ProcessPoolExecutor(args.jobs, initializer=wear, initargs=(kind,)) as pool:
            fell = Counter()
            for one, down in zip(tries, pool.map(ask, tries, chunksize=4)):
                fell[one[:3]] += down
        print(f"Falls of {each}, sole {kind}, {args.seconds:g} s")
        for doing, place in product(SPEEDS, PLACES):
            print(f"  {doing:8} at the {place:5}", "  ".join(f"{newtons:g} N: {fell[doing, place, newtons]:2}" for newtons in args.newtons), flush=True)


if __name__ == "__main__":
    main()
