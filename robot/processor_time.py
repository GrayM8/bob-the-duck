"""How much processor time the robot's own programs need on this computer: seeing, the edges, wandering, the rules and the walk.

    uv run processor_time.py              # 90 simulated seconds of wandering through a home
    uv run processor_time.py --home 7

It times each program while the simulated robot wanders, so it also works on the robot's own computer, which is the only
place where the numbers really count. Not in it: the simulator itself, the camera's driver, and the video.
"""

import argparse
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import time

import numpy as np

from judge_wander import Trial, Wandering
from wander import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--home", type=int, default=210)
    parser.add_argument("--seconds", type=float, default=90)
    args = parser.parse_args()
    one = Wandering(Trial(args.home, "depth", stroll=True, settings=Settings(nod=13)))
    took = {}

    def timed(name: str, thing, method: str):
        """Puts a stopwatch round one of its methods."""
        real, took[name] = getattr(thing, method), []

        def run(*words, **more):
            start = time.perf_counter()
            result = real(*words, **more)
            took[name].append(1000 * (time.perf_counter() - start))
            return result

        setattr(thing, method, run)

    timed("a picture into the map", one.edges, "see")
    timed("the edge guard", one.edges, "limit")
    timed("where to wander", one.wander, "think")
    timed("all rules, with the edge guard", one.control, "step")
    timed("the calm head", one.steady, "step")
    timed("the walk, with its policy", one.bob, "think")
    while one.now < args.seconds:
        one.tick()

    print(f"{'':32} a second  middle ms  worst 5 % ms  share of one core")
    whole = 0.0
    for name, times in took.items():
        times = np.sort(times)
        share = np.median(times) * len(times) / args.seconds / 1000
        whole += share * (name != "the edge guard")  # the rules have it in them
        print(f"{name:32} {len(times) / args.seconds:8.1f} {np.median(times):10.3f} {times[-max(1, len(times) // 20) :].mean():13.3f} {share:18.1%}")
    print(f"{'together':32} {'':8} {'':10} {'':13} {whole:18.1%}")


if __name__ == "__main__":
    main()
