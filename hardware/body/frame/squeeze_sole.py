# /// script
# requires-python = "==3.12.*"
# dependencies = ["ngsolve==6.2.2604", "gmsh", "numpy", "shapely"]
# ///
"""How hard the soft sole pushes back, by calculation. The numbers are in training/sole.py, for judging the walk on it.

    uv run --project ../../model feet.py     # first: writes _out/left_sole.step
    uv run squeeze_sole.py whole             # squeezed flat against the floor, to 5 mm. Half an hour or more
    uv run squeeze_sole.py whole --tilt 8    # with the foot tilted 8 degrees to the side
    uv run squeeze_sole.py whole --pitch 8   # tilted 8 degrees along the foot, onto its toe. -8: onto its heel
    uv run squeeze_sole.py whole --gone 0.8  # with so many mm worn off its bottom, which is 1.6 thick
    uv run squeeze_sole.py push              # how stiff it is against small pushes: down, to the side, along the foot
    uv run squeeze_sole.py ribs              # what happens once its ribs lie on each other, on a cross-section

Rubber-like plastic (neo-Hooke, 12 MPa, a TPU of 85A), held by the foot plate, on a hard floor without friction.
Only "ribs" knows that parts of the sole can touch each other: its hollows are filled with something 10,000 times
softer that can't be squeezed to nothing. Compare its shape past 3.5 mm, not its newtons: it is 66 mm of a flat strip.

Thin ribs can only buckle in a fine mesh. A coarse one made sole v2 look almost twice as hard as it is. So after a
change, run it again with a smaller --size and see whether the numbers stay.
"""

import argparse
import math
import time
from pathlib import Path

import numpy as np
from ngsolve import *

STEP = Path(__file__).parent / "_out" / "left_sole.step"
E, NU = 12.0, 0.45  # MPa, and how much it bulges to the sides
MU, LAM = E / 2 / (1 + NU), E * NU / (1 + NU) / (1 - 2 * NU)
# The cross-section, as in feet.py: half the width at each depth, the bottom, and for each rib its y, how far its knee
# stands to the side and how thick it is. Then how thick the outer walls are, measured level.
OUTSIDE, HEIGHT, BOTTOM = [(0, 20.3), (5.0, 14.0), (7.3, 10.6), (8.0, 8.0)], 8.0, 1.6
STRIPS = 13  # as many as the simulated sole has springs in a row (training/sole.py), each 7.2 mm of the foot long
LONG = 86.0 / (STRIPS - 1)  # mm
SECTIONS = {
    "v1.1": ([(0, 2.8, 0.8), (-6, -2.8, 0.8), (6, 2.8, 0.8)], 1.35),
    "v2": ([(0, 2.8, 0.45), (-7, -0.56, 0.5), (7, 0.56, 0.5)], 1.0),
    "v2.1": ([(0, 2.8, 0.45), (-7, -1.3, 0.8), (7, 1.3, 0.8)], 1.0),
}


def energy(u, size):
    """What it takes to bend and squeeze the plastic."""
    f = Id(size) + Grad(u)
    j = Det(f)
    return MU / 2 * (Trace(f.trans * f) - size) - MU * log(j) + LAM / 2 * log(j) ** 2


def settle(a, gf, free, solver, close, tries=40):
    """Newton's method: moves everything until nothing pulls any more. False if it can't."""
    r, w, old = (gf.vec.CreateVector() for _ in range(3))
    for _ in range(tries):
        a.Apply(gf.vec, r)
        a.AssembleLinearization(gf.vec)
        try:
            w.data = a.mat.Inverse(free, inverse=solver) * r
        except Exception:  # the matrix can't be solved: too big a step
            return False
        left, before, share = abs(InnerProduct(w, r)), a.Energy(gf.vec), 1.0
        if left != left:
            return False
        old.data = gf.vec
        while share > 1e-3:
            gf.vec.data = old - share * w
            now = a.Energy(gf.vec)
            if now == now and now <= before + 1e-10 * abs(before) + 1e-12:
                break
            share /= 2
        if left < close * max(abs(before), 0.5) and share == 1.0:
            return True
    return False


def squeeze(a, gf, free, depth, push, solver, close, most, least, along=tuple):
    """Deeper and deeper, in smaller steps where it gets hard. along() gives more numbers to print."""
    keep, mm, step, began = gf.vec.CreateVector(), 0.0, 0.25, time.time()
    while mm < most - 0.01 and step > least:
        keep.data = gf.vec
        depth.Set(mm + step)
        if settle(a, gf, free, solver, close):
            mm += step
            print(f"  {mm:4.2f} mm {push():6.1f} N   {time.time() - began:.0f} s", *(f"{f:.2f}" for f in along()), flush=True)
            step = min(step * 1.5, 0.25)
        else:
            gf.vec.data = keep
            step /= 2


def load(step, size, held=None, beyond=None, gone=0.0):
    """The sole from its STEP file, cut into tetrahedra this many mm long at most. Its top and its floor side have names.

    With a size of 2.3 the thin ribs can't buckle, and the sole comes out up to 1.6 times as hard.

    For another part, held says of a triangle's corners whether something holds it there, and that is its "top" then.
    beyond: only the part to the left of this y, in mm. gone: how many mm are worn off from below."""
    import gmsh
    from netgen.meshing import Element2D, Element3D, FaceDescriptor, MeshPoint, Pnt
    from netgen.meshing import Mesh as Empty

    gmsh.initialize()
    for name, value in {"General.Terminal": 0, "Mesh.MeshSizeMax": size, "Mesh.MeshSizeMin": 0.35, "Mesh.MeshSizeFromCurvature": 10}.items():
        gmsh.option.setNumber(name, value)
    gmsh.model.occ.importShapes(str(step))
    if beyond is not None:
        solids = gmsh.model.occ.getEntities(3)
        gmsh.model.occ.intersect(solids, [(3, gmsh.model.occ.addBox(-500, beyond, -500, 1000, 1000, 1000))])
    if gone:
        gmsh.model.occ.synchronize()
        low = gmsh.model.getBoundingBox(-1, -1)[2]
        gmsh.model.occ.cut(gmsh.model.occ.getEntities(3), [(3, gmsh.model.occ.addBox(-500, -500, low - 10, 1000, 1000, 10 + gone))])
    gmsh.model.occ.synchronize()
    gmsh.model.mesh.generate(3)
    tags, points, _ = gmsh.model.mesh.getNodes()
    points, place = np.array(points).reshape(-1, 3), {int(tag): i for i, tag in enumerate(tags)}
    solid, skin = (
        np.array([place[int(tag)] for tag in gmsh.model.mesh.getElementsByType(kind)[1]]).reshape(-1, corners)
        for kind, corners in ((4, 4), (2, 3))
    )
    gmsh.finalize()
    mesh = Empty()
    mesh.dim = 3
    used = np.unique(solid)
    ids = dict(zip(used, [mesh.Add(MeshPoint(Pnt(*points[i]))) for i in used], strict=True))
    names = ["free", "top", "floor"]
    faces = [mesh.Add(FaceDescriptor(surfnr=i + 1, domin=1, bc=i + 1)) for i in range(3)]
    for i, name in enumerate(names):
        mesh.SetBCName(i, name)
    low, high = points[used][:, 2].min(), points[used][:, 2].max()
    for corners in skin:
        z = points[corners][:, 2]
        kind = int(held(points[corners])) if held else 1 if (abs(z - high) < 1e-3).all() else 2 if (abs(z - low) < 1e-3).all() else 0
        mesh.Add(Element2D(faces[kind], [ids[i] for i in corners]))
    for a, b, c, d in solid:
        inside_out = np.dot(np.cross(points[b] - points[a], points[c] - points[a]), points[d] - points[a]) > 0
        mesh.Add(Element3D(1, [ids[i] for i in ((a, c, b, d) if inside_out else (a, b, c, d))]))
    return Mesh(mesh), points[used]


def whole(tilt, pitch, step, size, most, gone=0.0):
    mesh, points = load(step, size, gone=gone)
    top = points[:, 2].max()
    lean, nod = math.radians(tilt), math.radians(pitch)
    up = np.array([-math.sin(nod) * math.cos(lean), math.sin(lean), math.cos(nod) * math.cos(lean)])
    lowest, middle = float((points @ up).min()), (points[:, 0].min() + points[:, 0].max()) / 2
    space = VectorH1(mesh, order=2, dirichlet="top")
    u, gf, depth = space.TrialFunction(), GridFunction(space), Parameter(0.0)
    height = lambda w: (x + w[0]) * up[0] + (y + w[1]) * up[1] + (z + w[2]) * up[2] - lowest - depth  # noqa: E731  over the floor
    a = BilinearForm(space, symmetric=True)
    a += Variation(energy(u, 3) * dx)
    a += Variation(IfPos(-height(u), E * height(u) ** 2, 0) * ds("free|floor"))
    a += Variation(IfPos(z + u[2] - top, E * (z + u[2] - top) ** 2, 0) * ds("free"))  # short ribs meet the plate
    floor = IfPos(-height(gf), -2 * E * height(gf), 0)
    push = lambda: Integrate(floor * ds("free|floor"), mesh)  # noqa: E731
    ends = [-1e3, *(middle + LONG * (i - STRIPS / 2) for i in range(1, STRIPS)), 1e3]
    each = [IfPos(x - a, IfPos(b - x, floor, 0), 0) for a, b in zip(ends[:-1], ends[1:], strict=True)]
    along = lambda: [Integrate(one * ds("free|floor", bonus_intorder=6), mesh) for one in each]  # noqa: E731
    print(f"The whole sole, tilted {tilt:g} degrees to the side and {pitch:g} along the foot, {mesh.ne} tetrahedra, "
          f"{np.round(np.ptp(points, 0), 1)} mm. After the seconds: N on each strip, from the heel to the toe", flush=True)
    with TaskManager():
        squeeze(a, gf, space.FreeDofs(), depth, push, "sparsecholesky", 2e-3, most, 0.03, along)


def push(step, size):
    mesh, _ = load(step, size)
    space = VectorH1(mesh, order=2, dirichlet="top|floor")
    u, v = space.TnT()
    bent = lambda w: Sym(Grad(w))  # noqa: E731
    a = BilinearForm(space, symmetric=True)
    a += (2 * MU * InnerProduct(bent(u), bent(v)) + LAM * Trace(bent(u)) * Trace(bent(v))) * dx
    with TaskManager():
        a.Assemble()
        inverse = a.mat.Inverse(space.FreeDofs(), inverse="sparsecholesky")
        for name, way in (("down", (0, 0, 1)), ("to the side", (0, 1, 0)), ("along the foot", (1, 0, 0))):
            gf = GridFunction(space)
            gf.Set(CF(way), definedon=mesh.Boundaries("floor"))
            r = gf.vec.CreateVector()
            r.data = -a.mat * gf.vec
            gf.vec.data += inverse * r
            r.data = a.mat * gf.vec
            print(f"  {name}: {InnerProduct(gf.vec, r):.0f} N/mm", flush=True)


def ribs(version, tilt, size=0.5, air=1e-4):
    import shapely
    from netgen.occ import Axes, Glue, OCCGeometry, WorkPlane, X, Z
    from shapely.geometry import LineString, Point, Polygon

    knees, wall = SECTIONS[version]
    outline = Polygon([(-w, -d) for d, w in OUTSIDE] + [(w, -d) for d, w in reversed(OUTSIDE)])
    deep = HEIGHT - BOTTOM
    level = [d for d, _ in OUTSIDE if d < deep] + [deep]
    half = [np.interp(d, *zip(*OUTSIDE, strict=True)) - wall for d in level]
    hollow = Polygon([(-w, -d) for d, w in zip(level, half, strict=True)] + [(w, -d) for d, w in zip(level[::-1], half[::-1], strict=True)])
    for where, aside, thick in knees:
        rib = LineString([(where, 0.5), (where, 0), (where + aside, -deep / 2), (where, -deep), (where, -deep - 0.5)])
        hollow = hollow.difference(rib.buffer(thick / 2, cap_style=2, join_style=1))
    holes = [shapely.set_precision(part.simplify(0.03), 0.001) for part in hollow.geoms if part.area > 0.3]
    plastic = outline
    for hole in holes:
        plastic = plastic.difference(hole)

    def face(shape, name):
        def ring(line):
            points = list(line.coords)[:-1] if line.is_ccw else list(line.coords)[:0:-1]
            path = WorkPlane(Axes((0, 0, 0), n=Z, h=X)).MoveTo(*points[0])
            for point in points[1:]:
                path = path.LineTo(*point)
            return path.Close().Face()

        made = ring(shape.exterior)
        for inner in shape.interiors:
            made = made - ring(inner)
        made.faces.name = name
        return made

    pieces = list(plastic.geoms) if plastic.geom_type == "MultiPolygon" else [plastic]
    both = Glue([face(p, "plastic") for p in pieces] + [face(h, "air") for h in holes])
    for edge in both.edges:
        at = Point(edge.center.x, edge.center.y)
        edge.name = "top" if abs(at.y) < 0.06 else "free" if outline.exterior.distance(at) < 0.03 else "inside"
    mesh = Mesh(OCCGeometry(both, dim=2).GenerateMesh(maxh=size))
    lean = math.radians(tilt)
    si, co = math.sin(lean), math.cos(lean)
    lowest = min(x * si + y * co for x, y in outline.exterior.coords)
    space = VectorH1(mesh, order=2, dirichlet="top")
    u, gf, depth = space.TrialFunction(), GridFunction(space), Parameter(0.0)
    height = lambda w: (x + w[0]) * si + (y + w[1]) * co - lowest - depth  # noqa: E731
    bends = u.Operator("hesse")
    a = BilinearForm(space, symmetric=True)
    a += Variation(mesh.MaterialCF({"plastic": 1, "air": air}) * energy(u, 2) * dx)
    a += Variation(mesh.MaterialCF({"plastic": 0, "air": air * LAM / 2}) * InnerProduct(bends, bends) * dx)  # keeps it from folding
    a += Variation(IfPos(-height(u), 30 * E * height(u) ** 2, 0) * ds("free"))
    push = lambda: 66 * Integrate(IfPos(-height(gf), -60 * E * height(gf), 0) * ds("free"), mesh)  # noqa: E731
    print(f"66 mm of sole {version}'s cross-section, tilted {tilt:g} degrees, {mesh.ne} triangles, {plastic.area:.1f} mm2 of plastic", flush=True)
    squeeze(a, gf, space.FreeDofs(), depth, push, "umfpack", 1e-5, 5.6, 0.004)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["whole", "push", "ribs"])
    parser.add_argument("--tilt", type=float, default=0, help="degrees to the side")
    parser.add_argument("--pitch", type=float, default=0, help="degrees along the foot, only for whole. More than 0: onto the toe")
    parser.add_argument("--gone", type=float, default=0, help="mm worn off from below, only for whole")
    parser.add_argument("--most", type=float, default=5.0, help="mm, how deep, only for whole")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--size", type=float, help="mm, how fine: 1.3 for the whole sole, 0.5 for its cross-section. Halve it to see whether the numbers hold")
    parser.add_argument("--step", type=Path, default=STEP, help="the whole sole's file")
    parser.add_argument("--sole", choices=list(SECTIONS), default="v2.1", help="only for ribs, whole and push take the STEP file")
    args = parser.parse_args()
    SetNumThreads(args.threads)
    if args.what == "whole":
        whole(args.tilt, args.pitch, args.step, args.size or 1.3, args.most, args.gone)
    elif args.what == "push":
        push(args.step, args.size or 1.3)
    else:
        ribs(args.sole, args.tilt, args.size or 0.5)
