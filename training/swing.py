"""How close to the edge of his foot does his swing to the side carry him? With every step he swings over the one foot he
stands on, and past its outer edge nothing holds him any more. A walk that swings fast falls that way as soon as a foot
comes off a door sill and lands 10 mm lower than the clock expects.

    uv run swing.py                       # the walk in use
    uv run swing.py a.onnx b.onnx

For every step it takes the furthest point he would swing to by himself, in mm from the middle of the foot, outward is
more than 0. At about 10 he tips. Of 100 steps over sills of 10 mm, walk v2 gets to -16 in the worst one, a walk that
often fell sideways to -2.
"""

import argparse
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

from sim import WALK, Bob, build_model, our_robot

TIPS = 7  # as fast as a body this high tips over, for every m it is off, each second
TRIES = 10


def sills(spec):
    for ahead in range(1, 9):
        spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.03, 4, 0.005], pos=[ahead, 0, 0.005], contype=1, conaffinity=0)


def steps(task) -> list[float]:
    file, furnish, seed = task
    robot = our_robot()
    bob = Bob(build_model(robot, furnish), Path(file), robot=robot)
    model, data = bob.model, bob.data
    data.qpos[7:] += np.random.default_rng(seed).normal(0, 0.02, model.nq - 7)
    bob.drive(0.2 + 0.01 * seed)
    of_foot = [int(model.body_weldid[foot]) for foot in bob.feet]
    soles = [next(geom for geom in range(model.ngeom) if model.body_weldid[model.geom_bodyid[geom]] == foot
                  and model.geom_dataid[geom] >= 0 and model.mesh(model.geom_dataid[geom]).name == "foot_bottom_tpu") for foot in of_foot]
    furthest, now = [], [None, None]
    for tick in range(1200):
        bob.tick()
        if bob.fallen:
            break
        touching = {int(model.body_weldid[model.geom_bodyid[geom]]) for pair in data.contact.geom[: data.ncon] for geom in pair}
        down = [foot in touching for foot in of_foot]
        left = np.array([-math.sin(bob.heading), math.cos(bob.heading)])
        for foot, outward in ((0, 1), (1, -1)):
            if down[foot] and not down[1 - foot] and tick > 60:
                goes_to = data.subtree_com[1][:2] + data.qvel[:2] / TIPS
                off = 1000 * outward * (goes_to - data.geom_xpos[soles[foot]][:2]) @ left
                now[foot] = off if now[foot] is None else max(now[foot], off)
            elif now[foot] is not None:
                furthest.append(now[foot])
                now[foot] = None
    return furthest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walks", nargs="*", default=[str(WALK)], help=".onnx files")
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.jobs) as pool:
        for file in args.walks:
            for name, furnish in (("flat floor", None), ("sills", sills)):
                got = np.concatenate(list(pool.map(steps, [(file, furnish, seed) for seed in range(TRIES)])))
                middle, one_in_ten, one_in_100 = np.percentile(got, [50, 90, 99])
                print(f"{Path(file).name:20} {name:10} mostly {middle:4.0f} mm, one step in ten {one_in_ten:4.0f}, one in a hundred "
                      f"{one_in_100:4.0f}, the worst of {len(got)} {got.max():4.0f}", flush=True)


if __name__ == "__main__":
    main()
