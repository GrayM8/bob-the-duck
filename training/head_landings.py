"""Knock the robot over many times and keep the hardest moments of the head on the floor.

    uv run head_landings.py OUT.pkl --falls 100 --workers 4 [--rug] [--springs head_springs.json]

hardware/model/head_falls.py runs this by itself and says what cracks.
"""

import argparse
import pickle
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import numpy as np

import measure_loads as loads
from head_springs import FILE, SHELLS, Springs
from sim import TICK

RUG = 0.05, 5.0  # a guess: mm it gives for 1 N, until it is flat after so many mm
APART = 0.02  # s between two moments that are kept
KEEP = 3  # moments of every fall and get-up


class Landing(loads.Recorder):
    """The recorder, which also writes down where the floor pushes on the head, and can lay a rug."""

    def __init__(self, rug: bool, springs: str):
        super().__init__(loads.PHYSICAL)
        self.rug = rug
        self.head_springs = Springs(rug=RUG if rug else None, file=springs)

    def stiffness(self, geom, at):
        k = super().stiffness(geom, at)
        if self.rug:  # under the rest of him too
            body = (self.shell[geom] == "") & (k > 0)
            deep, own, (give, thick) = -1000 * at[body, 2], k[body] / 1000, RUG
            force = deep / (1 / own + give)
            k[body] = 1000 * np.where(force * give > thick, (deep - thick) * own, force) / deep
        return k

    def step(self, record=True):
        super().step(record=False)
        if not record or not self.touching:
            return
        b, f, at, _ = self.touching
        parts = [SHELLS.get(self.m.body(body).name) for body in b]
        mine = [i for i, part in enumerate(parts) if part]
        if mine:
            turn = self.R0[self.head] @ self.d.xmat[self.head].reshape(3, 3).T
            force, place = f[mine] @ turn.T, self.in_head(at[mine])
            hits = [(parts[i], p, q) for i, p, q in zip(mine, force, place, strict=True)]
            self.log.append((self.robot.doing, self.d.time, float(np.linalg.norm(force.sum(0))), hits))

    def clear(self):
        super().clear()
        self.log = []


def hardest(log: list) -> list:
    kept = []
    for _, time, _, hits in sorted(log, key=lambda x: -x[2]):
        if all(abs(time - t) > APART for t, _ in kept):
            kept.append((time, hits))
        if len(kept) == KEEP:
            break
    return [hits for _, hits in kept]


@lru_cache(1)
def robot(rug, springs):
    return Landing(rug, springs)


def fall(job) -> dict:
    """One shove, the fall and the get-up. Empty if he stays on his feet."""
    rug, springs, command, wait, shove = job
    r = robot(rug, springs)
    r.every = 1  # a landing lasts only a few ms
    r.robot.reset()
    r.clear()
    for i in range(int(wait / TICK)):
        if i == 10:
            r.robot.drive(*command)
        r.tick(record=False)
    r.robot.shove(*shove)
    after, doing = 0, []
    for i in range(int(9.0 / TICK)):
        r.tick()
        doing.append(r.robot.doing)
        after = after + 1 if i * TICK > 0.8 and not r.robot.down else 0
        if after > 25:
            break
    if not {"falling", "lying", "getting up"} & set(doing):
        return {}
    first = next((i for i, x in enumerate(r.log) if x[0] == "getting up"), len(r.log))
    out = dict(fall=hardest(r.log[:first]))
    if "getting up" in doing:  # everything from then on, so also when he tips over again
        out["getup"] = hardest(r.log[first:])
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("out", type=Path)
    a.add_argument("--falls", type=int, default=100)
    a.add_argument("--workers", type=int, default=8)
    a.add_argument("--rug", action="store_true")
    a.add_argument("--springs", default=str(FILE), help="how the head gives, if not as in head_springs.json")
    a = a.parse_args()
    rng, todo = np.random.default_rng(11), []
    for _ in range(a.falls):  # any walk, any direction, a shove of 0.6 to 1.6 m/s
        way, speed = rng.uniform(0, 2 * np.pi), rng.uniform(0.6, 1.6)
        command = tuple(rng.uniform(-1, 1, 3) * [0.5, 0.15, 1.2])
        todo.append((a.rug, a.springs, command, rng.uniform(1, 3), (speed * np.cos(way), speed * np.sin(way))))
    with get_context("spawn").Pool(min(a.workers, a.falls)) as pool:
        done = [x for x in pool.imap_unordered(fall, todo) if x]
    print(f"{a.falls} shoves, {len(done)} falls")
    a.out.write_bytes(pickle.dumps(done))


if __name__ == "__main__":
    main()
