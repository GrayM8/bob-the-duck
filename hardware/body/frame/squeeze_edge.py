# /// script
# requires-python = "==3.12.*"
# dependencies = ["ngsolve==6.2.2604", "gmsh", "numpy", "shapely"]
# ///
"""How hard the soft strip on the rear belly's back edge pushes back when he falls on one of its corners, by calculation.

    uv run --project ../../model ../../model/cover_shapes.py _out/covers   # first: writes pan_edge.step
    uv run squeeze_edge.py                      # the floor comes 21 degrees from his left, as in many of the hardest falls
    uv run squeeze_edge.py --side 16 --up 31    # and from below, by 31 degrees
    uv run squeeze_edge.py --mpa 12             # in TPU 85A

Rubber-like plastic (neo-Hooke, 35 MPa, a TPU of 95A, nobody has measured ours), glued to a belly that doesn't give, on a hard
floor without friction. Its pockets' walls can't touch each other here, so far beyond 4 mm the real strip is harder.
training/soft_back.py takes these numbers and says what they are worth in a fall.
"""

import argparse
import math
from pathlib import Path

import numpy as np
from ngsolve import BilinearForm, GridFunction, IfPos, Integrate, Parameter, SetNumThreads, TaskManager, Variation, VectorH1, ds, dx, x, y, z

from squeeze_sole import E, energy, load, squeeze

SLOPE, BACK = -145.05, -147.3  # where the belly ends behind, as in soft_edge() in ../design/design.py: x + z on its slope, and x above that


def on_the_belly(corners) -> bool:
    return (corners[:, 0] + corners[:, 2] > SLOPE - 0.02).all() or (abs(corners[:, 0] - BACK) < 1e-3).all()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--step", type=Path, default=Path(__file__).parent / "_out" / "covers" / "pan_edge.step")
    parser.add_argument("--side", type=float, default=21, help="degrees the floor comes from his left. 0 is straight from behind")
    parser.add_argument("--up", type=float, default=0, help="degrees it comes from below")
    parser.add_argument("--mpa", type=float, default=35, help="how stiff the plastic is")
    parser.add_argument("--most", type=float, default=4.5, help="mm")
    parser.add_argument("--size", type=float, default=2.2, help="mm, how fine")
    parser.add_argument("--beyond", type=float, default=14, help="mm, only this far to the left of his middle and more. Take -5 for less than 15 degrees")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    SetNumThreads(args.threads)
    side, up = math.radians(args.side), math.radians(args.up)
    way = np.array([math.cos(up) * math.cos(side), -math.cos(up) * math.sin(side), math.sin(up)])  # in which the floor pushes
    mesh, points = load(args.step, args.size, on_the_belly, args.beyond)
    first = float((points @ way).min())
    space = VectorH1(mesh, order=2, dirichlet="top")
    u, gf, depth = space.TrialFunction(), GridFunction(space), Parameter(0.0)
    over = lambda w: sum(float(n) * (c + w[i]) for i, (n, c) in enumerate(zip(way, (x, y, z), strict=True))) - first - depth  # noqa: E731  over the floor
    a = BilinearForm(space, symmetric=True)
    a += Variation(args.mpa / E * energy(u, 3) * dx)
    a += Variation(IfPos(-over(u), args.mpa * over(u) ** 2, 0) * ds("free"))
    push = lambda: Integrate(IfPos(-over(gf), -2 * args.mpa * over(gf), 0) * ds("free"), mesh)  # noqa: E731
    print(f"The floor comes {args.side:g} degrees from his left and {args.up:g} from below, {args.mpa:g} MPa, {mesh.ne} tetrahedra", flush=True)
    with TaskManager():
        squeeze(a, gf, space.FreeDofs(), depth, push, "sparsecholesky", 2e-3, args.most, 0.03)
