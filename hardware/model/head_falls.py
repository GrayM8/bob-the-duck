# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""How often does a fall crack the head, and what goes first? In mm and N.

    uv run head_falls.py                 100 falls onto a hard floor
    uv run head_falls.py --rug           onto a rug
    uv run head_falls.py --threads 4     how many processors it may use, 8 if not given
    uv run head_falls.py --same-falls    judge the last falls again, without new ones
    uv run head_falls.py --save-springs  keep how the head gives, for training/head_springs.py, when the head has been drawn anew
    uv run head_falls.py --pictures      also a picture of the middle, a bad and the worst fall, in _out/head_falls
    uv run head_falls.py --map           also how hard every place of each part is ever used, over all falls and get-ups: where
                                         the head could be lighter, and where it must not. Takes twice as long

The first time takes about half an hour on 8 processors, after that only the falls and the judging are done again.
LOADS.md says what came out, under "The new head".

How it works:
1. head_parts.py draws the head's five printed parts: hood, back, floor (tray), deck, and face with carrier.
2. strength.py solves each of them for a push on every screw, on every place where two parts lean on each other, and on
   every place where the head can land. Then they are put together: faces only push, screws pull too, washers give.
3. That says how far each landing place gives, alone and together with its neighbors. The simulation has these springs too.
4. training/head_landings.py knocks the robot over, with the head landing on these springs.
5. The hardest moments of each fall go back onto the solved head. If a place of any part is over its strength, it cracks
   there. How large that place is says more than whether there is one: at a sharp inner corner a single point is over its
   strength long before anything can be seen. So what counts is a place of 5 mm and more, corner to corner.
"""

import argparse
import hashlib
import json
import os
import pickle
import subprocess
import sys
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import strength as S  # noqa: E402  (first, because it sets the number of threads)

import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

HERE = Path(__file__).parent
OUT = Path(os.environ.get("HEAD_FALLS", HERE / "_out" / "head_falls"))  # another folder can hold a head drawn differently
TRAINING = HERE.parents[1] / "training"
SPRINGS = TRAINING / "head_springs.json"
WARM = 40  # degrees C in the head

# Where the head can land: the part, the place on its left side, and the way out of it. The right side is the same.
LANDINGS = {
    "front upper corner": ("hood", (123, 79.5, 225.5), (0.75, 0.45, 0.45)),
    "high side corner": ("hood", (105, 97.5, 213), (0.3, 0.95, 0.2)),
    "low side corner": ("hood", (105, 97.5, 190), (0.35, 0.93, -0.1)),
    "low front corner": ("hood", (111.8, 91, 185.5), (0.75, 0.65, -0.05)),
    "corner cap": ("hood", (106, 77.5, 236), (0.3, 0.65, 0.7)),
    "floor's corner": ("tray", (111.3, 88.0, 182.2), (0.87, 0.39, -0.1)),
    "floor's slope": ("tray", (109.8, 82.6, 176.8), (0.86, 0.29, -0.42)),
    "chin": ("tray", (108.4, 62.8, 171.5), (0.91, 0.15, -0.39)),
    "rear corner": ("back", (-103.8, 51.1, 199.1), (-0.91, 0.41, 0.1)),
    "antenna hub": ("back", (-81.9, 70.34, 202.0), (0, 1, 0)),  # its flange lands on the ring of the back
    "face's corner": ("front", (107.5, 90.0, 183.3), (0.84, 0.41, -0.35)),
}
SIZE = {"hood": 4.0, "tray": 3.6, "back": 4.5, "front": 3.6}  # mm, how far the push spreads there
# Which way the floor usually pushes there. Elsewhere straight against the way out
USUAL = {"front upper corner": (-0.9, -0.09, -0.2), "high side corner": (-0.1, -0.91, -0.21), "low side corner": (-0.57, -0.8, 0.05), "low front corner": (-0.85, -0.34, 0.07), "corner cap": (-0.17, -0.63, -0.69)}

# How much more than our careful ASA it takes, along and across the layers, at 40 degrees. Sources are in LOADS.md
ASA_MAKER = 43.8 / 33, 32 / 18
PC, PC_MAKER = (40 / 33 * 0.89 / 0.87, 23 / 18 * 0.89 / 0.87), (53.4 / 33 * 0.89 / 0.87, 41.4 / 18 * 0.89 / 0.87)
ALL_MAKER = {part: ASA_MAKER for part in ("hood", "back", "tray", "deck", "front")}
STRENGTHS = {
    "careful numbers": {},
    "maker's numbers": ALL_MAKER,
    "careful, hood in PolyMax PC": {"hood": PC},
    "maker's, hood in PolyMax PC": {**ALL_MAKER, "hood": PC_MAKER},
    "careful, hood and back in PC": {"hood": PC, "back": PC},
    "maker's, hood and back in PC": {**ALL_MAKER, "hood": PC_MAKER, "back": PC_MAKER},
}
CRACK = 5  # mm, from where on a place over its strength counts as a crack


# ------------------------------------------------------------------ how the parts touch
def leaning(a: tuple, b: tuple, screws: np.ndarray) -> list[tuple]:
    """Where part b lies closely in front of part a, about every 14 mm: (place on a, place on b, the way from a to b, mm of air)."""
    samples = []
    for v, f in (a, b):
        mesh = trimesh.Trimesh(v, f, process=False)
        p, face = trimesh.sample.sample_surface(mesh, int(mesh.area), seed=0)  # one a mm²
        samples.append((p, mesh.face_normals[face]))
    (p, n), (q, m) = samples
    near = cKDTree(q).query_ball_point(p, 2.0, workers=-1)
    found = []
    for i, js in enumerate(near):
        if not js:
            continue
        d = q[js] - p[i]
        air = d @ n[i]
        off = np.linalg.norm(d - air[:, None] * n[i], axis=1)
        good = (off < 0.9) & (m[js] @ n[i] < -0.9) & (air > -0.3) & (air < 1.2)
        if good.any():
            k = np.flatnonzero(good)[off[good].argmin()]
            found.append((air[k], i, js[k]))
    if not found:
        return []
    at = np.array([p[i] for _, i, _ in found])
    # not at a screw, which has its own places, and not at an edge: a full circle of neighbors has to lean there too
    around = np.array([len(x) for x in cKDTree(at).query_ball_point(at, 2.5)])
    left = (around > 9) & (cKDTree(screws).query(at)[0] > 7.5)
    picked = []
    order = np.argsort([x[0] for x in found])  # the closest first
    for k in order:
        if left[k] and all(np.linalg.norm(at[k] - at[o]) > 14 for o in picked):
            picked.append(k)
    return [(p[found[k][1]], q[found[k][2]], n[found[k][1]], max(found[k][0], 0.0)) for k in picked]


def connections() -> tuple[dict, list, dict]:
    """What touches every part, for strength.py, the list of all joints between them, and which way each part is printed."""
    drawn = json.loads((OUT / "screws.json").read_text())
    holds = {part: {} for part in drawn["up"]}
    joints = []
    for s in drawn["screws"]:
        out, name = np.array(s["out"]), s["name"]
        over, under = s["over"], s["under"]
        soft = drawn["washer"] if s["soft"] else None
        if over:
            holds[over][name] = [S.Screw(tuple(s["at"]), tuple(out), 1.7, s["seat"], 0 if under else 4.3)]
        if under:
            holds[under][name] = [S.Thread(tuple(s["insert"]), tuple(-out), 2.1, 5.6, 0 if over else 4.3)]
        joints.append(dict(kind="screw", name=name, over=over, under=under, soft=soft))
        if over and under:  # round the screw the two press on each other, through the washer if there is one
            u = S.unit(np.cross(out, (1, 0, 0) if abs(out[0]) < 0.9 else (0, 1, 0)))
            for way in (u, -u, np.cross(out, u), -np.cross(out, u)):
                a, b = np.array(s["at"]) + 3.4 * way, np.array(s["insert"]) + 3.4 * way
                lean(holds, joints, name, over, under, a, b, -out, 0.0, 1.3, soft)
    mesh = {part: tuple(np.load(OUT / f"{part}.npz")[k] for k in "vf") for part in holds}
    places = np.array([s[k] for s in drawn["screws"] for k in ("at", "insert")])
    parts = list(holds)
    for i, a in enumerate(parts):
        for b in parts[i + 1 :]:
            for at_a, at_b, way, air in leaning(mesh[a], mesh[b], places):
                lean(holds, joints, f"{a} on {b}", a, b, at_a, at_b, way, air, 2.5)
    for part in parts:
        here = [S.Spot(at, out, 2.2 if name == "antenna hub" else SIZE[part]) for name, (on, at, out) in LANDINGS.items() if on == part]
        if here:
            holds[part]["ground"] = here
    return holds, joints, drawn["up"]


def lean(holds, joints, name, a, b, at_a, at_b, way, air, r, soft=None):
    """One place where a and b push on each other once their air is closed. way: from a to b."""
    numbers = []
    for part, at, out in ((a, at_a, -np.array(way)), (b, at_b, np.array(way))):
        dots = holds[part].setdefault(f"{name}, pressed", [])
        dots.append(S.Dot(tuple(at), tuple(out), r))
        numbers.append(len(dots) - 1)
    joints.append(dict(kind="lean", name=name, over=a, under=b, dots=numbers, air=float(air), soft=soft))


# ------------------------------------------------------------------ the whole head
MESH = {"hood": 5}  # mm, how fine the mesh is, 2.5 for the others. With 7 mm the stress at corners was averaged over up to 5 mm


def solved_part(name, holds, up):
    """One part, solved for a push on everything that touches it. Kept in _out/head_falls until anything about it changes."""
    how = S.Print(up=tuple(up))
    shape = (OUT / f"{name}.step").read_bytes().split(b"DATA;", 1)[-1]
    key = hashlib.sha256(shape + repr((holds, how, MESH)).encode() + Path(S.__file__).read_bytes()).hexdigest()
    file = OUT / f"{name}.pkl"
    if file.exists():
        with open(file, "rb") as f:
            if pickle.load(f) == key:
                return pickle.load(f)
    part = S.Part(str(OUT / f"{name}.step"), holds, S.MATERIALS["ASA"].at(WARM), how, size=MESH.get(name, 2.5), fine=1.6, name=name)
    file.write_bytes(pickle.dumps(key) + pickle.dumps(part))
    return part


class Head:
    """The five parts together. Every joint and every screw patch is one unknown force, a row. A row pushes its patches, and for
    the sum of all forces each part and each screw has to stay in balance."""

    def __init__(self):
        holds, joints, up = connections()
        self.part = {name: solved_part(name, holds[name], up[name]) for name in holds}
        self.names = list(self.part)
        self.rows = []
        self.bodies = len(self.names)  # that can move: the parts, and every screw between two of them
        for joint in joints:
            self.add(joint)
        n = len(self.rows)
        self.on = {name: np.zeros((len(p.patches), n)) for name, p in self.part.items()}  # which row pushes which patch
        self.balance = np.zeros((6 * self.bodies, n))
        for c, row in enumerate(self.rows):
            for name, k in row["patches"]:
                self.on[name][k, c] = 1
            for body, w in row["wrench"].items():
                self.balance[6 * body : 6 * body + 6, c] = w
        # how much every row gives: the parts themselves, the other side of the contact, and the washer
        self.gives = sum(self.on[x].T @ self.part[x].flex @ self.on[x] for x in self.names) + np.diag([r["give"] for r in self.rows])
        self.air = np.array([r["air"] for r in self.rows])
        self.pulls = np.array([r["pulls"] for r in self.rows])
        self.last = {}  # landing place: which rows were closed
        # the last mm beside a screw or a push has no real stress in this model
        self.false = {}
        for name, p in self.part.items():
            touched = np.concatenate([p.P[p.tris[q.tris]].reshape(-1, 3) for q in p.patches])
            self.false[name] = cKDTree(touched).query(p.P)[0] < 1.0

    def patches(self, part, owner, feature, kinds):
        return [k for k, p in enumerate(self.part[part].patches) if p.owner == owner and p.feature == feature and p.kind in kinds]

    def add(self, joint):
        wrench = lambda patch, sign=1: sign * np.r_[patch.push, np.cross(patch.at, patch.push)]
        over, under, name = joint["over"], joint["under"], joint["name"]
        if joint["kind"] == "lean":
            sides = []
            for part, dot in zip((over, under), joint["dots"]):
                (k,) = self.patches(part, f"{name}, pressed", dot, ("dot",))
                sides.append((part, k, self.part[part].patches[k]))
            give = 1 / (S.STIFF * min(p.area for *_, p in sides)) + (4 / joint["soft"] if joint["soft"] else 0)
            self.rows.append(dict(name=name, patches=[(x, k) for x, k, _ in sides], wrench={self.names.index(x): wrench(p) for x, _, p in sides}, air=joint["air"], pulls=False, give=give))
            return
        screw = None
        if over and under:  # a screw of its own between two parts, which can move sideways in its hole by 0.2 mm
            screw, self.bodies = self.bodies, self.bodies + 1
        for part, kinds in ((over, ("head", "wall", "face")), (under, ("thread", "face"))):
            found = self.patches(part, name, 0, kinds) if part else []
            held = sum(self.part[part].patches[k].kind in ("head", "face") for k in found) if part else 0
            for k in found:
                p = self.part[part].patches[k]
                body = {self.names.index(part): wrench(p)}
                if screw is not None:
                    body[screw] = wrench(p, -1)
                soft = held / joint["soft"] if joint["soft"] and p.kind in ("head", "face") else 0
                self.rows.append(dict(name=name, patches=[(part, k)], wrench=body, air=0.2 if p.kind == "wall" else 0.0, pulls=p.free, give=1 / (S.STIFF * p.area) + soft))

    def ground(self, forces: dict) -> tuple[dict, np.ndarray]:
        """The floor's forces on every patch of every part, and on every part as a whole."""
        whole = np.zeros(6 * self.bodies)
        on = {name: np.zeros(len(p.patches)) for name, p in self.part.items()}
        for landing, force in forces.items():
            part = LANDINGS[landing][0]
            number = [x for x, (p, *_) in LANDINGS.items() if p == part].index(landing)
            b = 6 * self.names.index(part)
            for k in self.patches(part, "ground", number, ("spot",)):
                p = self.part[part].patches[k]
                push = p.push @ np.asarray(force, float)
                on[part][k] += push
                whole[b : b + 6] += push * np.r_[p.push, np.cross(p.at, p.push)]
        return on, whole

    def push(self, forces: dict) -> dict:
        """The floor pushes with these forces, {landing place: N}. Finds which joints close and what goes through them."""
        ground, whole = self.ground(forces)
        gap = self.air + sum(self.on[x].T @ (self.part[x].flex @ ground[x]) for x in self.names)
        size = max(np.linalg.norm(whole.reshape(-1, 6)[:, :3].sum(0)), 1e-6)
        loose = np.diag(1e-7 * np.tile([1, 1, 1, 30, 30, 30], self.bodies) ** 2)
        top = max(forces, key=lambda x: np.linalg.norm(forces[x]))  # start from what was closed the last time he landed there
        closed, seen = self.last.get(top, self.pulls | (self.air <= 0)), set()
        for turn in range(600):
            j = np.flatnonzero(closed)
            K = np.block([[self.gives[np.ix_(j, j)], self.balance[:, j].T], [self.balance[:, j], -loose]])
            x = np.linalg.solve(K, np.r_[-gap[j], -whole])
            force = np.zeros(len(gap))
            force[j] = x[: len(j)]
            move = x[len(j) :]
            open_ = gap + self.gives @ force + self.balance.T @ move
            new = (closed & (force > -1e-6 * size)) | (~closed & (open_ < -1e-6)) | self.pulls
            if (new == closed).all():
                break
            if new.tobytes() in seen or turn > 40:  # going in circles: change only the worst one
                bad = np.flatnonzero(new != closed)
                worst = bad[np.where(closed[bad], -force[bad] / size, -open_[bad]).argmax()]
                new = closed.copy()
                new[worst] = ~new[worst]
            seen.add(new.tobytes())
            closed = new
        else:
            print("   one push didn't settle, its numbers are rough")
        self.last[top] = closed
        return dict(ground=ground, whole=whole, move=move, on={x: self.on[x] @ force + ground[x] for x in self.names})

    def moves(self, result: dict, landing: str, way) -> float:
        """How far a landing place moves along `way` in this state, mm."""
        there, whole = self.ground({landing: way})
        return float(sum((self.part[x].flex @ result["on"][x]) @ there[x] for x in self.names) + whole @ result["move"])

    def used(self, result: dict) -> dict:
        """The share of its strength that every part uses at its worst point, for every set of strengths: {set: {part: (share, place)}}"""
        out = {name: {} for name in STRENGTHS}
        for x, part in self.part.items():
            along, across = (u[0] for u in part.use(result["on"][x]))
            for name, more in STRENGTHS.items():
                a, c = more.get(x, (1, 1))
                u = np.maximum(along / a, across / c)
                u[self.false[x]] = 0
                out[name][x] = float(u.max()), part.P[u.argmax()].round(1).tolist()
        return out

    def crack(self, result: dict, part: str, strength: str) -> float:
        """How large the largest place of this part is that is over its strength, in mm from corner to corner."""
        a, c = STRENGTHS[strength].get(part, (1, 1))
        along, across = (u[0] for u in self.part[part].use(result["on"][part]))
        over = np.maximum(along / a, across / c) > 1
        points = self.part[part].P[over & ~self.false[part]]
        if len(points) < 2:
            return 0.0
        tree = cKDTree(points)
        n, place = connected_components(tree.sparse_distance_matrix(tree, 2.5), directed=False)  # the mesh is up to 2 mm wide there
        return max(float(np.linalg.norm(np.ptp(points[place == k], axis=0))) for k in range(n))

    def springs(self) -> dict:
        """mm that every landing place gives for 1 N on itself and on each other place, at 120 N."""
        ways = {name: S.unit(USUAL.get(name, -np.array(out))) for name, (_, _, out) in LANDINGS.items()}
        C = np.zeros((len(ways), len(ways)))
        for j, (name, way) in enumerate(ways.items()):
            r = self.push({name: 120 * way})
            C[:, j] = [self.moves(r, other, w) / 120 for other, w in ways.items()]
        C = (C + C.T) / 2
        assert np.linalg.eigvalsh(C).min() > -1e-3, "the head's springs would push the wrong way"
        parts, places, _ = zip(*LANDINGS.values())
        return dict(names=np.array(list(LANDINGS)), part=np.array(parts), at=np.array(places, float), gives=C)

    def takes(self, landing: str) -> float:
        """N on one landing place until something cracks, with the careful numbers."""
        way = S.unit(USUAL.get(landing, -np.array(LANDINGS[landing][2])))
        low, high = 0.0, 1500.0
        for _ in range(12):
            middle = (low + high) / 2
            use = max(u for u, _ in self.used(self.push({landing: middle * way}))["careful numbers"].values())
            low, high = (middle, high) if use < 1 else (low, middle)
        return low


# ------------------------------------------------------------------ the falls
_head = None  # of one process of judge()


def _open():
    global _head
    _head = Head()


def _landed(moments: list):
    """For every moment and side: the forces on the landing places, and the largest push that hit none of them."""
    names, parts = list(LANDINGS), np.array([p for p, *_ in LANDINGS.values()])
    at = np.array([p for _, p, _ in LANDINGS.values()], float)
    for moment in moments:  # part, force, place of everything that touches the floor
        for side in (1, -1):  # the two sides hardly feel each other, so each is judged as the left one
            forces, missed = {}, 0.0
            for part, force, place in moment:
                force, place = np.array(force) * [1, side, 1], np.array(place) * [1, side, 1]
                if place[1] < 0:
                    continue
                far = np.where(parts == part, np.linalg.norm(at - place, axis=1), 1e9)
                if far.min() > 20:
                    missed = max(missed, float(np.linalg.norm(force)))
                else:
                    name = names[far.argmin()]
                    forces[name] = forces.get(name, 0) + force
            yield {name: f for name, f in forces.items() if np.linalg.norm(f) > 3}, missed


def _hardest(moments: list) -> dict:
    """The hardest of these moments for every set of strengths, and the largest push that hit none of the landing places."""
    best, missed = {}, 0.0
    most = {name: dict.fromkeys(_head.names, 0.0) for name in STRENGTHS}  # of every part, whichever moment is its hardest
    for forces, off in _landed(moments):
        missed = max(missed, off)
        if not forces:
            continue
        hardest = max(forces, key=lambda n: np.linalg.norm(forces[n]))
        push = float(np.linalg.norm(sum(forces.values())))
        for name, used in _head.used(_head.push(forces)).items():
            part = max(used, key=lambda p: used[p][0])
            most[name] = {p: max(most[name][p], round(used[p][0], 3)) for p in used}
            if name not in best or used[part][0] > best[name]["used"]:
                best[name] = dict(used=used[part][0], part=part, at=used[part][1], landing=hardest, push=push, forces=forces)
    for name, b in best.items():
        b["all"] = most[name]
        result = _head.push(b["forces"]) if b["used"] > 1 else None
        b["mm"] = {part: round(_head.crack(result, part, name), 1) if result and most[name][part] > 1 else 0.0 for part in _head.names}
    if missed < 100 or missed < max((b["push"] for b in best.values()), default=0):
        missed = 0
    return dict(best=best, missed=missed)


def judge(falls: list, processes: int) -> dict:
    """{"fall" or "getup": one entry for every event}. Every process takes about 1 GB."""
    with get_context("spawn").Pool(processes, _open) as pool:
        return {phase: pool.map(_hardest, [event[phase] for event in falls if phase in event], chunksize=2) for phase in ("fall", "getup")}


def _uses(moments: list) -> dict:
    """How much of its strength every place of every part uses at most, with the careful numbers."""
    most = {part: np.zeros(len(_head.part[part].P)) for part in _head.names}
    for forces, _ in _landed(moments):
        if not forces:
            continue
        on = _head.push(forces)["on"]
        for part in most:
            most[part] = np.maximum(most[part], np.maximum(*(u[0] for u in _head.part[part].use(on[part]))))
    return most


def draw_map(head: Head, falls: list, processes: int):
    """Where is plastic idle? map.npz has the numbers (points P, triangles, use), and there is a picture of every part."""
    with get_context("spawn").Pool(processes, _open) as pool:
        found = pool.map(_uses, [event[phase] for event in falls for phase in ("fall", "getup") if phase in event], chunksize=2)
    print("\n| Part | Its surface that never uses more than 20% of its strength | 40% | 70% |\n|---|---|---|---|")
    keep = {}
    for part in head.names:
        body = head.part[part]
        use = np.max([one[part] for one in found], axis=0)
        use[head.false[part]] = 0
        use = np.maximum(use, use[cKDTree(body.P).query(body.P * [1, -1, 1])[1]])  # every hit counts as one on the left, but he falls to both sides
        corners = body.P[body.tris]
        area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
        print(f"| {part} | " + " | ".join(f"{area[use[body.tris].max(1) < limit].sum() / area.sum():.0%}" for limit in (0.2, 0.4, 0.7)) + " |")
        body.picture(OUT / f"map-{part}.png", use, f"{part}: hardest use ever in {len(falls)} falls and the get-ups after them", limit=1.0)
        keep |= {f"{part}_P": body.P, f"{part}_tris": body.tris, f"{part}_use": use}
    np.savez_compressed(OUT / "map.npz", **keep)


def show(head: Head, judged: dict, rug: bool, pictures: bool) -> dict:
    """Print the tables of LOADS.md and return the numbers."""
    result = dict(floor="rug" if rug else "hard floor")
    for phase, events in judged.items():
        n = len(events)
        print(f"\n{n} {'falls' if phase == 'fall' else 'get-ups'} onto a {result['floor']}\n\n| Strength | Middle, margin | 1 in 10, margin | A crack of {CRACK} mm or more | of 10 mm or more | A point over its strength |\n|---|---|---|---|---|---|")
        for name in STRENGTHS:
            used = np.array([e["best"][name]["used"] if e["best"] else 1e-3 for e in events])
            long = np.array([max(e["best"][name]["mm"].values()) if e["best"] else 0.0 for e in events])
            row = dict(middle=1 / np.percentile(used, 50), bad=1 / np.percentile(used, 90), cracks=(long >= CRACK).mean(), cm=(long >= 10).mean(), point=(used > 1).mean(), events=n)
            result[f"{phase}, {name}"] = {k: round(float(v), 3) for k, v in row.items()}
            print(f"| {name} | {row['middle']:.2f} | {row['bad']:.2f} | {row['cracks']:.0%} | {row['cm']:.0%} | {row['point']:.0%} |")
        careful = [e["best"]["careful numbers"] for e in events if e["best"]]
        maker = [e["best"]["maker's numbers"] for e in events if e["best"]]
        broken = [b for b in careful if max(b["mm"].values()) >= CRACK]
        second = sum(sum(x >= CRACK for x in b["mm"].values()) > 1 for b in broken)
        print(f"\nCareful numbers: in {second} of the {len(broken)} that crack something, a second part cracks too.\n\n| Part | Cracks, of {n} | Its cracks, mm: middle, longest | By the maker's numbers |\n|---|---|---|---|")
        for part in head.names:
            long = [b["mm"][part] for b in careful if b["mm"][part] >= CRACK]
            row = [len(long), round(float(np.median(long or [0]))), round(max(long, default=0)), sum(b["mm"][part] >= CRACK for b in maker)]
            result[f"{phase}, {part}"] = row
            print(f"| {part} | {row[0]} | {row[1]}, {row[2]} | {row[3]} |")
        spots = Counter((b["part"], *(int(20 * round(x / 20)) for x in np.abs(b["at"]) * [np.sign(b["at"][0]) or 1, 1, 1])) for b in broken)
        print("\nWhere, within about 10 mm, left and right together: " + "; ".join(f"{part} {tuple(at)} {k} times" for (part, *at), k in spots.most_common(8)))
        print(f"In {sum(e['missed'] > 0 for e in events)} of {n} the hardest hit was at a place that isn't judged.")
        if phase == "fall":
            print("\n| Place | Falls | Takes |\n|---|---|---|")
            hits = Counter(b["landing"] for b in careful)
            for name in sorted(LANDINGS, key=lambda x: -hits[x]):
                takes = head.takes(name)
                result[f"takes, {name}"] = round(takes)
                print(f"| {name} | {hits[name]} | {takes:.0f} N |")
        careful.sort(key=lambda b: b["used"])
        for word, share in (("middle", 0.5), ("bad", 0.9), ("worst", 1.0)) if pictures and careful else ():
            b = careful[min(int(share * len(careful)), len(careful) - 1)]
            part = head.part[b["part"]]
            on = head.push(b["forces"])["on"][b["part"]]
            shares = np.maximum(*(u[0] for u in part.use(on)))
            shares[head.false[b["part"]]] = 0
            part.picture(OUT / f"{phase}-{word}.png", shares, f"{b['part']}, {phase}, {word}: {b['push']:.0f} N on the {b['landing']}, uses {b['used']:.2f} of its strength", b["at"], on, limit=1.0)
    return result


def main():
    a = argparse.ArgumentParser(description="How often does a fall crack the head?")
    a.add_argument("--falls", type=int, default=100)
    a.add_argument("--rug", action="store_true")
    a.add_argument("--threads", type=int, default=S.THREADS)
    a.add_argument("--same-falls", action="store_true")
    a.add_argument("--save-springs", action="store_true")
    a.add_argument("--pictures", action="store_true")
    a.add_argument("--map", action="store_true")
    a = a.parse_args()
    if a.threads != S.THREADS:  # it has to be known before numpy starts
        sys.exit(subprocess.run([sys.executable, *sys.argv], env=os.environ | {"THREADS": str(a.threads)}).returncode)
    if "HEAD_FALLS" not in os.environ:
        subprocess.run(["uv", "run", "head_parts.py"], cwd=HERE, check=True, stderr=subprocess.DEVNULL)
    head = Head()
    springs = head.springs()
    print("One landing place alone gives 1 mm for: " + ", ".join(f"{n} {1 / c:.0f} N" for n, c in zip(springs["names"], np.diag(springs["gives"]))))
    known = json.loads(SPRINGS.read_text(encoding="utf-8"))
    rows = {k: json.dumps(np.round(v, 5).tolist() if v.dtype.kind == "f" else v.tolist()) for k, v in springs.items()}
    text = "{\n" + ",\n".join(f' "{k}": {v}' for k, v in rows.items()).replace("], [", "],\n  [") + "\n}\n"
    (OUT / "springs.json").write_text(text, encoding="utf-8")
    if a.save_springs:
        SPRINGS.write_text(text, encoding="utf-8", newline="\n")
        print(f"kept in {SPRINGS.name}. The loads of all parts depend on it, so judge_frame.py records them again")
    elif known["names"] != list(LANDINGS) or abs(np.array(known["gives"]) / springs["gives"].diagonal().max() - springs["gives"] / springs["gives"].diagonal().max()).max() > 0.1:
        print("The head gives differently than training/head_springs.json says. Try --save-springs")
    landings = OUT / "landings.pkl"
    if not a.same_falls:
        subprocess.run(["uv", "run", "head_landings.py", str(landings), "--springs", str(OUT / "springs.json"), "--falls", str(a.falls), "--workers", str(a.threads), *(["--rug"] if a.rug else [])], cwd=TRAINING, check=True)
    falls, processes = pickle.loads(landings.read_bytes()), max(1, a.threads // 3)
    result = show(head, judge(falls, processes), a.rug, a.pictures)
    (OUT / f"{'rug' if a.rug else 'hard'}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    if a.map:
        draw_map(head, falls, processes)


if __name__ == "__main__":
    main()
