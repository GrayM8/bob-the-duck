"""How hard does he land on his back, and what does the frame get of it, with another soft strip on the rear belly's back edge?

    uv run soft_back.py --workers 4                                    his hardest falls on his back, with every try
    uv run soft_back.py --falls 141 "56 of the night" --tries "as printed" "half as hard" --near 2

A try is the strip's own curve in mm and N. ../hardware/body/frame/squeeze_edge.py calculates one for a shape, a plastic and the angle
at which the floor comes. The belly behind the strip is added here. Each fall runs once as it was and --near times with a shove up to a
few percent different. cover_falls.py does the same for all falls and every cover, but it takes much longer.
"""

import argparse
import json
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import numpy as np

import measure_loads as L

SECONDS = 1.5  # after the shove he lies on the floor
FALLS = {  # hardest on tail and rear belly together before he had the strip: its name in LOADS.md, then the seed and the number of the run
    "56 of the night": (0, 292), "299 of the night": (0, 535), "141": (1, 376), "113": (1, 348), "194": (1, 429), "336": (1, 571), "409": (1, 644), "423": (1, 658), "238": (1, 473),
    "90": (1, 325), "359": (1, 594), "284": (1, 519), "252": (1, 487), "88": (1, 323), "379": (1, 614), "170": (1, 405), "322": (1, 557), "219": (1, 454), "138": (1, 373),
}  # fmt: skip
BELLY = 920  # N/mm behind the strip: twice what cover_strength.py says, as in measure_loads.py
# In TPU 95A, squeeze_edge.py. He is hit from behind and below in the first, and only from behind in the second. The last two points are a guess
STEEP = (0.5, 11), (1, 53), (1.5, 143), (2, 294), (2.5, 513), (3, 809), (3.5, 1193), (4, 1680), (5, 3000)
LEVEL = (0.5, 28), (1, 90), (1.5, 187), (2, 326), (2.5, 500), (3, 725), (4, 1220), (5, 2100), (5.7, 4000)


def on_the_belly(points, times=1.0) -> list[tuple[float, float]]:
    """Strip and belly behind each other. times: how many times as hard the plastic is."""
    return [(mm + times * N / BELLY, times * N) for mm, N in points]


TRIES = {
    "as printed": on_the_belly(STEEP),
    "half as hard": on_the_belly(STEEP, 0.5),
    "twice as hard": on_the_belly(STEEP, 2),
    "in TPU 85A": on_the_belly(STEEP, 12 / 35),
    "hit from behind": on_the_belly(LEVEL),
    "of hard plastic": [(1, BELLY), (2, 2 * BELLY)],
}


@lru_cache(1)
def recorder():
    return L.Recorder(L.PHYSICAL)


def fall(job) -> dict:
    which, again, name, points, how = job
    r = recorder()
    (strip,) = r.soft
    r.soft[strip] = L.soft_edge(points)
    r.every = 1
    h = L.fall(r, **how | dict(seconds=SECONDS))
    names = [r.m.body(b).name for b in range(r.m.nbody)]
    parts = [r.m.body(b).name for b in r.parts]
    size = np.linalg.norm(h["touch"][..., :3], axis=2)
    held = {cover: -h["part"][:, [parts.index(body) for body in L.HANGS[cover][0]]].sum(1) for cover in ("tail", "rear_belly")}
    both = np.linalg.norm(sum(w[:, :3] for w in held.values()), axis=1)
    return dict(
        which=which,
        again=again,
        name=name,
        both=round(float(both.max())),
        peak={cover: round(float(np.linalg.norm(w[:, :3], axis=1).max())) for cover, w in held.items()},
        floor={names[b]: round(float(size[:, b].max())) for b in range(len(names)) if size[:, b].max() > 150},
    )


def main():
    parser = argparse.ArgumentParser(description="How hard he lands on his back with another soft strip")
    parser.add_argument("--falls", nargs="+", default=list(FALLS), choices=FALLS)
    parser.add_argument("--tries", nargs="+", default=list(TRIES))
    parser.add_argument("--more", type=Path, help='a json file with more tries: {"thicker": [[mm, N], ...]}, the strip alone')
    parser.add_argument("--near", type=int, default=0, help="how many more falls close to each")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.more:
        TRIES.update({name: on_the_belly(points) for name, points in json.loads(args.more.read_text(encoding="utf-8")).items()})
    rng, todo = np.random.default_rng(3), []
    jobs = {seed: L.jobs(L.PHYSICAL, falls=400, shoves=200, drops=50, seed=seed) for seed in {seed for seed, _ in FALLS.values()}}
    for which in args.falls:
        seed, run = FALLS[which]
        how = jobs[seed][run][2]
        for again in range(args.near + 1):
            shove = tuple(np.array(how["shove"]) * (1 + rng.normal(0, 0.02, 2) * (again > 0)))
            todo += [(which, again, name, TRIES[name], how | dict(shove=shove)) for name in args.tries]
    done = []
    with get_context("spawn").Pool(min(args.workers, len(todo))) as pool:
        for one in pool.imap_unordered(fall, todo):
            done.append(one)
            print(f"fall {one['which']:16}.{one['again']} {one['name']:16} tail and belly {one['both']:5} N, tail {one['peak']['tail']:5}, belly {one['peak']['rear_belly']:5}, floor {one['floor']}", flush=True)
    print(f"\n{'N on the frame':18}" + "".join(f"{name:>18}" for name in args.tries))
    for which in args.falls:
        most = {name: max(one["both"] for one in done if (one["which"], one["name"]) == (which, name)) for name in args.tries}
        print(f"{which:18}" + "".join(f"{most[name]:18}" for name in args.tries))


if __name__ == "__main__":
    main()
