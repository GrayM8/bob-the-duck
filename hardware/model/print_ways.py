# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Which way up makes a printed part strongest? The same stresses, with the layers laid another way.

    uv run print_ways.py left_hip_bracket                       straight and slanted ways, the best first
    uv run print_ways.py turn_link --up 0,0,1                   only this one, beside the way it is calculated for now
    uv run print_ways.py turn_link --only -60,-40,-30,30,180,210     only what lies in this box: x from, to, y from, to, z from, to

The part has to be solved already: `strength.py PART --shape mine.step --keep` or `judge_frame.py --keep PART` leaves it in _out/solved.
--solved takes another file. It takes a minute or two, because nothing is solved again: carbon nylon gives a little less along
its layers than across them, and that is left out. So let strength.py judge the way you choose. overhangs.py says how well it prints.
"""

import argparse
from itertools import product
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from loads import CASES
from stress_pictures import NORMAL, Places, open_solved, pushes, shares

HERE = Path(__file__).parent


def turned(stress: np.ndarray, before, after) -> np.ndarray:
    """Stresses (corners, six parts, patches) in the axes of layers that stack along `after` instead of `before`."""
    turn = S.layer_axes(after) @ S.layer_axes(before).T
    places = (0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1)
    table = np.zeros((6, 6))
    for k, (a, b) in enumerate(places):
        one = np.zeros((3, 3))
        one[a, b] = one[b, a] = 1
        there = turn @ one @ turn.T
        table[:, k] = [there[p] for p in places]
    return np.einsum("ab,pbk->pak", table.astype(np.float32), stress)


def all_ways() -> list[tuple]:
    """Straight and slanted by 45 degrees. Upside down makes no difference to the strength."""
    found = []
    for way in product((-1, 0, 1), repeat=3):
        if any(way) and tuple(-x for x in way) not in found:
            found.append(way)
    return sorted(found, key=lambda way: sum(map(abs, way)))


def main():
    from frame_parts import ALL
    from judge_frame import PARTS

    numbers = lambda text: tuple(float(x) for x in text.split(","))
    parser = argparse.ArgumentParser(description="Which way up makes a printed part strongest?")
    parser.add_argument("part", help="its name in frame_parts.py")
    parser.add_argument("--up", type=numbers, action="append", help="only this way. Can be given several times")
    parser.add_argument("--only", type=numbers, help="only what lies in this box: x from, x to, y from, y to, z from, z to")
    parser.add_argument("--solved", type=Path, help="the solved part, _out/solved/PART.pkl if not given")
    parser.add_argument("--material", help="the plastic, the one from judge_frame.py if not given")
    a = parser.parse_args()
    part, body = ALL[a.part], open_solved(a.solved or HERE / "_out" / "solved" / f"{a.part}.pkl")
    often = S.as_judged(body, part, a.material or PARTS.get(a.part, ("ASA",))[0])
    places, F = Places(body), {case: pushes(body, part, case) for case in NORMAL}
    counts = np.ones(len(places.at), bool)
    if a.only:
        low, high = np.reshape(a.only, (3, 2)).T
        counts = ((places.at >= low) & (places.at <= high)).all(1)
        assert counts.any(), "nothing of the part lies in that box"
    now, stress, rows = tuple(np.round(body.how.up, 3).tolist()), body.S, []
    for way in [now, *(a.up or all_ways())]:
        body.S = turned(stress, now, way)
        found = {}
        for case in NORMAL:
            share = np.where(counts, places.of(shares(body, F[case], case, often).max(0)), 0)
            found[case] = CASES[case].needs / share.max(), places.at[share.argmax()].round(1).tolist()
        worst = min(NORMAL, key=lambda case: found[case][0] / CASES[case].needs)
        rows.append((found[worst][0] / CASES[worst].needs, way, found, worst))
    print(f"{'up on the printer':24}" + "".join(f"{case:>8}" for case in NORMAL) + "   weakest place")
    print(f"{'needed':24}" + "".join(f"{CASES[case].needs:8.2f}" for case in NORMAL))
    for k, (_, way, found, worst) in enumerate(rows[:1] + sorted(rows[1:], key=lambda row: -row[0])):
        print(f"{str(way) + ('' if k else ', now'):24}" + "".join(f"{found[case][0]:8.2f}" for case in NORMAL) + f"   {worst} at {found[worst][1]}")


if __name__ == "__main__":
    main()
