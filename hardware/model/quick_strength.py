# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Quick tries: which of these shapes of a part is stronger? Solves each only for the worst moments of a shape that is solved already.

    uv run quick_strength.py left_hip_bracket thicker.step rounder.step      compares them, a minute or two for each

First solve one shape in full: `strength.py PART --shape mine.step --keep` or `judge_frame.py --keep PART` leaves it in _out/solved.
--like takes another file. Here every screw and face pushes as hard as it did there, so the shapes should differ only a
little: small changes come out within a few percent of the full answer. It can miss a new weak place that another moment
finds first, so let strength.py judge the one you choose. Each shape stays in _out/quick for stress_pictures.py.
"""

import argparse
import pickle
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from loads import CASES
from stress_pictures import NORMAL, Places, open_solved, pushes, shares

HERE = Path(__file__).parent


@dataclass
class Moments:
    """The worst moments of a part that is solved."""

    cases: list[str]  # which case each one is from
    forces: np.ndarray  # moments x patches of the solved part
    where: list[tuple]  # those patches: connection, number, kind, place, direction


def worst_moments(body: S.Part, part, material: str) -> Moments:
    """The moments that are the hardest for some place that comes near its limit."""
    often, places, cases, forces = S.as_judged(body, part, material), Places(body), [], []
    for case in NORMAL:
        F = pushes(body, part, case)
        share = shares(body, F, case, often)
        share = share[:, places.near[places.t == 0]]
        near = share.max(0) > min(0.6, 0.9 * share.max())
        chosen = np.unique(share[:, near].argmax(0))
        print(f"{case}: {len(chosen)} of {len(F)} moments are the hardest somewhere, margin {CASES[case].needs / share.max():.2f}", flush=True)
        cases += [case] * len(chosen)
        forces += list(F[chosen])
    return Moments(cases, np.array(forces), [(p.owner, p.feature, p.kind, p.at, p.push) for p in body.patches])


class Quick(S.Part):
    """A part solved for whole moments instead of a push on every patch."""

    def __init__(self, moments: Moments, *args, **kwargs):
        self.moments = moments
        super().__init__(*args, **kwargs)

    def mix(self, patches) -> np.ndarray:
        """The same forces on this shape: each goes to the patch of the same screw or face that lies nearest."""
        found = np.zeros((len(self.moments.forces), len(patches)))
        for (owner, feature, kind, at, push), force in zip(self.moments.where, self.moments.forces.T):
            same = [i for i, p in enumerate(patches) if (p.owner, p.feature, p.kind) == (owner, feature, kind)]
            assert same, f"this shape doesn't touch {owner} {feature + 1} any more"
            found[:, min(same, key=lambda i: np.linalg.norm(patches[i].at - at) + 50 * np.linalg.norm(patches[i].push - push))] += force
        return found


def main():
    from frame_parts import ALL
    from judge_frame import PARTS

    parser = argparse.ArgumentParser(description="Compares shapes of a printed part in the worst moments only.")
    parser.add_argument("part", help="its name in frame_parts.py")
    parser.add_argument("shapes", nargs="+", type=Path, help="step files")
    parser.add_argument("--like", type=Path, help="the solved part whose forces count, _out/solved/PART.pkl if not given")
    parser.add_argument("--material", help="the plastic, the one from judge_frame.py if not given")
    a = parser.parse_args()
    part, material = ALL[a.part], a.material or PARTS.get(a.part, ("ASA",))[0]
    moments = worst_moments(open_solved(a.like or HERE / "_out" / "solved" / f"{a.part}.pkl"), part, material)
    kept, table = HERE / "_out" / "quick", []
    kept.mkdir(parents=True, exist_ok=True)
    for shape in a.shapes:
        start, seen = time.time(), {}

        def used(body: S.Part) -> np.ndarray:
            often = S.as_judged(body, part, material)
            seen.update({case: shares(body, pushes(body, part, case), case, often).max(0) for case in NORMAL})
            return np.max(list(seen.values()), axis=0)

        body = S.refine(lambda finer: S.solve(a.part, shape, material, finer=finer, make=partial(Quick, moments)), used)
        used(body)
        (kept / f"{shape.stem}.pkl").write_bytes(pickle.dumps(body))
        places, margins = Places(body), []
        print(f"\n{shape.stem}: {body.grams():.1f} g, {time.time() - start:.0f} s")
        for case in NORMAL:
            share = places.of(seen[case])
            weak = [f"{CASES[case].needs / share[k]:.2f} at {places.at[k].round(1).tolist()}" for k in places.weakest(share, 4)]
            print(f"  {case:6} needs {CASES[case].needs}: {', '.join(weak)}", flush=True)
            margins.append(CASES[case].needs / share.max())
        table.append(f"{shape.stem:24}{body.grams():7.1f}" + "".join(f"{m:8.2f}" for m in margins))
    print(f"\n{'shape':24}{'grams':>7}" + "".join(f"{case:>8}" for case in NORMAL))
    print(f"{'needed':31}" + "".join(f"{CASES[case].needs:8.2f}" for case in NORMAL))
    print("\n".join(table))


if __name__ == "__main__":
    import quick_strength  # by name, so that stress_pictures.py can open what this saves

    quick_strength.main()
