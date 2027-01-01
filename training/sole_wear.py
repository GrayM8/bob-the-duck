"""How fast does the sole wear down, where first, and how far may it? In simulation, on a flat floor.

    uv run sole_wear.py            # walks him about as on a usual day, and adds up how far each spot slides under which load
    uv run sole_wear.py --worn     # the hardest landings and hits with the bottom gone and the ribs worn down more and more

The sole has no grooves: its underside is closed, 1.6 mm thick, and the ribs stand on it inside. Only once the bottom is
through can the ribs get shorter, and only shorter ribs give way less. judge_soles.py calls it worn when half of them is gone.

Plastic that slides loses so many mm3 for each N it is pressed down with and each m it slides. Nobody has measured that for
his TPU on his floor, so there are three numbers, far apart: shoes worn at work, an abrasive belt and abrasive paper. Where
he lives should be close to the first. So this tells where to look and how often, and no more.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import judge
import numpy as np
import sole
from day_current import DAY, SETTLES, STARTS
from judge import WALK, Setup, robot_for
from sim import TICK

# mm3 for each N and m. Shoes: 14 people of 90 kg lost 1.7 to 20 mm3 of tread in each km at work, 6.7 in the middle
# (https://pmc.ncbi.nlm.nih.gov/articles/PMC8167927), and nobody measured how far their soles slid. With a guessed 5 mm in
# each of 1,400 steps, under 600 N, that is this much. Five such soles on an abrasive belt: 0.0046 to 0.0138
# (https://pmc.ncbi.nlm.nih.gov/articles/PMC10190155). Paper: 82 mm3 in 40 m under 10 N, in the data sheet of a printed
# TPU 85A (https://forward-am.com/material-portfolio/ultrafuse-filaments-for-fused-filaments-fabrication-fff/flexible-filaments/ultrafuse-tpu-85a/).
FLOORS = {"shoes at work": 6.7 / (1400 * 600 * 0.005), "an abrasive belt": 0.014, "abrasive paper": 82 / (40 * 10)}
BOTTOM, RIBS = 1.6, 6.4  # mm, from feet.py
SPOT = 45.0  # mm2 of flat bottom that share the wear at one of the last springs at the heel. Its corners are cut off
GONE = {"the bottom is through": BOTTOM, "he lands too hard": BOTTOM + 0.12 * RIBS, "half the ribs are gone": BOTTOM + RIBS / 2}  # see --worn
LASTS = 30.0  # s


class Sliding(sole.Springs):
    """Springs that remember how far each has slid, times how hard it was pressed down: N·m, for each part of the flank."""

    def __init__(self, *args, **more):
        super().__init__(*args, **more)
        self.rubbed = np.zeros((2, len(sole.FLANK), len(sole.SPRINGS)))

    def push(self, place, turn, center, dt, floor=None):
        hold, held, rim = self.hold, self.held, self.rim
        got = super().push(place, turn, center, dt, floor)
        slid = np.hypot(*np.moveaxis(self.hold - hold, -1, 0)) * (held & self.held & (rim == self.rim))
        deep = (-1000 * self.lowest).clip(0)
        load = (self.slopes * np.minimum((deep[..., None] - self.starts).clip(0), self.lengths)).sum(-1)
        load *= self.down[..., None] / np.maximum(load.sum(-1, keepdims=True), 1e-9)
        for part in range(len(sole.FLANK)):
            self.rubbed[:, part] += (load * slid * (self.rim == part))[0]
        return got


def rub(task) -> tuple[np.ndarray, float]:
    """N·m in an hour at each spot of both soles, and m/s."""
    walk, way, seed = task
    sole.Springs = Sliding
    bob = robot_for(Setup(walk, None, servo="measured", sole=sole.IN_USE))
    bob.reset()
    bob.data.qvel[:2] = np.random.default_rng(seed).normal(0, 0.05, 2)
    bob.drive(*DAY[way][0])
    for i in range(round((SETTLES + LASTS) / TICK)):
        if i == round(SETTLES / TICK):
            before, far = bob.soles.springs.rubbed.copy(), 0.0
        at = bob.position[:2].copy()
        bob.tick()
        if i * TICK >= SETTLES:
            far += np.linalg.norm(bob.position[:2] - at)
    assert not bob.fallen, f"he fell: {way}"
    return (bob.soles.springs.rubbed - before) * 3600 / LASTS, far / LASTS


def wear_to(left: float):
    """Gives every robot of this process ribs worn to this share of their height, as judge_soles.py does for half."""
    new = sole.SOLES[sole.IN_USE]
    sole.STEPS = judge.STEPS = 4 if left == 1 else 6
    sole.HARD, sole.RIM = 5.5 * left, 3.0 * left
    sole.SOLES["so worn"] = replace(new, mm=tuple(mm * left for mm in new.mm), along=new.along / left, across=new.across / left)
    judge.COMMANDS |= judge.WAYS


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walk", nargs="?", default=str(WALK))
    parser.add_argument("--worn", action="store_true")
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    if args.worn:
        for left in (1, 0.9, 0.8, 0.7, 0.6, 0.5):
            with ProcessPoolExecutor(args.jobs, initializer=wear_to, initargs=(left,)) as pool:
                walks = dict(zip(judge.WAYS, pool.map(judge.walk, [(Setup(args.walk, None, servo="measured", sole="so worn"), way) for way in judge.WAYS])))
            fine = {way: one for way, one in walks.items() if "fell" not in one}
            hardest = {way: max(newtons for _, _, newtons in one["landings"]) for way, one in fine.items()}
            worst = max(hardest, key=hardest.get)
            hits = {way: one["hits"] for way, one in fine.items()}
            print(f"{(1 - left) * RIBS + (left < 1) * BOTTOM:3.1f} mm gone, ribs at {100 * left:3.0f} %: lands with {hardest[worst]:4.0f} N at most ({worst}), {np.mean(list(hits.values())):4.0f} hard hits a minute, "
                  f"{max(hits.values()):4.0f} {max(hits, key=hits.get)}, fell in {len(walks) - len(fine)} of {len(walks)} ways", flush=True)
        return
    ways = [way for way in DAY if way != "standing"]
    with ProcessPoolExecutor(args.jobs) as pool:
        got = list(pool.map(rub, [(args.walk, way, seed) for way in ways for seed in range(STARTS)]))
    shares = np.array([DAY[way][1] for way in ways for _ in range(STARTS)])
    shares /= shares.sum()
    hour, speed = sum(share * one for share, (one, _) in zip(shares, got, strict=True)), sum(share * far for share, (_, far) in zip(shares, got, strict=True))
    print(f"In an hour of walking he comes {3600 * speed:.0f} m far, and each foot slides with {hour.sum((1, 2)).mean():.0f} N·m.")
    rows = hour.reshape(2, len(sole.FLANK), sole.ROWS, 2)
    print("N·m an hour from heel to toe, both feet and sides together:", *(f"\n   {name:12}" + " ".join(f"{one:5.1f}" for one in rows[:, part].sum((0, 2))) for part, name in enumerate(("flat", "tipped", "tipped far"))))
    most = rows.max()
    print(f"{most:.0f} N·m an hour at the spot that rubs most, in row {np.argwhere(rows == most)[0][2] + 1} of {sole.ROWS} from the heel. At that spot", *(
        f"\n   {name:24}" + ", ".join(f"{mm * SPOT / (k * most):6,.0f} h ({floor})" for floor, k in FLOORS.items()) for name, mm in GONE.items()))


if __name__ == "__main__":
    main()
