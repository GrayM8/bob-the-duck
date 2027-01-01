# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""What do tight screws change? strength.py judges every part with loose ones, because plastic gives way under a screw's head over time.

    uv run tight_screws.py turn_link nod_link

It solves the part once more, with the mesh that its verdict was found with (judge_frame.py --keep leaves it), and tries its hardest falls
and everything else with loose screws and with a pull of 75, 300 and 450 N in each M3 screw of a servo's metal horn. 300 to 450 N is what
the README of the frame tightens them to. 75 N is a quarter of 300: a calculation for screws in PC-ABS found about half left after 1,000 hours
at 23 degrees (https://odr.chalmers.se/bitstreams/273044b7-21b7-4b1f-b314-3341d8974866/download, chapter 4.2.2), and half of that is the
careful side. All other screws stay loose: they are only turned in until they're snug.

A tight screw does two things. Its head and the horn squeeze the plastic between them, all the time. And as long as they do, the horn's face
also holds the plastic sideways, by friction. Where the sideways push gets larger than RUB times the squeeze, it slides.
"""

import argparse
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from loads import CASES, events_on, on_part

HERE = Path(__file__).parent
PULLS = 0, 75, 300, 450  # N in each screw
RUB = 0.2  # plastic on metal, the careful side
HARDEST = 60  # so many falls, those with the largest load
M3 = 1.5  # mm: screws whose hole has at least this radius go into a metal horn


def with_rubbing(holds: dict):
    """patches() from strength.py, and for every face under a tight screw two more that push sideways."""
    plain = S.patches

    def found(points, tris, holds):
        every = plain(points, tris, holds)
        for p in [p for p in every if p.kind == "face" and is_tight(holds[p.owner][p.feature])]:
            one = S.unit(np.cross(p.push, (1, 0, 0) if abs(p.push[0]) < 0.9 else (0, 1, 0)))
            every += [S.Patch(p.tris, way, p.at, p.area, p.owner, p.feature, "rub", True) for way in (one, np.cross(p.push, one))]
        return every

    return found


def is_tight(feature) -> bool:
    return isinstance(feature, S.Screw) and feature.hole >= M3


class Tight:
    """The solved part with the same pull in all its tight screws."""

    def __init__(self, body, pull: float):
        self.body, self.pull = body, pull
        body.hold({owner: np.zeros(6) for owner in body.owners[1:]})  # makes H and B
        kind = np.array([p.kind for p in body.patches])
        self.rub, self.n = kind == "rub", len(kind)
        faces = {(p.tris[0], len(p.tris)): i for i, p in enumerate(body.patches) if p.kind == "face"}
        self.under = np.array([faces.get((p.tris[0], len(p.tris)), -1) if p.kind == "rub" else -1 for p in body.patches])  # the face that squeezes there
        self.screws = {}
        for i, p in enumerate(body.patches):
            if p.kind == "head" and is_tight(body.holds[p.owner][p.feature]):
                self.screws.setdefault((p.owner, p.feature), []).append(i)
        self.air, self.squeezed = np.zeros(self.n), np.zeros(self.n)
        if pull:
            for heads in self.screws.values():
                self.air[heads] = -1e-3
            for _ in range(30):  # how much too short each screw has to be for that pull
                f, _, _ = self.balance(np.zeros(6 * len(body.owners)), ~self.rub, np.zeros(self.n))
                found = {screw: f[heads].sum() for screw, heads in self.screws.items()}
                if max(abs(x / pull - 1) for x in found.values()) < 1e-3:
                    break
                for screw, heads in self.screws.items():
                    self.air[heads] *= np.clip(pull / max(found[screw], 1e-6), 0.2, 5)
            f, gap, _ = self.balance(np.zeros(6 * len(body.owners)), ~self.rub, np.zeros(self.n))
            self.squeezed, self.air = f, np.where(self.rub, self.air - gap, self.air)  # sideways it holds from where it was when the screws got tight

    def balance(self, b, may, given):
        """Forces and gaps of all patches. may: those that may push here. given: sideways forces of the faces that slide."""
        H, B, give, on = self.body.H, self.body.B, np.diag(self.body.give), may.copy()
        seen = set()
        for _ in range(200):
            j = np.flatnonzero(on)
            K = np.block([[H[np.ix_(j, j)], B[:, j].T], [B[:, j], -give]])
            x = np.linalg.solve(K, np.r_[-self.air[j] - H[j] @ given, b - B @ given])
            f = given.copy()
            f[j] += x[: len(j)]
            gap = H @ f + B.T @ x[len(j) :] + self.air
            new = may & ((on & (f > -1e-7 * (abs(f).max() + 1e-9))) | (~on & (gap < -1e-9 * max(abs(gap).max(), 1e-12))) | self.body.pull)
            if (new == on).all():
                break
            if new.tobytes() in seen:  # going in circles: change only the worst one
                bad = np.flatnonzero(new != on)
                k = bad[np.argmax(np.where(on[bad], -f[bad] / (abs(f).max() + 1e-9), -gap[bad] / (abs(gap).max() + 1e-12)))]
                new = on.copy()
                new[k] = ~new[k]
            seen.add(new.tobytes())
            on = new
        return f, gap, on

    def hold(self, loads: dict) -> np.ndarray:
        """Patch forces for one load, like Part.hold()."""
        body, W = self.body, {o: np.asarray(x, float) for o, x in loads.items()}
        for missing in [o for o in body.owners if o not in W]:
            W[missing] = -sum(W.values())
        b = np.concatenate([W[o] for o in body.owners])
        pairs = np.flatnonzero(self.rub).reshape(-1, 2)
        sticks, given = np.full(len(pairs), bool(self.pull)), np.zeros(self.n)
        for _ in range(40):
            may = ~self.rub
            may[pairs[sticks].ravel()] = True
            f, _, _ = self.balance(b, may, given)
            limit, side = RUB * np.maximum(f[self.under[pairs[:, 0]]], 0), f[pairs]
            size = np.linalg.norm(side, axis=1)
            over = sticks & (size > 1.02 * limit)
            wanted = np.where(~(sticks & ~over)[:, None], side * (limit / np.maximum(size, 1e-9))[:, None], 0)
            settled = np.abs(wanted - given[pairs]).max(initial=0) < 0.02 * max(limit.max(initial=0), 1)
            if not over.any() and settled:
                break
            sticks &= ~over
            given = np.zeros(self.n)
            given[pairs] = wanted
        return f


def hardest_falls(part, many: int, verdict: dict) -> dict:
    """The falls with the largest load, and the one that decided the verdict: that isn't always among them."""
    size = lambda moments: max(max(np.linalg.norm(x[:3]) + np.linalg.norm(x[3:]) / 30 for x in (np.asarray(y, float) for y in moment.values())) for moment in moments)
    events = events_on(part.loads, "fall")
    decided = [tuple(verdict["fall"]["event"].split(", "))] if "event" in verdict.get("fall", {}) else []
    return {event: events[event] for event in dict.fromkeys([*decided, *sorted(events, key=lambda e: -size(events[e]))[:many]])}


def compare(name: str, material: str, shape: Path, solved: Path | None, falls: int, verdict: dict) -> None:
    from frame_parts import ALL
    from stress_pictures import open_solved

    part, finer = ALL[name], open_solved(solved).finer if solved else ()
    plain, S.patches = S.patches, with_rubbing(ALL[name].holds)
    try:
        body = S.solve(name, shape, material, finer=finer)
    finally:
        S.patches = plain
    left = S.as_judged(body, part, material)
    body.gap = S.cKDTree(S.spread(body.P[body.tris[np.unique(np.concatenate([p.tris for p in body.patches]))]], 0.2)).query(body.P)[0]
    tries = {case: [(event, moments) for event, moments in (hardest_falls(part, falls, verdict) if case == "fall" else {"the selection": on_part(part.loads, case)}).items()] for case in CASES if CASES[case].normal}
    first = None
    for pull in PULLS:
        tight, worst, worst_at = Tight(body, pull), {}, {}
        for case, events in tries.items():
            for event, moments in events:
                forces = np.array([tight.hold(moment) for moment in moments])
                along, across = body.use(forces, left if CASES[case].often else 1.0)
                used = np.maximum(along, across)
                most, at = body.elsewhere(used)
                if case not in worst or most > worst[case][0]:
                    worst[case] = most, at, event
                worst_at[case] = np.maximum(worst_at.get(case, 0), used.max(0) * CASES[case].needs)
        print(f"{name}, {pull} N in each of {len(tight.screws)} screws: " + "; ".join(f"{case} {1 / max(most, 1e-3):.2f} at {np.round(at, 1).tolist()} ({event})" for case, (most, at, event) in worst.items()), flush=True)
        needed = np.where(body.away(), np.max(list(worst_at.values()), axis=0), 0)
        if first is None:
            first = needed
            continue
        # where is tight worse than loose, among the places that come near what they need?
        worse = np.where(needed > 0.5 * first.max(), needed / np.maximum(first, 1e-3), 0)
        k, most = int(worse.argmax()), int(np.where(worse > 1.02, needed, 0).argmax())
        print(f"   worse than loose by at most {worse[k]:.2f} times, at {body.P[k].round(1).tolist()}: needs {first[k]:.2f} of what it has when loose, {needed[k]:.2f} tight" if worse[k] > 1.02 else "   nowhere worse than loose, among the places that use half as much as the weakest one")
        if worse[k] > 1.02:
            print(f"   the weakest place that got worse: {body.P[most].round(1).tolist()}, {first[most]:.2f} loose, {needed[most]:.2f} tight. Weakest of all when loose: {first.max():.2f}", flush=True)
        if CASES["walk"].often:
            steady = body.use(tight.squeezed[None], left)
            most, at = body.elsewhere(np.maximum(*steady))
            print(f"   only the squeeze, with no load: {most:.0%} of the strength that lasts, at {np.round(at, 1).tolist()}", flush=True)


def main():
    from judge_frame import PARTS, saved, shape

    parser = argparse.ArgumentParser(description="What do tight screws change?")
    parser.add_argument("parts", nargs="+", metavar="part")
    parser.add_argument("--falls", type=int, default=HARDEST, help=f"how many of the hardest falls, {HARDEST} if not given")
    args = parser.parse_args()
    for name in args.parts:
        solved = HERE / "_out" / "solved" / f"{name}.pkl"
        compare(name, PARTS[name][0], shape(name), solved if solved.exists() else None, args.falls, saved(name))


if __name__ == "__main__":
    main()
