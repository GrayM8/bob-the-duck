# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Does the bar behind the battery hold when a fall throws the battery against it?

    uv run ../body/frame/battery_cradle.py     draws the bar
    uv run battery_bar.py

In the hardest of 857 simulated falls the battery with its cradle is thrown backward with 226 N, and three quarters of that weight are
the battery's. The bar only leans on the ends of its slot, and the battery pushes through its foam, so evenly. The other rows are
guesses at how it might push unevenly. It needs 1.2 in this hardest one, and
1.5 in 99 of 100 falls, where it is 160 N and less.
"""

import argparse
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

SHAPE = Path(__file__).parent.parent / "body" / "frame" / "_out" / "battery_bar.step"
PUSH = 169  # N
BACK, FRONT, END = -136.6, -129.5, 31.7  # mm: the bar's back and front, and how far out it leans on the cradle
PLACES = [(y, z, high) for y in (-24, -12, 0, 12, 24) for z, high in ((15.2, 2.0), (26.2, 3.0))]  # on the two prongs


def main():
    parser = argparse.ArgumentParser(description="Does the battery bar hold?")
    parser.add_argument("--shape", type=Path, default=SHAPE)
    parser.add_argument("--push", type=float, default=PUSH, help="N")
    args = parser.parse_args()
    holds = {"cradle": [S.Dot((BACK + 0.4, side * END, z), (1, 0, 0), 2.2) for side in (1, -1) for z in (16.0, 26.5)]}
    for i, (y, z, high) in enumerate(PLACES):
        holds[f"battery {i}"] = [S.Contact((FRONT, y, z), (-1, 0, 0), (1, 5.5, high))]
    body = S.Part(args.shape, holds, "PA-CF", S.Print(up=(-1, 0, 0), walls=5, infill=1), size=1.6, fine=0.6, name="battery_bar")
    body.material = S.MATERIALS["PA-CF"].at(50)

    ways = {
        "evenly": lambda y, z: 1,
        "only on its middle": lambda y, z: abs(y) < 14,
        "more on the left": lambda y, z: 1 + y / 30,
        "more on the upper prong": lambda y, z: 1 + (z > 20),
    }
    for name, share in ways.items():
        parts = np.array([high * share(y, z) for y, z, high in PLACES], float)
        parts *= args.push / parts.sum()
        load = {f"battery {i}": [-f, 0, 0, 0, -z * f, y * f] for i, (f, (y, z, _)) in enumerate(zip(parts, PLACES))}
        most, where = body.elsewhere(np.maximum(*body.use(body.hold(load)["f"])))
        print(f"{name}: holds {1 / most:.2f} times {args.push:g} N, weakest at {np.round(where, 1).tolist()}")


if __name__ == "__main__":
    main()
