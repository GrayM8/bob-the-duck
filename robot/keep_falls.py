"""Drives him about over door sills on MuJoCo's plain floor and keeps the 1.4 s around every fall, tick by tick.

    uv run keep_falls.py falls.npz --walk ../training/walk.onnx --minutes 40

../training/learn/play_falls.py starts the training's simulator in the same moments. Where the two part, they aren't
the same. All robots here are alike and nothing trembles, so that only the simulators can differ.
"""

import argparse
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from judge_blocked import WALK, Battery, Driven, Try

BEFORE, AFTER = 60, 15  # ticks around the moment he leans 15 degrees


class Alike(Driven):
    """Kept in every tick, just before he thinks: where he is, what his servos aim for, and what they are told next."""

    def __init__(self, one: Try):
        super().__init__(one)
        bob, self.ticks = self.bob, []
        bob.HOLD_COURSE = False  # the training doesn't have it
        bob.model.body_mass[:], bob.model.body_inertia[:] = bob.usual
        bob.model.geom("floor").friction[0] = 0.6
        bob.servos.stiff, bob.servos.rough = np.ones(bob.model.nu), np.ones(bob.model.nu)
        bob.servos.battery = Battery(11.6)
        self.horns, self.lean, self.look = np.zeros_like(self.horns), np.zeros(2), np.zeros(2)

    def tick(self, walk):
        bob = self.bob
        now = {
            "qpos": bob.data.qpos.copy(),
            "qvel": bob.data.qvel.copy(),
            "aim": bob.data.ctrl.copy() if bob.servos.aim is None else bob.servos.aim.copy(),
            "told": bob.data.ctrl.copy(),
            "upright": bob.upright,
            "down": bob.down,
        }
        super().tick(walk)
        self.ticks.append(now | {"tells": bob.data.ctrl.copy()})


def falls(one: Try) -> tuple:
    driven = Alike(one)
    driven.walk_about()
    ticks, found, last = driven.ticks, [], 0
    for i in range(BEFORE, len(ticks) - AFTER):
        around = ticks[i - BEFORE : i + AFTER]
        leans = ticks[i]["upright"] < math.cos(math.radians(15)) <= ticks[i - 1]["upright"]
        if leans and i - last > BEFORE and around[-1]["upright"] < 0.9 and not any(t["down"] for t in around[:BEFORE]):
            found.append({key: np.array([t[key] for t in around]) for key in ticks[0]})
            last = i
    model = driven.bob.model
    grip = np.unique(model.geom_friction[(model.geom_bodyid == 0) & (model.geom_priority == 1), 0])
    names = [model.joint(i).name for i in range(1, model.njnt)], [model.actuator(i).name for i in range(model.nu)]
    return found, [grip.max()] * len(found), names


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out")
    parser.add_argument("--walk", default=str(WALK))
    parser.add_argument("--minutes", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.jobs) as pool:
        got = list(pool.map(falls, [Try("sills", 0.0, 300 + i, 60.0, walk=args.walk) for i in range(args.minutes)]))
    kept = [one for found, _, _ in got for one in found]
    if not kept:
        return print("He never fell.")
    joints, motors = got[0][2]
    np.savez(
        args.out, joints=joints, motors=motors, grip=np.array([g for _, grips, _ in got for g in grips]),
        **{key: np.stack([one[key] for one in kept]) for key in kept[0]},
    )
    print(f"{len(kept)} falls in {args.minutes} minutes, kept in {args.out}")


if __name__ == "__main__":
    main()
