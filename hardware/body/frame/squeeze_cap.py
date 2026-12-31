# /// script
# requires-python = "==3.12.*"
# dependencies = ["ngsolve==6.2.2604", "gmsh", "numpy", "shapely"]
# ///
"""How hard a round hollow cap of soft plastic pushes back when the floor squeezes it flat.

    uv run squeeze_cap.py                          the cap that was tried for the antennas' hubs
    uv run squeeze_cap.py --walls 10.3,1.2,0.5 5.5,1.2,0.5 --young 40 --to 5.5

It was meant to spare the neck in a fall onto an antenna's hub. training/soft_hub.py shows that it doesn't, so the hubs stay
as they are. Kept because it works for any such cap: thin walls with a knee push back with nearly the same force for several mm.

A cross-section turned round the middle: a flat top, and round walls under it. Each wall is its middle radius, its thickness and how
far its knee stands out, in mm. The walls stand on something stiff, and the floor is hard and without friction. Walls that meet
each other don't feel it here, so don't believe the last millimeter. Printed TPU can be half or twice as hard as --young says.
"""

import argparse
import math

from netgen.occ import Axes, OCCGeometry, WorkPlane, X, Z
from ngsolve import *
from squeeze_sole import NU, squeeze

HARD = 20  # times --young: the floor's stiffness per mm2


def outline(points):
    path = WorkPlane(Axes((0, 0, 0), n=Z, h=X)).MoveTo(*points[0])
    for point in points[1:]:
        path = path.LineTo(*point)
    return path.Close().Face()


def cap(radius, height, top, walls, size):
    under = height - top
    face = outline([(0, under), (radius, under), (radius, height), (0, height)])
    for r, thick, knee in walls:
        a, b = r - thick / 2, r + thick / 2
        face += outline([(a, 0), (b, 0), (b + knee, under / 2), (b, under + 0.01), (a, under + 0.01), (a + knee, under / 2)])
    face.edges.name = "free"
    for edge in face.edges:
        if abs(edge.center.y) < 1e-6:
            edge.name = "foot"
    return Mesh(OCCGeometry(face, dim=2).GenerateMesh(maxh=size))


def main():
    parser = argparse.ArgumentParser(description="How hard a round hollow cap pushes back")
    parser.add_argument("--radius", type=float, default=11.0)
    parser.add_argument("--height", type=float, default=9.4)
    parser.add_argument("--top", type=float, default=1.6, help="mm, how thick its top is")
    parser.add_argument("--walls", nargs="+", default=["10.4,0.95,0.5", "5.5,0.95,0.5"], help="RADIUS,THICKNESS,KNEE")
    parser.add_argument("--young", type=float, default=40.0, help="MPa. 40 is a TPU of 95A, 12 one of 85A")
    parser.add_argument("--size", type=float, default=0.35, help="mm, of the mesh")
    parser.add_argument("--to", type=float, default=5.5, help="mm")
    args = parser.parse_args()
    walls = [tuple(float(x) for x in wall.split(",")) for wall in args.walls]
    mesh = cap(args.radius, args.height, args.top, walls, args.size)
    mu, lam = args.young / 2 / (1 + NU), args.young * NU / (1 + NU) / (1 - 2 * NU)
    space = VectorH1(mesh, order=2, dirichlet="foot")
    u, gf, depth = space.TrialFunction(), GridFunction(space), Parameter(0.0)
    grad = Id(2) + Grad(u)
    hoop = 1 + u[0] / x  # how much longer the way round gets
    j = Det(grad) * hoop
    bent = mu / 2 * (Trace(grad.trans * grad) + hoop**2 - 3) - mu * log(j) + lam / 2 * log(j) ** 2
    room = lambda w: args.height - depth - (y + w[1])  # noqa: E731  to the floor
    a = BilinearForm(space, symmetric=True)
    a += Variation(2 * math.pi * x * bent * dx)
    for left in (room(u), y + u[1]):  # the floor, and what the walls stand on
        a += Variation(IfPos(-left, 2 * math.pi * x * HARD * args.young * left**2, 0) * ds("free"))
    push = lambda: Integrate(IfPos(-room(gf), -4 * math.pi * x * HARD * args.young * room(gf), 0) * ds("free"), mesh)  # noqa: E731
    print(f"{args.young:g} MPa, {args.height:g} mm tall, walls {walls}, {2 * math.pi * Integrate(x * 1.0 * dx, mesh):.0f} mm3", flush=True)
    with TaskManager():
        squeeze(a, gf, space.FreeDofs(), depth, push, "sparsecholesky", 2e-3, args.to, 0.02)


if __name__ == "__main__":
    main()
