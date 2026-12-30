"""Pulls every servo of the simulated robot in turn while it stands, walks and turns.

    uv run judge_servos.py                          # 20 times each, about 20 minutes
    uv run judge_servos.py --walk new.onnx --getup new_getup.onnx
    uv run judge_servos.py neck_pitch --sole v2.1   # one servo, on springs like this version of the sole

What should happen is in servo_watch.py. Without a servo of the neck, or a hip's turn or lean, he
stops and stays on his feet. Without one that moves his head he then walks on. Without any other he
lets go.
Then the servo comes back, and he has to end up standing with nothing wrong.
"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import numpy as np

from servo_watch import PLUGS, STANDS_WITHOUT, WALKS_WITHOUT

sys.path.append(str(Path(__file__).parent.parent / "training"))
from judge import TestBob
from sim import GETUP, SIM_DT, TICK, WALK, build_model, our_robot
from sole import SOLES, STEPS, SoftSoles, fit

from simulated import Wired

DOING = {"standing": (0, 0, 0), "walking": (0.25, 0, 0), "turning": (0, 0, 1.0)}


class WiredTestBob(Wired, TestBob):
    """Has plugs that can come off, and can stand on soft soles."""


@cache  # once for each process
def bob_with(walk: str, getup: str, model: str, sole: str | None) -> WiredTestBob:
    robot = our_robot()
    robot["servo"]["model"] = model
    forward = robot["feet_forward"] / 1000
    made = build_model(robot, (lambda spec: fit(spec, forward)) if sole else None)
    if sole:
        made.opt.timestep = SIM_DT / STEPS
    bob = WiredTestBob(made, Path(walk), Path(getup), robot)
    if sole:
        bob.soles = SoftSoles(bob, SOLES[sole], forward)
    return bob


def one(task) -> dict:
    policies, name, doing, seed = task
    bob, rng = bob_with(*policies), np.random.default_rng(seed)
    bob.reset()
    bob.board.pulled.clear()
    bob.watch.already_awake(bob.clock)

    def run(seconds, go=(0, 0, 0)):
        """Returns whether it stayed on its feet all the time."""
        up = True
        for _ in range(round(seconds / TICK)):
            bob.drive(*go)
            bob.tick()
            up &= bob.doing == "walking"
        return up

    run(rng.uniform(1.0, 2.0), DOING[doing])
    bob.shove(*rng.uniform(-0.15, 0.15, 2))  # so that no two tries are the same, also standing
    run(rng.uniform(0.1, 0.7), DOING[doing])
    bob.board.pulled.add(name)
    noticed = 0.0
    while not bob.do.problem and noticed < 1:
        run(TICK, DOING[doing])
        noticed += TICK
    limp = bob.limp
    up = run(1.0)
    at = bob.position[:2]
    up &= run(4.0)
    found = {"noticed": noticed, "limp": limp, "up": up, "drift": float(np.linalg.norm(bob.position[:2] - at))}
    if name in WALKS_WITHOUT and up:
        at = bob.position[:2]
        found["fell then"] = not run(5.0, DOING["walking"])
        found["walks on"] = not found["fell then"] and float(np.linalg.norm(bob.position[:2] - at)) > 0.6
        run(1.0)
    bob.board.pulled.clear()
    stayed = run(7.0)
    if not stayed:
        run(9.0)
    return found | {"well again": bob.doing == "walking" and not bob.do.problem}


def count(found: list[dict], what: str, tries: int) -> str:
    """How often that was so, for each of the things it was doing."""
    if not any(what in f for f in found):
        return "-"
    return "/".join(str(sum(bool(f.get(what)) for f in found[i : i + tries])) for i in range(0, len(found), tries))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", metavar="NAME", help="a joint like left_knee or a plug like 'left hip'. Default: all")
    parser.add_argument("--walk", default=str(WALK))
    parser.add_argument("--getup", default=str(GETUP))
    parser.add_argument("--servo", default="measured", choices=["measured", "datasheet"])
    parser.add_argument("--sole", choices=list(SOLES), help="stand on springs like this version of the sole. 9 times slower")
    parser.add_argument("--tries", type=int, default=20)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    policies = (args.walk, args.getup, args.servo, args.sole)

    names = [joint for joints in PLUGS.values() for joint in joints]
    names = [*STANDS_WITHOUT, *(joint for joint in names if joint not in STANDS_WITHOUT), *PLUGS]
    if unknown := set(args.names) - set(names):
        parser.error(f"no such servo or plug: {', '.join(sorted(unknown))}")
    names = args.names or names
    print(f"Of {args.tries} tries each: standing / walking / turning when the servo or the plug came off")
    print(f"{'':16}{'let go at once':>18}{'stayed on its feet':>20}{'walked on':>14}{'fell doing so':>16}{'well again':>14}   moved while standing", flush=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        for name in names:
            tasks = [(policies, name, doing, seed) for doing in DOING for seed in range(args.tries)]
            found = list(pool.map(one, tasks, chunksize=5))
            label = f"{name} plug" if name in PLUGS else name.replace("_", " ")
            drift = f"at most {100 * max(f['drift'] for f in found):.0f} cm" if name in STANDS_WITHOUT else ""
            counts = [count(found, what, args.tries) for what in ("limp", "up", "walks on", "fell then", "well again")]
            print(f"{label:16}{counts[0]:>18}{counts[1]:>20}{counts[2]:>14}{counts[3]:>16}{counts[4]:>14}   {drift}", flush=True)


if __name__ == "__main__":
    main()
