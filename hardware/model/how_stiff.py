# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""How much does a frame part give? Pushes and twists every place where something is screwed to it, and prints how stiff that is.

    uv run how_stiff.py right_shin_plate                       # as the scripts in body/frame drew it last
    uv run how_stiff.py right_shin_plate --shape mine.step --material ASA --temp 40

training/measure_loads.py assumes that a joint gives 1 rad for every 100 N·m of twist and 300 N·m sideways, with the servo's gears
and case, which nobody has measured. So a plate has to be a good deal stiffer than that. Two plates side by side, d mm apart,
resist sideways by pushing and pulling: together N/mm x d² / 2000 in N·m/rad. A stiffer robot also gets harder knocks.
The names are the ones in frame_parts.py. Takes a few minutes for each part.
"""

import argparse
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

import frame_parts as parts

PUSH, TWIST = 100.0, 1000.0  # N, N·mm


def moved(body: S.Part, name: str, load: dict, at: np.ndarray) -> np.ndarray:
    """How far this connection moves (mm) and turns (rad) as a whole, seen from a point."""
    spots = np.unique(np.concatenate([body.tris[p.tris].ravel() for p in body.patches if p.owner == name]))
    arm = body.P[spots] - at
    ways = np.concatenate([np.tile(np.eye(3), (len(arm), 1, 1)), np.stack([np.cross(e, arm) for e in np.eye(3)], -1)], -1)
    return np.linalg.lstsq(ways.reshape(-1, 6), (body.moves[spots] @ load["f"].astype(np.float32)).ravel(), rcond=None)[0]


def stiffness(body: S.Part, name: str, fixed: str) -> tuple[np.ndarray, np.ndarray]:
    """N/mm along x, y, z and N·m/rad about them, for one connection while another is held. The softer of both directions."""
    at = np.concatenate([body.P[body.tris[p.tris]].reshape(-1, 3) for p in body.patches if p.owner == name]).mean(0)
    found = np.full((2, 3), np.inf)
    for turn in (0, 1):
        for axis in range(3):
            for way in (1, -1):
                push = way * np.eye(3)[axis] * (TWIST if turn else PUSH)
                force, moment = (np.zeros(3), push) if turn else (push, np.cross(at, push))
                loads = {other: np.zeros(6) for other in body.owners if other != fixed} | {name: np.r_[force, moment]}
                load = body.hold(loads)
                gives = moved(body, name, load, at) - moved(body, fixed, load, at)
                amount = way * gives[3 * turn + axis]
                found[turn, axis] = min(found[turn, axis], TWIST / 1000 / amount if turn else PUSH / amount)
    return found[0], found[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=parts.ALL, metavar="PART")
    parser.add_argument("--shape", type=Path, help="brep, step, stl or obj, in robot coordinates")
    parser.add_argument("--material", default="PA-CF", choices=S.MATERIALS)
    parser.add_argument("--temp", type=float, help="degrees C, if not the part's usual one")
    args = parser.parse_args()
    shape = args.shape or Path(__file__).parents[1] / "body" / "frame" / "_out" / f"{args.part}.step"
    if not shape.exists():
        parser.error(f"there is no {shape}")
    body = S.solve(args.part, shape, args.material, args.temp)
    fixed = max(body.owners, key=lambda name: sum(p.area for p in body.patches if p.owner == name))
    print(f"\nHeld at: {fixed}\n{'':24}{'N/mm along x':>14}{'y':>8}{'z':>8}{'N·m/rad about x':>18}{'y':>8}{'z':>8}")
    for name in body.owners:
        if name != fixed:
            push, twist = stiffness(body, name, fixed)
            print(f"{name:24}{push[0]:14.0f}{push[1]:8.0f}{push[2]:8.0f}{twist[0]:18.0f}{twist[1]:8.0f}{twist[2]:8.0f}")


if __name__ == "__main__":
    main()
