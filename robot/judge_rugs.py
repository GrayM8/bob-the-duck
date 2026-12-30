"""Thick rugs: does the simulated robot get onto one while it wanders, and does it fall when somebody drives it over the edge?

    uv run judge_rugs.py --wander 12          # wanders for 90 s in each of 20 homes whose rug is 12 mm thick
    uv run judge_rugs.py --drive 10 12        # driven over the edges of such rugs, 24 tries for each speed and turn
    uv run judge_rugs.py --drive 10 --speeds 0.3 --turns 0.8

`OVER_RUGS` in control.py and the part about rugs in README.md rest on this. Run it again for every new walk.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import mujoco
import numpy as np

from control import FASTEST, OVER_RUGS, SPEED_UP
from judge_wander import Trial, Wandering

import rooms
from sim import TICK, WALK, Bob, build_model, our_robot

WIDE = 0.6  # m, a strip of rug and the gap to the next one


def wander(task) -> dict | None:
    """What happens in one home, or None if it has no rug."""
    home, mm, seconds = task
    one = Wandering(Trial(home, "depth", stroll=True, rugs=mm))
    rug = next((thing for thing in one.home.things if thing.kind == "rug"), None)
    if rug is None:
        return None

    def on_it() -> bool:
        return bool((np.abs(one.bob.position[:2] - rug.at[:2]) < np.array(rug.half[:2]) + 0.05).all())

    before = began = on_it()
    onto, long = 0, 0.0
    while one.now < seconds:
        one.tick()
        now = on_it()
        onto += now and not before and not one.bob.down
        long += now * TICK
        before = now
    return {"began": began, "onto": onto, "share": long / seconds, "falls": [near for _, near in one.falls]}


def drive(task) -> bool:
    """Whether it falls within 10 s over strips of rug, turning left and right in between."""
    walk, mm, speed, turn, number = task
    rng = np.random.default_rng([number, 5])

    def strips(spec):
        for i in range(-6, 7, 2):
            spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, pos=[i * WIDE, 0, mm / 2000], size=[WIDE / 2, 6, mm / 2000], contype=1, conaffinity=0)

    robot = our_robot()
    bob = Bob(build_model(robot, strips), walk, robot=robot)
    rooms.stand_at(bob, WIDE, 0, rng.uniform(-np.pi, np.pi))
    now = np.zeros(3)
    for i in range(round(10 / TICK)):
        way = 1 if (i * TICK + number * 0.37) % 4 < 2.4 else -1
        now += np.clip([speed, 0, turn * way] - now, -SPEED_UP * TICK, SPEED_UP * TICK)
        bob.drive(*now)
        bob.tick()
        if bob.down:
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--wander", type=float, nargs="+", metavar="MM", help="how thick the rugs are")
    what.add_argument("--drive", type=float, nargs="+", metavar="MM")
    parser.add_argument("--homes", type=int, default=20, help="to wander in")
    parser.add_argument("--first", type=int, default=200, help="number of the first home")
    parser.add_argument("--seconds", type=float, default=90, help="in each home")
    parser.add_argument("--speeds", type=float, nargs="+", default=[OVER_RUGS, float(FASTEST[0])], metavar="M/S")
    parser.add_argument("--turns", type=float, nargs="+", default=[0, 0.4, float(FASTEST[2])], metavar="RAD/S")
    parser.add_argument("--tries", type=int, default=24)
    parser.add_argument("--walk", default=str(WALK), help="another walk's .onnx, for --drive")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()

    with ProcessPoolExecutor(args.jobs) as pool:
        for mm in args.wander or []:
            homes = [one for one in pool.map(wander, [(n, mm, args.seconds) for n in range(args.first, args.first + args.homes)]) if one]
            off = [one for one in homes if not one["began"]]
            falls = [near for one in homes for near in one["falls"]]
            print(f"Rugs of {mm:g} mm: {len(homes)} homes have one. Of {len(off)} where it starts beside it, it got onto it in {sum(one['onto'] > 0 for one in off)} "
                  f"and spent {np.mean([one['share'] for one in off]):.0%} of the time there. {len(falls)} falls{', near: ' * bool(falls)}{', '.join(falls)}", flush=True)  # fmt: skip
        for mm, speed in product(args.drive or [], args.speeds):
            fell = [sum(pool.map(drive, [(args.walk, mm, speed, turn, n) for n in range(args.tries)])) for turn in args.turns]
            each = ", ".join(f"{count} at {turn:g} rad/s" for count, turn in zip(fell, args.turns, strict=True))
            print(f"Rugs of {mm:g} mm at {speed:g} m/s: fell in {sum(fell)} of {args.tries * len(args.turns)} tries ({each})", flush=True)


if __name__ == "__main__":
    main()
