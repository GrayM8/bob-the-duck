"""How hard is the trunk hit in a fall, if its covers are softer or stiffer than we think?

    uv run cover_falls.py --times 0.5 2 --workers 12
    uv run cover_falls.py --times 1 --stiff battery_latch=300 --deeper battery_latch=1.6 --name soft --only 314 183

--stiff tries another stiffness for a cover, in N/mm, and --deeper moves it so many mm toward the front. --only takes these falls.
--curve pan_rear=6.1:1000,10.4:4000 gives a cover a soft edge: so many N when it is squeezed by so many mm, with straight lines between.
Beyond the last one it goes on as steeply. --times doesn't count for it. --seed 0 takes the shoves of the night's recording.

Knocks him over 400 times, the same way for every number after --times, and stops before he gets up. COVERS in measure_loads.py says how
stiff each cover is, and the number how many times that. It prints the hardest hits on every cover and saves what the trunk had to carry
into _out/covers/TIMES.json, in the form of hardware/model/_out/single_events.json. A stiffer cover hits harder, so the frame has to hold the worse
of the two. It takes about a quarter of an hour for each number on 12 processors.
"""

import argparse
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

import measure_loads as L

OUT = Path(__file__).parent / "_out" / "covers"
SECONDS = 1.5  # after the shove he lies on the floor
TRY = json.loads(os.environ.get("TRY_COVERS", "{}"))  # what --stiff and --deeper say, so that every process knows it


class Recorder(L.Recorder):
    """The recorder of measure_loads.py with a cover that sits deeper or has a soft edge."""

    def __init__(self, setup):
        super().__init__(setup)
        for cover, mm in TRY.get("deeper", {}).items():
            b = self.m.body(cover).id
            forward = self.R0[b].T @ self.R0[self.m.body("base").id][:, 0]
            for g in np.flatnonzero(self.m.geom_bodyid == b):
                self.m.geom_pos[g] += forward * mm / 1000
                self.m.geom_sameframe[g] = 0  # otherwise MuJoCo takes the body's place for it
        self.curves = {}  # number of the shape: mm and N
        for cover, points in TRY.get("curve", {}).items():
            mm, N = np.array([[0, 0], *points], float).T
            far = mm[-1] + 50, N[-1] + 50 * (N[-1] - N[-2]) / (mm[-1] - mm[-2])
            for g in np.flatnonzero(self.m.geom_bodyid == self.m.body(cover).id):
                self.curves[int(g)] = np.append(mm, far[0]), np.append(N, far[1])

    def stiffness(self, geom, at):
        k = super().stiffness(geom, at)
        for g, (mm, N) in self.curves.items():
            mine = geom == g
            if mine.any():
                deep = -1000 * at[mine, 2].min()  # the deepest point counts, see once()
                k[mine] = 1000 * np.interp(deep, mm, N) / deep
        return k


if TRY:
    L.COVERS |= {cover: k * 1000 for cover, k in TRY.get("stiff", {}).items()}
    L.Recorder = Recorder


def falls() -> list[int]:
    return [n for n, job in enumerate(L.jobs(L.PHYSICAL, **L.MANY)) if job[1] == "fall"]


def record(times: float, workers: int, name="", only=None):
    """All falls with covers this many times as stiff."""
    setup = replace(L.PHYSICAL, name=f"covers x {times} {name}".strip(), covers=times)
    folder = OUT / f"{times}{name}"
    plain = L.jobs

    def short(*args, **how):
        return [(s, kind, a | dict(seconds=SECONDS) if kind == "fall" else a) for s, kind, a in plain(*args, **how)]

    L.jobs = short
    try:
        L.simulate(setup, folder, workers, some={falls()[n] for n in only} if only else set(falls()), **L.MANY)
        return L.saved(setup, folder)
    finally:
        L.jobs = plain


def on_trunk(about: dict, runs: list) -> dict:
    """What pulls on the trunk in every fall, as in single_events.json."""
    sys.path.insert(0, str(L.MODEL))
    import loads

    joints, anchor = about["joints"], about["anchor"]
    hangs = {group: [about["parts"].index(p) for p in parts] for group, (parts, _) in L.HANGS.items()}

    def wrench(event, joint):
        if joint in L.HANGS:
            return -event["part"][:, hangs[joint]].sum(1).astype(float)
        w = event["parent"][:, joints.index(joint)].astype(float)
        return np.c_[w[:, :3], w[:, 3:] + np.cross(anchor[joints.index(joint)], w[:, :3])]

    found = {}
    for n, event in enumerate(L.pick(runs, "fall")):
        rows = np.hstack([wrench(event, joint) for joint, _ in loads.SECTIONS["trunk"]])
        size = np.abs(rows / np.tile(loads.SIX, rows.shape[1] // 6)).sum(1)
        kept = np.argsort(-size)[:60]
        found[f"fall {n}"] = [[float(f"{x:.4g}") for x in rows[k] / np.tile(loads.SIX, rows.shape[1] // 6)] for k in kept]
    return found


def main():
    parser = argparse.ArgumentParser(description="How hard the trunk is hit with softer or stiffer covers")
    parser.add_argument("--times", type=float, nargs="+", default=[0.5, 2.0])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--stiff", nargs="+", default=[], help="COVER=N/mm")
    parser.add_argument("--deeper", nargs="+", default=[], help="COVER=mm")
    parser.add_argument("--curve", nargs="+", default=[], help="COVER=mm:N,mm:N,...")
    parser.add_argument("--seed", type=int, default=L.MANY["seed"], help="which shoves, see MANY in measure_loads.py")
    parser.add_argument("--name", default="", help="for the files of such a try")
    parser.add_argument("--only", type=int, nargs="+", help="numbers of falls")
    args = parser.parse_args()
    tries = {what: {x.split("=")[0]: float(x.split("=")[1]) for x in getattr(args, what)} for what in ("stiff", "deeper")}
    tries["curve"] = {x.split("=")[0]: [[float(n) for n in point.split(":")] for point in x.split("=")[1].split(",")] for x in args.curve}
    L.MANY["seed"] = args.seed
    if any(tries.values()) and tries != TRY:  # once more from the start, now that every process can read it
        assert args.name, "give this try a --name"
        os.environ["TRY_COVERS"] = json.dumps(tries)
        sys.exit(subprocess.call([sys.executable, *sys.argv]))
    for times in args.times:
        about, runs = record(times, args.workers, args.name, args.only)
        events = L.pick(runs, "fall")
        (OUT / f"{times}{args.name}.json").write_text(json.dumps({"trunk": on_trunk(about, runs)}, separators=(",", ":")), encoding="utf-8")
        print(f"\nCovers {times} times as stiff {args.name}, {len(events)} falls. Middle, 99% and hardest hit, in N:")
        for cover, stiff in L.COVERS.items():
            peak = np.array([e["touch_peak"][about["bodies"].index(cover)] for e in events])
            hit = peak[peak > 5]
            print(f"  {cover:14} {stiff * times / 1000:5.0f} N/mm, hit in {len(hit)}: " + (" / ".join(f"{x:.0f}" for x in (np.median(hit), np.percentile(hit, 99), hit.max())) + f", fall {int(peak.argmax())}" if len(hit) else "never"))


if __name__ == "__main__":
    main()
