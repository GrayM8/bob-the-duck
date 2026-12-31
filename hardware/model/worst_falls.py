# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Which falls are the hardest for a part, and how does it do when he falls the same way to the other side?

    uv run judge_frame.py --same-loads --keep trunk_top_back     solves it first
    uv run worst_falls.py trunk_top_back                         every fall to both sides, a quarter of an hour or more
    uv run worst_falls.py trunk_top_back --first 40              only the 40 with the largest loads, a few minutes
    uv run worst_falls.py turn_link --case getup

loads.json has every fall only the way it happened. A leg part gets those of both legs, but a part in the middle of the body or in the
neck that isn't the same on both sides may do worse in the mirror image of a fall. The full load of the worst moment stands behind each
one, in N and N·m about the robot's zero point. Needs _out/one_by_one.json: `uv run measure_loads.py write` in training/ makes it.
"""

import argparse
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from frame_parts import ALL
from judge_frame import PARTS
from loads import CASES, LEGS, SECTIONS, on_part, one_by_one
from stress_pictures import open_solved

HERE = Path(__file__).parent


def mirrored(among: dict) -> dict:
    """The same falls to the other side, for the body, neck and head."""
    other = {"left": "right", "right": "left"}
    sections = dict(among["sections"])
    for key, joints in SECTIONS.items():
        if key in LEGS:
            continue
        names = [name for name, _ in joints]
        swapped = [names.index("_".join([other.get(first, first), *rest])) for first, *rest in (n.split("_") for n in names)]
        turn = lambda rows: (np.array(rows, float).reshape(len(rows), -1, 6)[:, swapped] * [1, -1, 1, -1, 1, -1]).reshape(len(rows), -1).tolist()
        sections[key] = {event: turn(rows) for event, rows in sections[key].items()}
    return among | {"sections": sections}


def size(load: dict) -> float:
    """Roughly how hard a load is: its forces, and its moments at a lever of 40 mm."""
    return sum(np.linalg.norm(w[:3]) + np.linalg.norm(w[3:]) / 40 for w in load.values())


def main():
    parser = argparse.ArgumentParser(description="The hardest falls for a part, to both sides")
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("--case", choices=("fall", "getup", "walk"), default="fall")
    parser.add_argument("--first", type=int, help="only this many, those with the largest loads")
    parser.add_argument("--show", type=int, default=10, help="how many it prints")
    args = parser.parse_args()
    part, body = ALL[args.part], open_solved(HERE / "_out" / "solved" / f"{args.part}.pkl")
    often = S.as_judged(body, part, PARTS[args.part][0])
    left = often if CASES[args.case].often else 1.0  # of its strength
    ways = {"as it was": one_by_one()}
    ways["mirrored"] = mirrored(ways["as it was"])
    events = [e for e in ways["as it was"]["sections"]["trunk"] if e.split()[0] == args.case]
    loads = {(e, way): on_part(part.loads, e, among) for way, among in ways.items() for e in events}
    if args.first:
        largest = sorted(events, key=lambda e: -max(map(size, loads[e, "as it was"])))[: args.first]
        loads = {k: v for k, v in loads.items() if k[0] in largest}

    found = []
    for (event, way), moments in loads.items():
        forces, on = [], None
        for load in moments:
            held = body.hold(load, on)
            on = held["on"]
            forces.append(held["f"])
        used = np.maximum(*body.use(np.array(forces), left))
        most, where = body.elsewhere(used)
        hardest = moments[int(np.where(body.away(), used, 0).max(1).argmax())]
        found.append((1 / max(most, 1e-3), event, way, where, hardest))
    needs = CASES[args.case].needs
    print(f"{args.part}, {args.case}, needs {needs}: {len(found) // 2} to both sides, {sum(m < needs for m, *_ in found)} too hard")
    for margin, event, way, where, load in sorted(found, key=lambda f: f[0])[: args.show]:
        print(f"{margin:5.2f}  {event}, {way}, at {np.round(where, 1).tolist()}")
        for name, w in load.items():
            print(f"       {name}: {np.round(np.asarray(w) / [1, 1, 1, 1000, 1000, 1000], 1).tolist()}")


if __name__ == "__main__":
    main()
