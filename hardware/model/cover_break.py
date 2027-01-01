# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "pypardiso==0.4.7", "gmsh==5.0.0", "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "rtree",
# ]
# ///
"""How hard can the floor push on the covers of his back until they have broken through, and what does the floor push on then?

    uv run cover_shapes.py FOLDER                     writes the shapes into FOLDER, and behind.npz with the frame behind them
    uv run cover_break.py FOLDER                      every case, by the maker's strength
    uv run cover_break.py FOLDER corner --print strong   one case, with a strength that is surely too high
    uv run cover_break.py FOLDER corner --print uncracked --alone --push -150 -45 51 34 534 239 90 --push -146 -44 2.5 4 706 286 45 --times 0.5 1 1.3
        instead of a floor two pushes with these forces, and what the frame gets of them: loads.py has that in SHARES

cover_strength.py says where a crack starts. This goes on from there: a flat, hard floor moves in step by step, and wherever the
plastic is over its strength it carries less and less, until the energy that tearing it takes is used up. Large bends count.
The frame behind is stiff here, so what the covers pass on to it comes out too high rather than too low.
"""

import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("THREADS", "3")

import numpy as np
import trimesh
from pypardiso import PyPardisoSolver
from scipy.sparse import csr_matrix

import strength as S
from cover_strength import BACK_HALF, DOWN, PARTS, flat

GONE = 1e-6  # what is left of the stiffness of torn plastic. With 1e-3 it still held on, because it gets stretched so far
STILL = 0.01  # how much of the hurt plastic may still be losing strength when a step ends
HARD = 1000.0  # N/mm3, how hard the other side of every contact is
TEAR = 10.3, 6.7  # N/mm (kJ/m2) to tear the maker's bars along and across the layers, with a blow: LOADS.md
PRINT = {  # MPa along, across, shear, and how much of TEAR
    "careful": (33, 18, 18, 0.5),
    "maker": (44, 32, 26, 1.0),
    "uncracked": (1e9, 1e9, 1e9, 1.0),
    "strong": (57, 42, 34, 1.0),  # the maker's and 30% more, because plastic is stronger in a blow of a millisecond than in a slow test
}
# which way the floor pushes in fall 141 of the recording of 31 December 2026
CORNER = np.array((1810.0, 751.0, 41.0)) / np.linalg.norm((1810, 751, 41))
# besides the places that cover_strength.py knows: the belly's tab under the hip carrier, and its front edge under the battery cradle
BACK = [*BACK_HALF["frame"], flat((-45, 0, -27), DOWN, (4.5, 9.6, 1), 0.1), flat((-63.1, 0, 4.6), DOWN, (1.4, 33.5, 1), 1.5)]
CASES = {  # shape, what holds it, where the floor comes in, which way it goes, and how far around it the mesh is fine
    "corner": ("back_half", BACK, (-150, -42, 48), CORNER, 45),
    "corner sideways": ("back_half", BACK, (-150, -42, 48), (785, 618, -56), 45),
    "belly": ("back_half_apart", BACK, (-146, -43.5, 2.5), (930, 360, 0), 45),  # behind the soft strip, which isn't in here
}


def solid_mesh(path, holds, at, wide, size, fine):
    """Fine where the floor comes in, coarse elsewhere."""
    spots = [(np.asarray(at, float), wide, fine)] + [(np.asarray(h.at, float), 5.0, min(3.0, size)) for h in holds]
    return S.mesh_solid(path, size, spots)


def reach(points, way, parts):
    """How far each point can go that way until it meets one of the parts, and which."""
    far, which = np.full(len(points), np.inf), np.full(len(points), -1)
    for k, mesh in enumerate(parts.values()):
        spot, ray, _ = mesh.ray.intersects_location(points, np.tile(way, (len(points), 1)), multiple_hits=False)
        if not len(ray):
            continue
        d = (spot - points[ray]) @ way
        better = d < far[ray]
        far[ray[better]], which[ray[better]] = d[better], k
    return far, which


EDGES = (0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)
GAUSS = np.full((4, 4), 0.1381966) + np.eye(4) * (0.5854102 - 0.1381966)


class Break:
    """The covers of his back in one piece, on everything that can push on them."""

    def __init__(self, folder, case, print_as, size=7.0, fine=2.6, alone=False):
        shape, holds, at, way, wide = CASES[case]
        if alone:
            holds = [h for h in holds if h.at[0] > -140]  # without the places on the cradle's back plate
        at = np.asarray(at, float)
        self.way = S.unit(way)
        P, T = solid_mesh(f"{folder}/{shape}.step", holds, at, wide, size, fine)
        tris = self.tris = S.boundary(T)
        # a point in the middle of every edge, so that thin walls can bend
        pairs = np.sort(np.stack([T[:, e] for e in EDGES], 1).reshape(-1, 2), 1)
        edge, inverse = np.unique(pairs, axis=0, return_inverse=True)
        self.T = np.c_[T, len(P) + inverse.reshape(-1, 6)]
        self.P = np.vstack([P, P[edge].mean(1)])
        middle = {tuple(e): len(P) + i for i, e in enumerate(edge)}
        six = lambda t: [*t, *(middle[tuple(sorted((t[i], t[j])))] for i, j in ((0, 1), (1, 2), (0, 2)))]  # noqa: E731
        self.six = np.array([six(t) for t in tris])
        self.n = len(self.P)
        self.free = np.ones(3 * self.n, bool)
        self.solid(shape, print_as)
        self.springs(holds, at, folder, len(P), alone)
        self.u, self.left = np.zeros(3 * self.n), np.ones(self.volume.shape)

    def solid(self, shape, print_as):
        """Shape functions at four points of every element, and what the plastic can take there."""
        self.limits = *_, tear = PRINT[print_as]
        self.plastic = m = S.MATERIALS["ASA"]
        L = S.layer_axes(PARTS[shape][1])
        corners = self.P[self.T[:, :4]] @ L.T  # everything is worked out along and across the layers
        J = np.stack([corners[:, i] - corners[:, 0] for i in (1, 2, 3)], 1)  # rows: x along the three edges
        self.L, Ji = L, np.linalg.inv(J)
        grad = np.concatenate([-Ji.sum(2)[:, None], Ji.transpose(0, 2, 1)], 1)  # element, corner, axis
        N = []
        for g in GAUSS:
            N.append(np.concatenate([(4 * g - 1)[None, :, None] * grad, np.stack([4 * (g[i] * grad[:, j] + g[j] * grad[:, i]) for i, j in EDGES], 1)], 1))
        self.N = np.stack(N, 1)  # element, point, corner, axis
        self.volume = np.repeat(abs(np.linalg.det(J))[:, None] / 24, 4, 1)
        self.C = S.stiffness(m)
        band = 1.5 * np.cbrt(4 * self.volume)
        along, across, _, tear = self.limits
        # after the peak the plastic carries less and less. How far it stretches until it is torn depends on how large the element is
        self.end = [np.maximum(2 * tear * G * E / (f * f * band), 1.5) for G, E, f in ((TEAR[0], m.E, along), (TEAR[1], m.Ez, across))]
        self.band = band
        dof = (3 * self.T[:, :, None] + np.arange(3)).reshape(len(self.T), 30)
        r, c = np.repeat(dof, 30, 1).ravel(), np.tile(dof, (1, 30)).ravel()
        keep = (c >= r) & self.free[r] & self.free[c]
        size = int(self.free.sum())
        self.new = np.cumsum(self.free) - 1
        self.keep, key = np.flatnonzero(keep), self.new[r[keep]] * size + self.new[c[keep]]
        diagonal = np.arange(size) * (size + 1)
        self.keys = np.unique(np.concatenate([key, diagonal]))
        self.dof, self.size = dof, size
        self.key = key

    def strains(self):
        """How it is bent and stretched at every point, large turns included."""
        u = self.u.reshape(-1, 3)[self.T] @ self.L.T
        H = np.einsum("eqni,enj->eqji", self.N, u, optimize=True)  # du_j / dx_i
        F = H + np.eye(3)
        E = (F.transpose(0, 1, 3, 2) @ F - np.eye(3)) / 2
        e = np.stack([E[..., 0, 0], E[..., 1, 1], E[..., 2, 2], 2 * E[..., 1, 2], 2 * E[..., 0, 2], 2 * E[..., 0, 1]], -1)
        return F, e

    def springs(self, holds, at, folder, corners_only, alone):
        """Every place that can push on it, as springs on single corners of the mesh: corner, way of the push, N/mm, mm of air, whose."""
        P, tris, six = self.P, self.tris, self.six
        a = P[tris]
        cross = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) / 2
        area = np.zeros(len(P))
        np.add.at(area, six.ravel(), np.repeat(np.linalg.norm(cross, axis=1) / 6, 6))
        out = np.zeros_like(P)
        np.add.at(out, six.ravel(), np.repeat(cross, 6, axis=0))
        out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
        rows = []
        self.names = []
        for patch in S.patches(P[:corners_only], tris, {"frame": holds}):
            hold = holds[patch.feature]
            name = f"{type(hold).__name__} at {np.round(hold.at, 0).astype(int).tolist()}"
            if name not in self.names:
                self.names.append(name)
            corners, part = np.unique(six[patch.tris], return_inverse=True)
            size = np.bincount(part.ravel(), np.repeat(np.linalg.norm(cross[patch.tris], axis=1) / 6, 6))
            rows += [(k, *patch.push, HARD * w, getattr(hold, "air", 0.0), self.names.index(name), patch.free) for k, w in zip(corners, size)]
        surface = np.unique(six)
        behind = np.load(f"{folder}/behind.npz")
        parts = {k[:-2]: trimesh.Trimesh(behind[k], behind[f"{k[:-2]}|f"], process=False) for k in behind.files if k.endswith("|v")}
        inner = surface[(out[surface] @ self.way > 0.3) & (np.linalg.norm(P[surface] - at, axis=1) < 90)]
        far, which = reach(P[inner] + 0.01 * self.way, self.way, parts)
        for k, name in enumerate(parts):
            if (which == k).any():
                self.names.append(name)
                rows += [(i, *-self.way, HARD * area[i], d, len(self.names) - 1, False) for i, d in zip(inner[which == k], far[which == k]) if d < 15]
        self.names.append("floor")
        front = surface[out[surface] @ self.way < -0.05]
        depth = P[front] @ self.way
        rows += [(i, *self.way, 300 * area[i], d, len(self.names) - 1, False) for i, d in zip(front, depth - depth.min()) if d < 20]
        rows = np.array(rows)
        self.corner, self.push, self.k, self.air, self.whose = rows[:, 0].astype(int), rows[:, 1:4], rows[:, 4], rows[:, 5], rows[:, 6].astype(int)
        self.pulls = rows[:, 7] > 0
        self.floor = self.whose == len(self.names) - 1
        self.soft = self.whose == self.names.index("battery_cradle") if "battery_cradle" in self.names else np.zeros(len(rows), bool)
        self.given = None
        self.turns, self.lever = False, self.P[self.corner][:, 2] - at[2]
        if alone:
            self.k[self.soft] = 0
        self.slot, self.diagonal = np.searchsorted(self.keys, self.key), np.searchsorted(self.keys, np.arange(self.size) * (self.size + 1))
        # places the springs link that no element does can't happen: a spring sits on one corner
        self.starts = np.searchsorted(self.keys, np.arange(self.size + 1) * self.size)

    def push_there(self, pushes):
        """Forces instead of the floor. Each is a place, how far it is spread up and down from there, and N in x, y and z."""
        self.k[self.floor], self.given = 0, np.zeros((self.n, 3))
        for x, y, z, tall, *force in pushes:
            away = self.P[self.six] - (x, y, z)
            away[..., 2] = np.maximum(abs(away[..., 2]) - tall, 0)
            tris = (np.linalg.norm(away, axis=2) < 5).all(1)
            assert tris.any(), f"nothing at {x, y, z}"
            a = self.P[self.six[tris, :3]]
            weight = np.bincount(self.six[tris, 3:].ravel(), np.repeat(np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1), 3), self.n)
            self.given += weight[:, None] / weight.sum() * np.array(force)
            print(f"   {np.round(force).tolist()} N with their middle at {np.round(weight @ self.P / weight.sum(), 1).tolist()}")
        self.given = self.given.ravel()

    def squeezed(self, depth):
        moved = self.u.reshape(-1, 3)[self.corner]
        near = -(moved * self.push).sum(1) - self.air + depth * self.floor
        if self.turns and (near[self.floor] > 0).any():  # it turns until its push has its middle at the height it should
            near[self.floor] -= self.lever[self.floor] * settle(lambda turn: (self.k * self.lever * np.maximum(near - turn * self.lever, 0))[self.floor].sum(), -0.3, 0.3)
        return np.where(self.pulls, near, np.maximum(near, 0))

    def step(self, depth, solver, tries=25):
        """Moves the floor to this depth and lets the plastic tear until nothing changes any more. With push_there() it is how many times
        those forces push."""
        before = None
        for turn in range(tries):
            F, e = self.strains()
            s = (e @ self.C) * self.left[..., None]
            B = np.empty((*self.N.shape[:2], 6, 10, 3))
            for k, (i, j) in enumerate(((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))):
                B[:, :, k] = self.N[..., i, None] * F[:, :, None, :, j] + (self.N[..., j, None] * F[:, :, None, :, i] if i != j else 0)
            B = (B @ self.L).reshape(*self.N.shape[:2], 6, 30)
            w = self.volume
            inner = np.einsum("eqkd,eqk,eq->ed", B, s, w, optimize=True)
            f = np.bincount(self.dof.ravel(), inner.ravel(), 3 * self.n)
            flat_b = (B * np.sqrt(w * self.left)[..., None, None]).reshape(len(B), 24, 30)
            K = flat_b.transpose(0, 2, 1) @ (np.kron(np.eye(4), self.C) @ flat_b)
            S3 = np.stack([s[..., i] for i in (0, 5, 4, 5, 1, 3, 4, 3, 2)], -1).reshape(*s.shape[:2], 3, 3)
            turned = np.einsum("eqni,eqij,eqmj,eq->enm", self.N, S3, self.N, w, optimize=True)
            for i in range(3):
                K[:, i::3, i::3] += turned
            data = np.bincount(self.slot, K.reshape(-1)[self.keep], len(self.keys))
            pen = self.squeezed(depth)
            on = np.flatnonzero(pen)
            for i in range(3):
                np.subtract.at(f, 3 * self.corner[on] + i, self.k[on] * pen[on] * self.push[on, i])
                for j in range(i, 3):
                    r, c = 3 * self.corner[on] + i, 3 * self.corner[on] + j
                    ok = self.free[r] & self.free[c]
                    key = self.new[r[ok]] * self.size + self.new[c[ok]]
                    np.add.at(data, np.searchsorted(self.keys, key), (self.k[on] * self.push[on, i] * self.push[on, j])[ok])
            if self.given is not None:
                f -= self.given * depth
            data[self.diagonal] += 1e-5
            A = csr_matrix((data, self.keys % self.size, self.starts), shape=(self.size, self.size))
            on = np.flatnonzero((pen > 0) & self.floor)
            if self.turns and len(on) > 1:  # the floor turns in one piece
                U = sum(np.bincount(3 * self.corner[on] + i, self.k[on] * self.lever[on] * self.push[on, i], 3 * self.n) for i in range(3))
                x, y = solve(solver, A, np.c_[f, U]).T
                x = x + y * (U @ x) / ((self.k[on] * self.lever[on] ** 2).sum() - U @ y)
            else:
                x = solve(solver, A, f[:, None])[:, 0]
            big = abs(x).max()
            self.u[self.free] -= x * min(1, 1.5 / max(big, 1e-9))
            worse = self.tear()
            floor = self.floor_force(depth)
            quiet = before is not None and abs(floor - before) < 0.005 * max(floor, 50) and big < 0.05
            before = floor
            if quiet and worse < STILL:
                break
        return turn + 1

    def tear(self):
        """Takes strength from every point that is stretched too far. It never gets it back. How much was lost, on average."""
        _, e = self.strains()
        x, y, z, yz, xz, xy = np.moveaxis(e @ self.C, -1, 0)  # the stress there would be without any damage
        along, across, shear, _ = self.limits
        q, tr = self.plastic.squash, x + y + z
        j2 = ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) / 2 + 3 * (yz**2 + xz**2 + xy**2)
        used = ((q - 1) * tr + np.sqrt((q - 1) ** 2 * tr**2 + 4 * q * j2)) / (2 * q) / along, np.sqrt((np.maximum(z, 0) / across) ** 2 + (yz**2 + xz**2) / shear**2)
        most = np.ones_like(self.left)
        for one, end in zip(used, self.end):
            over = np.maximum(one, 1)
            most = np.minimum(most, np.where(tr > 0, np.clip((end - over) / (end - 1), 0, 1), 1) / over)  # pressed plastic yields but doesn't tear
        new = np.minimum(self.left, np.maximum(most, GONE))
        new[(new < 0.02).sum(1) >= 2] = GONE  # an element torn at two of its four points tears, or the other two would hold the crack together
        hurt = new < 0.98
        change = float(((self.left - new) * self.volume).sum() / max(self.volume[hurt].sum(), 1.0))
        self.left = new
        return change

    def floor_force(self, depth):
        return float((self.k * self.squeezed(depth))[self.floor].sum())

    def shares(self, depth):
        """Who pushes on the covers: N in x, y and z, the middle of that push, and how far it reaches to both sides of it in y and z."""
        f, at, out = self.k * self.squeezed(depth), self.P[self.corner], {}
        for i, name in enumerate(self.names):
            mine = (self.whose == i) & (abs(f) > 0.01)
            if abs(f[mine]).sum() > 5:
                w = abs(f[mine]) / abs(f[mine]).sum()
                mid = w @ at[mine]
                out[name] = {"N": (f[mine] @ self.push[mine]).round(1).tolist(), "at": mid.round(1).tolist(), "wide": np.sqrt(w @ (at[mine] - mid) ** 2).round(1).tolist()[1:]}
        return out

    def too_near(self, depth):
        """mm that the covers have come closer to the cradle than there is air."""
        moved = self.u.reshape(-1, 3)[self.corner]
        near = (-(moved * self.push).sum(1) - self.air)[self.soft]
        return round(float(near.max()), 2), self.P[self.corner[self.soft][near.argmax()]].round(1).tolist()

    def cracks(self):
        """mm2 of torn plastic, and the same at each place, the worst first: {place: mm2}."""
        torn = np.where(self.left < 0.1, self.volume / self.band, 0).sum(1)
        middle, places, rest = self.P[self.T[:, :4]].mean(1), {}, torn.copy()
        while rest.max() > 0 and len(places) < 4:
            near = (np.linalg.norm(middle - middle[rest.argmax()], axis=1) < 12) & (rest > 0)
            places[str((rest[near] @ middle[near] / rest[near].sum()).round().astype(int).tolist())] = round(float(rest[near].sum()), 1)
            rest[near] = 0
        return float(torn.sum()), places


def solve(solver, A, b):
    """The same places are filled every time, so PARDISO has to look for a good order only once."""
    solver._check_A(A)
    if not getattr(solver, "ready", False):
        solver.set_phase(11)
        solver._call_pardiso(A, np.zeros((A.shape[0], 1), order="F"))
        solver.ready = True
    solver.set_phase(23)
    return solver._call_pardiso(A, np.asfortranarray(b))


def settle(much, low, high):
    """Where much(x), which only falls, passes through 0."""
    for _ in range(45):
        x = (low + high) / 2
        low, high = (x, high) if much(x) > 0 else (low, x)
    return (low + high) / 2


def main():
    parser = argparse.ArgumentParser(description="How hard can the floor push on the covers until they have broken through?")
    parser.add_argument("folder")
    parser.add_argument("cases", nargs="*", default=list(CASES))
    parser.add_argument("--print", dest="print_as", default="maker", choices=PRINT)
    parser.add_argument("--alone", action="store_true", help="as if the cradle weren't there. Then it says how much more air the cradle would need")
    parser.add_argument("--to", type=float, default=8.0, help="mm")
    parser.add_argument("--step", type=float, default=0.4, help="mm")
    parser.add_argument("--until", type=float, default=np.inf, help="N, stop when the floor pushes that hard")
    parser.add_argument("--middle", action="store_true", help="the floor turns so that its push stays at the height of the place it is aimed at")
    parser.add_argument("--push", type=float, nargs=7, action="append", help="X Y Z, mm it is spread up and down, and N in x, y and z. No floor then")
    parser.add_argument("--times", type=float, nargs="+", default=[0.5, 1.0], help="how many times these forces")
    parser.add_argument("--note", default="", help="goes into the name of the file")
    parser.add_argument("--fine", type=float, default=2.6, help="mm, the mesh where the floor comes in")
    parser.add_argument("--size", type=float, default=7.0, help="mm, the mesh elsewhere")
    args = parser.parse_args()
    for case in args.cases:
        t0 = time.time()
        body = Break(args.folder, case, args.print_as, args.size, args.fine, args.alone)
        print(f"{case}, {args.print_as}{', without the cradle' * args.alone}: {len(body.T)} tetrahedra, {time.time() - t0:.0f} s", flush=True)
        body.turns = args.middle
        if args.push:
            body.push_there(args.push)
        solver, curve = PyPardisoSolver(mtype=-2), []
        for depth in args.times if args.push else np.arange(args.step, args.to + 1e-6, args.step):
            turns = body.step(depth, solver)
            force = body.floor_force(depth)
            (torn, places), shares = body.cracks(), body.shares(depth)
            if args.push:
                force = depth * np.linalg.norm(np.sum(args.push, 0)[4:])
            curve.append({"mm": round(float(depth), 2), "N": round(force), "torn_mm2": round(torn, 1), "torn_at": places, "shares": shares, "cradle": body.too_near(depth) if body.soft.any() else None})
            print(f"  {depth:5.2f} {'times' if args.push else 'mm'} {force:6.0f} N, torn {torn:5.0f} mm2 {places}, {turns:2} turns, {time.time() - t0:.0f} s | cradle {curve[-1]['cradle']} | " + ", ".join(f"{k} {np.round(v['N']).astype(int).tolist()}" + (f" at {v['at']} +- {v['wide']}" if k == "battery_cradle" else "") for k, v in shares.items() if k != "floor"), flush=True)
            Path(args.folder, f"break_{case.replace(' ', '_')}_{args.print_as}{'_alone' * args.alone}{args.note}.json").write_text(json.dumps(curve))
            if force > args.until:
                break
        solver.free_memory(everything=True)


if __name__ == "__main__":
    main()
