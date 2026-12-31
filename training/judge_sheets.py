"""What if his soles were cut from a sheet of foam or sponge rubber? Only a trial: he keeps the printed ones.

    uv run judge_sheets.py                 # all six soles, an hour with 30 jobs
    uv run judge_sheets.py --only b c      # some of them

It counts the hard hits on the gears in all his ways of walking, how hard he lands, the shoves he survives, and how he
does in an hour of sills of 10 mm and rugs of 8 mm.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product

import numpy as np

import judge
import sole
from pick_walk import WAYS

import judge_blocked  # isort: skip  it's in robot/, which sim adds to the path

OURS = sole.SOLES[sole.IN_USE]
SWALLOWS = replace(OURS, damping=3 * OURS.damping)
SOFT = replace(SWALLOWS, newtons=tuple(n / 2 for n in OURS.newtons), along=OURS.along / 2, across=OURS.across / 2)
# As hard as ours when it is squeezed by 3 mm. There it carries 89 N, about as much as his hardest landings
STRAIGHT = replace(SWALLOWS, newtons=tuple(OURS.newtons[OURS.mm.index(3)] / 3 * mm for mm in OURS.mm), strips=())  # a sheet has no walls at its ends
SHEETS = {
    "a": ("ours, v2.1", OURS, None),
    "b": ("ours with three times the damping", SWALLOWS, None),
    "c": ("the same, half as stiff", SOFT, None),
    "d": ("b with a straight force line", STRAIGHT, None),
    "e": ("d that grips like rubber", STRAIGHT, 1.0),
    "f": ("d, as soft sideways as foam", replace(STRAIGHT, along=12.0, across=12.0), None),  # N/mm, by hand
}
OTHERS = {}, {"weight": 3}, {"weight": -3}


def wear(new: sole.Sole, grip: float | None):
    """Gives every robot of this process such soles, and every floor that grip."""
    sole.SOLES[sole.IN_USE], stand_at = new, judge_blocked.stand_at

    def stand(bob, *where):
        bob.model.geom("floor").friction[0] = grip
        return stand_at(bob, *where)

    if grip:
        judge_blocked.stand_at = stand


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="+", choices=SHEETS, default=list(SHEETS))
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()
    print("   hits in 10 min   hardest landing   falls   hung   shoves of 288")
    for letter in args.only:
        name, new, grip = SHEETS[letter]
        setup = judge.Setup(str(judge.WALK), str(judge.GETUP), servo="measured", sole=sole.IN_USE, grip=grip)
        with ProcessPoolExecutor(args.jobs, initializer=wear, initargs=(new, grip)) as pool:
            walks = list(pool.map(judge.walk, [(replace(setup, **other), way) for way in WAYS for other in OTHERS]))
            shoves = product([setup], np.arange(8) * np.pi / 4, judge.SHOVES, range(0, 27, 3))
            stood = sum(stands for stands, _ in pool.map(judge.survives, shoves, chunksize=2))
            tries = [judge_blocked.Try(thing, 0.0, 1000 + i, 60.0, sole=sole.IN_USE) for i in range(30) for thing in ("sills", "rugs")]
            drives = list(pool.map(judge_blocked.one_try, tries))
        fine = [walk for walk in walks if "fell" not in walk]
        hits = 10 * np.mean([walk["hits"] for walk in fine])
        landing = max(newtons for walk in fine for _, _, newtons in walk["landings"])
        falls, hung = (sum(int(np.sum(one[key])) for one in drives) for key in ("falls", "hung"))
        by_himself = f", and he fell by himself in {len(walks) - len(fine)} of {len(walks)} walks" * (len(fine) < len(walks))
        print(f"{letter}  {hits:14.0f}   {landing:13.0f} N   {falls:5}   {hung:4}   {stood:13}   {name}{by_himself}", flush=True)


if __name__ == "__main__":
    main()
