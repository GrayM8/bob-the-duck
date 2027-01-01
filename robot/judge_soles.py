"""Somebody drives the simulated robot about over door sills of 10 mm and rugs of 8 mm, on the sole as planned, on
harder ones and on a worn one. It counts the falls, because the real sole may come out harder, and it wears down.

    uv run judge_soles.py --save old.json                      # the walk in use, two hours with 8 jobs
    uv run judge_soles.py --walk new.onnx --against old.json   # may a new walk replace it?
    uv run judge_soles.py --even                               # on an even floor: hard hits, landings and shoves, 20 minutes

The same number gives the same course for every walk. A new walk may not fall more often than the one in use, on each
sole, on the three hard ones together and on all four. More falls only count when chance alone gives as many in fewer than 5 of 100
cases. So few falls prove little: look at the numbers too.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path

import judge_blocked
import numpy as np

import judge
import sole
from sim import GETUP, WALK

PLANNED = "as planned"
HARD = "twice as stiff", "four times as stiff", "worn"
THINGS = "sills", "rugs"
CHANCE = 0.05


def put_on(kind: str):
    """Gives every robot of this process such a sole."""
    new = sole.SOLES[sole.IN_USE]
    times = {"twice as stiff": 2, "four times as stiff": 4}.get(kind, 1)
    # Stiffer springs need finer steps. With twice as many, the feet land the same within 5 %.
    sole.STEPS = judge_blocked.STEPS = {PLANNED: 4, "four times as stiff": 8}.get(kind, 6)
    if kind == "worn":  # 4.8 mm gone: the whole bottom and half of the ribs, so half the way takes the same force. A guess: nobody wore one down
        sole.HARD, sole.RIM = sole.HARD / 2, sole.RIM / 2
        changed = replace(new, mm=tuple(mm / 2 for mm in new.mm), along=2 * new.along, across=2 * new.across)
    else:
        harder = tuple(times * newtons for newtons in new.newtons)
        changed = replace(new, newtons=harder, along=times * new.along, across=times * new.across)
    sole.SOLES[kind] = changed


def drive(one: judge_blocked.Try) -> dict:
    found = judge_blocked.one_try(one)
    return {"sole": one.sole, "thing": one.scene, "number": one.seed, "falls": int(found["falls"]),
            "crossed": int(found["crossed"]), "hung": int(found["hung"][0])}


def wear(kind: str):
    put_on(kind)
    judge.STEPS = sole.STEPS
    judge.COMMANDS |= judge.WAYS


def on_even_floor(walk: str, kind: str, jobs: int) -> dict:
    """All the ways of pick_walk.py, and half of its shoves."""
    setup = judge.Setup(walk, str(GETUP), servo="measured", sole=kind)
    tries = list(product([setup], np.arange(8) * np.pi / 4, judge.SHOVES, [moment for moment in range(27) if moment % 3 < 2]))
    with ProcessPoolExecutor(jobs, initializer=wear, initargs=(kind,)) as pool:
        walks = dict(zip(judge.WAYS, pool.map(judge.walk, [(setup, way) for way in judge.WAYS])))
        stood = sum(stands for stands, _ in pool.map(judge.survives, tries, chunksize=4))
    fine = {way: one for way, one in walks.items() if "fell" not in one}
    landings = [newtons for one in fine.values() for _, _, newtons in one["landings"]]
    return {"hits": {way: one["hits"] for way, one in fine.items()}, "landings": landings, "stood": stood, "shoves": len(tries),
            "hardest": {way: max(newtons for _, _, newtons in one["landings"]) for way, one in fine.items()}, "fell": sorted(set(walks) - set(fine))}


def by_chance(new: list[dict], old: list[dict]) -> float:
    """How often the new walk would fall at least this much more if both were equally good: it swaps their results at
    random, for a whole course at once."""
    courses = sorted({(one["thing"], one["number"]) for one in new})
    more = np.zeros(len(courses))
    for walk, sign in ((new, 1), (old, -1)):
        for one in walk:
            more[courses.index((one["thing"], one["number"]))] += sign * one["falls"]
    swaps = np.random.default_rng(0).choice([-1, 1], (20000, len(courses)))
    return float((swaps @ more >= more.sum()).mean())


def as_good(new: list[dict], old: list[dict]) -> bool:
    """Whether a new walk falls no more often than the old one, as far as chance lets us tell."""
    courses = [sorted((one["sole"], one["thing"], one["number"]) for one in walk) for walk in (new, old)]
    if courses[0] != courses[1]:
        raise SystemExit("These runs can't be compared: they weren't on the same courses.")
    good = True
    together = ("the three hard ones", HARD), ("all four", (PLANNED, *HARD))
    for name, soles in (*((kind, [kind]) for kind in (PLANNED, *HARD)), *together):
        some = [[one for one in walk if one["sole"] in soles] for walk in (new, old)]
        if not some[0]:
            continue
        falls, before = (sum(one["falls"] for one in walk) for walk in some)
        chance = by_chance(*some)
        bad = falls > before and chance < CHANCE
        good &= not bad
        print(f"  {name:20} falls {falls:3}, before {before:3}. By chance {chance:4.0%}", "TOO OFTEN" if bad else "")
    return good


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--walk", default=str(WALK), help="another walk than the one in use")
    parser.add_argument("--soles", nargs="+", choices=(PLANNED, *HARD), default=(PLANNED, *HARD))
    parser.add_argument("--minutes", type=int, default=30, help="over sills, and as many over rugs, on each sole")
    parser.add_argument("--first", type=int, default=1000, help="number of the first course")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--even", action="store_true", help="on an even floor instead: hard hits, landings and shoves")
    parser.add_argument("--save", help="file to write everything to, as JSON")
    parser.add_argument("--against", metavar="FILE",
                        help="what --save wrote with the walk in use. Fails if the new one falls more")
    args = parser.parse_args()

    if args.even:
        found = {}
        for kind in args.soles:
            one = found[kind] = on_even_floor(str(Path(args.walk).resolve()), kind, args.jobs)
            hits, hard = one["hits"], one["hardest"]
            print(f"{kind:20} hard hits a minute {np.mean(list(hits.values())):4.0f}, worst {max(hits.values()):4} ({max(hits, key=hits.get)}). "
                  f"Hardest landing {max(hard.values()):4.0f} N ({max(hard, key=hard.get)}), {sum(n > 90 for n in one['landings'])} of "
                  f"{len(one['landings'])} above 90 N. Survives {one['stood']} of {one['shoves']} shoves", *(f"FALLS: {way}" for way in one["fell"]), flush=True)
        if args.save:
            Path(args.save).write_text(json.dumps(found), encoding="utf-8")
        return

    results = []
    for kind in args.soles:
        tries = [judge_blocked.Try(thing, 0.0, number, 60.0, walk=str(Path(args.walk).resolve()), sole=kind)
                 for thing in THINGS for number in range(args.first, args.first + args.minutes)]
        with ProcessPoolExecutor(args.jobs, initializer=put_on, initargs=(kind,)) as pool:
            here = list(pool.map(drive, tries))
        results += here
        print(f"{kind:20}", ", ".join(
            f"{sum(one['falls'] for one in here if one['thing'] == thing):3} falls and "
            f"{sum(one['hung'] for one in here if one['thing'] == thing):3} times hung at "
            f"{sum(one['crossed'] for one in here if one['thing'] == thing):4} edges of {thing}"
            for thing in THINGS), flush=True)
    if args.save:
        Path(args.save).write_text(json.dumps(results), encoding="utf-8")
    if args.against and not as_good(results, json.loads(Path(args.against).read_text("utf-8"))):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
