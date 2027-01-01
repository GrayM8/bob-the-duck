# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0", "pytest==9.2.0",
# ]
# ///
"""Can strength.py be trusted? Textbook parts, a second solver, a published test and a deliberately weak part.

    uv run test_strength.py              everything, a few minutes
    uv run test_strength.py -k weak      only the tests with "weak" in their name
"""
import sys
from dataclasses import replace
from types import SimpleNamespace
import strength as S   # first: it limits how many threads the others use
import frame_parts
import numpy as np
import pytest
gmsh = pytest.importorskip("gmsh")   # the model's own tests run without the solver

SAME = S.Material("test", 50, 50, 1e9, 2000, 2000, (1, 1, 1), 1, nu=.35, squash=1.0)   # as strong across the layers as along them


def solid(build, path):
    """A brep file of what build(occ) draws."""
    gmsh.initialize(interruptible=False); gmsh.option.setNumber("General.Terminal", 0); build(gmsh.model.occ)
    gmsh.model.occ.synchronize(); gmsh.write(str(path)); gmsh.finalize(); return path


def test_beam(tmp_path):
    """60 x 10 x 5 mm, held at one end, 10 N at the other: how far it bends and the stress halfway."""
    L, b, h, F = 60, 10, 5, 10
    path = solid(lambda o: o.addBox(0, 0, 0, L, b, h), tmp_path / "beam.brep")
    p = S.Part(path, {"wall": [S.Glue((0, 5, 2.5), (1, 0, 0), 50)], "tip": [S.Glue((L, 5, 2.5), (-1, 0, 0), 50)]}, SAME, S.Print(infill=1), size=2, blur=.15, depth=0)
    r = p.hold({"tip": [0, 0, F, b / 2 * F, -L * F, 0]}); U, I = r["move"], b * h ** 3 / 12; c = np.array([L, 5, 2.5])
    bend = (U[1][:3] + np.cross(U[1][3:], c) - U[0][:3] - np.cross(U[0][3:], c))[2]
    assert bend == pytest.approx(F * L ** 3 / 3 / SAME.E / I + 1.2 * F * L / (SAME.E / 2.7) / b / h, rel=.04)
    x = p.P; mid = (abs(x[:, 0] - 30) < 2) & (x[:, 2] > h - 1e-6); stress = p.use(r["f"])[0][0] * 50
    assert (stress[mid] / (L - x[mid, 0])).mean() * 30 == pytest.approx(F * 30 * h / 2 / I, rel=.04)


def test_two_plastics(tmp_path):
    """The same beam with an outer half that is a third as stiff: how far it bends."""
    L, b, h, F = 60, 10, 5, 10; soft = replace(SAME, E=SAME.E / 3, Ez=SAME.E / 3)
    path = solid(lambda o: o.addBox(0, 0, 0, L, b, h), tmp_path / "beam.brep")
    p = S.Part(path, {"wall": [S.Glue((0, 5, 2.5), (1, 0, 0), 50)], "tip": [S.Glue((L, 5, 2.5), (-1, 0, 0), 50)]}, SAME, S.Print(infill=1), size=2, blur=.15, depth=0, second=(soft, [((30, -9, -9), (99, 99, 99))]))
    U, I, c = p.hold({"tip": [0, 0, F, b / 2 * F, -L * F, 0]})["move"], b * h ** 3 / 12, np.array([L, 5, 2.5])
    bend = (U[1][:3] + np.cross(U[1][3:], c) - U[0][:3] - np.cross(U[0][3:], c))[2]
    assert bend == pytest.approx(F / 3 / I * ((L ** 3 - 30 ** 3) / SAME.E + 30 ** 3 / soft.E) + 1.2 * F * 30 * 2.7 / b / h * (1 / SAME.E + 1 / soft.E), rel=.05)


def test_a_stop_with_air(tmp_path):
    """The same beam under a stop at 50 mm that it touches at once, halfway or never: how much the stop takes, against the textbook."""
    L, a, b, h, F = 60, 50, 10, 5, 10; I = b * h ** 3 / 12; path = solid(lambda o: o.addBox(0, 0, 0, L, b, h), tmp_path / "beam.brep"); stop = S.Contact((a, 5, h), (0, 0, -1), (1.5, 5, 1))
    p = S.Part(path, {"wall": [S.Glue((0, 5, 2.5), (1, 0, 0), 50), stop], "tip": [S.Glue((L, 5, 2.5), (-1, 0, 0), 50)]}, SAME, S.Print(infill=1), size=2, blur=.15, depth=0)
    shear = 1.2 * 2.7 / SAME.E / b / h; alone = F * a ** 2 * (3 * L - a) / 6 / SAME.E / I + F * a * shear; soft = a ** 3 / 3 / SAME.E / I + a * shear
    for stop.air in alone / 4, alone / 2, 0, 9:
        p.__dict__.pop("air", None); f = p.hold({"tip": [0, 0, F, b / 2 * F, -L * F, 0]})["f"]
        assert sum(f[i] for i, q in enumerate(p.patches) if (q.owner, q.feature) == ("wall", 1)) == pytest.approx(max(alone - stop.air, 0) / soft, rel=.05, abs=.01), stop.air


def test_push_on_a_corner(tmp_path):
    """The same beam, pushed down on the end of its top, as when a shell hits the floor: the stress halfway, against the textbook."""
    path = solid(lambda o: o.addBox(0, 0, 0, 60, 10, 5), tmp_path / "beam.brep")
    p = S.Part(path, {"wall": [S.Glue((0, 5, 2.5), (1, 0, 0), 50)], "floor": [S.Spot((60, 5, 5), (.5, 0, 1), 4)]}, SAME, S.Print(infill=1), size=2, blur=.15, depth=0)
    at = next(q.at for q in p.patches if q.owner == "floor"); r = p.hold({"floor": np.r_[0, 0, -10, np.cross(at, (0, 0, -10))]}); x = p.P; mid = (abs(x[:, 0] - 30) < 2) & (x[:, 2] > 5 - 1e-6)
    assert (p.use(r["f"])[0][0][mid] * 50 / (at[0] - x[mid, 0])).mean() == pytest.approx(10 * 6 / 10 / 5 ** 2, rel=.05)


@pytest.mark.parametrize("apart", (.3, .2, .1))
def test_the_average_keeps_its_millimeter(apart):
    """The stress that counts is averaged over a ball of 1 mm, however fine the mesh is. One that grows as x squared has to come out as 1/7 in
    the middle. Until December 31, 2026 only the nearest 64 sample points counted, so a fine mesh made the ball smaller and the part weaker."""
    line = np.arange(-1.6, 1.6, apart) + apart / 2; gauss = np.array(np.meshgrid(line, line, line)).reshape(3, -1).T
    p = SimpleNamespace(P=np.vstack([np.zeros(3), np.eye(3)]), T=np.zeros((len(gauss), 4), int), tris=np.array([[1, 2, 3]]), depth=0, blur=1.0)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(S, "quality", lambda P, T: (np.full(len(T), apart ** 3), None)); weight = S.Part.averages(p, gauss, 1)
    assert (weight @ gauss[:, 0] ** 2)[0] == pytest.approx(1 / 7, rel=.05); assert (weight @ gauss[:, 0])[0] == pytest.approx(0, abs=1e-3)
    inside = np.linalg.norm(gauss, axis=1) < 1; assert p.points[0] == inside.sum(); assert p.far[0] == pytest.approx(np.linalg.norm(gauss[inside], axis=1).max())


@pytest.mark.parametrize("near", (1.0, .6))   # the answer must not depend on the mesh
def test_plate_with_a_hole(tmp_path, monkeypatch, near):
    """Pulled lengthwise. The stress beside the hole is 2.52 times the average there (Heywood's formula)."""
    path = solid(lambda o: o.cut([(3, o.addBox(-40, -20, 0, 80, 40, 4))], [(3, o.addCylinder(0, 0, -1, 0, 0, 6, 4))]), tmp_path / "plate.brep")
    monkeypatch.setattr(S, "fine_spots", lambda holds, fine: [(np.array([0, 0, 2.]), 4.5, near)])
    p = S.Part(path, {"left": [S.Glue((-40, 0, 2), (1, 0, 0), 50)], "right": [S.Glue((40, 0, 2), (-1, 0, 0), 50)]}, SAME, S.Print(infill=1), size=3, blur=.15, depth=0)
    stress = p.use(p.hold({"right": [1000, 0, 0, 0, 2000, 0]})["f"])[0][0] * 50; x = p.P
    beside = (np.hypot(x[:, 0], x[:, 1]) < 4.02) & (abs(x[:, 1]) > 3.95)
    assert stress[beside].max() / (1000 / (40 - 8) / 4) == pytest.approx(2.52, rel=.05)


def bracket(path, thick=4.0, fillet=2.0):
    """An L, 30 wide, foot 40 long, upright 40 tall, on two M3 screws."""
    def draw(o):
        r, _ = o.fuse([(3, o.addBox(0, 0, 0, 40, 30, thick))], [(3, o.addBox(0, 0, 0, thick, 30, 40))]); o.synchronize()
        e = [x[1] for x in gmsh.model.getEntities(1) if np.allclose(o.getCenterOfMass(1, x[1]), (thick, 15, thick), atol=.01)]
        o.cut(o.fillet([r[0][1]], e, [fillet]) if fillet else r, [(3, o.addCylinder(25, y, -1, 0, 0, thick + 2, 1.7)) for y in (7.5, 22.5)])
    return solid(draw, path), {"ground": [*(S.Screw((25, y, 0), (0, 0, 1), 1.7, 2.75) for y in (7.5, 22.5)), S.Contact((20, 15, 0), (0, 0, 1), (21, 16, 1))],
                               "push": [S.Glue((0, 15, 38), (1, 0, 0), (1, 15.1, 2.05))]}


def push(p, F): return p.hold({"push": np.r_[-F, 0, 0, np.cross((0, 15, 38), (-F, 0, 0))]})


def test_bracket_on_screws(tmp_path, monkeypatch):
    """Screws that can lift and pry. CalculiX, another solver, with full contact
    gives 31.8 N on each screw and 13.0 MPa in the corner for a push of 20 N.
    The usual sum by hand, 15 N a screw, misses the prying."""
    path, holds = bracket(tmp_path / "bracket.brep"); same = S.Material("test", 50, 50, 1e9, 2200, 2200, (1, 1, 1), 1); spots = S.fine_spots
    monkeypatch.setattr(S, "fine_spots", lambda h, fine: [*spots(h, fine), *((np.array([4., y, 4.]), 4, .8) for y in range(3, 28, 6))])
    p = S.Part(path, holds, same, S.Print(infill=1), 2.2, .6, blur=.15, depth=0); f = push(p, 20)["f"]
    for pull, _ in p.screws(f[None]).values(): assert pull == pytest.approx(31.8, rel=.05)
    x = p.P; corner = (np.hypot(x[:, 0] - 6, x[:, 2] - 6) < 2.02) & (x[:, 0] < 6) & (x[:, 2] < 6) & (x[:, 1] > 3) & (x[:, 1] < 27)
    xx, yy, zz, yz, xz, xy = (p.S @ f.astype(np.float32))[corner].T; tension = np.linalg.eigvalsh(np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]]).transpose(2, 0, 1))[:, 2]
    assert tension.max() == pytest.approx(13.0, rel=.08)


def worst(path, holds, load, expected, size, fine=1):
    """The highest stress the program counts, in MPa, with its own way of making the mesh finer where it matters. expected: about how high."""
    used = lambda b: b.use(b.hold(load)["f"])[0]
    b = S.refine(lambda places: S.Part(path, holds, SAME, S.Print(infill=1), size, fine, finer=places), lambda b: used(b)[0] * 50 / expected)
    return b.elsewhere(used(b))[0] * 50


MESHES = pytest.mark.parametrize("size", (6, 3.4, 1.6))   # mm: from far too coarse to fine. All have to say the same
# The program counts the stress 0.35 mm under the surface. So the textbook's peak and how fast it falls below the surface both count here.


@MESHES
def test_hole_as_in_the_textbook(tmp_path, size):
    """A plate of 80 x 40 x 4 mm with a 10 mm hole, pulled by 2000 N. Peak: Heywood, 2 + (1 - d/w)^3 times the average beside the hole. Below it: Kirsch."""
    path = solid(lambda o: o.cut([(3, o.addBox(-40, -20, 0, 80, 40, 4))], [(3, o.addCylinder(0, 0, -1, 0, 0, 6, 5))]), tmp_path / "hole.brep"); q = 5 / 5.35
    expected = (2 + (1 - 10 / 40) ** 3) * 2000 / 30 / 4 * (2 + q ** 2 + 3 * q ** 4) / 6
    holds = {"left": [S.Glue((-40, 0, 2), (1, 0, 0), 50)], "right": [S.Glue((40, 0, 2), (-1, 0, 0), 50)]}
    assert worst(path, holds, {"right": [2000, 0, 0, 0, 4000, 0]}, expected, size) == pytest.approx(expected, rel=.05)


@pytest.mark.parametrize("size", (6, 2))
def test_a_millimeter_is_a_millimeter_on_every_mesh(tmp_path, size):
    """How far a place is from what touches the part: over the middle of a pushed face that's its height, however large the mesh's triangles are."""
    path = solid(lambda o: o.addBox(-15, -15, 0, 30, 30, 8), tmp_path / "block.brep"); holds = {"under": [S.Contact((0, 0, 0), (0, 0, 1), 12)], "top": [S.Glue((0, 0, 8), (0, 0, -1), 50)]}
    b = S.Part(path, holds, SAME, S.Print(infill=1), size, 1); b.away(); over = (np.hypot(b.P[:, 0], b.P[:, 1]) < 5) & (b.P[:, 2] < 4); assert over.sum() > 3
    assert b.gap[over] == pytest.approx(b.P[over, 2], abs=.12) and b.gap[over & (b.P[:, 2] > .9)] == pytest.approx(b.P[over & (b.P[:, 2] > .9), 2], rel=.01)


def test_a_finer_mesh_changes_nothing(tmp_path):
    """The same plate on three meshes, each twice as fine beside the hole. What the program says has to stay within 3% and agree with the textbook,
    and every sample point within its millimeter has to count: more of them with every mesh, out to the end of the millimeter."""
    path = solid(lambda o: o.cut([(3, o.addBox(-40, -20, 0, 80, 40, 4))], [(3, o.addCylinder(0, 0, -1, 0, 0, 6, 5))]), tmp_path / "hole.brep"); q = 5 / 5.35; found = []
    expected = (2 + (1 - 10 / 40) ** 3) * 2000 / 30 / 4 * (2 + q ** 2 + 3 * q ** 4) / 6
    holds = {"left": [S.Glue((-40, 0, 2), (1, 0, 0), 50)], "right": [S.Glue((40, 0, 2), (-1, 0, 0), 50)]}
    for size in (1.1, .6, .3):
        b = S.Part(path, holds, SAME, S.Print(infill=1), 3.4, 1, finer=[((0, 5 * k, z), size) for k in (1, -1) for z in (0, 2, 4)]); most, at = b.elsewhere(b.use(b.hold({"right": [2000, 0, 0, 0, 4000, 0]})["f"])[0]); i = np.linalg.norm(b.P - at, axis=1).argmin()
        found.append((most * 50, int(b.points[i]), float(b.far[i]))); print(f"mesh {size} mm: {most * 50:.1f} MPa, textbook {expected:.1f}, {b.points[i]} sample points out to {b.far[i]:.2f} mm")
    stress, points, far = zip(*found); assert max(stress) / min(stress) < 1.03 and stress == pytest.approx([expected] * 3, rel=.05)
    assert points[0] < points[1] / 3 < points[2] / 9 and min(far) > .9


@MESHES
def test_shoulder_as_in_the_textbook(tmp_path, size):
    """A bar 30 mm wide that goes on 20 mm wide, with a radius of 4 mm, pulled by 2000 N. Peak: Peterson's formula for h/r below 2. Below it: Creager and Paris.
    The program says 5% less on every mesh from 1.1 to 0.2 mm, because it averages over 1 mm where the stress falls in a curve."""
    def draw(o):
        r, _ = o.fuse([(3, o.addBox(-40, -15, 0, 40, 30, 4))], [(3, o.addBox(-1, -10, 0, 41, 20, 4))]); o.synchronize()
        o.fillet([r[0][1]], [x[1] for x in gmsh.model.getEntities(1) if np.allclose(np.abs(o.getCenterOfMass(1, x[1])), (0, 10, 2), atol=.01)], [4])
    q, a, z, x = 5 / 4, (5 / 4) ** .5, 10 / 30, .35 / 4 + .5
    peak = (1.006 + 1.008 * a - .044 * q) + (-.115 - .584 * a + .315 * q) * z + (.245 - 1.006 * a - .257 * q) * z ** 2 + (-.135 + .582 * a - .017 * q) * z ** 3
    expected = peak * 2000 / 20 / 4 * (x ** -.5 + x ** -1.5 / 2) / 8 ** .5
    holds = {"left": [S.Glue((-40, 0, 2), (1, 0, 0), 50)], "right": [S.Glue((40, 0, 2), (-1, 0, 0), 50)]}
    assert worst(solid(draw, tmp_path / "step.brep"), holds, {"right": [2000, 0, 0, 0, 4000, 0]}, expected, size) == pytest.approx(expected, rel=.06)


@pytest.mark.parametrize("size, fine", ((6, 1.3), (3.4, 1), (1.6, .5)))
def test_beam_on_a_screw_as_in_the_textbook(tmp_path, size, fine):
    """A bar of 60 x 7 x 5 mm, held 10 mm from its end by a screw whose head is nearly as wide, its tip pulled up by 20 N. Halfway it bends as
    the textbook says. The worst place is right where the program begins to count, 1 mm outside the head. The textbook's 27.3 MPa don't know
    the head's edge there. The program finds 7% more, and has to on every mesh."""
    path = solid(lambda o: o.cut([(3, o.addBox(0, -3.5, 0, 60, 7, 5))], [(3, o.addCylinder(10, 0, -1, 0, 0, 7, 1.7))]), tmp_path / "arm.brep")
    holds = {"ground": [S.Screw((10, 0, 0), (0, 0, 1), 1.7, 2.75), S.Contact((10, 0, 0), (0, 0, 1), (10, 3.5, 1))], "pull": [S.Glue((60, 0, 2.5), (-1, 0, 0), 50)]}
    load = {"pull": [0, 0, 20, 0, -1200, 0]}; used = lambda b: b.use(b.hold(load)["f"])[0]
    b = S.refine(lambda places: S.Part(path, holds, SAME, S.Print(infill=1), size, fine, finer=places), lambda b: used(b)[0] * 50 / 31); u = used(b); x, y, z = b.P.T
    top = (abs(x - 35) < 7) & (z > 5 - 1e-6) & (abs(y) < 3); textbook = 6 * 20 * (60 - x[top]) / 7 / 5 ** 2 * (1 - .35 / 2.5)
    assert (u[0][top] * 50 / textbook).mean() == pytest.approx(1, rel=.05) and b.elsewhere(u)[0] * 50 == pytest.approx(29.2, rel=.03)


def test_a_coarse_mesh_is_too_kind_to_a_sharp_corner(tmp_path):
    """The L with a sharp corner. On a coarse mesh it looks much stronger, because the stress is averaged over too wide a ball. Fine only where
    it matters has to say the same as fine everywhere."""
    path, holds = bracket(tmp_path / "sharp.brep", fillet=0); used = lambda p: p.use(push(p, 20)["f"])[0]; make = lambda size, finer=(): S.Part(path, holds, SAME, S.Print(infill=1), size, 1, finer=finer)
    everywhere = make(S.SHARP); top = everywhere.elsewhere(used(everywhere))[0]
    coarse, refined = make(4.5), S.refine(lambda places: make(4.5, places), lambda p: used(p)[0] / top)
    assert coarse.elsewhere(used(coarse))[0] < .9 * top and refined.elsewhere(used(refined))[0] == pytest.approx(top, rel=.05)


def test_bearing_in_a_block(tmp_path):
    """A bearing pushed sideways against the wall of its hole, 1 mm above the wall's middle. By hand: the pressure round the wall follows a
    cosine, so all the pushes together are 4 / pi times the load, and up the wall it is a straight line, so the top third gets
    1/3 + 4/3 x (1 mm / height) of it."""
    high, F = 6.0, 100.0; path = solid(lambda o: o.cut([(3, o.addBox(-40, -40, 0, 80, 80, high))], [(3, o.addCylinder(0, 0, -1, 0, 0, high + 2, 16.1))]), tmp_path / "block.brep")
    p = S.Part(path, {"bearing": [S.Seat((0, 0, 0), (0, 0, 1), 16.1, high)], "rest": [S.Glue((k * 40, 0, 3), (-k, 0, 0), 60) for k in (1, -1)]}, SAME, S.Print(infill=1), size=5, fine=1)
    f = p.hold({"bearing": np.r_[F, 0, 0, np.cross((0, 0, high / 2 + 1), (F, 0, 0))]})["f"]; seat = [k for k, q in enumerate(p.patches) if q.kind == "seat"]
    assert f[seat].sum() / F == pytest.approx(4 / np.pi, rel=.1)
    top = sum(f[k] * p.patches[k].push[0] for k in seat if p.patches[k].at[2] > high * 2 / 3) / F
    assert top == pytest.approx(1 / 3 + 4 / 3 / high, rel=.15)


def test_a_free_horn_does_not_hold_against_turning(tmp_path):
    """A link with one arm on a servo's driving horn and one on its free horn, twisted round the servo's axis. The driving horn takes it all."""
    def draw(o):
        r, _ = o.fuse([(3, o.addBox(22, -12, -6, 8, 24, 52))], [(3, o.addBox(-12, -12, z, 35, 24, 6)) for z in (-6, 40)])
        o.cut(r, [(3, o.addCylinder(x, y, z, 0, 0, h, d)) for x, y in ((7, 0), (-7, 0), (0, 7), (0, -7)) for z, h, d in ((39, 9, 1.6), (43.6, 9, 3.2), (-9, 10, 1.6), (-9, 5.4, 3.2))])
    holds = {"servo": [*frame_parts.horn((0, 0, 40), (0, 0, 1), 3.0), *frame_parts.free_horn((0, 0, 0), (0, 0, -1), 3.6, hole=None)], "neck": [S.Glue((30, 0, 20), (-1, 0, 0), 50)]}
    p = S.Part(solid(draw, tmp_path / "link.brep"), holds, SAME, S.Print(infill=1), size=4, blur=.3, depth=0); f = p.hold({"servo": [0, 0, 0, 0, 0, 3000]})["f"]
    turn = [sum(v * np.cross(q.at, q.push)[2] for v, q in zip(f, p.patches) if q.owner == "servo" and (q.feature < 4) == drive) for drive in (True, False)]
    assert turn[0] == pytest.approx(3000, rel=.01) and abs(turn[1]) < 30
    f = p.hold({"servo": [200, 0, 0, 0, 4000, 0]})["f"]; push = sum(v * q.push for v, q in zip(f, p.patches) if q.owner == "servo" and q.feature >= 4)
    assert push[0] > 50   # but it does help when something pushes sideways


def test_ring_height_changes_little(tmp_path):
    """A bearing ring on an arm, loaded 1 mm above the middle of its wall. By hand, the arm is pulled and bent a little, so its stress is
    F / (b h) + 6 F e / (b h^2): 0.4 mm more rim takes about 10 percent off, and never more than that by a jump."""
    def ring(high):
        def draw(o): r, _ = o.fuse([(3, o.addCylinder(0, 0, 0, 0, 0, high, 20.1))], [(3, o.addBox(-45, -10, 0, 28, 20, high))]); o.cut(r, [(3, o.addCylinder(0, 0, -1, 0, 0, high + 2, 16.1))])
        p = S.Part(solid(draw, tmp_path / f"ring{high}.brep"), {"bearing": [S.Seat((0, 0, 0), (0, 0, 1), 16.1, high)], "arm": [S.Glue((-45, 0, 3), (1, 0, 0), 20)]}, SAME, S.Print(infill=1), size=2.5, fine=1, blur=.15, depth=0)
        used = p.use(p.hold({"bearing": np.r_[100, 0, 0, np.cross((0, 0, high / 2 + 1), (100, 0, 0))]})["f"])[0][0] * 50; x = p.P
        return used[(abs(x[:, 0] + 34) < 2) & (abs(x[:, 1]) < 6)].max(), used.max()
    high = (5.6, 6.0, 6.4); arm, most = np.array([ring(h) for h in high]).T
    assert arm == pytest.approx([100 / 20 / h + 6 * 100 / 20 / h ** 2 for h in high], rel=.12)
    assert (abs(most[1:] / most[:-1] - 1) < .2).all(), most


def test_bending_is_judged_kindly_but_not_too_kindly(tmp_path):
    """A published test: Polymaker's ASA bars, 10 x 4 mm on supports 64 mm apart, broke in bending at 73 MPa and in tension at 44.
    A tool that calls the bar broken anywhere between the two is on the safe side."""
    path = solid(lambda o: o.addBox(0, 0, 0, 32, 10, 4), tmp_path / "bar.brep"); asa = S.Material("test", 43.8, 32, 1e9, 2379, 1965, (1, 1, 1), 1)   # half the bar, held in its middle
    p = S.Part(path, {"middle": [S.Glue((0, 5, 2), (1, 0, 0), 50)], "end": [S.Glue((32, 5, 2), (-1, 0, 0), 50)]}, asa, S.Print(infill=1), size=1.5)
    x = p.P; near = (x[:, 0] > 2) & (x[:, 0] < 4); r = p.use(p.hold({"end": [0, 0, 1, 5, -32, 0]})["f"])[0][0]
    breaks = 6 / (10 * 4 ** 2) * ((32 - x[near, 0]) / r[near]).min()   # MPa at the surface when the tool says it breaks
    assert 43.8 < breaks < 73.4


def test_layers_matter(tmp_path):
    """The same bracket is much weaker when its upright is bent layer from layer than when the layers run round the corner."""
    path, holds = bracket(tmp_path / "bracket.brep"); case = {"push": {"loads": [{"push": np.r_[-40, 0, 0, np.cross((0, 15, 38), (-40, 0, 0))]}]}}
    lying, standing = (S.Part(path, holds, "ASA", S.Print(up=up, infill=1), 2.5, .8).check(case)["push"]["margin_elsewhere"] for up in ((0, 1, 0), (0, 0, 1)))
    assert lying > 1.4 * standing


def test_quick_tries_and_pictures(tmp_path):
    """Solved for one whole moment only, a shape must come out like the one solved patch by patch. And the weakest place lies in the bend, pulled along the upright."""
    import stress_pictures as C
    from quick_strength import Moments, Quick
    path, holds = bracket(tmp_path / "bracket.brep"); how = "ASA", S.Print(up=(0, 1, 0), infill=1), 2.5, .8
    full = S.Part(path, holds, *how); f = full.hold({"push": np.r_[-40, 0, 0, np.cross((0, 15, 38), (-40, 0, 0))]})["f"]; used = np.maximum(*full.use(f))
    quick = Quick(Moments(["fall"], np.array([f]), [(p.owner, p.feature, p.kind, p.at, p.push) for p in full.patches]), path, holds, *how)
    assert np.maximum(*quick.use(np.eye(1))) == pytest.approx(used, abs=float(.02 * used.max()))
    places = C.Places(full); k = places.weakest(places.of(used[0]), 1)[0]; way = C.main_way(C.tension(full, places, k, f))[1]
    assert np.hypot(places.at[k][0] - 5, places.at[k][2] - 5) < 3, places.at[k]
    assert C.pulled_by(full, places, k, f, way)[0][0] > 0
    assert C.picture(full, [dict(at=places.at[k], share=used[0], way=way, words="bend")], tmp_path / "close.png", 20).stat().st_size > 10000


def test_layers_laid_another_way(tmp_path):
    """print_ways.py turns the stresses of a solved part. For a plastic that gives the same in all directions this must be the answer of solving it anew."""
    from print_ways import turned
    path, holds = bracket(tmp_path / "bracket.brep"); push = {"push": np.r_[-40, 0, 0, np.cross((0, 15, 38), (-40, 0, 0))]}; weak = replace(SAME, across=20, shear=15); before, after = (0, 0, 1), (0, 1, 1)
    one, two = (S.Part(path, holds, weak, S.Print(up=up, infill=1), 2.5, .8) for up in (before, after)); f = one.hold(push)["f"]; new = np.maximum(*two.use(f)); old = np.maximum(*one.use(f)); one.S = turned(one.S, before, after)
    assert np.maximum(*one.use(f)) == pytest.approx(new, abs=float(.02 * new.max())) and abs(old.max() / new.max() - 1) > .05


def shin(path, thick):
    """The plainest left shin plate that fits the screws of today's leg: a slab with a step for the ankle servo."""
    def draw(o):
        y = 109.05; body, _ = o.fuse([(3, o.addBox(-48, y, -110, 26, thick, 42.5))], [(3, o.addBox(-48, 105.9, -138, 26, thick, 29)), (3, o.addBox(-48, 105.9, -112, 26, y - 105.9 + thick, 6))])
        holes = [(-35.06 + a, y, -78.72 + b, 1.7) for a, b in ((7, 0), (-7, 0), (0, 7), (0, -7))] + [(x, y, -99.05, 1.7) for x in (-27.06, -43.06)] + [(x, 105.9, -128.37, 1.25) for x in (-24.81, -45.31)]
        o.cut(body, [(3, o.addCylinder(x, q - 5, z, 0, 40, 0, r)) for x, q, z, r in holes])
    return solid(draw, path)


def test_weak_part_is_caught(tmp_path):
    """A 1.2 mm thin shin plate must fail and a 10 mm one must do far better."""
    margin = {}
    for thick in (1.2, 10.0): body = S.solve("left_shin_plate_today", shin(tmp_path / f"shin{thick}.brep", thick)); margin[thick] = S.judge("left_shin_plate_today", picture=False, body=body)["score"]
    assert margin[1.2] < .5 and margin[10.0] > 3 * margin[1.2], margin


def test_tight_screws(tmp_path, monkeypatch):
    """tight_screws.py on a plate with four screws. Loose, it says the same as strength.py. Tight, every screw pulls as told, the friction takes
    most of a small push sideways, and never more than it can."""
    import tight_screws as T
    path = solid(lambda o: o.cut([(3, o.addBox(-15, -15, 0, 30, 30, 4))], [(3, o.addCylinder(x, y, -1, 0, 0, 6, 1.6)) for x, y in ((7, 0), (-7, 0), (0, 7), (0, -7))]), tmp_path / "plate.brep")
    holds = {"horn": [S.Screw((x, y, 0), (0, 0, 1), 1.6, 3.0) for x, y in ((7, 0), (-7, 0), (0, 7), (0, -7))], "edge": [S.Glue((15, 0, 2), (-1, 0, 0), 50)]}
    make = lambda: S.Part(path, holds, SAME, S.Print(infill=1), 2.5, 1); loads = {"edge": np.array([50., 0, 30, 0, -450, 0])}; plain = make().hold(loads)["f"]
    monkeypatch.setattr(S, "patches", T.with_rubbing(holds)); body = make(); loose, tight = T.Tight(body, 0), T.Tight(body, 300); rub = tight.rub; push = np.array([p.push for p in body.patches])
    assert loose.hold(loads)[~rub] == pytest.approx(plain, abs=.01 * plain.max())
    assert [tight.squeezed[heads].sum() for heads in tight.screws.values()] == pytest.approx([300] * 4, rel=.01)
    f = tight.hold(loads); horn = np.array([p.owner == "horn" for p in body.patches]); assert f[horn] @ push[horn] == pytest.approx([-50, 0, -30], abs=.5) and f[rub] @ push[rub] @ (-1, 0, 0) > 30
    f = tight.hold({"edge": np.array([600., 0, 0, 0, 0, 0])}); each = f[rub].reshape(-1, 2); assert (np.linalg.norm(each, axis=1) <= 1.05 * T.RUB * np.maximum(f[tight.under[rub][::2]], 0) + .5).all()



if __name__ == "__main__": sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider", *sys.argv[1:]]))


def test_the_quick_search_finds_the_hardest_falls(tmp_path, monkeypatch):
    """worst_falls.py tries every single event only at a few places of the part. Judging each one everywhere has to give the same."""
    import worst_falls
    from loads import CASES, on_part
    name = "left_shin_plate_today"; part = frame_parts.ALL[name]; body = S.solve(name, shin(tmp_path / "shin.brep", 4.0)); rng = np.random.default_rng(3)
    rows = on_part(part.loads, "fall"); near = lambda w, much: w * rng.normal(1, .25, 6) * much
    events = {(f"fall {i}", way): [{k: near(w, much) for k, w in rows[rng.integers(len(rows))].items()} for _ in range(4)] for i in range(60) for way in ("as it was", "mirrored") for much in [rng.uniform(.2, 1)]}
    monkeypatch.setattr(worst_falls, "events_on", lambda loads, case: events)
    each = {key: body.check({"fall": dict(loads=found)})["fall"]["margin_elsewhere"] for key, found in events.items()}
    found, short, of = worst_falls.hardest(body, part.loads, "fall", 1.0); order = sorted(each, key=each.get)
    assert (found[0].name, found[0].way) == order[0] and found[0].result["margin_elsewhere"] == pytest.approx(each[order[0]], rel=1e-3)
    assert [(e.name, e.way) for e in found[:4]] == order[:4]
    places = worst_falls.weak_places(body, found, 1.1 * found[0].result["margin_elsewhere"]); holds = [holds for holds, *_ in places]
    assert holds == sorted(holds) and holds[0] == pytest.approx(found[0].result["margin_elsewhere"]) and places[0][2] is found[0]
    assert of == 120 and short == pytest.approx(sum(m < CASES["fall"].needs for m in each.values()), abs=1)
