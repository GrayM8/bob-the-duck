# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""How much a flat panel, a ribbed one or a bent corner holds, by thickness, ribs and rounding. For choosing sizes before drawing a part.

    uv run plain_shapes.py panels                        # a 60 x 60 mm panel held at its rim, pushed on a spot 10 mm wide
    uv run plain_shapes.py panels --thick 2.5 --ribs 12 --material PA-CF
    uv run plain_shapes.py corners                       # an L on two screws, bent open and shut at the top
    uv run plain_shapes.py corners --round 3

The tables under "Wall, rib and corner sizes" in LOADS.md come from this. All solid prints. A few minutes in all.
"""

import argparse
import tempfile
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import gmsh
import numpy as np

SIDE, SPOT, RIB, DEEP = 60, 5.0, 2.4, 8  # mm: a panel's side, the pushed spot's radius, how wide and deep ribs are
LEG, WIDE, TALL, PUSHED = 40, 30, 40, 38  # mm: the L's foot, its width, its height and where it is pushed
SCREWS = [(33, 7.5), (33, 22.5)]
PANELS = [(2, 0), (3, 0), (4, 0), (5, 0), (2.4, 15), (3, 15), (3, 10)]  # thickness and rib spacing


def drawn(build, file: Path) -> Path:
    gmsh.initialize(interruptible=False)
    gmsh.option.setNumber("General.Terminal", 0)
    build(gmsh.model.occ)
    gmsh.model.occ.synchronize()
    gmsh.write(str(file))
    gmsh.finalize()
    return file


def solve(file: Path, holds: dict, material, up, size: float, fine: float, spots) -> S.Part:
    """strength.py's own calculation, with a fine mesh where it matters here as well."""
    usual = S.fine_spots
    S.fine_spots = lambda *words: [*usual(*words), *spots]
    try:
        return S.Part(file, holds, material, S.Print(up=up, infill=1), size, fine, name=file.stem, say=lambda *words, **more: None)
    finally:
        S.fine_spots = usual


def panel(thick: float, every: float, plastic: str, temp: float, folder: Path):
    half, deep = SIDE / 2, thick + (DEEP if every else 0)

    def build(occ):
        whole, ribs = [(3, occ.addBox(-half, -half, -thick, SIDE, SIDE, thick))], []
        for at in np.arange(-(half // every) * every, half, every) if every else ():
            if abs(at) < half - 1:
                ribs += [(3, occ.addBox(at - RIB / 2, -half, -deep, RIB, SIDE, DEEP + 0.2)), (3, occ.addBox(-half, at - RIB / 2, -deep, SIDE, RIB, DEEP + 0.2))]
        if ribs:
            occ.fuse(whole, ribs)

    rim = [S.Glue((side * half, 0, -deep / 2), (-side, 0, 0), (1, half + 1, deep / 2 + 0.1)) for side in (1, -1)]
    rim += [S.Glue((0, side * half, -deep / 2), (0, -side, 0), (half + 1, 1, deep / 2 + 0.1)) for side in (1, -1)]
    holds = {"floor": [S.Glue((0, 0, 0), (0, 0, -1), SPOT)], "rim": rim}
    part = solve(drawn(build, folder / "panel.brep"), holds, S.MATERIALS[plastic].at(temp), (0, 0, 1), 3.0, 1.2, [(np.zeros(3), 7, 1.2)])
    force = part.hold({"floor": [0, 0, -100, 0, 0, 0]})["f"]
    from_middle = np.hypot(part.P[:, 0], part.P[:, 1])
    used = np.maximum(*part.use(force))[0][from_middle < 25].max()
    gives = abs((part.moves @ force.astype(np.float32))[from_middle < 4][:, 2].mean())
    print(f"{thick:g} mm" + (f" with ribs {RIB} x {DEEP} every {every:g}" if every else "") + f": breaks at {100 / used:.0f} N, gives 1 mm at {100 / gives:.0f} N, {part.grams():.1f} g", flush=True)


def corner(thick: float, radius: float, plastic: str, temp: float, force: float, folder: Path):
    def build(occ):
        body, _ = occ.fuse([(3, occ.addBox(0, 0, 0, LEG, WIDE, thick))], [(3, occ.addBox(0, 0, 0, thick, WIDE, TALL))])
        occ.synchronize()
        if radius:
            inside = [edge for _, edge in gmsh.model.getEntities(1) if np.allclose(np.array(occ.getCenterOfMass(1, edge))[[0, 2]], thick, atol=0.01)]
            body = occ.fillet([body[0][1]], inside, [radius])
        occ.cut(body, [(3, occ.addCylinder(x, y, -1, 0, 0, thick + 2, 1.7)) for x, y in SCREWS])

    holds = {
        "ground": [*(S.Screw((x, y, 0), (0, 0, 1), 1.7, 2.75) for x, y in SCREWS), S.Contact((LEG / 2, WIDE / 2, 0), (0, 0, 1), (LEG / 2 + 1, WIDE / 2 + 1, 1))],
        "push": [S.Glue((0, WIDE / 2, PUSHED), (1, 0, 0), (1, WIDE / 2 + 0.1, 2.05))],
    }
    file = drawn(build, folder / "corner.brep")
    spots = [(np.array([thick + radius / 3, y, thick + radius / 3]), max(radius, 1.5), 0.8) for y in np.linspace(3, WIDE - 3, 5)]
    margins = []
    for up in ((0, 1, 0), (0, 0, 1)):
        part = solve(file, holds, S.MATERIALS[plastic].at(temp), up, 3.0, 1.1, spots)
        x, _, z = part.P.T
        near = (x < thick + max(radius, 4) + 8) & (x < 26) & (z > 0.01) & (z < 34)
        worst = 0
        for way in (force, -force):  # open and shut
            push = np.array([-way, 0, 0])
            held = part.hold({"push": np.r_[push, np.cross((0, WIDE / 2, PUSHED), push)]})["f"]
            worst = max(worst, np.maximum(*part.use(held))[0][near].max())
        margins.append(1 / worst)
    print(f"{thick:g} mm, {f'rounded by {radius:g} mm' if radius else 'sharp'}: takes {force * margins[0]:.1f} N at the top when its layers run round the corner, {force * margins[1]:.1f} N when they are stacked up the wall. {part.grams():.1f} g", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["panels", "corners"])
    parser.add_argument("--thick", type=float, nargs="+", metavar="MM", help="instead of the usual ones")
    parser.add_argument("--ribs", type=float, default=0, metavar="MM", help="panels: how far apart, with --thick")
    parser.add_argument("--round", type=float, nargs="+", default=[0, 2, 4], metavar="MM", help="corners: the radius inside")
    parser.add_argument("--material", default="ASA", choices=list(S.MATERIALS))
    parser.add_argument("--temp", type=float, default=40, help="degrees C")
    parser.add_argument("--force", type=float, default=40, help="N at the corner's top. What it can take hardly depends on this")
    args = parser.parse_args()
    print(f"{args.material} at {args.temp:g} degrees C, printed solid")
    with tempfile.TemporaryDirectory() as folder:
        if args.what == "panels":
            for thick, every in [(thick, args.ribs) for thick in args.thick] if args.thick else PANELS:
                panel(thick, every, args.material, args.temp, Path(folder))
        else:
            for thick in args.thick or [3]:
                for radius in args.round:
                    corner(thick, radius, args.material, args.temp, args.force, Path(folder))


if __name__ == "__main__":
    main()
