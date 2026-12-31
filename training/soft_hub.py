"""Would a soft cap on the antennas' hubs spare the neck in a fall? Tried on 31 December 2026: no, so there is none.

    uv run soft_hub.py --workers 4                    fall 604 and 490 of measure_loads.py, which load the neck most, with every cap
    uv run soft_hub.py --falls 604 --hard 0.5 2 --near 2

An antenna's hub is the farthest thing out on the head, and the floor pushes on it with some 650 N in the hardest falls. The
cap gives way at about 300 N for 5 mm (hardware/body/frame/squeeze_cap.py) and springs back. Printed TPU can be half or twice as
hard as calculated: --hard takes such factors. Each fall runs once as it was and --near times with a shove up to a few percent
different, because one fall alone says little.

What it prints are the means: how hard the floor pushes on the hub, and the largest moment in every joint of the neck. That one comes
when the hub has nearly left the floor again, from the head's own weight, so a softer hub hardly changes it.
"""

import argparse
from functools import lru_cache
from multiprocessing import get_context

import numpy as np

import measure_loads as L
from head_springs import Springs
from sim import JOINTS, TICK

HUB = -81.9, 70.34, 202.0  # its place in head_springs.json
CAP = np.array([(0, 0), (0.36, 125), (1.07, 256), (1.54, 297), (2.21, 317), (3.2, 317), (3.84, 305), (4.49, 298), (5.02, 286), (5.6, 400), (6.1, 2500)])  # mm and N. From 5 mm on it's a guess: then it lies flat
NECK = [joint for joint in JOINTS if "neck" in joint or "head" in joint]
SECONDS = 2.2  # after the shove he lies on the floor


class Capped(Springs):
    """The head's springs, with the cap in front of the hub's."""

    def __init__(self, hard: float):
        super().__init__()
        self.hard, self.hub = hard, int(np.flatnonzero((self.at == HUB).all(1))[0])

    def together(self, places, deep):
        if not self.hard or self.hub not in places:
            return super().together(places, deep)
        i, low, high = places.index(self.hub), 0.0, float(deep[places.index(self.hub)])
        for _ in range(30):  # how far the cap is squeezed: until it pushes as hard as the head behind it
            squeezed = (low + high) / 2
            left = np.array(deep, float)
            left[i] -= squeezed
            force = super().together(places, left)
            if force[i] > self.hard * np.interp(squeezed, *CAP.T):
                low = squeezed
            else:
                high = squeezed
        return force


@lru_cache(1)
def recorder():
    return L.Recorder(L.PHYSICAL)


def fall(job) -> dict:
    which, hard, command, wait, shove = job
    r = recorder()
    r.head_springs, r.every = Capped(hard), 1
    r.robot.reset()
    r.clear()
    for i in range(int(wait / TICK)):
        if i == 10:
            r.robot.drive(*command)
        r.tick(record=False)
    r.robot.shove(*shove)
    for _ in range(int(SECONDS / TICK)):
        r.tick()
    h = r.history()
    push = {r.m.body(b).name: float(np.linalg.norm(h["touch"][:, b, :3], axis=1).max()) for b in range(r.m.nbody)}
    moment = np.linalg.norm(h["child"][:, [list(JOINTS).index(j) for j in NECK], 3:], axis=2) / 1000  # N·m
    worst = moment[:, NECK.index("head_roll")].argmax()
    hubs = [r.m.body(f"{side}_antenna_hub").id for side in ("left", "right")]
    return dict(
        which=which,
        hard=hard,
        hub=max(push[f"{side}_antenna_hub"] for side in ("left", "right")),
        then=float(np.linalg.norm(h["touch"][worst][hubs, :3], axis=1).max()),
        **dict(zip(NECK, moment.max(0).tolist(), strict=True)),
    )


def main():
    parser = argparse.ArgumentParser(description="Falls onto an antenna's hub with a soft cap on it")
    parser.add_argument("--falls", type=int, nargs="+", default=[604, 490], help="numbers of runs in measure_loads.py")
    parser.add_argument("--hard", type=float, nargs="+", default=[0.4, 0.5, 0.8, 1.0, 1.6, 2.0], help="how many times as hard as calculated")
    parser.add_argument("--near", type=int, default=8, help="how many more falls close to each")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    rng, runs, todo = np.random.default_rng(3), L.jobs(L.PHYSICAL, **L.MANY), []
    for n in args.falls:
        _, kind, how = runs[n]
        assert kind == "fall", f"run {n} is no fall"
        for k in range(args.near + 1):
            shove = tuple(np.array(how["shove"]) * (1 + rng.normal(0, 0.02, 2) * (k > 0)))
            todo += [(n, hard, how["command"], how["wait"], shove) for hard in (0.0, *args.hard)]
    with get_context("spawn").Pool(min(args.workers, len(todo))) as pool:
        done = pool.map(fall, todo, chunksize=1)
    for n in args.falls:
        print(f"\nRun {n}, means of {args.near + 1} falls. N on the hub, then N·m in the joints: {', '.join(NECK)}")
        for hard in (0.0, *args.hard):
            some = [x for x in done if x["which"] == n and x["hard"] == hard]
            mean = lambda key: np.mean([x[key] for x in some])  # noqa: B023, E731
            name = f"cap x {hard:g}" if hard else "no cap"
            print(f"  {name:10} {mean('hub'):4.0f} N, and {mean('then'):3.0f} N when the tilt joint has its worst: " + "  ".join(f"{mean(j):5.1f}" for j in NECK))


if __name__ == "__main__":
    main()
