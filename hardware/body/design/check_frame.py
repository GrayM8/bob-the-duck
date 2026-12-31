# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#     "build123d==0.15.0", "trimesh==5.2.6", "python-fcl==0.7.0.11", "manifold3d==4.0.0", "scipy==1.18.1", "numpy==2.6.0",
# ]
# ///
"""Checks a new design for any of our frame parts against frame_spec.py. It looks only at what the part has to do, not at its shape.

    uv run design.py --no-pictures --no-check                 once, to place the rest of the robot in _out/
    uv run check_frame.py right_shin_plate=mine.step          one part
    uv run check_frame.py right_shin_plate=mine.step@+y       and it prints with the robot's +y pointing up
    uv run check_frame.py trunk_bottom=a.step trunk_top_front=b.step       several, also against each other
    uv run check_frame.py trunk_top_front+trunk_top_back=one.step          one solid that does two jobs
    uv run check_frame.py --old                               the trunk and head parts we have now

Shapes are STEP or BREP files in robot coordinates: mm, x forward, y to the robot's left, z up. --moved file.json moves the
screws that are ours to choose, for example {"J1": [[10, 8, 44.79], [10, -8, 44.79]], "sensor": [-2, 0, 0]}: new places for a
joint between our own parts, or a shift for a board. "change" in it gives a screw other values, for example {"change": {"J1.3":
{"hold": "trunk_top_back", "middle": "trunk_top_front", "thick": 4.1}}}. --swap battery_cradle=new.step checks against a new shape
of a part we don't check here. --supports allows printed supports. Ends with exit code 1 if anything fails.
"""
import ast, json, math, pickle, sys
from fnmatch import fnmatch
from functools import cached_property
from itertools import product
from pathlib import Path
import fcl, manifold3d, numpy as np
from scipy import ndimage
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from build123d import Box, Face, Plane, Pos, Rot, Solid, Vector, import_brep, import_step
from nanocct.BRepClass3d import BRepClass3d_SolidClassifier
from nanocct.gp import gp_Dir, gp_Lin, gp_Pnt
from nanocct.IntCurvesFace import IntCurvesFace_ShapeIntersector
from nanocct.TopAbs import TopAbs_State
import frame_spec as spec
from frame_spec import BENCH, FIT, FREE, GOES_IN, INSERT, INTO, KEEP_OUT, ORDER, PARTS, SCREW, SCREWS, SEATS, SENSOR, SERVOS, TURN, WALL, WASHER, replace

HERE = Path(__file__).parent
X, Y, Z = (np.eye(3)[i] for i in range(3))
OLD = [n for n in PARTS if n.startswith("trunk")]   # the parts we have now that still do the same job. The lower legs and the head's bearing holder changed
THIN_AREA = 8           # mm2, largest single thin spot that is let through, for the odd corner beside a hole
RING = 1.6   # least plastic under a screw head, all the way round
BRIDGE, HANG = 20, 30   # longest bridge in mm and largest unsupported area in mm2 without printed supports
BED = 256               # mm, the smaller of the two printers


# ------------------------------------------------------------------ shapes
def block(a, b): a, b = np.minimum(a, b), np.maximum(a, b); return Pos(*((a + b) / 2)) * Box(*(b - a))
def rod(a, b, d): a, b = np.array(a, float), np.array(b, float); return Solid.make_cylinder(d / 2, float(np.linalg.norm(b - a)), Plane(origin=tuple(a), z_dir=tuple(b - a)))
def solid(q):
    if isinstance(q, spec.Turned): return Pos(*q.about) * Rot(0, -q.degrees, 0) * Pos(*(-x for x in q.about)) * block(q.box.lo, q.box.hi)
    return block(q.lo, q.hi) if isinstance(q, spec.Box) else rod(q.a, q.b, q.d)
def shifted(q, by):
    if not any(by): return q
    return spec.Box(tuple(np.add(q.lo, by)), tuple(np.add(q.hi, by))) if isinstance(q, spec.Box) else spec.Rod(tuple(np.add(q.a, by)), tuple(np.add(q.b, by)), q.d)
def swept(q, way):
    """All the room a box or rod passes through when it is pushed this way, along one of the axes."""
    way = np.array(way, float)
    if isinstance(q, spec.Box): return [spec.Box(tuple(np.minimum(q.lo, q.lo + way)), tuple(np.maximum(q.hi, q.hi + way)))]
    a, b = np.array(q.a), np.array(q.b); axis = (b - a) / np.linalg.norm(b - a); along = axis @ way
    if abs(along) > 1e-6: return [spec.Rod(tuple(a + way * (along < 0)), tuple(b + way * (along > 0)), q.d)]
    side = np.abs(np.cross(axis, way)) / np.linalg.norm(way) * q.d / 2; middle = spec.Box(tuple(np.minimum(a, b) - side), tuple(np.maximum(a, b) + side)); return [q, shifted(q, way), *swept(middle, way)]


# ------------------------------------------------------------------ how the robot moves
def constant(name):
    """A table from training/sim.py, without loading the simulator."""
    tree = ast.parse((HERE.parents[2] / "training" / "sim.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == name)
TREE = {"neck_lower": ("trunk", "neck_pitch"), "neck_upper": ("neck_lower", "head_pitch"), "neck_yaw": ("neck_upper", "head_yaw"), "head": ("neck_yaw", "head_roll")}
for s in ("left", "right"): TREE |= {f"{s}_{b}": (f"{s}_{p}".replace(f"{s}_trunk", "trunk"), f"{s}_{j}") for b, p, j in (("hip", "trunk", "hip_yaw"), ("bracket", "hip", "hip_roll"), ("thigh", "bracket", "hip_pitch"), ("shin", "thigh", "knee"), ("foot", "shin", "ankle"))}
SWEEPS = {   # body the part is on: joints to turn, with how many stops each. Joints further away can't bring anything closer to it
    "trunk": [{f"{s}_hip_yaw": 7, f"{s}_hip_roll": 7, f"{s}_hip_pitch": 9, f"{s}_knee": 3} for s in ("left", "right")] + [{"neck_pitch": 15, "head_pitch": 7, "head_yaw": 5}],
    "left_shin": [{"left_knee": 41}, {"left_ankle": 41}], "right_shin": [{"right_knee": 41}, {"right_ankle": 41}], "left_foot": [{"left_ankle": 41}], "right_foot": [{"right_ankle": 41}], "head": [{"head_roll": 15, "head_yaw": 9, "head_pitch": 5}],
}


class Robot:
    """Everything around the six parts, from design.py."""
    def __init__(s):
        file = HERE / "_out" / "design.pkl"
        if not file.exists(): sys.exit("Run `uv run design.py --no-pictures --no-check` first: it places the rest of the robot.")
        model = HERE.parents[1] / "model"; drawn_by = HERE / "design.py", HERE / "kit.py", model / "robot.py", model / "parts" / "head.py", model / "parts" / "head_shell.py"
        newer = [f.name for f in drawn_by if f.exists() and f.stat().st_mtime > file.stat().st_mtime]
        if newer: print(f"WATCH OUT: the robot around the parts is older than {', '.join(newer)}. Run `uv run design.py --no-pictures --no-check` to place it anew.")
        d = pickle.load(open(file, "rb")); s.limits = constant("LIMITS"); s.zero = {b: frame(*f) for b, f in d["base"]["zero"].items()}
        s.pieces = {n: (p["body"], np.asarray(p["v"], float), np.asarray(p["f"], int), p["kind"]) for n, p in d["pieces"].items()}
        s.mirror_left_leg()
        s.geo = {n: bvh(v, f) for n, (_, v, f, _) in s.pieces.items()}
    def mirror_left_leg(s):
        """The left lower leg as the right one's mirror image, and without the published shin plates and spacers that ours replace."""
        inner = [n for n, (b, *_) in s.pieces.items() if b.endswith("_shin") and ("_sheet" in n or "leg_spacer" in n)] + [n for n, (b, _, _, k) in s.pieces.items() if b in ("left_thigh", "left_shin") and k == "skeleton" and n not in PARTS]
        for n in inner: s.pieces.pop(n, None)
        for n, (b, v, f, k) in list(s.pieces.items()):
            if b in ("right_thigh", "right_shin") and k == "skeleton" and n not in PARTS: s.pieces[n.replace("right_", "left_", 1)] = b.replace("right_", "left_"), v * [1, -1, 1], f[:, ::-1], k
    def around(s, given):
        """Every piece, with the new parts that today's robot doesn't have yet."""
        return s.pieces if given == "old" else {**s.pieces, **{n: (PARTS[n], *p.mesh, "skeleton") for n, p in given.items() if n not in s.pieces}}
    def moves(s, own, q):
        """How every other body moves as seen from one body, for these joint angles."""
        F = {"trunk": s.zero["trunk"]}
        for b, (parent, joint) in TREE.items():
            c, n = math.cos(q.get(joint, 0)), math.sin(q.get(joint, 0)); F[b] = F[parent] @ np.linalg.inv(s.zero[parent]) @ s.zero[b] @ frame([[c, -n, 0], [n, c, 0], [0, 0, 1]], (0, 0, 0))
        M = {b: F[b] @ np.linalg.inv(s.zero[b]) for b in F}; back = np.linalg.inv(M[own]); return {b: back @ m for b, m in M.items()}


def frame(R, p): M = np.eye(4); M[:3, :3] = R; M[:3, 3] = p; return M
def bvh(v, f): m = fcl.BVHModel(); m.beginModel(len(v), len(f)); m.addSubModel(v, f); m.endModel(); return m
def spot(p): return "(" + ", ".join(f"{x:.1f}" for x in p) + ")"
def common(part, shapes):
    """Exact volume that a part shares with some shapes, and its middle."""
    v, c = 0.0, np.zeros(3)
    for t in (solid(q) if isinstance(q, (spec.Box, spec.Rod, spec.Turned)) else q for q in shapes):
        for k in (part & t).solids() if (part & t) else []: v += k.volume; c += k.volume * np.array(tuple(k.center()))
    return v, c / v if v else c


class Part:
    """A solid to look at with straight lines (exact) and as fine triangles (0.01 mm)."""
    def __init__(s, shape):
        s.whole = shape; s.solid = shape.solids()[0] if len(shape.solids()) == 1 else shape
        s.cut = IntCurvesFace_ShapeIntersector(); s.cut.Load(s.solid.wrapped, 1e-6); s.where = BRepClass3d_SolidClassifier(s.solid.wrapped)
    def inside(s, p): s.where.Perform(gp_Pnt(*map(float, p)), 1e-7); return s.where.State() == TopAbs_State.TopAbs_IN
    @cached_property
    def mesh(s): v, f = s.solid.tessellate(.01, .1); return np.array([tuple(p) for p in v], float), np.array(f, int)
    @cached_property
    def bvh(s): return bvh(*s.mesh)
    def runs(s, p, d, lo, hi):
        """Where a line is inside the plastic: (from, to) in mm along d, measured from p."""
        p, d = np.array(p, float), np.array(d, float); s.cut.Perform(gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*map(float, d))), lo, hi)
        t = [lo] + sorted(s.cut.WParameter(i) for i in range(1, s.cut.NbPnt() + 1)) + [hi]; out = []
        for a, b in zip(t, t[1:]):
            if b - a > 1e-5 and s.inside(p + d * (a + b) / 2):
                if out and a - out[-1][1] < 1e-5: out[-1][1] = b
                else: out.append([a, b])
        return out


def ring(way, n=24, turn=.013):
    """Unit vectors square to way."""
    way = np.array(way, float); a = X if abs(way[0]) < .9 else Y; u = np.cross(way, a); u /= np.linalg.norm(u); w = np.cross(way, u)
    return [u * math.cos(k) + w * math.sin(k) for k in np.arange(n) * 2 * math.pi / n + turn]


# ------------------------------------------------------------------ the checks. Each yields (state, what, words)
OK, BAD, NOTE = "ok", "FAIL", "note"
def judge(good, what, words): return OK if good else BAD, what, words


def check_solid(part):
    n, b = len(part.whole.solids()), part.whole.bounding_box(); gaps = open_edges(*part.mesh)
    yield judge(n == 1 and part.whole.is_valid and part.whole.is_manifold and not len(gaps), "SOLID", f"{n} piece{'s' * (n != 1)}, {part.whole.volume / 1000:.1f} cm3, {b.size.X:.1f} x {b.size.Y:.1f} x {b.size.Z:.1f} mm" + (", but NOT a valid solid" if not part.whole.is_valid else "") + (", but its surface does NOT close" if not part.whole.is_manifold else "") + (f", but it does NOT close when turned into triangles for printing, for example at {spot(gaps[0])}" if len(gaps) else ""))
    if max(b.size.X, b.size.Y, b.size.Z) > BED: yield BAD, "SOLID", f"too long for the {BED} mm bed"
def open_edges(v, f):
    """Middles of triangle edges that don't have exactly one partner."""
    i = np.unique(np.round(v, 4), axis=0, return_inverse=True)[1].reshape(-1)[f]; keep = (i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2]); i, f = i[keep], f[keep]
    e = np.sort(np.vstack([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]]), 1); w = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); _, first, count = np.unique(e, axis=0, return_index=True, return_counts=True)
    return v[w[first[count % 2 == 1]]].mean(1)


def check_head(part, s, notes):
    """The side the screw passes through: hole, seat for the head, wall, and a clear way in for the screwdriver."""
    _, lengths, least, most = INTO[s.into]; kind, lengths = s.kind, s.lengths or lengths; k = SCREW[kind]; at, way = np.array(s.at, float), np.array(s.way, float); around = ring(way); bad = []
    under = [part.runs(at + u * k["press"], way, -45, 6) for u in around]
    near = [min(r, key=lambda q: abs(q[1])) for r in under if r and min(abs(q[1]) for q in r) < 1.5]
    if len(near) < (s.round - .1) * len(around): yield BAD, s.id, f"no solid ring for the screw head at {spot(at)}: {len(near)} of {len(around)} spots {k['press']} mm from the axis have plastic that ends at the meeting face"; return
    top, end = np.array([q[0] for q in near]), np.array([q[1] for q in near]); seat, face = float(np.median(top)), float(np.median(end)); grip = s.washer - seat
    if np.ptp(top) > .1: bad.append(f"the seat under the head is not flat (it varies by {np.ptp(top):.2f} mm)")
    if not s.gap[0] <= -face <= s.gap[1] or np.ptp(end) > .06: bad.append(f"its face sits {abs(face):.2f} mm {'short of' if face < 0 else 'past'} where it should meet the other side{'' if np.ptp(end) <= .06 else ', and is not flat there'}")
    whole = [any(abs(q[0] - seat) < .15 and q[1] - q[0] > min(RING, grip) - .02 for q in r) for r in under]
    if sum(whole) < s.round * len(whole): bad.append(f"the ring under the screw head is cut open: {len(whole) - sum(whole)} of {len(whole)} spots have less than {min(RING, grip):.1f} mm of plastic")
    middle = at + way * (seat + face) / 2; hits = [part.runs(middle, u, 0, 30) for u in around]; radius = np.array([h[0][0] if h else np.inf for h in hits]); wall = np.array([h[0][1] - h[0][0] if h else 0 for h in hits])
    lo, _, hi = k["hole"]; across = 2 * float(np.median(radius)); narrow, wide = 2 * radius.min(), 2 * np.quantile(radius, s.round - .15)
    if narrow < lo - .01: bad.append(f"the hole is only {narrow:.2f} mm round this axis, wants {lo} to {hi} (too small or off by up to {(across - narrow) / 2:.2f} mm)")
    elif wide > hi + .01: bad.append(f"the hole is {wide:.2f} mm wide, wants {lo} to {hi}")
    if (thin := np.quantile(wall, 1 - s.round)) < k["wall"] - .01: bad.append(f"only {thin:.2f} mm of wall round the hole, wants {k['wall']}")
    grip += s.thick + k.get("cone", 0); fits = [L for L in lengths if least - .02 <= L - grip <= (most or 99) + .02]
    if most is None: depth = notes.get(("depth", s.id), 6.7); most = depth - .2; fits = [L for L in lengths if least <= L - grip <= most]
    if not fits: L = min(lengths, key=lambda L: abs(L - grip - (least + most) / 2)); bad.append(f"grips {grip:.2f} mm, so a {kind}x{L} reaches {L - grip:.2f} mm into the {s.into}: wants {least} to {most:.1f}")
    v, c = common(part.solid, driver(s, seat - k.get("cone", 0), max(k["room"], WASHER[0] + .3) if s.washer else k["room"]))
    if v > .3: bad.append(f"the screw head or driver runs into the part itself ({v:.0f} mm3 round {spot(c)})")
    yield judge(not bad, s.id, "; ".join(bad) or f"{kind}x{fits[0]} into the {s.into}: hole {across:.2f}, grip {grip:.2f}{' with its washer' * bool(s.washer)}, reaches {fits[0] - grip:.2f} mm"); notes["seat", s.id] = seat
    notes.setdefault("heads", {})[s.id] = rod(at + way * seat, at + way * (seat - s.washer - k["head"][1]), k["head"][0])


def driver(s, seat, room):
    """Head and straight driver: as wide as the head's pocket for 55 mm, then a hand-sized handle."""
    at, way = np.array(s.at, float) + np.array(s.way, float) * (seat - .02), np.array(s.way, float)
    return [rod(at, at - way * 55, room), rod(at - way * 55, at - way * 115, 18)]


def check_insert(part, s, notes):
    """The side that holds the heat-set insert."""
    way = np.array(s.way, float); at = np.array(s.at, float) + way * s.thick; around = ring(way); lo, _, hi = INSERT["hole"]; bad = []; wall, wide, narrow = [], [], []
    rim = [part.runs(at + u * 2.9, way, -1.5, 9) for u in around]; off = [min((q[0] for q in r), key=abs) if r else 9 for r in rim]
    if np.quantile(np.abs(off), .75) > .06: bad.append(f"no flat face round the hole at {spot(at)}, where the parts meet")
    for d in (.4, 2, 4, 5.6):
        hits = [part.runs(at + way * d, u, 0, 30) for u in around]; r = np.array([h[0][0] if h else np.inf for h in hits]); wall += [h[0][1] - h[0][0] if h else 0 for h in hits]; wide.append(2 * np.quantile(r, .7)); narrow.append(2 * r.min())
    deep = [part.runs(at + u * 1.5, way, .01, 40) for u in around] + [part.runs(at, way, .01, 40)]; depth = min(r[0][0] if r else 40 for r in deep); notes["depth", s.id] = depth
    if min(narrow) < lo - .01: bad.append(f"the hole is only {min(narrow):.2f} mm round this axis, wants {lo} to {hi}")
    elif max(wide) > hi + .01: bad.append(f"the hole is {max(wide):.2f} mm wide, wants {lo} to {hi}, or the insert won't hold")
    if depth < INSERT["deep"] - .01: bad.append(f"the hole is {depth:.2f} mm deep, wants {INSERT["deep"]} or more")
    if np.quantile(wall, .05) < INSERT["wall"] - .01: bad.append(f"only {np.quantile(wall, .05):.2f} mm of wall round the insert, wants {INSERT['wall']}")
    yield judge(not bad, s.id + " insert", "; ".join(bad) or f"M3 insert: hole {min(narrow):.2f}, {depth:.1f} deep, wall {np.quantile(wall, .05):.1f}")


def check_middle(part, s):
    """A part the screw only passes, clamped between the two it joins: a clear hole, and flat plastic on both sides."""
    kind = INTO[s.into][0]; k = SCREW[kind]; at, way = np.array(s.at, float), np.array(s.way, float); around = ring(way); lo, _, hi = k["hole"]; bad = []
    r = 2 * np.array([[h[0][0] if (h := part.runs(at + way * s.thick * f, u, 0, 30)) else np.inf for u in around] for f in (.2, .8)])
    if r.min() < lo - .01 or np.quantile(r, .7) > hi + .01: bad.append(f"the hole is {r.min():.2f} to {np.quantile(r, .7):.2f} mm, wants {lo} to {hi}")
    runs = [[q for q in part.runs(at + u * k["press"], way, -3, s.thick + 3) if q[0] < s.thick / 2 < q[1]] for u in around]; ends = np.array([q[0] for q in runs if q])
    if len(ends) < .9 * len(around) or abs(np.median(ends, axis=0) - (0, s.thick)).max() > .06 or np.ptp(ends, axis=0).max() > .06: bad.append(f"it is not {s.thick} mm thick and flat round the hole at {spot(at)}")
    yield judge(not bad, s.id + " between", "; ".join(bad) or f"clamped: hole {r.min():.2f}, {s.thick} thick")


def check_way_in(part, name, s, robot, given, notes, order):
    """Nothing already on the robot is in the way of the screwdriver."""
    if ("seat", s.id) not in notes: return
    at, way = np.array(s.at, float) + np.array(s.way, float) * notes["seat", s.id], np.array(s.way, float); hit = set()
    turn = turned(way); room = SCREW[s.kind]["room"]; tools = [(room / 2 - .1, 54.8, 27.6), (8.9, 59.8, 85)]
    there = [n for k, names in order.items() if k <= s.step for n in names]
    for n, (body, v, f, kind) in robot.around(given).items():
        if n in name.split("+") or not any(fnmatch(body, b) for b in BENCH[PARTS[name.split("+")[0]]]) or not any(fnmatch(n, p) for p in there) or (n in PARTS and n not in given and given != "old"): continue
        g = given[n].bvh if n in PARTS and given != "old" else robot.geo[n]
        for r, h, off in tools:
            if fcl.collide(fcl.CollisionObject(fcl.Cylinder(r, h), fcl.Transform(turn, at - way * off)), fcl.CollisionObject(g, fcl.Transform()), fcl.CollisionRequest(), fcl.CollisionResult()): hit.add(n)
    if hit: yield BAD, s.id, f"can't get a screwdriver in: {', '.join(sorted(hit))} is in the way at that point of the build"


def turned(z): z = np.array(z, float); u = ring(z, 4, 0)[0]; return np.c_[u, np.cross(z, u), z]


def check_seat(part, b):
    k = b.bearing; round_ = k["opening"][2] / 2 + .2   # radius of a circle that the shoulder always has to have
    at, out = np.array(b.at, float), np.array(b.out, float); around = ring(out, 48); bad = []
    lands = [[q for q in part.runs(at + u * round_, out, -15, 6) if -2 < q[1] < 3] for u in around]; tops = np.array([q[-1][1] for q in lands if q])
    if len(tops) < .8 * len(around): yield BAD, b.id, f"no shoulder behind the bearing: only {len(tops)} of {len(around)} spots on a {2 * round_:.1f} mm circle have one"; return
    sh = float(np.median(tops))
    if not b.slack[0] - .001 <= sh <= b.slack[1] + .001 or np.ptp(tops) > .05: bad.append(f"the shoulder is {sh:+.2f} mm from its place, wants {b.slack[0]:+.2f} to {b.slack[1]:+.2f}, and flat")
    sizes, walls = [], []
    for d in np.linspace(.3, k["deep"] - .1, 6):
        hits = [part.runs(at + out * (sh + d), u, 0, 45) for u in around]; sizes.append([h[0][0] if h else np.inf for h in hits]); walls += [h[0][1] - h[0][0] if h else 0 for h in hits]
    r = np.array(sizes); lo, _, hi = k["bore"]; small, big = 2 * r.min(), 2 * np.quantile(r, .75, axis=1).max(); wall = np.quantile(np.reshape(walls, r.shape), .25, axis=1).min()
    if small < lo - .01: bad.append(f"the bore is only {small:.2f} mm round the bearing's axis, wants {lo} to {hi}")
    if big > hi + .01: bad.append(f"the bore is {big:.2f} mm wide, or not {k["deep"]} mm deep: wants {lo} to {hi}")
    if wall < k["wall"] - .01: bad.append(f"only {wall:.2f} mm of wall round the bearing, wants {k["wall"]} for three quarters of the way round")
    hole = [part.runs(at + out * (sh - .3), u, 0, 25) for u in around]; hole = 2 * np.array([h[0][0] if h else np.inf for h in hole]); lo, _, hi = k["opening"]
    if hole.min() < lo - .01 or np.quantile(hole, .8) > hi + .01: bad.append(f"the opening behind it is {hole.min():.1f} to {np.quantile(hole, .8):.1f} mm, wants {lo} to {hi}: it must press on the outer ring only")
    v, c = common(part.solid, [rod(at + out * (sh + .02), at + out * 60, k["outside"] - .1)])
    if v > .5: bad.append(f"the bearing can't get in: {v:.0f} mm3 in its way round {spot(c)}")
    yield judge(not bad, b.id, "; ".join(bad) or f"bore {small:.2f} to {big:.2f}, shoulder {sh:+.2f}, wall {wall:.1f}, opening {hole.min():.1f}")


def check_boards(part, moved):
    def pilot(at, way, k):
        """What is wrong with the pilot hole of a small screw here."""
        around = ring(way); at, way = np.array(at), np.array(way); face = [part.runs(at + u * 1.7, way, -2, 3) for u in around]; off = [min((q[0] for q in r), key=abs) if r else 9 for r in face]
        hits = [[part.runs(at + way * d, u, 0, 30) for u in around] for d in (.6, k["deep"] / 2, k["deep"] - .3)]; r = np.array([[h[0][0] if h else np.inf for h in row] for row in hits]); w = min(h[0][1] - h[0][0] if h else 0 for row in hits for h in row)
        floor = part.runs(at, way, .01, 30); lo, _, hi = k["hole"]; small, big = 2 * r.min(), 2 * np.quantile(r, .7); why = []
        if np.quantile(np.abs(off), .7) > .06: why.append("no flat face there")
        if small < lo - .01 or big > hi + .01: why.append(f"hole {small:.2f} to {big:.2f}, wants {lo} to {hi}")
        if floor and floor[0][0] < k["deep"] - .01: why.append(f"{floor[0][0]:.1f} deep, wants {k['deep']}")
        if w < k["wall"] - .01: why.append(f"wall {w:.2f}, wants {k['wall']}")
        return why
    shift = moved.get("sensor", (0, 0, 0)); tried = {name: [f"hole at {spot(p)}: {', '.join(why)}" for q in holes for p in [np.add(q, shift)] if (why := pilot(p, (0, 0, 1), SCREW["M2.5"])) and not slot(part, p)] for name, holes in SENSOR.items()}; good = [n for n, w in tried.items() if not w]
    yield judge(good, "SENSOR", f"fits the {' and '.join(good)}" if good else "; ".join(f"for {n}: {w[0]}" for n, w in tried.items()))
def slot(part, p):
    """A clear 2.6 mm way right through for a screw and nut, with a face to clamp on."""
    return not any(part.runs(np.array(p) + u * 1.3, Z, .01, 8) for u in ring(Z, 12)) and sum(bool(part.runs(np.array(p) + u * 2.2, Z, -.05, 3)) for u in ring(Z, 12)) >= 6


def check_room(name, part, moved, heads):
    for owner, what, shapes in KEEP_OUT:
        if owner in name.split("+") or PARTS[owner] == PARTS[name.split("+")[0]]: shapes = [shifted(q, moved.get("sensor" if what.startswith("motion sensor") else "", (0, 0, 0))) for q in shapes]
        if owner in name.split("+"): v, c = common(part.solid, shapes); yield judge(v < .5, "ROOM", what if v < .5 else f"{what}: {v:.0f} mm3 of the part is there, round {spot(c)}")
        for i, h in heads.items():
            if PARTS[owner] == PARTS[name.split("+")[0]] and (q := common(h, shapes))[0] > .1: yield BAD, i, f"its head sticks into the room for the {what}, round {spot(q[1])}"


def check_servos(name, part):
    for owner, servo, ways in GOES_IN:
        if owner not in name.split("+"): continue
        s = SERVOS[servo]; v, c = common(part.solid, s.case() + s.shafts())
        if v > .5: yield BAD, f"SERVO {servo}", f"the case doesn't fit where it belongs: {v:.0f} mm3 too much round {spot(c)}"; continue
        v, c = common(part.solid, s.case(FIT))
        if v > .5: yield BAD, f"SERVO {servo}", f"less than {FIT} mm of room beside the case round {spot(c)}, so a printed pocket will pinch"
        blocked = []
        for w in ways:
            for horns, body in (("with its horns on", s.case() + s.shafts() + s.drive_horn() + ([] if "yaw" in servo else s.passive_horn())), ("without its horns, they go on after", s.case() + s.shafts())):
                v, c = common(part.solid, [q for b in body for q in swept(b, np.array(w) * 70)])
                if v < .5: break
                if horns.startswith("without"): blocked.append(f"from {axis_name(w)} it hits the part round {spot(c)}")
            if v < .5: yield OK, f"SERVO {servo}", f"slides in from {axis_name(w)}, {horns}"; break
        else: yield BAD, f"SERVO {servo}", "can't be put in: " + ", ".join(blocked)
def axis_name(w): i = int(np.argmax(np.abs(w))); return "+-"[int(w[i] < 0)] + "xyz"[i]


SKIP = ("*_servo_*", "*middlecase*", "*palonier*", "*roll_bearing*", "trunk_board", "trunk_bno055",   # bought parts: drawn better above
        "*_foot_shell", "*_toe_cap", "*_shin_guard", "*_foot_bottom_*")   # covers and the old foot plate: hardware/body/frame/feet.py draws those that go with the new legs, and hardware/model/check.py checks them
def check_neighbours(name, part, robot, given, heads):
    own = PARTS[name.split("+")[0]]; v, f = part.mesh; me = solid_mesh(v, f); clean = True
    for h in heads.values(): me = me + solid_mesh(*Part(h).mesh)
    lo, hi = np.split(np.array(me.bounding_box()), 2)
    for n, (body, w, g, kind) in robot.around(given).items():
        if body != own or n in name.split("+") or any(fnmatch(n, p) for p in SKIP) or (lo > w.max(0)).any() or (w.min(0) > hi).any(): continue
        if n in PARTS and given != "old" and n in given: w, g = given[n].mesh
        elif n in PARTS and given != "old": continue
        both = me ^ solid_mesh(w, g); vol = both.volume()
        # A brass insert is melted into a hole that is up to 0.6 mm too small for it, about 25 mm3. Without a hole it would be 50.
        if vol > (25 if n.endswith(" insert") else .5): b = both.bounding_box(); clean = False; yield BAD, "NEIGHBOUR", f"{vol:.1f} mm3 of the part or its screw heads inside {n}, round {spot((np.array(b[:3]) + b[3:]) / 2)}"
    if clean: yield OK, "NEIGHBOUR", "clear of everything fixed to the same section"
    absent = [n for n in PARTS if PARTS[n] == own and n not in name.split("+") and given != "old" and n not in given]
    if absent: yield NOTE, "NEIGHBOUR", f"not checked against {' and '.join(absent)}: give those too, like {absent[0]}=file.step"
def solid_mesh(v, f):
    u, i = np.unique(np.round(v, 5), axis=0, return_inverse=True); f = i.reshape(-1)[f]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=u.astype(np.float32), tri_verts=f.astype(np.uint32)))


def check_moving(name, part, robot, heads):
    """Closest that anything on another section gets while the joints turn through LIMITS. Horns are left out: they turn on the spot, see KEEP_OUT."""
    own = PARTS[name.split("+")[0]]; v, f = part.mesh
    for h in heads.values(): w, g = Part(h).mesh; f = np.vstack([f, g + len(v)]); v = np.vstack([v, w])
    me = fcl.CollisionObject(bvh(v, f)); c, r = (v.min(0) + v.max(0)) / 2, np.linalg.norm(np.ptp(v, 0)) / 2; best, stopped = {}, {}
    fixed = [n for n, p in robot.pieces.items() if p[0] == own and n not in PARTS and "palonier" not in n]
    for sweep in SWEEPS[own]:
        joints = list(sweep); near = [n for n, p in robot.pieces.items() if p[0] in TREE.keys() | {"trunk"} and moved_by(p[0], own, joints) and n not in PARTS and "palonier" not in n]; seen = set()
        ball = {n: ((p := robot.pieces[n][1]).min(0) / 2 + p.max(0) / 2, np.linalg.norm(np.ptp(p, 0)) / 2) for n in near}
        for angles in product(*(np.linspace(*robot.limits[j], k) for j, k in sweep.items())):
            if "neck_pitch" in joints and not spec.LEAN[0] <= math.degrees(angles[0] + angles[1]) <= spec.LEAN[1]: continue   # the software forbids it
            M = robot.moves(own, dict(zip(joints, angles)))
            for n in near:
                body = robot.pieces[n][0]; m = M[body]; key = (n, *np.round(m, 6).ravel()); so_far = best.get(n, (3,))[0]
                if key in seen or np.linalg.norm(m[:3, :3] @ ball[n][0] + m[:3, 3] - c) - r - ball[n][1] > so_far: continue
                seen.add(key); o = fcl.CollisionObject(robot.geo[n], fcl.Transform(m[:3, :3], m[:3, 3])); q = fcl.DistanceResult(); d = fcl.distance(me, o, fcl.DistanceRequest(enable_nearest_points=True), q); at = q.nearest_points[0]
                if d <= 0 or fcl.collide(me, o): fcl.collide(me, o, fcl.CollisionRequest(enable_contact=True), hit := fcl.CollisionResult()); d, at = 0, hit.contacts[0].pos if hit.contacts else at
                if d >= so_far: continue
                wall = next((k for k in fixed if d < TURN and fcl.collide(o, still := fcl.CollisionObject(robot.geo[k], fcl.Transform())) and not fcl.collide(fcl.CollisionObject(robot.geo[n], fcl.Transform()), still)), None)
                if wall: stopped[n] = wall; continue   # the robot can't get into this pose: something else is already in the way
                best[n] = d, at, ", ".join(f"{j} {a:+.2f}" for j, a in zip(joints, angles) if moved_by(body, own, [j]))
    for n, (d, p, pose) in sorted(best.items(), key=lambda t: t[1][0]):
        if d < TURN: yield BAD, "MOVING", f"{n} {'hits it' if d <= 0 else f'comes within {d:.2f} mm (wants {TURN})'} at {spot(p)} with {pose}"
    if all(d >= TURN for d, *_ in best.values()): n, (d, *_) = min(best.items(), key=lambda t: t[1][0], default=("", (3,))); yield OK, "MOVING", f"closest: {n} at {d:.2f} mm" if n else "nothing comes within 3 mm"
    for n, k in stopped.items(): yield NOTE, "MOVING", f"{n} would also reach it, but only in poses where {k} already stops it"
def moved_by(body, own, joints):
    """Does turning these joints move body as seen from own?"""
    def chain(b): out = []; [out.append(TREE[b][1]) or (b := TREE[b][0]) for _ in range(9) if b in TREE]; return set(out)
    return bool((chain(body) ^ chain(own)) & set(joints))


def check_walls(part):
    """Thickness straight in from about one spot per 2 mm2 of surface. Only places where the two faces look away from each other count, not edges and corners."""
    v, f = part.mesh; t = v[f]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); area = np.linalg.norm(n, axis=1) / 2; good = area > 1e-9; t, n, area = t[good], n[good] / (2 * area[good, None]), area[good]
    count = int(np.clip(area.sum() / 2, 3000, 60000)); rng = np.random.default_rng(0); i = rng.choice(len(t), count, p=area / area.sum()); a, b = rng.random((2, count)); flip = a + b > 1; a[flip], b[flip] = 1 - a[flip], 1 - b[flip]
    p = t[i, 0] + a[:, None] * (t[i, 1] - t[i, 0]) + b[:, None] * (t[i, 2] - t[i, 0]); thin = []
    for q, d in zip(p, -n[i]):
        part.cut.Perform(gp_Lin(gp_Pnt(*map(float, q)), gp_Dir(*map(float, d))), .02, WALL - .015); hits = range(1, part.cut.NbPnt() + 1)
        if hits: k = min(hits, key=part.cut.WParameter); w = part.cut.WParameter(k); far = Face(part.cut.Face(k)).normal_at(Vector(*(q + d * w)))
        if hits and np.array(tuple(far)) @ d > .86: thin.append((*q, w))
    spots = []
    if thin:
        thin = np.array(thin); _, group = connected_components(cKDTree(thin[:, :3]).sparse_distance_matrix(cKDTree(thin[:, :3]), 3)); spots = sorted(((group == g).sum() * area.sum() / count / 2, *thin[group == g][thin[group == g][:, 3].argmin()]) for g in range(group.max() + 1))[::-1]
    bad = [q for q in spots if q[0] > THIN_AREA]
    for size, x, y, z, w in bad[:6]: yield BAD, "WALLS", f"about {size:.0f} mm2 is under {WALL} mm thick, down to {w:.2f} mm, at {spot((x, y, z))}"
    if not bad: yield OK, "WALLS", f"{WALL} mm or more" + (f", but for {len(spots)} small spots, the largest {spots[0][0]:.0f} mm2 at {spot(spots[0][1:4])}" if spots else " everywhere")

def layers(part, up, cell=.25, height=.2):
    """The part as printed: which cells of each layer have plastic. up: the robot axis that points up on the printer."""
    v, f = part.mesh; k = int(np.argmax(np.abs(up))); o = [i for i in range(3) if i != k]; h = v[:, k] * np.sign(up[k]); h = h - h.min(); uv = (v[:, o] - v[:, o].min(0)) / cell + 2
    shape = tuple(np.ceil(uv.max(0) + 2).astype(int)); L = int(math.ceil(h.max() / height - 1e-6)); grid = np.zeros((L + 1, *shape), np.int32)
    for tri in f:
        q, z = uv[tri], h[tri]; a, b = np.floor(q.min(0)).astype(int), np.ceil(q.max(0)).astype(int) + 1; d = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])
        if abs(d) < 1e-9: continue
        I, J = np.meshgrid(np.arange(a[0], b[0]), np.arange(a[1], b[1]), indexing="ij"); x, y = I + .5037 - q[0, 0], J + .5041 - q[0, 1]
        s = (x * (q[2, 1] - q[0, 1]) - y * (q[2, 0] - q[0, 0])) / d; t = (y * (q[1, 0] - q[0, 0]) - x * (q[1, 1] - q[0, 1])) / d; on = (s >= 0) & (t >= 0) & (s + t < 1)
        if on.any(): zz = z[0] + s[on] * (z[1] - z[0]) + t[on] * (z[2] - z[0]); np.add.at(grid, (np.clip(np.ceil(zz / height - .5).astype(int), 0, L), I[on], J[on]), int(np.sign(d)))
    return np.abs(np.cumsum(grid, 0))[:L] > 0


def hanging(part, up, cell=.25):
    """Largest bridge (mm) and the area (mm2) that hangs out into the air, for this print direction."""
    V = layers(part, up, cell); disk = np.hypot(*np.mgrid[-1:2, -1:2]) <= 1.01; bridge, hang, where = 0.0, 0.0, None; k = int(np.argmax(np.abs(up)))
    for i in range(1, len(V)):
        held = ndimage.binary_dilation(V[i - 1], disk); new = V[i] & ~held
        if new.sum() * cell ** 2 < 1: continue
        span = np.full(new.shape, np.inf)
        for step in ((0, 1), (1, 0), (1, 1), (1, -1)):   # shortest straight line over the gap with both ends on plastic below
            a, b = reach(new, held & V[i], step), reach(new, held & V[i], (-step[0], -step[1])); span = np.minimum(span, (a + b) * cell * math.hypot(*step))
        out = new & np.isinf(span); far = ndimage.distance_transform_edt(~held)[out] * cell; area = (far > .6).sum() * cell ** 2; worst = span[new & np.isfinite(span)].max(initial=0)
        if area > hang and area > 1: where = i
        hang, bridge = hang + area, max(bridge, float(worst))
    return bridge, hang, (V[0].sum() * cell ** 2), len(V) * .2


def in_the_air(part, up, cell=.25):
    """Pieces of a layer with nothing below them, as (height above the bed in mm, area in mm2). A lower edge between two slopes of 45 degrees is one: both slopes print well, but the edge itself starts in thin air."""
    V = layers(part, up, cell); found = []
    for i in range(1, len(V)):
        pieces, n = ndimage.label(V[i], np.ones((3, 3))); held = set(np.unique(pieces[ndimage.binary_dilation(V[i - 1])]))
        found += [(round(i * .2, 1), size) for k in range(1, n + 1) if k not in held and (size := float((pieces == k).sum() * cell ** 2)) >= .2]
    return found


def reach(new, held, step):
    """Cells from each new cell to the first held one, walking one way; inf if the plastic ends first."""
    d = np.full(new.shape, np.inf); d[held] = 0
    for _ in range(max(new.shape)):
        moved = np.full(new.shape, np.inf); a = [slice(max(s, 0), n + min(s, 0)) for s, n in zip(step, new.shape)]; b = [slice(max(-s, 0), n + min(-s, 0)) for s, n in zip(step, new.shape)]
        moved[tuple(b)] = d[tuple(a)] + 1; better = new & (moved < d)
        if not better.any(): break
        d[better] = moved[better]
    return d


def check_print(part, up, supports):
    ways = [np.array(w) for w in (up,)] if up is not None else [s * a for a in (X, Y, Z) for s in (1, -1)]; seen = sorted(((*hanging(part, w), axis_name(w)) for w in ways), key=lambda t: (t[0] > BRIDGE, t[1] > HANG, t[1], t[0]))
    bridge, hang, bed, tall, name = seen[0]; good = bridge <= BRIDGE and hang <= HANG
    words = f"{name} up: {hang:.0f} mm2 hangs in the air, longest bridge {bridge:.0f} mm, {bed:.0f} mm2 on the bed, {tall:.0f} mm tall"
    yield (OK if good else NOTE if supports else BAD), "PRINT", words + ("" if good else ". It needs supports: turn it, reshape it, or allow them with --supports")
    way = next(w for w in ways if axis_name(w) == name)
    if air := in_the_air(part, way): yield (NOTE if supports else BAD), "PRINT", "starts in the air at " + ", ".join(f"{h} mm" for h, _ in air[:6]) + " above the bed, with nothing below"
    if up is None: yield NOTE, "PRINT", "other ways up: " + "; ".join(f"{n} hangs {h:.0f} mm2, bridge {b:.0f} mm" for b, h, _, _, n in seen[1:])


# ------------------------------------------------------------------ run them
def check(name, part, robot, given, screws, moved, order, up=None, supports=False):
    """Every check for one solid that does the job of the named part, or of several joined with +."""
    names = name.split("+"); notes = {}; mine = [s for s in screws if not (s.through in names and s.hold in names)]; yield from check_solid(part)
    if len(part.whole.solids()) != 1: return   # nothing sensible to measure
    for s in mine:
        if s.hold in names: yield from check_insert(part, s, notes)
        elif s.hold and given != "old" and s.hold in given: list(check_insert(given[s.hold], s, notes))   # how deep the other side's hole is
    for s in screws:
        if s.middle in names: yield from check_middle(part, s)
    for s in mine:
        if s.through in names: yield from check_head(part, s, notes); yield from check_way_in(part, name, s, robot, given, notes, order)
    for b in SEATS:
        if b.part in names: yield from check_seat(part, b)
    if "trunk_top_back" in names: yield from check_boards(part, moved)
    heads = notes.get("heads", {}); yield from check_servos(name, part); yield from check_room(name, part, moved, heads); yield from check_neighbours(name, part, robot, given, heads); yield from check_moving(name, part, robot, heads); yield from check_walls(part); yield from check_print(part, up, supports)


def rearrange(screws, moved):
    change = moved.get("change", {})
    for key, places in moved.items():
        if key == "change": continue
        assert key in FREE, f"{key} is fixed by a part we don't make. These can move: {', '.join(FREE)}"
        if key == "sensor": continue
        mine = lambda s: s.id.rstrip("0123456789").rstrip(".") == key; first = next(filter(mine, screws)); screws = [s for s in screws if not mine(s)] + [replace(first, id=f"{first.id[:-1]}{i + 1}", at=tuple(p)) for i, p in enumerate(places)]
    assert not (wrong := change.keys() - {s.id for s in screws}), f"no such screw: {wrong}"
    return [replace(s, **change.get(s.id, {})) for s in screws]


def load(file):
    file = Path(file); kind = file.suffix.lower()
    if kind not in (".step", ".stp", ".brep"): sys.exit(f"{file.name}: give a STEP or BREP file. A mesh has no exact holes to measure.")
    return Part(import_brep(str(file)) if kind == ".brep" else import_step(str(file)))
def old_part(name):
    shape = import_brep(str(HERE / "frame" / f"{name}.brep"))
    return Part(shape - [rod((x, y, 40), (x, y, 70), 3.4) for x in (-101, -73) for y in (-20.5, 20.5)] if name == "trunk_top_back" else shape)   # with the cradle holes that design.py adds
def way_up(text):
    if len(text) != 2 or text[0] not in "+-" or text[1] not in "xyz": sys.exit(f"@{text}: write the robot axis that points up on the printer, like @+z")
    return (1 if text[0] == "+" else -1) * np.eye(3)["xyz".index(text[1])]


def main(args):
    robot = Robot(); moved = json.loads(Path(args[args.index("--moved") + 1]).read_text(encoding="utf-8")) if "--moved" in args else {}; todo = {}; ups = {}
    for i, a in enumerate(args):
        if "=" not in a: continue
        if args[i - 1] == "--swap": n, file = a.split("=", 1); v, f = load(file).mesh; robot.pieces[n] = robot.pieces[n][0], v, f, robot.pieces[n][3]; robot.geo[n] = bvh(v, f); continue
        name, file = a.split("=", 1); file, _, up = file.partition("@"); assert all(n in PARTS for n in name.split("+")), f"{name}: the parts are {', '.join(PARTS)}"; todo[name] = load(file); ups[name] = way_up(up) if up else None
    screws, order, given = rearrange(SCREWS, moved), ORDER, {n: p for name, p in todo.items() for n in name.split("+")}
    if "--old" in args: screws, order, given, todo = [s for s in SCREWS if s.id[:2] not in ("J1", "J2", "J3", "J4")] + spec.OLD_J1 + spec.OLD_J2, spec.OLD_ORDER, "old", {n: old_part(n) for n in OLD}
    if not todo: sys.exit(__doc__)
    fails = 0
    for name, part in todo.items():
        print(f"\n{name}", flush=True)
        for state, what, words in check(name, part, robot, given, screws, moved, order, ups.get(name), "--supports" in args): fails += state == BAD; print(f"  {state:5}{what:20} {words}", flush=True)
    print(f"\n{'FAILED: ' + str(fails) + ' things to fix' if fails else 'All good'}"); return fails


if __name__ == "__main__": sys.exit(1 if main(sys.argv[1:]) else 0)
