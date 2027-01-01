# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Is a printed part strong enough? Finite elements with real screws, bearings and layers. In mm, N and MPa.

    uv run strength.py left_shin_plate --shape mine.step    check a new part against every load in loads.json
    uv run strength.py trunk_bottom_today                   check a part we have now
    uv run strength.py --today --stock                      every part we have now, ranked
    uv run strength.py left_shin_plate --shape mine.step --material PC --up 0,0,1 --walls 6 --infill 100 --temp 60
    uv run judge_frame.py                                   the whole frame, with the loads recorded again if the robot has changed

Shapes: brep, step, stl or obj, in robot coordinates. The parts, their screws and what pulls on them are in frame_parts.py.
It says OK or TOO WEAK for each case, where the weakest spot is, how far the part bends and what each screw has to hold,
and puts a picture into _out/strength. It ends with an error if a part is too weak. A drop doesn't count for that: it is not needed for normal use.

LOADS.md says what the numbers mean and how large the margins have to be. test_strength.py checks this tool
against textbook answers and shows it a deliberately weak part.

How it works: the part is cut into small tetrahedra with curved displacement (NGSolve, order 2). Screws, bearings
and faces touch it in patches of a few mm, and each patch can push but not pull. The part is solved once for a unit
push on every patch. For each load the pushes are then found that hold the balance, close no gap the wrong way and
cost the least energy. That is the exact answer for loose screws: nothing is glued and friction doesn't help.
"""
import argparse, hashlib, json, math, os, pickle, sys, time
THREADS = int(os.environ.get("THREADS", 8))
for key, n in (("MKL_NUM_THREADS", THREADS), ("OMP_NUM_THREADS", THREADS), ("OPENBLAS_NUM_THREADS", 2)): os.environ.setdefault(key, str(n))   # before numpy
from dataclasses import dataclass, field, replace
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix, kron, triu, vstack
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
OUT = HERE / "_out" / "strength"


# ------------------------------------------------------------------ materials
@dataclass(frozen=True)
class Material:
    """Printed solid in an enclosed printer, at room temperature. Careful numbers: sources and reasons are in LOADS.md."""
    name: str
    along: float  # MPa, tension within the layers
    across: float  # MPa, tension that pulls layers apart
    shear: float  # MPa, sliding of one layer on the next
    E: float  # MPa, along the layers
    Ez: float  # MPa, across
    warm: tuple  # share of the strength and stiffness left at 40, 60 and 80 degrees C
    tired: float  # share of the strength left after a million pulls
    nu: float = 0.36
    squash: float = 1.3  # how much more it takes in compression than in tension
    density: float = 1.1  # g/cm3

    def left(self, temp): return float(np.interp(temp, (23, 40, 60, 80), (1, *self.warm)))

    def at(self, temp):
        """The same plastic at `temp` degrees C."""
        k = self.left(temp); return replace(self, **{n: getattr(self, n) * k for n in ("along", "across", "shear", "E", "Ez")})


MATERIALS = {m.name: m for m in (
    Material("ASA", 33, 18, 18, 1900, 1700, (.87, .73, .56), .24, density=1.07),
    Material("ABS", 31, 18, 18, 2000, 1800, (.87, .73, .56), .24, density=1.05),
    Material("PC", 55, 30, 28, 2100, 1600, (.89, .80, .68), .07, density=1.20),
    Material("PA-CF", 75, 35, 25, 3400, 2100, (.82, .67, .54), .35, density=1.03),   # nylon with 15% carbon fiber, after it has soaked up moisture from the air
    Material("PETG", 45, 22, 22, 2200, 2000, (.80, .45, .05), .15, density=1.25),   # its warm numbers are guesses
    Material("PLA", 45, 22, 22, 2500, 2200, (.65, .02, .01), .11, density=1.24),
)}


@dataclass(frozen=True)
class Print:
    """How it is printed. up: which way the layers stack, in robot coordinates."""
    up: tuple = (0, 0, 1)
    walls: int = 4
    line: float = .45  # mm
    lids: float = 1.2  # mm of solid top and bottom
    infill: float = .4  # 1 is solid

    def share(self):  # stiffness and strength of the infill against solid plastic
        return self.infill ** 1.6


# ------------------------------------------------------------------ connections
@dataclass
class Screw:
    """A screw through a clearance hole. at: a point on its axis, out: the way from the other part to the screw's head. If there is no flat
    face for the head, it sits in a cone, and pushes the plastic apart as a countersunk head does."""
    at: tuple; out: tuple; hole: float = 1.6; head: float = 2.75; pad: float = 5.0
    stretch: float = 1.5e5  # N/mm, how stiff the screw is along its length

@dataclass
class Thread:
    """A heat-set insert or a screw cut into the plastic, `depth` deep from the face at `at`, going in along `out`."""
    at: tuple; out: tuple; r: float = 2.0; depth: float = 5.7; pad: float = 5.0

@dataclass
class Seat:
    """The round wall a bearing pushes on, or a pin (it finds out which), `depth` long from `at` along `out`. along: it only pushes this way
    and back. So a horn that turns freely can push with its four screws, but never hold against turning."""
    at: tuple; out: tuple; r: float = 16.1; depth: float = 7.0; along: tuple | None = None

@dataclass
class Contact:
    """A flat face another part pushes on. out: away from the other part. r: radius, or half the size along each axis.
    maybe: it doesn't matter if the part has no such face. air: mm between the two at rest. It only pushes once the part has moved that far.
    Where another part takes a share like that, put it in the same connection as the part it is fixed to."""
    at: tuple; out: tuple; r: float | tuple = 10.0; maybe: bool = False; air: float = 0.0

@dataclass
class Dot:
    """A small round place where another part may lean on this one, on any face. It only pushes. out: away from the other part."""
    at: tuple; out: tuple; r: float = 2.5

@dataclass
class Glue:
    """A flat face held on every side, as if glued. Only for tests and for places that really are glued."""
    at: tuple; out: tuple; r: float | tuple = 10.0

@dataclass
class Spot:
    """Where something hits a surface of any shape, corners too: all of it within r of `at` that looks roughly along `out`, out of the
    part. It pushes in every direction, spread evenly, and can't twist."""
    at: tuple; out: tuple; r: float = 4.0


STIFF = 3000.0  # N/mm3, how hard the other side of a contact is: a few mm of metal or glass-filled nylon


@dataclass
class Patch:
    tris: np.ndarray; push: np.ndarray; at: np.ndarray; area: float
    owner: str; feature: int; kind: str; free: bool  # free: can also pull


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


def patches(points, tris, holds):
    """Find the triangles every screw, bearing and face touches, in pieces of a few mm."""
    a = points[tris]; c = a.mean(1); cross = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); area = np.linalg.norm(cross, axis=1) / 2
    n = cross / np.maximum(2 * area[:, None], 1e-12); used = np.zeros(len(tris), bool); out = []

    def add(mask, key, push, owner, i, kind, free=False):
        for k in np.unique(key[mask], axis=0):
            t = np.flatnonzero(mask & (key == k).all(1) if key.ndim > 1 else mask & (key == k))
            if area[t].sum() < .02: continue
            w = area[t] / area[t].sum(); used[t] = True
            for p in (np.eye(3) if free else [unit(-(w @ n[t])) if push is None else np.asarray(push, float)]):
                out.append(Patch(t, p, w @ c[t], area[t].sum(), owner, i, kind, free))

    def rows(h, lo, hi, least=1):
        """Which row up the wall of a hole, about 2 mm each. With one row all forces act at one height: a load a little above or below it
        then has nothing to lean on, and the balance is only found with huge false forces."""
        n = int(np.clip(round((hi - lo) / 2), least, 3)); return np.clip(np.floor((h - lo) / max(hi - lo, 1e-9) * n), 0, n - 1)

    for owner, features in holds.items():
        for i, f in enumerate(features):
            o = unit(f.out); d = c - np.asarray(f.at, float); h = d @ o; q = d - h[:, None] * o; r = np.linalg.norm(q, axis=1); face = n @ o
            u = unit(np.cross(o, (1, 0, 0) if abs(o[0]) < .9 else (0, 1, 0))); v = np.cross(o, u); th = np.arctan2(q @ v, q @ u)
            before = len(out)
            if isinstance(f, (Screw, Thread)):
                R = f.hole if isinstance(f, Screw) else f.r; few = math.pi / (4 if R > 1.5 else 2)   # small holes get fewer, wider patches
                wall = (abs(r - R) < .12 * R + .08) & (abs(face) < .35) & ((n * q).sum(1) < 0) & ~used
                if isinstance(f, Screw):
                    near = h[wall]; assert len(near), f"{owner}: no hole of radius {R} at {f.at}"
                    k = near[abs(near).argmin()]; hs = np.sort(near)  # only the stretch of hole nearest to the mark
                    lo, hi = k, k
                    for x in hs[hs >= k]: hi = x if x - hi < 2.5 else hi
                    for x in hs[hs <= k][::-1]: lo = x if lo - x < 2.5 else lo
                else: lo, hi = 0, f.depth
                wall &= (h > lo - .3) & (h < hi + .3); top = a[wall] @ o - np.asarray(f.at, float) @ o
                lo, hi = top.min(), top.max()
                if isinstance(f, Screw):
                    add(wall, np.c_[np.floor(th / few), rows(h, lo, hi)], None, owner, i, "wall")
                    flat = (face > .9) & (r < f.head) & (abs(h - hi) < .3) & ~used
                    cone = (face > .4) & (face < .9) & ((n * q).sum(1) < 0) & (r < f.head) & (h > hi - .3) & (h < hi + f.head) & ~used
                    if flat.any(): add(flat, np.floor(th / few), -o, owner, i, "head")
                    else: add(cone, np.floor(th / few), None, owner, i, "head")
                else: add(wall, np.c_[np.floor(th / (math.pi / 2)), h > (lo + hi) / 2], None, owner, i, "thread", True)
                add((face < -.9) & (r < f.pad) & (abs(h - lo) < .3) & ~used, np.c_[np.floor(th / (few * 4 / 3)), (r > (R + f.pad) / 2) & (R > 1.5)], o, owner, i, "face")
                assert any(p.kind in ("head", "thread") for p in out[before:]), f"{owner}: nothing for the screw at {f.at} to hold on to"
            elif isinstance(f, Seat):
                wall = (abs(r - f.r) < .3) & (abs(face) < .35) & (h > -.2) & (h < f.depth + .2) & ~used
                assert wall.any(), f"{owner}: no round wall of radius {f.r} at {f.at}"
                top = a[wall] @ o - np.asarray(f.at, float) @ o; row = rows(h, top.min(), top.max(), 2)
                if f.along is None: add(wall, np.c_[np.floor(th / (math.pi / 8)), row], None, owner, i, "seat")
                else:
                    for w in (unit(f.along), -unit(f.along)): add(wall & (n @ w < -.7), row, w, owner, i, "seat")   # one piece per row, so it pushes through the middle
            elif isinstance(f, Dot):
                add((np.linalg.norm(d, axis=1) < f.r) & (face < -.6) & ~used, np.zeros(len(c)), o, owner, i, "dot")
            elif isinstance(f, Spot):
                add((np.linalg.norm(d, axis=1) < f.r) & (face > .2) & ~used, np.zeros(len(c)), None, owner, i, "spot", True)
            else:
                inside = r < f.r if np.isscalar(f.r) else (abs(d) < np.where(abs(o) > .5, 1e9, np.asarray(f.r, float))).all(1)
                m = inside & (face < -.9) & (abs(h) < .3) & ~used
                if not m.any() and getattr(f, "maybe", False): continue
                assert m.any(), f"{owner}: no face at {f.at} looking along {-o}"
                flat = (a[m] - np.asarray(f.at, float)) @ np.c_[u, v]; lo, wide = flat.min((0, 1)), np.ptp(flat, axis=(0, 1))
                many = np.maximum(np.ceil(wide / np.clip(wide / 5, 1.2, 12)), 2)   # at least two rows each way, also on a narrow face
                add(m, np.clip(np.floor((np.c_[q @ u, q @ v] - lo) / wide * many), 0, many - 1), o, owner, i, "glue" if isinstance(f, Glue) else "face", isinstance(f, Glue))
            assert len(out) > before, f"{owner}: found no surface for {f}"
    return out


# ------------------------------------------------------------------ meshing
def quality(P, T):
    a = P[T]; vol = np.einsum("ij,ij->i", a[:, 1] - a[:, 0], np.cross(a[:, 2] - a[:, 0], a[:, 3] - a[:, 0])) / 6
    edge = sum(((a[:, i] - a[:, j]) ** 2).sum(1) for i in range(4) for j in range(i)); return vol, 12 * (3 * abs(vol)) ** (2 / 3) / edge

def tidy(P, T):
    vol, _ = quality(P, T); T = np.where((vol < 0)[:, None], T[:, [0, 2, 1, 3]], T)[abs(vol) > 1e-9]
    keep, new = np.unique(T, return_inverse=True); return P[keep], new.reshape(-1, 4)

def fine_spots(holds, fine):
    """Where the mesh has to be fine: round every hole and seat."""
    for features in holds.values():
        for f in features:
            if isinstance(f, (Screw, Thread)): yield np.asarray(f.at, float) + unit(f.out) * 2, 4.5, fine
            elif isinstance(f, Seat): yield np.asarray(f.at, float) + unit(f.out) * f.depth / 2, f.r + 2, 2 * fine
            elif isinstance(f, Spot): yield np.asarray(f.at, float), f.r + 1, 1.5 * fine
            elif isinstance(f, Dot): yield np.asarray(f.at, float), f.r, fine

def mesh_solid(path, size, spots, drill=()):
    """An exact solid (brep or step) with gmsh."""
    import gmsh
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0); gmsh.option.setNumber("General.NumThreads", THREADS)
        body = gmsh.model.occ.importShapes(str(path))
        if drill: gmsh.model.occ.cut(body, [(3, gmsh.model.occ.addCylinder(x, y, z0, 0, 0, z1 - z0, r)) for x, y, z0, z1, r in drill])
        gmsh.model.occ.synchronize(); F = gmsh.model.mesh.field; balls = []
        for c, r, s in spots:
            b = F.add("Ball"); balls.append(b)
            for k, x in dict(VIn=s, VOut=size, XCenter=c[0], YCenter=c[1], ZCenter=c[2], Radius=r, Thickness=3 * size).items(): F.setNumber(b, k, x)
        if balls: m = F.add("Min"); F.setNumbers(m, "FieldsList", balls); F.setAsBackgroundMesh(m)
        for k, x in dict(MeshSizeMax=size, MeshSizeMin=min([size / 8, *(s for _, _, s in spots)]), MeshSizeFromCurvature=14, Algorithm=6, Algorithm3D=10, Optimize=1).items(): gmsh.option.setNumber(f"Mesh.{k}", x)
        try: gmsh.model.mesh.generate(3)
        except Exception: gmsh.option.setNumber("Mesh.Algorithm3D", 1); gmsh.model.mesh.clear(); gmsh.model.mesh.generate(3)   # slower, but copes with thin gaps
        tag, xyz, _ = gmsh.model.mesh.getNodes(); at = np.zeros(int(tag.max()) + 1, int); at[tag.astype(int)] = np.arange(len(tag))
        kinds, _, nodes = gmsh.model.mesh.getElements(3); return tidy(xyz.reshape(-1, 3), at[nodes[list(kinds).index(4)].astype(int)].reshape(-1, 4))
    finally: gmsh.finalize()

def mesh_surface(v, f, size, spots):
    """A closed triangle mesh: fill it with tetrahedra, then even them out with MMG. Tries three ways and takes the first good one."""
    import trimesh, tetgen, mmgpy
    m = trimesh.Trimesh(v, f, process=True); m.merge_vertices(digits_vertex=4); m.update_faces(m.nondegenerate_faces()); m.remove_unreferenced_vertices()
    assert m.is_watertight, "the shape is not closed"; full = abs(m.volume); why = []
    def fill(how):
        if how != "wild": g = tetgen.TetGen(np.asarray(m.vertices), np.asarray(m.faces)).tetrahedralize(switches=how); return g[0], g[1]
        import pytetwild; g = pytetwild.tetrahedralize(m.vertices, m.faces, edge_length_abs=1.6 * size, epsilon=.05 / np.linalg.norm(m.extents), stop_energy=20, num_threads=THREADS); return g[0], g[1]
    for how in ("pq2.0/0Q", "wild", "pq2.0/0YQ"):
        try:
            P, T = tidy(*fill(how)); h = np.full(len(P), float(size))
            for c, r, s in spots: h = np.minimum(h, s + .5 * np.maximum(np.linalg.norm(P - c, axis=1) - r, 0))
            g = mmgpy.MmgMesh3D(np.array(P, float, order="C"), np.array(T, np.int32, order="C")); g.set_field("metric", h[:, None].copy())
            g.remesh(hmax=float(size), hmin=.2, hausd=.02, hgrad=1.5, ar=30.0, verbose=-1)
            P, T = tidy(np.asarray(g.get_vertices(), float), np.asarray(g.get_tetrahedra(), int)); vol, q = quality(P, T)
            if abs(vol.sum() / full - 1) < .012 and np.percentile(q, 1) > .3 and q.min() > .005: return P, T
            why.append(f"{how}: volume {vol.sum() / full:.3f}, quality {q.min():.3f}")
        except (RuntimeError, ValueError) as e: why.append(f"{how}: {str(e)[:80]}")
    raise RuntimeError(f"could not mesh it: {why}")

SHARP = 1.1   # mm: with a mesh as fine as this, the stress is really averaged over 1 mm, and not over the 2 to 3 mm that a coarse mesh needs
FINER, SETTLED = ((.6, .75), (.3, .75), (.15, .9)), .03   # mm: the next meshes where a part is weakest, at all places above this share of its highest stress. And how little its numbers may change from one mesh to the next. See settle()

def boundary(T):
    f = np.vstack([T[:, i] for i in ([1, 2, 3], [0, 3, 2], [0, 1, 3], [0, 2, 1])]); _, i, n = np.unique(np.sort(f, 1), axis=0, return_index=True, return_counts=True)
    return f[i[n == 1]]

def mesh(shape, holds, size=2.5, fine=.7, drill=(), finer=()):
    """shape: a path to brep, step, stl or obj, (points, triangles), or a build123d solid. finer: more places where it has to be fine, each a
    point, or a point and how fine. Without that it's SHARP."""
    finer = [(at[0], at[1]) if len(at) == 2 else (at, SHARP) for at in finer]; spots = [*fine_spots(holds, fine), *((np.asarray(at, float), 3.0 if s > .5 else 2.0 if s > .2 else 1.5, s) for at, s in finer)]
    if hasattr(shape, "tessellate"):
        import tempfile; from build123d import export_brep
        path = Path(tempfile.mkdtemp()) / "part.brep"; export_brep(shape, str(path)); shape = path
    if isinstance(shape, (str, Path)):
        if Path(shape).suffix.lower() in (".brep", ".step", ".stp"): return mesh_solid(shape, size, spots, drill)
        import trimesh; m = trimesh.load(shape, force="mesh"); shape = m.vertices, m.faces
    return mesh_surface(*shape, size, spots)


def spread(a, step):
    """Points all over the triangles, no farther apart than step. The corners alone would say that a place above the middle of a large triangle
    is far from it, and how far depended on the mesh."""
    n = np.maximum(np.ceil(np.linalg.norm(a - np.roll(a, 1, axis=1), axis=2).max(1) / step), 1).astype(int); out = []
    for k in np.unique(n): i, j = np.array([(i, j) for i in range(k + 1) for j in range(k + 1 - i)]).T / k; out.append(np.einsum("pc,tcx->tpx", np.c_[i, j, 1 - i - j], a[n == k]).reshape(-1, 3))
    return np.concatenate(out)


def under(points, a, depth):
    """Moves the points that lie less than `depth` under any part of the surface down to that depth. a: the surface's triangles. Without this the
    stress was read ever closer to the surface beside an edge, and with every finer mesh in between, and so it grew with the mesh."""
    from trimesh.triangles import closest_point
    points = points.copy(); tree = cKDTree(a.mean(1)); k = min(16, len(a)); near = np.flatnonzero(tree.query(points, workers=THREADS)[0] < depth + 1.5 * np.linalg.norm(a - a.mean(1)[:, None], axis=2).max(1).max())
    for _ in range(6 if depth else 0):
        if not len(near): break
        some = points[near]; which = tree.query(some, k=k, workers=THREADS)[1].reshape(len(some), k); on = closest_point(a[which.ravel()], np.repeat(some, k, axis=0)).reshape(len(some), k, 3)
        away = some[:, None] - on; d = np.linalg.norm(away, axis=2); i = d.argmin(1); d, away = d[np.arange(len(d)), i], away[np.arange(len(d)), i]; short = (d < .99 * depth) & (d > 1e-6)
        points[near[short]] += (away[short] / d[short, None]) * (depth - d[short])[:, None]; near = near[short]
    return points


# ------------------------------------------------------------------ the part, solved once per patch
def layer_axes(up):
    z = unit(up); x = unit(np.cross(z, (1, 0, 0) if abs(z[0]) < .9 else (0, 1, 0))); return np.array([x, np.cross(z, x), z])

def stiffness(m: Material):
    """6x6 in the layers' own axes: xx yy zz yz xz xy."""
    G, Gz = m.E / 2 / (1 + m.nu), min(m.E, m.Ez) / 2 / (1 + m.nu); S = np.zeros((6, 6))
    S[:3, :3] = [[1 / m.E, -m.nu / m.E, -m.nu / m.E], [-m.nu / m.E, 1 / m.E, -m.nu / m.E], [-m.nu / m.E, -m.nu / m.E, 1 / m.Ez]]
    S[3:, 3:] = np.diag([1 / Gz, 1 / Gz, 1 / G]); return np.linalg.inv(S)


def inside(points, boxes):
    """Which of the points are in one of the boxes, each given as its two far corners."""
    return np.any([((points > low) & (points < high)).all(1) for low, high in boxes], axis=0)


class Part:
    mix = None   # quick_strength.py solves whole moments instead of single patches: mix(patches) gives moments x patches

    def __init__(self, shape, holds, material="ASA", how=Print(), size=2.5, fine=.7, blur=1.0, depth=.35, name="part", drill=(), say=print, second=(), finer=()):
        """holds: what touches it, {connection: [Screw, Thread, Seat, Contact, ...]}. size, fine: mesh, in general and at holes.
        blur, depth: the stress that counts is the one this many mm under the surface, averaged over a ball of this radius. Printed plastic
        doesn't break at the first sharp point: LOADS.md has the tests behind it. A sharp corner has no stress of its own.
        second: another plastic in the same shape, and the boxes it fills. finer: places where the mesh has to be fine, see refined()."""
        t0 = time.time(); self.name, self.holds, self.how, self.blur, self.depth = name, holds, how, blur, depth
        self.material = m = MATERIALS[material] if isinstance(material, str) else material
        self.P, self.T = P, T = mesh(shape, holds, size, fine, drill, finer) if not (isinstance(shape, tuple) and shape[1].shape[1] == 4) else tidy(*shape)
        self.tris = boundary(T); self.patches = patches(P, self.tris, holds); self.owners = list(holds); self.second = second
        self.finer = finer; self.solid = self.filled()
        say(f"{name}: {len(T)} tetrahedra, {len(self.patches)} patches", end="", flush=True)
        self.solve(m); say(f", solved in {time.time() - t0:.0f} s", flush=True)

    def grams(self):
        heavy = np.where(inside(self.P[self.T].mean(1), self.second[1]), self.second[0].density, self.material.density) if self.second else self.material.density
        return float((quality(self.P, self.T)[0] * self.fill * heavy).sum() / 1000)

    def filled(self):
        """Share of solid plastic in every tetrahedron: walls and lids are solid, the inside is infill."""
        h = self.how; c = self.P[self.T].mean(1)
        self.fill = np.ones(len(c))
        if h.infill >= .999: return self.fill
        a = self.P[self.tris]; n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); w = np.linalg.norm(n, axis=1); n /= np.maximum(w[:, None], 1e-12)
        rng = np.random.default_rng(0); k = rng.choice(len(a), max(60000, 4 * len(a)), p=w / w.sum()); b = rng.dirichlet((1, 1, 1), len(k)); s = np.einsum("ij,ijk->ik", b, a[k])
        flat = abs(n[k] @ unit(h.up)) > .7; size = np.cbrt(quality(self.P, self.T)[0]) * 1.5; solid = np.zeros(len(c))
        for which, thick in ((flat, h.lids), (~flat, h.walls * h.line)):
            if which.any(): solid = np.maximum(solid, np.clip((thick - cKDTree(s[which]).query(c)[0]) / size + .5, 0, 1))
        self.fill = solid + (1 - solid) * h.infill; return solid + (1 - solid) * h.share()

    def solve(self, m):
        import ngsolve as ng; ng.SetNumThreads(THREADS)
        from pypardiso import PyPardisoSolver
        from netgen.meshing import Mesh, MeshPoint, Pnt, FaceDescriptor, Element2D, Element3D
        P, T, tris, L = self.P, self.T, self.tris, layer_axes(self.how.up); region = np.full(len(tris), 1); sets = []
        for p in self.patches:   # patches on the same triangles share a region
            if not sets or sets[-1] is not p.tris: sets.append(p.tris); region[p.tris] = len(sets) + 1
            p.region = len(sets) + 1
        g = Mesh(dim=3); g.AddPoints(np.ascontiguousarray(P, float)); g.SetMaterial(1, "part")
        for i in range(len(sets) + 1): g.Add(FaceDescriptor(surfnr=i + 1, domin=1, domout=0, bc=i + 1)); g.SetBCName(i, f"b{i + 1}")
        for i in range(len(sets) + 1): g.AddElements(dim=2, index=i + 1, data=np.ascontiguousarray(tris[region == i + 1], np.int32), base=0)
        g.AddElements(dim=3, index=1, data=np.ascontiguousarray(T, np.int32), base=0)
        M = ng.Mesh(g); V = ng.VectorH1(M, order=2); u, v = V.TnT(); C = stiffness(m)
        W = ng.L2(M, order=0); soft = ng.GridFunction(W); soft.vec.FV().NumPy()[:] = self.solid; self.order_check(M)
        def strain(w):
            e = ng.Sym(ng.Grad(w)); R = ng.CoefficientFunction(tuple(L.ravel()), dims=(3, 3)); e = R * e * R.trans
            return ng.CoefficientFunction((e[0, 0], e[1, 1], e[2, 2], 2 * e[1, 2], 2 * e[0, 2], 2 * e[0, 1]))
        Cc = ng.CoefficientFunction(tuple(C.ravel()), dims=(6, 6))
        if self.second:
            there = ng.GridFunction(W); there.vec.FV().NumPy()[:] = inside(P[T].mean(1), self.second[1])
            Cc = Cc + there * ng.CoefficientFunction(tuple((stiffness(self.second[0]) - C).ravel()), dims=(6, 6))
        with ng.TaskManager():
            a = ng.BilinearForm(V, symmetric=True); a += soft * ng.InnerProduct(Cc * strain(u), strain(v)) * ng.dx; a.Assemble()
            free = V.FreeDofs(); nv = M.nv; pins = self.pins(P)   # six pins that hold it without straining it
            for node, axis in pins: free[axis * (V.ndof // 3) + node] = False
            x = ng.CoefficientFunction((ng.x, ng.y, ng.z)); mid = P.mean(0)
            rigid = [ng.CoefficientFunction(tuple(np.eye(3)[i])) for i in range(3)] + [ng.Cross(ng.CoefficientFunction(tuple(np.eye(3)[i])), x - ng.CoefficientFunction(tuple(mid))) for i in range(3)]
            def vector(form): f = ng.LinearForm(V); f += form; f.Assemble(); return f.vec.FV().NumPy().copy()
            mass = [vector(soft * r * v * ng.dx) for r in rigid]; modes = []
            for r in rigid: q = ng.GridFunction(V); q.Set(r); modes.append(q.vec.FV().NumPy().copy())
            modes, mass = np.array(modes), np.array(mass); G = mass @ modes.T
            Q, H = ng.SurfaceL2(M, order=0), ng.H1(M, order=2); each = ng.BilinearForm(trialspace=Q, testspace=H); each += Q.TrialFunction().Trace() * H.TestFunction() * ng.ds; each.Assemble()
            dof, on, much = (np.array(q) for q in each.mat.COO()); place = np.argsort(np.argsort(region, kind="stable"))   # where each triangle went: they are added region by region
            one = csr_matrix((much, (on, dof)), shape=(Q.ndof, H.ndof))[place]   # a push of 1 on every triangle of the surface
            F = vstack([kron(csr_matrix(p.push / p.area), csr_matrix(one[p.tris].sum(0))) for p in self.patches]).tocsr()
            if self.mix is not None: F = csr_matrix(self.mix(self.patches)) @ F
            lift = np.linalg.solve(G, modes @ F.T).T   # what doesn't balance is carried by the part's own weight, spread out: F - lift @ mass
            I = ng.comp.IntegrationRuleSpace(M, order=1); at = ng.dx(intrules=I.GetIntegrationRules()); t = I.TestFunction()   # the points inside the elements where the stress is right
            def points(form): f = ng.LinearForm(I); f += form * t * at; f.Assemble(); return f.vec.FV().NumPy().copy()
            size = points(1); gauss = np.array([points(q) for q in (ng.x, ng.y, ng.z)]).T / size[:, None]; weight = self.averages(gauss, I.ndof // M.ne); flex, S, moves = [], [], []
            def rows(k):
                f = ng.BilinearForm(trialspace=V, testspace=I); f += (Cc * strain(u))[k] * t * at; f.Assemble(); dof, on, much = (np.array(q) for q in f.mat.COO()); return csr_matrix((much / size[dof], (dof, on)), shape=(I.ndof, V.ndof))
            stress = [rows(k) for k in range(6)]
            r, c, x = (np.array(q) for q in a.mat.COO()); on = np.array([bool(q) for q in free]); K = csr_matrix((x, (r, c)), shape=(V.ndof, V.ndof)); del r, c, x
            K = triu(K[on][:, on], format="csr"); pardiso = PyPardisoSolver(mtype=2); pardiso.factorize(K)
            for k in range(0, F.shape[0], 24):   # a few at a time, to save memory
                push = F[k:k + 24].toarray() - lift[k:k + 24] @ mass; U = np.zeros_like(push); U[:, on] = pardiso.solve(K, np.asfortranarray(push[:, on].T)).T
                S.append(np.stack([weight @ (row @ U.T) for row in stress]).astype(np.float32))   # stress, point, patch
                U -= np.linalg.solve(G, mass @ U.T).T @ modes   # the pins left some rigid motion in
                flex.append(F @ U.T - lift @ (mass @ U.T)); moves.append(U.reshape(len(U), 3, -1)[:, :, :nv].astype(np.float32))
            pardiso.free_memory(everything=True)
        self.flex = np.hstack(flex); self.flex = (self.flex + self.flex.T) / 2; self.S = np.ascontiguousarray(np.concatenate(S, axis=2).transpose(1, 0, 2))   # point, stress, patch
        self.moves = np.concatenate(moves).transpose(2, 1, 0)   # vertex, axis, patch
        self.A = {o: np.array([np.r_[p.push, np.cross(p.at, p.push)] * (p.owner == o) for p in self.patches]).T for o in self.owners}

    def order_check(self, M):
        first = [v.nr for v in M[__import__("ngsolve").ElementId(__import__("ngsolve").VOL, len(self.T) // 2)].vertices]
        assert sorted(first) == sorted(self.T[len(self.T) // 2]), "the solver changed the order of the elements"

    @staticmethod
    def pins(P):
        d = np.ptp(P, axis=0); a = int(d.argmax()); b, c = [i for i in range(3) if i != a]; n0, n1 = int(P[:, a].argmin()), int(P[:, a].argmax()); line = P[n1] - P[n0]
        q = P - P[n0]; q = q - (q @ line)[:, None] * line / (line @ line)   # third pin: far from the line through the first two
        k = [(abs(q[:, c]).max(), b, int(abs(q[:, c]).argmax())), (abs(q[:, b]).max(), c, int(abs(q[:, b]).argmax()))]; _, axis, n2 = max(k)
        return [(n0, 0), (n0, 1), (n0, 2), (n1, b), (n1, c), (n2, axis)]

    def averages(self, gauss, per):
        """Stress at every corner of the mesh, or `depth` under it at the surface: a straight-line fit through the sample points within the
        blur radius (or the nearest few). A plain mean would miss how bending grows toward the surface."""
        a = self.P[self.tris]; n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); inward = np.zeros_like(self.P)
        for k in range(3): np.add.at(inward, self.tris[:, k], -n)
        at = under(self.P + self.depth * inward / np.maximum(np.linalg.norm(inward, axis=1), 1e-9)[:, None], a, self.depth)
        vol = np.repeat(quality(self.P, self.T)[0] / per, per); tree = cKDTree(gauss); reach = self.reach = np.maximum(self.blur, 1.2 * tree.query(at, k=12, workers=THREADS)[0][:, 11]); found, left, k = [], np.arange(len(at)), 64; self.points, self.far = np.zeros(len(at), int), np.zeros(len(at))
        while len(left):   # every point within reach has to count: where the mesh is fine that's hundreds, and with only the nearest 64 the ball would shrink with the mesh
            k = min(k, len(gauss)); rest = []
            for some in np.array_split(left, len(left) * k // 2_000_000 + 1):
                d, i = tree.query(at[some], k=k, workers=THREADS); all_in = (d[:, -1] >= reach[some]) | (k == len(gauss)); rest.append(some[~all_in]); some, d, i = some[all_in], d[all_in], i[all_in]
                r = reach[some][:, None]; self.points[some], self.far[some] = (d < r).sum(1), np.where(d < r, d, 0).max(1, initial=0); w = vol[i] * np.maximum(1 - (d / r) ** 2, 0); w /= w.sum(1, keepdims=True)
                X = np.concatenate([np.ones((*i.shape, 1)), (gauss[i] - at[some][:, None]) / r[..., None]], -1); N = np.einsum("nk,nka,nkb->nab", w, X, X)
                N += np.diag([0, 2e-3, 2e-3, 2e-3]); w = w * np.einsum("nka,na->nk", X, np.linalg.solve(N, np.tile(np.eye(4)[0], (len(N), 1))[..., None])[..., 0])
                n, m = np.nonzero(w); found.append((some[n], i[n, m], w[n, m]))
            left = np.concatenate(rest); k *= 4
        every = tree.query_ball_point(at, reach * (1 - 1e-9), workers=THREADS, return_length=True); assert (self.points >= every).all(), f"the stress is averaged over {(self.points / every).min():.0%} of the sample points that lie within reach"
        on, of, much = (np.concatenate(x) for x in zip(*found))
        return csr_matrix((much, (on, of)), shape=(len(self.P), len(gauss)))

    # -------------------------------------------------------------- one load
    def hold(self, loads, start=None):
        """Patch forces for one load: {connection: [Fx, Fy, Fz, Mx, My, Mz]} on the part, moments about the base point.
        Leave one connection out and it takes whatever is needed for balance."""
        missing = [o for o in self.owners if o not in loads]; assert len(missing) < 2, f"no load given for {missing}"
        W = {o: np.asarray(loads[o], float) for o in self.owners if o in loads}
        if missing: W[missing[0]] = -sum(W.values())
        if not hasattr(self, "H"):
            k = np.array([1 / (STIFF * p.area) for p in self.patches]); self.H = self.flex + np.diag(k)
            for o, features in self.holds.items():
                for i, f in enumerate(features):
                    if isinstance(f, Screw): j = np.array([p.owner == o and p.feature == i and p.kind == "head" for p in self.patches]); self.H = self.H + np.outer(j, j) / f.stretch
            self.B = np.vstack([self.A[o] for o in self.owners]); self.pull = np.array([p.free for p in self.patches]); scale = np.tile([1, 1, 1, 30, 30, 30], len(self.owners)); self.give = 1e-2 * scale ** 2
        if not hasattr(self, "air"): self.air = np.array([getattr(self.holds[p.owner][p.feature], "air", 0.0) for p in self.patches])
        H, B, n = self.H, self.B, len(self.H); b = np.concatenate([W[o] for o in self.owners]); on = np.ones(n, bool) if start is None else start.copy(); seen = set()
        for turn in range(200):
            j = np.flatnonzero(on); K = np.block([[H[np.ix_(j, j)], B[:, j].T], [B[:, j], -np.diag(self.give)]]); x = np.linalg.solve(K, np.r_[-self.air[j], b])
            f = np.zeros(n); f[j] = x[:len(j)]; lam = x[len(j):]; gap = H @ f + B.T @ lam + self.air; tol = 1e-7 * (abs(f).max() + 1e-9)
            new = (on & (f > -tol)) | (~on & (gap < -1e-9 * max(abs(gap).max(), 1e-12))) | self.pull
            if (new == on).all(): break
            if new.tobytes() in seen:   # going in circles: change only the worst one
                bad = np.flatnonzero(new != on); new = on.copy(); k = bad[np.argmax(np.where(on[bad], -f[bad] / (abs(f).max() + 1e-9), -gap[bad] / (abs(gap).max() + 1e-12)))]; new[k] = ~new[k]
            seen.add(new.tobytes()); on = new
        lost = (b - B @ f).reshape(-1, 6); size = max(np.linalg.norm(b.reshape(-1, 6)[:, :3], axis=1).max(), np.linalg.norm(b.reshape(-1, 6)[:, 3:], axis=1).max() / 30, 1e-9)
        slip = {o: float(max(np.linalg.norm(q[:3]), np.linalg.norm(q[3:]) / 30) / size) for o, q in zip(self.owners, lost)}
        return dict(f=f, on=on, move=-lam.reshape(-1, 6), lost=slip, turns=turn)

    def use(self, F, k=1.0, at=None, S=None):
        """Share of the strength that is used at every point, along and across the layers, for patch forces F (loads, patches). k: how much of the
        strength is left. at: only at these points, with their part of self.S."""
        m = self.material; along, across = [], []; S = self.S if at is None else S
        if at is not None: m = replace(m, **{n: getattr(m, n)[at] for n in ("along", "across", "shear") if np.ndim(getattr(m, n))})
        for f in np.atleast_2d(F):
            s = S @ f.astype(np.float32); x, y, z, yz, xz, xy = s.T; I = x + y + z; J = ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) / 2 + 3 * (yz ** 2 + xz ** 2 + xy ** 2); q = m.squash
            along.append(((q - 1) * I + np.sqrt((q - 1) ** 2 * I ** 2 + 4 * q * J)) / (2 * q) / (m.along * k))
            across.append(np.sqrt((np.maximum(z, 0) / m.across) ** 2 + (yz ** 2 + xz ** 2) / m.shear ** 2) / k)
        return np.array(along), np.array(across)

    def away(self):
        """Which corners of the mesh are at least 1 mm away from everything that touches the part."""
        if not hasattr(self, "gap"): self.gap = cKDTree(spread(self.P[self.tris[np.unique(np.concatenate([p.tris for p in self.patches]))]], .2)).query(self.P, workers=THREADS)[0]
        return self.gap >= 1.0

    def elsewhere(self, used):
        """The largest share of the strength that is used outside that millimeter, over all loads (loads, points), and where. It also looks
        exactly where the millimeter ends, between two corners of the mesh: the stress falls steeply there, and without that the same part
        came out up to 15% better or worse, depending on where the mesh happened to have its corners."""
        away = self.away()
        if not hasattr(self, "rim"):
            e = np.unique(np.sort(np.concatenate([self.T[:, [i, j]] for i in range(4) for j in range(i)]), axis=1), axis=0); e = e[away[e[:, 0]] != away[e[:, 1]]]
            e = np.where(away[e[:, :1]], e[:, ::-1], e); self.rim = e, (1 - self.gap[e[:, 0]]) / (self.gap[e[:, 1]] - self.gap[e[:, 0]])
        (near, far), t = self.rim[0].T, self.rim[1]; most = np.where(away, used.max(0), 0); k = int(most.argmax()); found = float(most[k]), self.P[k]
        if len(t):
            line = (used[:, near] * (1 - t) + used[:, far] * t).max(0); k = int(line.argmax())
            if line[k] > found[0]: found = float(line[k]), self.P[near[k]] * (1 - t[k]) + self.P[far[k]] * t[k]
        return found

    def check(self, cases):
        """cases: {name: {"loads": [{connection: six numbers}, ...], "left": share of the strength}}. The worst load of every case."""
        out = {}; at_screw = ~self.away()
        for name, case in cases.items():
            H = []; on = None
            for w in case["loads"]: h = self.hold(w, on); on = h["on"]; H.append(h)
            F = np.array([h["f"] for h in H]); a, c = self.use(F, case.get("left", 1.0)); both = np.maximum(a, c); most, where = self.elsewhere(both); i, p = np.unravel_index(both.argmax(), both.shape); r = dict(
                margin_along=float(1 / max(a.max(), 1e-3)), margin_across=float(1 / max(c.max(), 1e-3)), load=int(i), at=self.P[p].round(1).tolist(), at_screw=bool(at_screw[p]),
                margin_elsewhere=1 / max(most, 1e-3), at_elsewhere=where.round(1).tolist(),
                lost=max(max(h["lost"].values()) for h in H), used=both.max(0), F=F[i], bend=float(max(self.bend(h) for h in H)), screws=self.screws(F))
            out[name] = r
        return out

    def bend(self, h):
        """mm the connections move against each other: how far each one's middle strays from the largest one, taken as fixed."""
        if not hasattr(self, "spots"): self.spots = {o: np.unique(np.concatenate([self.tris[p.tris].ravel() for p in self.patches if p.owner == o])) for o in self.owners}
        base = max(self.owners, key=lambda o: np.ptp(self.P[self.spots[o]], axis=0).sum()); U = {o: self.moves[k] @ h["f"].astype(np.float32) for o, k in self.spots.items()}
        def turn(o): x = self.P[self.spots[o]]; return np.concatenate([np.tile(np.eye(3), (len(x), 1, 1)), np.stack([np.cross(e, x) for e in np.eye(3)], -1)], -1)
        fixed = np.linalg.lstsq(turn(base).reshape(-1, 6), U[base].ravel(), rcond=None)[0]
        return max([np.linalg.norm((U[o] - turn(o) @ fixed).mean(0)) for o in self.owners if o != base], default=0)

    def screws(self, F):
        """The largest pull and side load on every screw, N."""
        out = {}
        for o, features in self.holds.items():
            for i, f in enumerate(features):
                if not isinstance(f, (Screw, Thread)): continue
                j = [k for k, p in enumerate(self.patches) if p.owner == o and p.feature == i and p.kind in ("head", "wall", "thread")]; q = F[:, j] @ np.array([self.patches[k].push for k in j]); ax = q @ unit(f.out)
                out[f"{o} {i + 1}"] = (float(abs(ax).max()), float(np.linalg.norm(q - ax[:, None] * unit(f.out), axis=1).max()))
        return out

    def picture(self, path, used, title, at=None, f=None, limit=None):
        import pyvista as pv
        pv.global_theme.allow_empty_mesh = True; P = self.P.copy(); size = np.ptp(P, axis=0).max(); move = self.moves @ f if f is not None else 0 * P
        if f is not None: move = move - move.mean(0); P = P + move * (min(.06 * size / max(np.linalg.norm(move, axis=1).max(), 1e-9), 200))
        m = pv.PolyData(P, np.c_[np.full(len(self.tris), 3), self.tris].ravel()); m["share of strength used"] = used; top = limit or max(float(used.max()), .05)
        p = pv.Plotter(off_screen=True, shape=(1, 2), window_size=(1800, 860)); c = P.mean(0) if at is None else np.asarray(at, float); mid = (P.min(0) + P.max(0)) / 2
        look = unit(c - mid + 1e-3 * np.ones(3)); az = math.atan2(look[1], look[0]); el = np.clip(math.asin(look[2]), -.6, .7)
        for i, (turn, tilt) in enumerate(((0.5, 0.15), (math.pi + .5, .15))):
            p.subplot(0, i); p.set_background("white"); p.add_mesh(m, scalars="share of strength used", cmap="turbo", clim=(0, top), smooth_shading=False, show_scalar_bar=i == 0, scalar_bar_args=dict(color="black", width=.5, position_x=.25, n_labels=4, fmt="%.2f"))
            e = m.extract_feature_edges(35, boundary_edges=False, non_manifold_edges=False, manifold_edges=False); p.add_mesh(e, color="black", line_width=1.2, opacity=.5)
            if at is not None: p.add_mesh(pv.Sphere(radius=size * .012, center=P[np.linalg.norm(self.P - np.asarray(at), axis=1).argmin()]), color="magenta")
            a, e2 = az + turn, el + tilt; d = np.array([math.cos(e2) * math.cos(a), math.cos(e2) * math.sin(a), math.sin(e2)]); p.camera_position = [mid + d * size * 2.7, mid, (0, 0, 1)]
            if i == 0: p.add_text(title, color="black", font_size=11)
        path = Path(path); path.parent.mkdir(parents=True, exist_ok=True); p.screenshot(str(path)); p.close(); return path


# ------------------------------------------------------------------ the robot's parts
def shape_of(part):
    """A part we have now: the exact solid if there is one, else its mesh from the design."""
    design = HERE.parent / "body" / "design"; exact = design / "frame" / f"{part.piece}.brep"
    if exact.exists(): return exact
    made = design / "_out" / "design.pkl"; assert made.exists(), "run `uv run design.py` in hardware/body/design once"
    p = pickle.load(open(made, "rb"))["pieces"][part.piece]; return p["v"], p["f"]


def solve(name, shape=None, material="ASA", temp=None, size=None, fine=None, finer=(), make=None, **how):
    """The part, solved for a push on every screw and face. This takes the time; judging it is quick."""
    from frame_parts import ALL
    part = ALL[name]; hot = part.temp if temp is None else temp; second = part.second and (MATERIALS[part.second[0]].at(hot), part.second[1])
    return (make or Part)(shape if shape is not None else shape_of(part), part.holds, MATERIALS[material.split(",")[0]].at(hot), replace(part.how, **how), size or part.mesh[0], fine or part.mesh[1], name=name, drill=() if shape is not None else part.drill, second=second, finer=finer)


def refine(make, used, say=print):
    """make(places): a Part with a fine mesh at these places. used(body): share of the limit at every corner of the mesh. A coarse mesh averages
    the stress over too wide a ball, and the part looks stronger than it is. In a sharp corner the stress grows by the ball's size to the power
    of 0.45. So the part is made again until no place could come within a tenth of its limit that way. One that is far too weak stays as it
    is: it would need the fine mesh nearly everywhere."""
    places = []
    for _ in range(4):
        body = make(places); share = np.where(body.away(), used(body), 0); near = np.where(body.reach > 1.1 * body.blur, share * (body.reach / body.blur) ** .45, 0); say(f"{body.name}: the mesh is fine at {len(places)} places", flush=True); new = []
        for i in np.argsort(-near):
            if near[i] < .9 or share.max() > 1.5 or len(new) == 40: break
            if all(np.linalg.norm(body.P[i] - p) > 4 for p in new): new.append(body.P[i])
        if not new: break
        places = places + new
    return body


def settle(make, look, holds, more=(), say=print):
    """refine(), and then a mesh about twice as fine wherever the part is weakest, until that changes its numbers by less than SETTLED. look(body):
    share of the limit at every corner of the mesh, and how many times what it needs the part holds in each case. more: places that are weak
    too. Right beside a screw the stress falls steeply: on a mesh of 1.1 mm one front deck held 1.12 on the left and 1.36 on the right, and it's
    the same on both sides. body.fine has the places, body.change how much the last mesh still changed."""
    coarse = [*more]; body = refine(lambda places: make([*coarse, *places]), lambda b: look(b)[0], say); coarse = [*body.finer]; fine = []
    screws = [np.asarray(q.at, float) + k * unit(q.out) for features in holds.values() for q in features if isinstance(q, (Screw, Thread)) for k in (0, 2)]
    for size, share_of in FINER:
        share, before = look(body); share = np.where(body.away(), share, 0); hot = [np.asarray(at, float) for at in more]
        for i in np.argsort(-share):
            if share[i] < share_of * share.max() or len(hot) > 30: break
            if all(np.linalg.norm(body.P[i] - p) > 3 for p in hot): hot.append(body.P[i])
        hot += [at for at in screws if min(np.linalg.norm(at - p) for p in hot) < 6]   # the whole rim of a hole, and not only the side that is weak
        fine += hot; body = make([*coarse, *((at, size) for at in hot)]); after = look(body)[1]; worst = max((c for c in before if before[c] < 1.5 * min(before.values())), key=lambda c: abs(after[c] / before[c] - 1))
        body.change = float(abs(after[worst] / before[worst] - 1)); say(f"{body.name}: with a mesh of {size} mm at its weakest places {worst} changes from {before[worst]:.2f} to {after[worst]:.2f} times what it needs, {body.change:.1%}")
        coarse += [(at, size) for at in hot]
        if body.change < SETTLED: break
    body.fine = np.array(fine); return body


def refined(name, shape=None, material="ASA", temp=None, size=None, fine=None, more=(), **how):
    """solve(), with a fine mesh wherever the part comes near what it needs in normal use, and finer until its numbers settle. more: places that were
    weak in a single event."""
    from frame_parts import ALL
    from loads import CASES
    def look(body):
        if not hasattr(body, "looked"):
            r = judge(name, shape, material.split(",")[0], temp, picture=False, body=body, singles=False); print(f"{name}: {r['worst']} {r[r['worst']]['margin']:.2f} of {r[r['worst']]['needs']} at {r[r['worst']]['at_elsewhere']}", flush=True)
            body.looked = np.max([r[c]["used"] * k.needs for c, k in CASES.items() if k.normal], axis=0), {c: r[c]["hardest"] / k.needs for c, k in CASES.items() if k.normal}
        return body.looked
    return settle(lambda places: solve(name, shape, material, temp, size, fine, places, **how), look, ALL[name].holds, more)


def solved(name, shape, material="ASA", **how):
    """solve(), or the same part as it was solved last time: from _out/solved, if nothing about it has changed."""
    from frame_parts import ALL
    exact = Path(shape).read_bytes().split(b"DATA;", 1)[-1]   # a STEP file's head has the time in it
    key = hashlib.sha256(exact + repr((ALL[name], material, sorted(how.items()))).encode() + Path(__file__).read_bytes()).hexdigest(); file = HERE / "_out" / "solved" / f"{name}.pkl"
    if file.exists():
        with open(file, "rb") as f:
            if pickle.load(f) == key: print(f"{name}: solved before"); return pickle.load(f)
    body = refined(name, shape, material, **how); file.parent.mkdir(parents=True, exist_ok=True); half = file.with_suffix(".part")
    half.write_bytes(pickle.dumps(key) + pickle.dumps(body)); half.replace(file); return body


def as_judged(body, part, material, temp=None):
    """Makes the solved part as warm as it gets, and gives the share of its strength that lasts when a load comes millions of times."""
    m, hot = MATERIALS[material], part.temp if temp is None else temp; body.material = m.at(hot)
    if part.second:   # that part is judged by itself. Here it only helps to carry, and where the two are grown together, 2 mm are left out too: its edge isn't real
        there = inside(body.P, [(np.array(low) - 2, np.array(high) + 2) for low, high in part.second[1]])
        body.material = replace(body.material, **{k: np.where(there, 1e9, getattr(body.material, k)) for k in ("along", "across", "shear")})
    return m.tired * m.left(hot - 10) / m.left(hot)   # a part is about 10 degrees cooler on an ordinary walk than at its worst


def judge(name, shape=None, material="ASA", temp=None, size=None, fine=None, picture=True, body=None, singles=True, **how):
    """Check one part of frame_parts.py against every load. Returns {case: result}, each with margin, needs and ok. material: a name, or
    several with commas; the part is solved in the first one, and the others only change what it can take. body: from solve(), to save time.
    singles: also in every single walk, get-up and fall, as it happened and mirrored. Then each of those cases names its hardest event.
    Without it the margin comes from the selection in loads.json, and a single fall can be up to a tenth harder. worst and score are
    about normal use, so without the drops."""
    from frame_parts import ALL
    from loads import CASES, ONE_BY_ONE, on_part, single_events
    from worst_falls import hardest, may_miss
    part = ALL[name]; names = material.split(","); body = body or refined(name, shape, material, temp, size, fine, **how)
    out = {}; rows = {c: on_part(part.loads, c) for c in CASES}; singles = singles and single_events() is not None
    for n in names[::-1]:
        often = as_judged(body, part, n, temp); left = {c: often if k.often else 1.0 for c, k in CASES.items()}
        out[n] = r = body.check({c: dict(loads=rows[c], left=left[c]) for c in CASES})
        for c in ONE_BY_ONE if singles else ():
            found, short, of = hardest(body, part.loads, c, left[c]); one = found[0]; most = found[min(may_miss(c, of), len(found) - 1)]
            if one.result["margin_elsewhere"] <= r[c]["margin_elsewhere"]: r[c] = {**one.result, "screws": {k: max(v, one.result["screws"][k], key=lambda x: math.hypot(*x)) for k, v in r[c]["screws"].items()}}
            r[c].update(event=f"{one.name}, {one.way}", short=short, of=of, most=most.result["margin_elsewhere"])
        for c, k in CASES.items():   # hardest: in the one hardest event. margin: in 99 of 100, if that is what a case asks for
            r[c]["needs"] = k.needs; r[c]["hardest"] = r[c]["margin_elsewhere"]; r[c]["margin"] = r[c].pop("most", r[c]["hardest"]) if k.hardest else r[c]["hardest"]
            r[c]["score"] = min(r[c]["margin"] / k.needs, r[c]["hardest"] / k.hardest if k.hardest and "event" in r[c] else 9e9); r[c]["ok"] = r[c]["score"] >= 1
        r["worst"] = min((c for c, k in CASES.items() if k.normal), key=lambda c: r[c]["score"]); r["score"] = r[r["worst"]]["score"]
    out = {**out[names[0]], "grams": body.grams(), "singles": singles, "others": {n: out[n] for n in names[1:]}}
    if picture: r = out[out["worst"]]; out["picture"] = body.picture(OUT / f"{name}.png", r["used"], f"{name}, {names[0]}, {out['worst']}: margin {r['margin']:.2f}, needs {r['needs']}", r["at_elsewhere"], r["F"])
    return out


def report(name, out):
    from frame_parts import ALL
    from loads import CASES
    if ALL[name].second: print(f"\n{name} has a second part in it, of {ALL[name].second[0]}. That one is judged by itself, not here.")
    others = out["others"]; print(f"\n{name}: {out['grams']:.0f} g\n{'case':8}{'margin':>8}{'needs':>7}  {'':9}{'along':>6}{'across':>7}{'bends':>9}" + "".join(f"{'in ' + n:>10}" for n in others) + "   weakest spot")
    for c in CASES:
        r = out[c]; print(f"{c:8}{r['margin']:8.2f}{r['needs']:7.1f}  {'OK' if r['ok'] else 'TOO WEAK' if CASES[c].normal else 'SHORT *':9}{r['margin_along']:6.2f}{r['margin_across']:7.2f}{r['bend']:6.2f} mm" + "".join(f"{o[c]['margin']:10.2f}" for o in others.values())
                          + f"   {r['at_elsewhere']}" + (f"  {r['event']}" if "event" in r else "") + (f". {r['hardest']:.2f} in that one, needs {CASES[c].hardest}, the other number is for 99 of 100" if CASES[c].hardest and "event" in r else "") + (f"   its screws and faces can't hold {r['lost']:.0%} of this load" if r["lost"] > .03 else ""))
    if not all(out[c]["ok"] for c, k in CASES.items() if not k.normal): print("* not needed for normal use")
    if out["singles"]: print("one by one, both ways: " + ", ".join(f"{r['short']} of {r['of']} {c}s below {r['needs']}" for c, r in out.items() if isinstance(r, dict) and "event" in r))
    else: print("ONLY A SELECTION OF MOMENTS. A single fall can be up to a tenth harder. For a verdict: uv run measure_loads.py record, then write, in training/")
    most = {k: max(((*out[c]["screws"][k], c) for c in CASES), key=lambda x: math.hypot(x[0], x[1])) for k in out["walk"]["screws"]}
    print("screws: " + "; ".join(f"{k} pull {a:.0f} N, sideways {b:.0f} N ({c})" for k, (a, b, c) in most.items()))
    if "picture" in out: print("picture:", out["picture"])


def short(out):
    """The numbers of judge() that fit in a table."""
    from loads import CASES
    return {"grams": round(out["grams"], 1), "worst": out["worst"], "singles": out["singles"], "change": round(out.get("change", 1), 4), **{c: {"margin": round(float(out[c]["margin"]), 3), "needs": out[c]["needs"], "at": str(out[c]["at_elsewhere"]), **{k: out[c][k] for k in ("hardest", "score", "event", "short", "of") if k in out[c]}} for c in CASES}}


def main():
    from frame_parts import ALL, NEW, STOCK, TODAY
    from loads import CASES
    a = argparse.ArgumentParser(description="Is a printed part strong enough?"); a.add_argument("parts", nargs="*", metavar="part", help=", ".join(ALL)); a.add_argument("--shape", help="brep, step, stl or obj in robot coordinates")
    a.add_argument("--today", action="store_true", help="the six parts we are replacing"); a.add_argument("--stock", action="store_true", help="the stock parts that carry a servo")
    a.add_argument("--material", default="ASA", help=f"{', '.join(MATERIALS)}, or several with commas"); a.add_argument("--temp", type=float, help="degrees C, 60 for most parts"); a.add_argument("--up", help="which way the layers stack, such as 0,0,1")
    a.add_argument("--walls", type=int, help="loops of 0.45 mm, 4 if not given"); a.add_argument("--infill", type=float, help="percent, 40 if not given"); a.add_argument("--solid", action="store_true", help="printed solid all through, the same as --infill 100"); a.add_argument("--size", type=float, help="mesh, mm"); a.add_argument("--fine", type=float, help="mesh at holes, mm"); a.add_argument("--no-picture", action="store_true")
    a.add_argument("--keep", action="store_true", help="save the solved part in _out/solved, or use it if nothing has changed"); a.add_argument("--json", help="also write the margins into this file")
    a.add_argument("--selection", action="store_true", help="only a quick look with the selection in loads.json, not at every single fall")
    a = a.parse_args(); names = a.parts + [f"{n}_today" for n in TODAY if a.today] + [n for n in STOCK if a.stock]
    for n in names: assert n in ALL, f"{n}? The parts are {', '.join(ALL)}"
    assert set(a.material.split(",")) <= set(MATERIALS), f"materials: {', '.join(MATERIALS)}"
    assert names, "name a part, or say --today or --stock"; assert not a.shape or len(names) == 1, "one part for one shape"
    assert a.shape or not a.keep, "--keep goes with --shape"
    if not a.shape: assert not set(names) & set(NEW), "that part isn't drawn yet: give its file with --shape, or add _today for the one we have now"
    how = {k: v for k, v in dict(up=a.up and tuple(float(x) for x in a.up.split(",")), walls=a.walls, infill=1.0 if a.solid else None if a.infill is None else a.infill / 100).items() if v is not None}; done = {}
    for n in names:
        more = ()
        while True:
            body = (solved if a.keep else refined)(n, a.shape, a.material, temp=a.temp, size=a.size, fine=a.fine, more=more, **how); done[n] = r = judge(n, a.shape, a.material, a.temp, a.size, a.fine, not a.no_picture, body, not a.selection, **how); report(n, r)
            far = [tuple(r[c]["at_elsewhere"]) for c, k in CASES.items() if k.normal and min(r[c]["margin"] / k.needs, r[c]["hardest"] / k.hardest if k.hardest else 9e9) < 1.5 * r["score"] and np.linalg.norm(body.fine - r[c]["at_elsewhere"], axis=1).min() > 2.5]
            if not far or a.selection or len(more) > 8: break
            print(f"\n{n}: it's weakest where the mesh isn't fine yet, at {far}. Once more"); more += tuple(far)
        r["change"] = body.change
        if a.keep and not a.no_picture: import stress_pictures; print("the weakest places from near:", stress_pictures.show(n, body, a.material.split(",")[0], OUT / f"{n}-close.png"))
    if a.json: Path(a.json).write_text(json.dumps({n: short(o) for n, o in done.items()}, indent=1), encoding="utf-8")
    if len(done) > 1:
        print(f"\nWeakest first. 1.00 is just enough.\n" + "".join(f"{m:>8}" for m in a.material.split(",")))
        for n, o in sorted(done.items(), key=lambda x: x[1]["score"]): print("".join(f"{x['score']:8.2f}" for x in (o, *o["others"].values())) + f"  {n}, {o['worst']}")
    sys.exit(1 if any(o["score"] < 1 for o in done.values()) else 0 if a.selection or all(o["singles"] for o in done.values()) else 3)


if __name__ == "__main__":
    import strength; strength.main()   # by name, so frame_parts.py shares these very classes
