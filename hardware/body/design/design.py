# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#     "build123d==0.15.0", "trimesh==5.2.6", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1",
#     "pillow==13.0.0", "numpy==2.6.0", "mujoco==4.2.0", "onnxruntime==1.32.0", "manifold3d>=3.3,<4",
# ]
# ///
"""The robot's printed shell: clean industrial armour in off-white and black. All in mm.

    uv run design.py    rebuild every part, check it, and draw it into _out/
    uv run export.py    then write the parts and weights the simulator uses

The head is drawn in new_head.py and comes in through hardware/model, with everything inside it. Where the
electronics in the body sit comes from training/our_robot.toml. The engraved "02" uses a Windows font.
"""
import sys, math, inspect, hashlib, pickle, time
from pathlib import Path
import numpy as np
from scipy.spatial import HalfspaceIntersection
import kit
from kit import MODS, OUT, Design, triangles
sys.path.append(str(Path(__file__).resolve().parents[1] / "frame"))
import battery_cradle, power_button
from build123d import *

GREY = "#17181a"; WHITE, DARK, BLACK, ACCENT = "#e6e5e0", GREY, "#17181a", "#17181a"   # two colours: off-white and black

# ------------------------------------------------------------------ outlines and prisms
AXES = {"side": ((1, 0, 0), (0, 1, 0)), "top": ((1, 0, 0), (0, 0, 1)), "front": ((0, 1, 0), (1, 0, 0))}

def ccw(P): return P if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) > 0 else P[::-1]
def prof(pts, t=0.0):
    """Closed outline from corner points (a, b[, corner radius]), grown by t."""
    n = len(pts); Q = [(p[0], p[1], p[2] if len(p) > 2 else 0) for p in pts]; Q = ccw(Q)
    P = np.array([p[:2] for p in Q], float); R = [p[2] for p in Q]
    d = np.roll(P, -1, 0) - P; d /= np.linalg.norm(d, axis=1)[:, None]; N = np.c_[d[:, 1], -d[:, 0]]; V = []
    for i in range(n):
        A = np.array([N[i - 1], N[i]])
        V.append(P[i] + N[i] * t if abs(np.linalg.det(A)) < 1e-6 else np.linalg.solve(A, [N[i - 1] @ P[i] + t, N[i] @ P[i] + t]))
    segs = []
    for i in range(n):
        a, b, v = d[i - 1], d[i], V[i]; cr = a[0] * b[1] - a[1] * b[0]; ang = math.atan2(cr, a @ b)
        r = max(R[i] + (t if cr > 0 else -t), 0) if R[i] else 0
        if r < .05 or abs(ang) < 1e-3: segs.append((v, v, None)); continue
        L = r * math.tan(abs(ang) / 2); c = v - a * L + np.array([-a[1], a[0]]) * np.sign(cr) * r; m = v - c
        segs.append((v - a * L, v + b * L, c + m / np.linalg.norm(m) * r))
    E = []
    for i in range(n):
        s, e, m = segs[i]; q = segs[(i + 1) % n][0]
        if m is not None: E.append(ThreePointArc(tuple(s), tuple(m), tuple(e)))
        if np.linalg.norm(q - e) > 1e-4: E.append(Line(tuple(e), tuple(q)))
    return make_face(Curve() + E)
def place(face, kind, at):
    return {"side": Plane((0, at, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)), "top": Plane((0, 0, at)), "front": Plane((at, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))}[kind] * face
class Region:
    """A prism through the robot: kind side = outline in (x, z), top = (x, y), front = (y, z), running from lo to hi."""
    def __init__(s, kind, pts, lo, hi): s.k, s.p, s.lo, s.hi = kind, pts, lo, hi
    def __call__(s, t=0.0): return extrude(place(prof(s.p, t), s.k, s.lo), amount=s.hi - s.lo, dir=AXES[s.k][1])
class Disc(Region):
    def __init__(s, kind, c, r, lo, hi): s.k, s.c, s.r, s.lo, s.hi = kind, c, r, lo, hi
    def __call__(s, t=0.0): return extrude(place(Pos(*s.c) * Circle(s.r + t), s.k, s.lo), amount=s.hi - s.lo, dir=AXES[s.k][1])
def prism(kind, pts, lo, hi, t=0.0): return Region(kind, pts, lo, hi)(t)
def disc(kind, c, r, lo, hi): return Disc(kind, c, r, lo, hi)()
def box(x0, x1, y0, y1, z0, z1): return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)
def cut45(a0, a1, b0, b1, c, corners="1111"):
    """Rectangle with 45 degree corners, the house shape for every panel. corners: a0b0, a1b0, a1b1, a0b1."""
    k = [c if x == "1" else 0 for x in corners]; q = [(a0, b0 + k[0]), (a0 + k[0], b0), (a1 - k[1], b0), (a1, b0 + k[1]), (a1, b1 - k[2]), (a1 - k[2], b1), (a0 + k[3], b1), (a0, b1 - k[3])]
    return [p for i, p in enumerate(q) if p != q[i - 1]]
def strip(pts, w):
    """Outline of a line of width w through points, for panel lines."""
    P = np.array(pts, float); L, Q = [], []
    for i in range(len(P)):
        a = P[i] - P[i - 1] if i else P[1] - P[0]; b = P[i + 1] - P[i] if i < len(P) - 1 else a
        a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); m = a + b; m /= np.linalg.norm(m); n = np.array([-m[1], m[0]]); k = w / 2 / max(m @ a, .3)
        L.append(tuple(P[i] + n * k)); Q.append(tuple(P[i] - n * k))
    return L + Q[::-1]
def fuse(*s):
    s = [x for x in s if x is not None]; return s[0].fuse(*s[1:]) if len(s) > 1 else s[0]
def many(*s): return Compound(children=[x for b in s for x in b.solids()])
def mirror_y(s): return mirror(s, about=Plane.XZ)
def rod(a, b, r):
    a, b = Vector(*a), Vector(*b); return extrude(Plane(origin=a, z_dir=b - a) * Circle(r), amount=(b - a).length)
def ring(kind, c, pts):
    """Turned part round an axis through c along the kind's direction. pts = (radius, height along the axis)."""
    xd, zd = AXES[kind]; pl = Plane(origin=c, x_dir=xd, z_dir=np.cross(xd, zd).tolist()); ly = np.cross(np.cross(xd, zd), xd); sgn = 1 if np.dot(ly, zd) > 0 else -1
    return revolve(pl * make_face(Polyline(*[(a, sgn * b) for a, b in pts], close=True)), axis=Axis(c, zd))
def around(c, r, n, a0=0.0): return [(c[0] + r * math.cos(a0 + k * 2 * math.pi / n), c[1] + r * math.sin(a0 + k * 2 * math.pi / n)) for k in range(n)]

# ------------------------------------------------------------------ hard-surface hulls
def planes2(kind, pts):
    P = np.array(ccw([tuple(p[:2]) for p in pts]), float); n = len(P)
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; d = b - a; m = np.array([d[1], -d[0]]) / np.linalg.norm(d)
        yield np.array({"side": (m[0], 0, m[1]), "top": (m[0], m[1], 0), "front": (0, m[0], m[1])}[kind], float), m @ a
FAR = [(1, 0, 0, -900), (-1, 0, 0, -900), (0, 1, 0, -900), (0, -1, 0, -900), (0, 0, 1, -900), (0, 0, -1, -900)]
class Hull:
    """A flat-faced hull from its side, top and front outlines (convex) with the same bevel on every edge. hull(t) = the hull grown by t mm."""
    def __init__(s, side, top, front, bevel=2.4, mid=None, extra=()):
        s.mid = np.array(mid or (np.mean([p[0] for p in side]), 0, np.mean([p[1] for p in side])), float); s.c = {}
        pl = [*planes2("side", side), *planes2("top", top), *planes2("front", front)]
        for n, p in extra: n = np.array(n, float) / np.linalg.norm(n); pl.append((n, n @ np.array(p, float)))
        s.pl = s.prune(pl, .5); B = []
        V = s.verts(s.pl); on = [np.abs(V @ n - k) < 1e-5 for n, k in s.pl]
        for i, (n, k) in enumerate(s.pl):
            for j in range(i):
                m, _ = s.pl[j]; q = V[on[i] & on[j]]
                if len(q) < 2 or np.ptp(q, 0).max() < 1.5: continue
                phi = math.acos(np.clip(n @ m, -1, 1))
                if phi < math.radians(66): continue   # gentle breaks stay as one crisp crease
                b = (n + m) / np.linalg.norm(n + m); B.append((b, b @ q[0] - bevel / 2 * math.tan(phi / 2)))
        s.main = list(s.pl); s.pl = s.prune(s.pl + B, .02)
    def verts(s, pl):
        V = HalfspaceIntersection(np.array([(*n, -k) for n, k in pl] + FAR), s.mid).intersections; V = V[np.isfinite(V).all(1)]
        return V[np.unique(V.round(4), axis=0, return_index=True)[1]]
    def prune(s, pl, eps):
        i = 0; pl = list(pl)
        while i < len(pl):
            V = s.verts([p for j, p in enumerate(pl) if j != i])
            if (V @ pl[i][0]).max() < pl[i][1] + eps: pl.pop(i)
            else: i += 1
        return pl
    def __call__(s, t=0.0):
        t = round(t, 3)
        if t not in s.c:
            b = Pos(*s.mid) * Box(700, 700, 700)
            for n, k in s.pl: b = split(b, bisect_by=Plane(origin=tuple(n * (k + t)), z_dir=tuple(n)), keep=Keep.BOTTOM)
            s.c[t] = b.solids()[0]
        return s.c[t]
    def grown(s, by):
        """The same hull with each of its faces moved out by by(its normal) mm."""
        g = Hull.__new__(Hull); g.mid, g.c, g.pl = s.mid, {}, [(n, k + by(n)) for n, k in s.pl]; return g
    def layer(s, lo, hi): return s(hi) - s(lo)
    def skin(s, region, lo, hi, t=0.0): return s.layer(lo, hi) & region(t)
    def poke(s, pieces, body, t):
        """Which skeleton parts and electronics stick out of the hull shrunk by t, and how far."""
        out = []
        for n, v in pieces:
            e = np.max([v @ m - k - t for m, k in s.pl], 0); i = e.argmax()
            if e[i] > 0: out.append((round(float(e[i]), 1), n, v[i].round().tolist()))
        return sorted(out, reverse=True)
def screws(hull, base, kind, pts, lo, hi, r=2.7, depth=1.3):
    """Counterbores for M3 screws, moulded into the part."""
    for p in pts: base = base - hull.skin(Disc(kind, p, r, lo, hi), -depth, 5)
    return base
def lines(hull, base, *regions, depth=1.0):
    for r in regions: base = base - hull.skin(r, -depth, 5)
    return base
def slab(kind, pts, lo, hi, c):
    """A plate from lo to hi with a 45 degree chamfer c round the hi face (hi may be less than lo)."""
    s = extrude(place(prof(pts), kind, lo), amount=abs(hi - lo), dir=tuple(np.array(AXES[kind][1]) * np.sign(hi - lo)))
    ax = {"side": Axis.Y, "top": Axis.Z, "front": Axis.X}[kind]; f = s.faces().sort_by(ax)[-1 if hi > lo else 0]
    return chamfer(f.outer_wire().edges(), c)

# ------------------------------------------------------------------ power: these stay in the robot when the tail comes off
PACK = (-92, 0, 20.5), (72, 58, 21)   # battery: middle and size
JACK = -30, 46   # charging jack: middle (y, z)

P_ = []
def put(name, body, shape, color, finish="plastic"):
    L = sorted(shape.solids(), key=lambda x: -x.volume)
    if len(L) > 1: print(f"   {name}: {len(L)} solids, dropping", [round(x.volume) for x in L[1:8]])
    if not L[0].is_valid: print("   BROKEN SOLID", name)
    P_.append((name, body, *triangles(L[0]), color, finish))
def build(fn):
    global P_
    here = OUT / "parts"; here.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5((LIB_SRC + repr([(np.round(n, 6).tolist(), round(float(k), 5)) for n, k in TRUNK.pl]) + repr((STEP, XF, XT)) + inspect.getsource(fn) + (inspect.getsource(leg) if "leg" in fn.__name__ else "") + (inspect.getsource(mounts) + inspect.getsource(collar_holds) + repr((HEAD, WAY, BRASS, DEEP, BITE)) if fn.__name__ == "trunk" else "") + (FRAME_SRC if fn.__name__ in ("trunk", "power") else "")).encode()).hexdigest()[:16]; name = fn.__name__; f = here / f"{name}_{key}.pkl"
    if f.exists(): return pickle.load(open(f, "rb"))
    t = time.time(); P_ = []; fn(); print(f"built {name}: {len(P_)} parts, {time.time() - t:.1f} s", flush=True)
    for o in here.glob(f"{name}_{'?' * 16}.pkl"): o.unlink()
    pickle.dump(P_, open(f, "wb")); return P_
LIB_SRC = Path(__file__).read_text(encoding="utf-8").split("# === PARTS ===")[0]
FRAME_SRC = "".join(Path(m.__file__).read_text(encoding="utf-8") for m in (battery_cradle, power_button))
# === PARTS ===
T15 = math.tan(math.radians(15))
def rectp(a0, a1, b0, b1): return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
def chamfer_ring(side, y, c):
    """Planes that put one 45 degree chamfer c round the outer face (at y) of a hull drawn in side view."""
    out = []; P = ccw(side)
    for i in range(len(P)):
        a, b = np.array(P[i], float), np.array(P[(i + 1) % len(P)], float); d = b - a; m = np.array([d[1], -d[0]]) / np.linalg.norm(d)
        out.append(((m[0], 1, m[1]), (a[0], y - c, a[1])))
    return out
def loop(hull, region, w=1.2, depth=1.0): return hull.skin(region, -depth, 5, w / 2) - region(-w / 2)
def slots(n, a, b0, b1, w=3, pitch=7):
    """The house vent: upright slots leaning 15 degrees."""
    k = (b1 - b0) * T15; return [[(a + i * pitch, b0), (a + w + i * pitch, b0), (a + w + k + i * pitch, b1), (a + k + i * pitch, b1)] for i in range(n)]

STEP = 2.2   # the middle section sits one wall further in, so parts overlap

# ------------------------------------------------------------------ body: chest and tail lap over a middle section, dark pan underneath
XF, XT = 14, -62   # shut lines, on the edges of the hip opening
BODY = dict(side=[(70, 92), (52, 110), (XT, 110), (-136, 110 - 74 * T15), (-150, 76), (-150, 0), (-136, -14), (-56, -30), (29, -30), (70 - 103 * T15, -11)],
            top=[(76, -44), (60, -60), (-134, -60), (-152, -42), (-152, 42), (-134, 60), (60, 60), (76, 44)],
            front=[(60, 90), (40, 110), (-40, 110), (-60, 90), (-50, -34), (50, -34)], bevel=2.4, mid=(-40, 0, 45))
TAPER = [((-1 / 16, s, z), (XT, s * 60, 90)) for s in (1, -1) for z in (-10 / 124, 1)]   # the tail narrows towards the back, so the thighs clear it when the hips turn
TRUNK = Hull(**BODY, extra=TAPER)
def cable_notch(s):
    """In the saddle's lower edge beside the hip: the knee's cable rises in here when the leg leans out and turns. Its edges are round, 1 mm on both faces."""
    x0, x1, top, c = -58, -40, 34, 3; way = [(x0, -90), (x0, top - c), (x0 + c, top), (x1 - c, top), (x1, top - c), (x1, -90)]
    lean = math.atan(10 / 124); out = Vector(0, s * math.cos(lean), -math.sin(lean)); on = lambda d: Plane(Vector(0, s * 50.87, 34) + out * d, x_dir=(1, 0, 0), z_dir=out)   # d from the inner face
    def flare(pts, d, to):   # wider toward one face of the wall, in two steps
        def one(start, wide, far):
            P = on(d + to * start); q = [P.to_local_coords(Vector(x, s * (50.87 + (z - 34) * 10 / 124), z)) for x, z in pts]
            return extrude(P * make_face(Polyline(*[(p.X, p.Y) for p in q], close=True)), far, dir=out * to, taper=-wide)
        return fuse(one(-1, 22.5, 1.3), one(-.41, 67.5, .5))
    cut = fuse(prism("side", way, *sorted((s * 30, s * 75))), flare(way, 0, -1))
    # outside, the wall has three levels: the plain one, the lip along its lower edge, and the raised cover of the hip block
    return fuse(cut, flare([(x0, 24), *way[1:3], (-48.4, top), (-48.4, 24)], 2.41, 1), flare([(x0, -40), (x0, 27), (-50, 27), (-50, -40)], 3.6, 1), flare([(-50, -40), (-50, top), *way[3:5], (x1, -40)], 5.9, 1))
SIDE = Vector(0, 124, -10).normalized(), Vector(24, 60 - 6 * 10 / 124, 84)   # the chest's left wall: its way out, and where its screw goes through its outside
FRONT = Vector(103, 0, -103 * T15).normalized(), lambda y: Vector(70 - (92 - 53) * T15, y, 53)   # the same for the chest's lower two front screws
COLLAR_HOOK = 15, 24   # y of the collar's hook behind. There is none on the right, because the turn servo's cable swings there
AIR, KEY_Z = 1.2, 63.0   # mm between the tail's ribs and the cage's towers, and how high the tail's screw sits
HEAD, WAY, BRASS, DEEP, BITE = 3.0, 1.7, 2.1, 7.2, 1.45   # M3: radius of the room for a button head, of a screw's way through, and of an insert's hole, how deep that hole is, and the radius of a hole that a screw cuts its thread into
SOFT_EDGE = True   # False: the rear belly keeps a hard back edge of its own, as in body v4, and there is no strip
def soft_edge(rear, KEEL, out=3):
    """Makes the rear belly's back edge a soft strip of its own, both corners included. When he falls on his back it lands 3 mm before the hard tail does. The belly ends on one slope at 45 degrees,
    which it also prints on. The strip is what is missing behind it, and 3 mm more. A bulb along its inside is pushed into a groove in the belly from outside, and nothing else holds it.
    It is solid at the corners, for he nearly always lands on one of them. Between them it has pockets, open to the inside. ../frame/squeeze_edge.py says how hard it pushes back"""
    slope, back, k = -145.05, -147.3, 2 ** .5   # where the belly ends: x + z on its slope, and above that x, level with the back of the lip behind the tail
    behind = lambda t: prism("side", [(-190, 40), (back + t, 40), (back + t, slope - back + (k - 1) * t), (slope + 60 + k * t, -60), (-190, -60)], -70, 70)   # everything behind its end, t mm farther in
    at = lambda u, w: (-139.6 + (u + w) / k, slope + 139.6 + (w - u) / k); along = lambda q, lo, hi: prism("side", [at(*p) for p in q], lo, hi)   # from the groove's middle u mm down the slope and w mm in
    top = prism("front", [(-60, -40), (60, -40), (60, 4.5), (41, 4.5), (39, 2.5), (-39, 2.5), (-41, 4.5), (-60, 4.5)], -170, -100)   # its upper edge keeps the same gap to the tail as the belly
    bulb = lambda t: along([(-1.8 - t, -1), (-1.8 - t, .8), (-2.2 - t, 1.3), (-1.3 - t, 2.4 + t), (1.3 + t, 2.4 + t), (2.2 + t, 1.3), (1.8 + t, .8), (1.8 + t, -1)], -36 - t, 36 + t)
    full = KEEL.grown(lambda n: out if n[0] < -.4 and n[2] < .05 else 0); strip = full(0) & top & behind(0); room = full(-2) & behind(0) & box(-170, -100, -60, 60, -40, .8)
    for lo, hi in ((-13, -3.8), (3.8, 10.4)):   # two rows of pockets, above and below the bulb
        for i in range(6): strip = strip - (room & along([(lo, 1), (hi, 1), (hi, -14), (lo, -14)], -33 + i * 11.3, -23.5 + i * 11.3))
    strip = fuse(strip, bulb(0) - behind(0))
    wall = (KEEL(0) & top & behind(2.1)) - behind(0); seat = along([(-4.4, 0), (-4.4, 2.6), (-2.6, 4.4), (2.6, 4.4), (4.4, 2.6), (4.4, 0)], -38, 38)
    return fuse(rear - behind(0), wall, seat, (box(back, -140.6, -40, 40, .8, 2.4) & KEEL(-.3)) - behind(0)) - bulb(.15), strip
def mounts(front, mid, tail, pan, rear):
    """What holds the covers. Middle: four hooks under the edges of the front deck's roof. Chest: two screws into the middle and two into the
    front belly. Bellies: one screw each from below into the hip carrier. Tail: four tongues under the middle's edge, and one screw into the
    back cage that stays in the tail. Collar: a hook on the left under the middle, and two tongues that the chest lies on."""
    def bar(o, d, r, lo, hi): return rod(o + d * lo, o + d * hi, r)
    def drop(o, d, r, lo, hi, up, root, far):   # a round post that prints lying down: pointed toward the bed, and with a rib under it from the wall at root to its free end
        a = o + d * lo; k = r / math.sqrt(2); side = d.cross(up).normalized(); high = side.cross(d).normalized()
        rib = [o + d * u + high * v - side for u, v in ((far, 0), (far, -2 * k + 1), (root, -2 * k + 1 - abs(far - root)), (root, 0))]
        return fuse(rod(a, o + d * hi, r), extrude(make_face(Polyline(*[a + side * i + high * j for i, j in ((-k, -k), (0, -2 * k), (k, -k), (0, 0))], close=True)), hi - lo, dir=d), extrude(make_face(Polyline(*rib, close=True)), 2, dir=side))
    for s in (1, -1):
        m = (lambda v: v) if s > 0 else (lambda v: Vector(v.X, -v.Y, v.Z)); R = lambda pts: Region("side", pts, *sorted((s * 20, s * 90)))
        # chest to the middle: the screw recess at the side is a real one
        d, o = m(SIDE[0]), m(SIDE[1])
        front = fuse(front, TRUNK.skin(R(cut45(21.8, 29.4, 78.6, 96, 2)), -3.4, -2)) - bar(o, d, HEAD, -1.3, 6) - bar(o, d, WAY, -9, 6)
        mid = fuse(mid, TRUNK.skin(R(cut45(12, 29.2, 78.8, 88.8, 2)), -5.7, -3.7) - TRUNK.skin(R(rectp(21.2, 40, 60, 100)), -3.7, 0), drop(o, d, BRASS + 1.8, -11.7, -3.7, Vector(0, 0, -1), -5.6, -11.7) & TRUNK(-3.7)) - bar(o, d, BRASS, -3.7 - DEEP, -3)
        # chest to the front belly
        d, o = FRONT[0], FRONT[1](s * 35); lo, hi = sorted((s * 29.5, s * 40.5)); a, b = sorted((s * 34, s * 36)); up = Vector(0, 0, 1)
        front = front - bar(o, d, HEAD, .2, 6) - bar(o, d, WAY, -9, 6)
        pan = fuse(pan, TRUNK.skin(Region("front", cut45(lo, hi, 34, 58, 3, "0011"), 20, 100), -7.7, -5.6), TRUNK.skin(Region("front", rectp(a, b, 1, 56), 20, 100), -11.5, -7) & box(27, 100, -90, 90, 1, 90), drop(o, d, BRASS + 1.8, -10.6, -2.6, up, -5.7, -2.6)) - bar(o, d, BRASS, -2.6 - DEEP, -1)
        # the chest's upper two screws hold nothing, they are there for the look: an M3 x 8 cuts its thread into each
        o = Vector(70 - (92 - 77) * T15, s * 29.5, 77)
        front = fuse(front - bar(o, d, HEAD, .2, 6), drop(o, d, 3, -6.8, -2, Vector(0, 0, -1), -2.2, -6.8)) - bar(o, d, BITE, -9, 1)
        # middle onto the deck: a rib on top of the roof's edge and a hook under it, where the deck's outer wall is cut out at 45 degrees
        for x0, x1, top in ((-54, -45.5, lambda x: 26.9 - x), (-20.6, -12, lambda x: 91.9 + x)):
            low = min(top(x0), top(x1)) - 1.5
            fin = prism("front", [(s * 47.6, 85.9), (s * 47.6, 89), (s * 60, 101.4), (s * 60, low - 4), (s * 52.5, low - 4), (s * 48, low), (s * 48, 85.9)], x0, x1) & TRUNK(-3)
            fin = fin - prism("side", [(x0 - 1, top(x0 - 1)), (x1 + 1, top(x1 + 1)), (x1 + 1, 85.9), (x0 - 1, 85.9)], *sorted((s * 40, s * 49.95)))
            # the rear one leaves 1 mm round the head of the hip servo's screw on the roof, at (-51.75, 45.25) and up to 4.5 wide. The notch runs out through the slope, so that no thin lip stays over it
            if x0 < -50: fin = fin - box(x0 - 1, -49.3, *sorted((s * 40, s * 48.5)), 80, 100)
            mid = fuse(mid, fin)
        # a block on each side pushes on the rear edge of the deck's roof when the tail pushes the middle forward in a fall, so that the hooks don't have to: the rear ones have 0.3 mm of air there
        # low enough for the hip servo's cable to pass over it. It needs a small support in the print
        stop = prism("top", [(-59.15, s * 38), (-59.15, s * 44.6), (-54.6, s * 50.2), (-54.6, s * 60), (-66.2, s * 60), (-66.2, s * 45), (-63.6, s * 42.4), (-61.8, s * 42.4), (-61.8, s * 38)], 81.6, 120)
        mid = fuse(mid, stop & prism("front", [(s * 37, 81.6), (s * 60, 81.6), (s * 60, 102), (s * 50, 92), (s * 50, 88), (s * 37, 88)], -70, -50) & TRUNK(-3))
        # tail to the middle: it goes on and off along a slope of 45 degrees, because the power button's key stands out there. So the upper tongues lie under a slanted end of the
        # middle's edge, along that way, and the lower ones only keep the sides from spreading
        lo, hi = sorted((s * 23.5, s * 36.5)); mid = mid - prism("side", [(-66.5, 106.1), (-64.2, 103.8), (-64.2, 95), (-72, 95), (-72, 106.1)], lo, hi)
        lo, hi = sorted((s * 24, s * 36)); tail = fuse(tail, prism("side", [(-71, 108), (-66.8, 108), (-66.8, 106), (-63.8, 103), (-63.8, 101.9), (-66.9, 101.9), (-71, 106)], lo, hi) & TRUNK(-1.5))
        down_there = R([(-70.5, 50), (-66.9, 50), (-62.3, 45.4), (-62.3, 36), (-70.5, 36)])
        behind = box(-71, -66.9, -90, 90, 0, 140)
        tail = fuse(tail, *[fuse(TRUNK.skin(q, -6.9, -4.9), TRUNK.skin(q, -6.9, -2) & behind) for q in (down_there,)], prism("front", [(s * 49.3, 49.9), (s * 57, 49.9), (s * 57, 57.6)], -70.5, -66.9) & TRUNK(-1.5))
        # the collar's places: a slanted edge for its hook, a notch for each of its tongues, and a slanted edge of the chest over it
        if s > 0: mid = mid - prism("side", [(-43.6, 105.4), (-42, 107), (-40, 107), (-40, 100), (-43.6, 100)], COLLAR_HOOK[0] - .4, COLLAR_HOOK[1] + .4)
        lo, hi = sorted((s * 30, s * 37.4)); mid = mid - box(8.7, 30, lo, hi, 100, 110); front = front - prism("side", [(13.9, 109.3), (15.7, 107.5), (13.9, 107.5)], lo, hi)
    # front belly to the hip carrier: the wall behind its screw leans on the carrier's foot, for a hit from the front
    pan = fuse(pan, prism("top", cut45(4, 28, -8, 8, 3), -30, -27), *[prism("side", [(5.4, -27.2), (26, -27.2), (26, -14), (5.4, -19)], y - 1.1, y + 1.1) for y in (-5.2, 5.2)], box(13.1, 15.1, -5, 5, -27.2, -18.9)) - rod((9, 0, -40), (9, 0, -20), WAY)
    # rear belly: like the front one it hangs on the hip carrier with one screw, and a hit on its back goes through its floor and two feet into the carrier's rear face. Behind it lies in the
    # tail's lower edge, which takes hits from below and from the side. The floor round the screw is 3.4 mm thick, because in a fall the hole's edge pushes the screw sideways. It keeps 3 mm off the battery cradle everywhere: there is no lip behind, and the seam lies 2 mm lower there
    keels = [prism("side", [(-149, 2.4), (-125, 2.4), (-100, -8), (-64, -17), (-58, -14), (-43.3, -14), (-43.3, -26.6), (-61, -29), (-136, -15), (-149, -1)], y - .8, y + .8) & TRUNK(-.3) for y in (-9.6, 9.6)]
    feet = [box(-45.5, -43.3, *sorted((s * 5.2, s * 12.8)), -26.4, -14) for s in (1, -1)]
    edge = [box(-149, -143.6, -40, 40, .8, 2.4) & TRUNK(-.3), *[prism("side", [(-149, 1), (-134, 1), (-122, -13), (-134, -17), (-149, -2)], y - .8, y + .8) & TRUNK(-.3) for y in (-25, 25)]]   # so that the back edge doesn't bend in as far as the cradle
    rear = fuse(rear, prism("top", cut45(-76, -40.5, -10.4, 10.4, 3), -31, -26) & prism("side", [(-76, -26), (-59.8, -30.4), (-40.5, -30.4), (-40.5, -27), (-61, -27), (-61, -26)], -11, 11), *keels, *feet, *edge) - rod((-45, 0, -40), (-45, 0, -20), WAY + .2)
    lip = box(-147.3, -145.7, -36, 36, 1, 5.4)   # behind the tail's lower edge, so that it can't swing in against the cradle
    low = prism("front", [(-42, 4.5), (-39, 1.6 + .9), (39, 1.6 + .9), (42, 4.5), (42, 12), (-42, 12)], -152, -143); rear = fuse(rear - low - box(-152, -134, -60, 60, 4.6, 12), lip)
    tail = fuse(tail, TRUNK.layer(-2.4, 0) & prism("front", [(-41.5, 6.2), (-38.2, 2.9), (38.2, 2.9), (41.5, 6.2)], -152, -146))
    for s in (1, -1): tail = fuse(tail, prism("side", [(-132, 9.8), (-112, 9.8), (-112, 11.5), (-114, 13.5), (-130, 13.5), (-132, 11.5)], *sorted((s * 40, s * 60))) & TRUNK.layer(-4.4, -2))
    # tail to the cage: a rib hangs from its roof in front of each of the cage's two towers. A hit on the back first bends the tail over, and only after AIR do the ribs' ends push on
    # the towers. They don't touch the back wall, or the hit would go straight through them. Each reaches round its tower's outer face for a hit from the side.
    # In the right one a screw with a washer stays in a room of its own: both go in from below, the washer through a slot of its own, and the screw's head only passes the opening with a click. The key gets there through the catch and a tube.
    # The room's inner corner is cut at 45 degrees, because the power button's seat passes there. The screw pulls the tail's edge against the middle's
    for s in (1, -1):
        y, z, mid_y = s * 21, KEY_Z, sorted((s * 20, s * 22)); face = lambda pts, x0, x1: prism("front", [(s * a, b) for a, b in pts], x0, x1)
        end = face([(17.7, 67), (25, 67), (25, 76.4), (22.4, 79), (20, 79), (17.7, 76.7)], -114, -109.5 - AIR)
        if s < 0: end = fuse(end, face([(17.7, z - 5.5), (26.6, z - 5.5), (26.6, 74.5), (22.3, 79), (20, 79), (17.7, 76.7)], -130.5, -110 - AIR), face([(15.4, 62), (26.6, 62), (26.6, 74.5), (22.3, 79), (20, 79), (15.4, 74.4)], -120.4, -110 - AIR))
        brace = face([(22, 64), (28.2, 64), (60, 95.8), (60, 120), (22, 120)], -113, -111.4) - face([(26, 72), (30, 72), (45, 87), (45, 88), (40, 90.5), (26, 90.5)], -114, -110)
        reach = prism("side", [(-112, 64), (-103.5, 64), (-103.5, 70.3), (-112, 78.8)], *sorted((s * 25.7, s * 28.2)))
        beam = prism("side", [(-140, z), (-111.5, z), (-111.5, 110), (-137, 110), (-137, 83), (-134, 81), (-140, 75)] if s < 0 else [(-122, 67), (-111.5, 67), (-111.5, 110), (-131, 110), (-131, 76)], *mid_y)
        beam = beam - prism("side", [(-125, 110), (-125, 88.5), (-120.5, 84), (-116, 88.5), (-116, 110)], *mid_y)
        rib = fuse(beam, end, brace, reach, *([disc("front", (y, z), 3.3, -140, -115)] if s < 0 else [])) & TRUNK(-1.5)
        if s < 0:
            rib = rib - disc("front", (y, z), 1.9, -160, -115.8) - disc("front", (y, z), 2.5, -118, -100)   # 1 mm of play all round, so that the screw only holds the tail back
            rib = rib - box(-129.3, -115.8, -24.65, -17.35, z - 3.65, z + 3.65) - box(-129.3, -123.5, -23.75, -18.25, z - 6, z) - box(-123.6, -115.8, -22.7, -19.3, z - 6, z) - box(-116.7, -115.8, -24.65, -17.35, z - 6, z)
            rib = rib - box(-131, -120.4, -18.6, -17, z - 3.65, z + 3.65) - prism("side", [(-135, 87.5), (-108, 60.5), (-108, 50), (-135, 50)], -17.5, -10) - box(-120, -105, -18.8, -17, 50, z + 1.5)
        tail = fuse(tail, rib)
    return front, mid, tail, pan, rear
def collar_holds(collar):
    """The collar goes down 4 mm too far forward and slides back: a hook on the left goes under the middle's rear edge. The chest keeps it there, and lies over its two tongues."""
    collar = fuse(collar, prism("side", [(-41.8, 111.5), (-41.2, 111.5), (-39.9, 110.2), (-39.9, 102.4), (-45.4, 102.4), (-45.4, 103.4), (-41.8, 107)], *COLLAR_HOOK))
    for s in (1, -1):
        collar = fuse(collar, prism("side", [(9, 109.5), (13.8, 109.5), (13.8, 109.2), (17.2, 105.8), (17.2, 105.4), (9, 105.4)], *sorted((s * 31.6, s * 37))))
    return collar
LATCH_SCREWS, LATCH_TOP = ((-12.5, 64.5), (12.5, 64.5)), -140.9   # y and z of the tail catch's two screws, and x of their flat heads' tops
def trunk():
    """Leaves 3 mm of room for the legs at every hip angle that the rules in training/sim.py allow."""
    front_x, arch_x, lean, flat = 25.5, 7, 24, 35.5   # front edge of the hip opening, front end of its flat top, how far the rear belly leans in, half the width of its flat floor
    KEEL = Hull(**BODY, extra=TAPER + [((-1 / 16, s, -math.tan(math.radians(lean))), (XT, s * 52.3, 4.6)) for s in (1, -1)])   # the rear pan leans in below its top edge, for the same reason
    HIP = Region("side", [(XT, -90), (XT, 14), (-44, 32), (arch_x, 32), (front_x, 32 + arch_x - front_x), (front_x, -90)], -90, 90)
    NECK = Region("top", cut45(-42, 45, -31, 31, 6.5), 80, 140); up = box(-300, 300, -300, 300, 6, 300)
    skin = (TRUNK.layer(-2.4, 0) & up) - NECK(0) - HIP(4.4)
    front, tail = skin & box(XF, 300, -300, 300, -300, 300), skin & box(-300, XT, -300, 300, -300, 300)
    # the tail slides back 5 mm to clear the lip, then lifts off over the power button and the charging jack, which stay on the cradle
    # the dark saddle the neck and hips hang from: middle section, hip arch and a hidden flange behind the white edges
    arch = lambda a, b, t: (HIP(t) - HIP(0)) & TRUNK.layer(a, b) & box(-300, 300, -300, 300, 5.4, 300)
    mid = fuse(((TRUNK.layer(-STEP - 2.4, -STEP) & up) - NECK(0) - HIP(2)) & box(XT + .4, XF - .4, -300, 300, 20, 300), ((TRUNK.layer(-STEP - 2.4, -STEP - .5) & up) - NECK(0) - HIP(2)) & box(XT - 4.4, XF + 7, -300, 300, 20, 300), arch(-STEP - 2.4, -STEP - .5, 9), arch(-3.6, -1, 3.8)) - box(front_x - 2, front_x + 6, -90, 90, 0, 7.4)
    pan = lambda h, w=39: (h(0) - h(-2.4) - (h(-2.2) & box(-300, 300, -w, w, -90, 90))) & box(-300, 300, -90, 90, -90, 4.6)   # 2.4 mm sides on a 2.2 mm floor
    wall = lambda x0, x1, z: box(x0, x1, -90, 90, -90, z) & TRUNK(-1)
    rear = fuse(pan(KEEL, flat) & box(-300, XT, -90, 90, -90, 90), wall(XT - 2.2, XT, 4.6) & KEEL(-1), KEEL.layer(-4.2, -2.8) & box(-300, XT - 9, -90, 90, 0, 9.5), KEEL.layer(-4.2, -2) & box(-300, XT - 9, -90, 90, 0, 4))
    pan = fuse(pan(TRUNK) & box(front_x, 300, -90, 90, -90, 90), wall(front_x, front_x + 2.2, 4.6))
    # chest: one raised cover; under it the dark pan climbs into the armour as the air intake for the hip drives
    CP = Region("front", [(-29, 86), (29, 86), (39, 76), (45, 53), (36, 44), (-36, 44), (-45, 53), (-39, 76)], 20, 100)
    front = fuse(front, TRUNK.skin(CP, -1, 1.8));
    IN = Region("front", [(-60, 6.8), (-60, 0), (60, 0), (60, 6.8), (46, 6.8), (30, 36), (-30, 36), (-46, 6.8)], front_x, 100)
    front = front - TRUNK.skin(IN, -5, 5); lv = fuse(TRUNK.skin(IN, -2.8, 0, -.8), TRUNK.skin(IN, -4.4, -2.7, 3) & box(26.6, 300, -46, 46, 8, 60))
    for k in range(3):   # slots that rise by 45 degrees toward the inside, so that they print without support and nobody sees in
        at = lambda z, x: (70 - (92 - z) * T15 + x, z - x)   # x mm out from the wall's outside, along the slope
        lv = lv - Region("side", [at(29.4 - k * 8, 9), at(29.4 - k * 8, -9), at(26 - k * 8, -9), at(26 - k * 8, 9)], -25 - k * 4, 25 + k * 4)(0)
    pan = fuse(pan, lv, TRUNK.skin(Region("front", rectp(-50, 50, 1, 38), 26, 100), -7.6, -5.8) & box(front_x + 2, 100, -50, 50, 1, 60), box(front_x + 2, 100, -50, 50, 1, 3) & TRUNK(-1))
    for s in (1, -1):
        lo, hi = sorted((s * 20, s * 90)); R = lambda pts: Region("side", pts, lo, hi)
        mid = fuse(mid, TRUNK.skin(R(cut45(-57, 9, 42, 81, 7)), -STEP - 3.3, -STEP - 2)) - TRUNK.skin(R(cut45(-54, 6, 44, 78, 7)), -STEP - .9, 5)
        out, cut, top = 1.3, 12, 48.4   # raised over the hip block, which swings out when the leg turns. Low and well cut off, because the leg swings past outside
        mid = fuse(mid, TRUNK.skin(R(cut45(-47, 9, 25, top, cut, "0011")), -STEP - 1, out) - HIP(0)) - prism("side", cut45(-43.6, 5.6, 24, 46.5, 9.4, "0011"), *sorted((s * 20, s * 54.8)))
        for q in slots(6, -46 + 3 * T15, 53, 72): mid = mid - R(q)(0)
        mid = mid - cable_notch(s)
        # grips to pull the tail off by
        for k in range(4): tail = fuse(tail, TRUNK.skin(R(rectp(-124 + k * 7, -120.6 + k * 7, 34, 62)), -1, 1.4))
    LT = Region("front", cut45(-24, 24, 57, 73, 5), -200, -118)
    # the catch lies 2.5 mm behind the tail's face, so that in a fall the wide face lands first. Beside the button the wall over it is thicker. Behind its middle there is no wall, only the power button's housing and the battery cradle's edge
    catch = TRUNK.skin(LT, -5.4, -2.5, -.4) - TRUNK.skin(Region("front", rectp(-16, 16, 59, 62.5), -200, -118), -4.2, 5) - box(-145.4, -140, -11.5, 11.5, 67, 80) - box(-145.6, -140, -12.5, 12.5, 50, 59)
    put("battery_latch", "trunk", catch - fuse(*[disc("front", c, .9, -146.9, -140) for c in LATCH_SCREWS], disc("front", (-21, KEY_Z), 1.4, -160, -140)), ACCENT)
    seat = TRUNK.skin(LT, -6.8, -2, 2) - box(-160, -130, -13, 13, 50, 90)
    for s in (1, -1): seat = fuse(seat, prism("side", [(-147.8, 74.5), (-143.2, 74.5), (-147.8, 79.1)], *sorted((s * 13, s * 22))), prism("side", [(-143.5, 60.4), (-140.9, 60.4), (-140.9, 68.6), (-143.5, 71.2)], *sorted((s * 9.9, s * 16))))
    tail = fuse(tail, seat & TRUNK(-2), *[TRUNK.skin(Region("front", [(s * 11, 73), (s * 27, 73), (s * 24, 78), (s * 11, 78)], -200, -118), -4.4, -2) for s in (1, -1)]) - TRUNK.skin(LT, -5.5, 5) - disc("front", (-21, KEY_Z), 1.9, -160, -138)
    for y, z in LATCH_SCREWS: tail = tail - disc("front", (y, z), 1.25, -160, -135) - ring("front", (LATCH_TOP, y, z), [(0, 2), (4.0, 2), (4.0, 0), (1.25, -.75), (0, -.75)])   # two small screws from inside hold it
    tail = tail - power_button.opening()   # the power button and its light look out here
    tail = fuse(tail, slab("front", cut45(JACK[0] - 11.5, JACK[0] + 11.5, JACK[1] - 10.5, JACK[1] + 12.5, 6), -149, -151.4, 1.2)) - disc("front", (JACK[0], JACK[1] + 1), 8.7, -160, -140)   # raised rim round the charging port, open wide enough for a 14 mm plug
    mark = extrude(Plane((-170, 30, 47), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)) * Text("02", font_size=15, font_path="C:/Windows/Fonts/bahnschrift.ttf"), amount=40, dir=(1, 0, 0))   # unit marking, engraved
    tail = tail - (TRUNK.layer(-1, 5) & mark)
    front, mid, tail, pan, rear = mounts(front, mid, tail, pan, rear)
    if SOFT_EDGE: rear, strip = soft_edge(rear, KEEL); put("pan_edge", "trunk", strip, DARK, "rubber")
    put("pan_front", "trunk", pan, DARK); put("pan_rear", "trunk", rear, DARK)
    put("trunk_front", "trunk", front, WHITE); put("trunk_mid", "trunk", mid, DARK); put("trunk_tail", "trunk", tail, WHITE)
    put("neck_collar", "trunk", collar_holds(slab("top", cut45(-48, 51, -37.5, 37.5, 12), 106, 114.5, 2) - NECK(-.6) - (TRUNK(0) & box(XF, 300, -90, 90, 0, 200)) - TRUNK(-STEP) - collar_notch()), DARK)

def collar_notch(edge=-41.4, top=114.5, deep=.8, r=1.2):
    """Room for two thin cables at the neck collar's rear edge when he leans forward: 16 mm wide, rounded on top, and it starts and ends softly."""
    soft = lambda y: 1 if abs(y) <= 8 else (1 + math.cos(math.pi * (abs(y) - 8) / 4)) / 2
    def cut(z, more): return Plane.XY.offset(z) * make_face(Polyline(*[(edge + .02 - soft(y) * (deep + more), y) for y in range(-12, 13)], (edge + 3, 12), (edge + 3, -12), close=True))
    turns = [math.radians(a) for a in (0, 20, 40, 60, 80)]
    return loft([cut(100, 0)] + [cut(top - r + r * math.sin(a), r * (1 - math.cos(a))) for a in turns] + [cut(top + .5, r)], ruled=True)

def power():
    """The battery cradle and what it carries, drawn in ../frame."""
    put("battery_cradle", "trunk", battery_cradle.cradle(), DARK); put("battery_bar", "trunk", battery_cradle.bar(), DARK)
    for name, draw in (("button_key", power_button.key), ("button_housing", power_button.housing), ("light_bar", power_button.light_bar)): put(name, "trunk", draw(), WHITE if name == "light_bar" else DARK)
    put("trunk_top_back", "trunk", kit.solid("trunk_top_back") - fuse(*[disc("top", (x, y), 1.7, 40, 70) for x in (-101, -73) for y in (-20.5, 20.5)]), DARK)
    # the bought parts, only to look at and to check against
    put("button_switch", "trunk", power_button.switch(), "#1f5a34")
    f = battery_cradle.BACK + 3.05; back = battery_cradle.BACK; put("charging_jack", "trunk", fuse(disc("front", JACK, 3.97, f - 5.7, f + 1), disc("front", JACK, 5.5, f, f + 2.7), disc("front", JACK, 4.2, f, f + 7.8), disc("front", JACK, 4, f, f + 15.2), disc("front", JACK, 5.8, back - 2.45, back - .05)) - disc("front", JACK, 2.85, f - 6, f + 3.3) + disc("front", JACK, 1, f - 3.9, f + 4), BLACK)   # Same Sky PJ-005A: goes in from inside, washer and nut outside

WIRE_GAP = 9.5, 125, 2.5   # half the width, the top and the cut corners of the notch for the head's wires in the neck cover
def wire_gap(walls):
    """Behind, in the middle, the neck cover is open from its lower edge up. The head's wires go through there in one loose loop and
    lean on the edges when he looks up or down, so the edges are round, 1 mm on both faces."""
    y, z, c = WIRE_GAP
    cut = walls - prism("front", [(-y, 80), (y, 80), (y, z - c), (y - c, z), (c - y, z), (-y, z - c)], -60, -8)
    def new(e):
        q = [e.position_at(t) for t in (0, .02, .5, .98, 1)]
        return all(p.X < -8 and abs(p.Y) < y + .01 and p.Z < z + .01 for p in q) and not (e.geom_type == GeomType.LINE and abs(q[0].Y - q[4].Y) < .01)   # not those that go through the wall
    return cut.fillet(1, [e for e in cut.edges() if new(e)])

NECK_SCREW = 1, 107   # side view: where a screw holds each half of the neck cover to its neck plate
def neck():
    """The neck cover in a left and a right half that meet on a fine line down the middle. They go on last, over the plugs and
    the horns' screws. Each prints lying on its cheek, without supports."""
    at, seam, c = (1, 0, 90), .15, 2   # neck pivot, half the gap between the halves, the bevel round the cheeks
    fan = lambda x, z, a0, a1, t=0: prism("side", [(x, z)] + [(x + 90 * math.sin(a), 90 + 90 * math.cos(a)) for a in np.linspace(math.radians(a0), math.radians(a1), 7)], -40, 40, t)
    drum = lambda r0, r1, y0, y1: ring("side", at, [(r0, y0), (r1, y0), (r1, y1), (r0, y1)])
    shutter = drum(37.3, 39.5, -26, 26) & fan(1, 90, -58, 73)
    cheek = ring("side", at, [(0, 24), (39.5, 24), (39.5, 28.4 - c), (39.5 - c, 28.4), (0, 28.4)]) & fan(1, 92, -58, 73)
    P = [(-20, 109), (22, 109), (15, 141), (15, 156), (-13, 156), (-13, 141)]
    blade = fuse(slab("side", P, 24, 28.4, 1), slab("side", around((1, 156), 15.13, 48), 24, 28.4, 1))
    # inside, 2 mm of wall are enough between the edges and what rests on the neck plates
    floor = 26.4; hollow = fuse(drum(0, 37.3, 20, floor) & fan(1, 92, -58, 73, -2), prism("side", P, 20, floor, -2), disc("side", (1, 156), 13.1, 20, floor)) - disc("side", NECK_SCREW, 5.5, 20, floor)
    band = prism("side", [(-20, 122), (22, 122), (19.5, 137), (-17.5, 137)], -25, 25) - prism("side", [(-18, 100), (20, 100), (17.2, 140), (-15.2, 140)], -23.8, 23.8)
    ramp = prism("side", [(1 - math.sqrt(39.5 ** 2 - 31 ** 2), 121), (-19, 128), (-17, 128), (-20.5, 120)], -23.9, 23.9)   # behind, so the notch's edge runs smoothly from the round part into the band
    walls = wire_gap(fuse(shutter - box(-15, 17, -23.8, 23.8, 100, 140), fuse(band, ramp) - drum(0, 37.3, -30, 30)))
    for s, side in ((1, "left"), (-1, "right")):
        m = (lambda q: q) if s > 0 else mirror_y; plate = 24.4 if s > 0 else 21.75   # how far out this side's neck plate reaches
        half = walls & box(-60, 60, seam, 60, 0, 200)
        half = fuse(half, cheek, blade) - hollow
        if s > 0: half = half - box(-15.8, 17.8, 20, plate + .35, 92, 139)   # a shallow pocket inside, for the left plate is thicker
        x, z = NECK_SCREW; half = fuse(half, disc("side", (x, z), 4.5, plate + .1, floor + .1), prism("side", rectp(-11, 13, 129, 135), plate + .1, floor + .1),   # rests on the plate at the screw and at the top
                    *[prism("side", [(x0, 105), (x0 + 2 * k, 105), (x0 + 3.7 * k, 117), (x0 + 1.7 * k, 117)], plate - 2, floor + .1) for x0, k in ((14.8, 1), (-12.8, -1))])   # and grips its two edges, so one screw is enough
        half = half - disc("side", (x, z), 1.7, 20, 30) - disc("side", (x, z), 3.05, 26.6, 30)
        for x0, x1, x2, z0 in ((20, 40, 20, 126), (20, 40, 20, 132), (-30, -18.2, -17.83, 128.6), (-30, -17.5, -17.13, 132.8)):   # the vents leave a rib beside the seam. Behind, they sit higher, above the notch
            half = half - prism("side", [(x0, z0), (x1, z0), (x1 if x0 > 0 else x2, z0 + 2.2), (x0, z0 + 2.2)], 3.5, 21)
        for x0, x1 in ((-60, 1), (1, 60)):   # a fine line where the halves meet
            half = half - (fuse(drum(38.9, 41, -1, .75) & fan(1, 90, -58, 73), prism("side", [(-21, 122), (23, 122), (20.5, 138), (-18.5, 138)], -1, .75) - prism("side", [(-19.35, 118), (21.35, 118), (18.75, 140), (-16.75, 140)], -2, 2)) & box(x0, x1, -5, 5, 0, 200))
        half = half - (ring("side", (1, 0, 156), [(11.4, 27.8), (12.6, 27.8), (12.6, 30), (11.4, 30)]))   # the hub, drawn with a line
        for p in around((1, 156), 8.2, 6): half = half - disc("side", p, 1.3, 27.6, 30)
        if s < 0: half = half - box(-9.6, 11.6, 23, 26.8, 139.3, 144.6) - prism("front", [(20, 112), (24, 112), (26.4, 114.4), (26.4, 140), (20, 140)], -7.4, 8.4)   # the nod servo's two plugs, and a groove for their cables, which go straight down from there
        else: half = fuse(half - disc("side", (1, 97), 3.7, 23, 26.4), (drum(35.3, 37.4, -4, 5) & fan(1, 90, 30, 44)) - drum(36, 38, -5, seam),
                         *[fuse(prism("side", [(x - k * 1.1, 126.5), (x, 126.5), (x - k * .28, 130.5), (x - k * 1.38, 130.5)], -4, 5), prism("side", [(x - k, 126.5), (x + k * .6, 126.5), (x + k * .32, 130.5), (x - k * 1.28, 130.5)], seam, 5)) for x, k in ((17.93, 1), (-15.93, -1))])   # tongues that slide under the other half. And a dent inside for the head of the horn's top screw
        put(f"neck_yoke_{side}", "neck_lower", m(half), DARK)

THIGH = [(-50, 46), (-11, 46), (15, 20), (-6, -96), (-20, -110), (-49, -110), (-63, -96), (-78, 18)]   # side view, corners of the thigh cover
THIGH_SCREWS = [(-56.5, -34), (-9.6, -34)]   # they go into posts on the outer thigh plate, see ../frame/thighs.py
THIGH_EDGE = 9   # its bevel. The flat face inside it is this much smaller all round
KNEE = -35.06, -78.72   # the knee's axis
def thigh_hull(): return Hull(side=THIGH, top=[(100, 67), (100, 124), (-160, 124), (-160, 67)], front=[(67, 60), (67, -140), (124, -140), (124, 60)], extra=chamfer_ring(THIGH, 124, THIGH_EDGE), bevel=2, mid=(-35, 95, -30))
CAP_SCREWS = ((-35, 0), 8), (KNEE, 6)   # middle and radius of the three screws in the hip cap and in the knee cap
def cap_screws(c, r0): return around(c, r0, 3, math.pi / 2)
def prism_holes(c, r0, d, lo, hi): return fuse(*[disc("side", p, d / 2, lo, hi) for p in cap_screws(c, r0)])
def sinks(c, r0, y): return fuse(*[ring("side", (p[0], y, p[1]), [(0, -1), (2.0, -1), (2.0, 0), (1.25, .75), (0, .75)]) for p in cap_screws(c, r0)])   # for the flat heads of M2 screws, whose tops lie at y
def leg(side):
    s, L = (1, "left") if side > 0 else (-1, "right"); m = (lambda q: q) if s > 0 else mirror_y
    def add(name, body, shape, *a): put(f"{L}_{name}", f"{L}_{body}", m(shape), *a)
    # thigh: one wedge from hip to knee, open inside
    S, TH = THIGH, thigh_hull()
    th = TH.layer(-2.2, 0) - box(-200, 200, 0, 69.4, -200, 200)
    for i in (6, 7, 0, 1):   # the open side slopes back towards the rear and top edges, to clear the body when the hip turns and leans
        (x0, z0), (x1, z1) = S[i], S[(i + 1) % 8]; k = T15 / math.hypot(x1 - x0, z1 - z0)
        th = split(th, bisect_by=Plane(origin=(x0, 69.4 + 12, z0), z_dir=((z0 - z1) * k, -1, (x1 - x0) * k)), keep=Keep.BOTTOM)
    th = th - box(-61, 100, 0, 117, -200, -48) - box(-200, 100, 0, 117, -200, -85.2)
    for c, r in (((-35, 0), 28.6), (KNEE, 17.6)): th = th - disc("side", c, r, 123.6, 130)
    # a seat round each screw, resting on its post, and three pegs that rest on the plate itself
    for c in THIGH_SCREWS: th = fuse(th, disc("side", c, 5, 119.8, 122.5)) - disc("side", c, 1.7, 115, 130) - disc("side", c, 3.15, 122.4, 130)
    th = fuse(th, *[disc("side", c, 2.5, 114.7, 122.5) for c in ((-46, 6), (-24, 6), (-45, -52.5))])
    for c, r0 in CAP_SCREWS: th = th - prism_holes(c, r0, 2.5, 118, 124) - sinks(c, r0, 122.5)   # three small screws from inside hold each cap
    th = th - (disc("side", (-35.065, -.07), 44.25, 60, 114.4) & box(-60, -10, 0, 200, 43, 60))   # the hip bracket's front edge swings past inside, under the roof
    inner = 83   # the panel's inner edge, clear of the slope on the front upper edge
    FP = Region("front", cut45(inner, 110, -38, 14, 6), -20, 60); th = th - loop(TH, FP); th = screws(TH, th, "front", [(inner / 2 + 55, 7), (inner / 2 + 55, -31)], -20, 60)
    add("thigh_shell", "thigh", th, WHITE)
    # hip: ring and cap in one part, with the line between them. All 28 / 33 of the size they were first drawn in
    k = 28 / 33; c = (-35, 123, 0)
    cap = fuse(ring("side", c, [(25 * k, 0), (28, 0), (28, 4), (25.5, 6.5), (25 * k, 6.5)]), ring("side", c, [(24 * k, 0), (25.5 * k, 0), (25.5 * k, 3), (24 * k, 3)]),
               ring("side", c, [(0, 0), (24.5 * k, 0), (24.5 * k, 6), (24.5 * k - 2.5, 8.5), (12 * k, 8.5), (12 * k - 1.5, 7), (0, 7)]))
    for p in around((-35, 0), 17.3 * k, 6): cap = cap - disc("side", p, 2 * k, 130, 140)
    add("hip_cap", "thigh", cap - prism_holes(*CAP_SCREWS[0], 1.8, 122, 127) - disc("side", (-35, 0), 40, 100, 123.6), GREY)
    kx, kz = KNEE
    kn = ring("side", (kx, 123, kz), [(0, 0), (17, 0), (17, 4), (14.8, 6.2), (7.6, 6.2), (6.4, 5), (0, 5)])
    for p in around((kx, kz), 11.2, 6): kn = kn - disc("side", p, 1.4, 127.8, 140)
    add("knee_cap", "thigh", kn - prism_holes(*CAP_SCREWS[1], 1.8, 122, 127) - disc("side", KNEE, 40, 100, 123.6), GREY)
    # shin guard: ends on circles round the knee and the ankle, so the gaps stay even as it walks
    SS = [(-11, -95), (-11, -138), (-20, -156), (-43, -156), (-52, -138), (-52, -95)]
    G = Hull(side=SS, top=[(100, 66), (100, 119), (-160, 119), (-160, 66)], front=[(66, -60), (66, -200), (119, -200), (119, -60)], extra=chamfer_ring(SS, 119, 8), bevel=2, mid=(-35, 93, -125))
    g = G.layer(-2.2, 0) - box(-200, 200, 0, 66.1, -300, 200) - box(-200, -19, 0, 116.6, -200, 0) - box(-200, 200, 0, 200, -100, 0) - box(-200, 200, 0, 116.6, -200, -140)
    g = g - disc("side", (-35, -78.7), 39.5, 108, 140) - disc("side", (-35, -157.4), 20.5, 60, 140)
    add("shin_guard", "shin", g, WHITE)
    F = Hull(side=[(37, -189), (37, -180.5), (-18, -180.5 + 55 * T15), (-66, -180.5 + 55 * T15), (-81, -180.5), (-81, -189)], top=[(37, 80), (21, 64), (-68, 64), (-81, 77), (-81, 103), (-68, 116), (21, 116), (37, 100)],
             front=[(64, -189), (64, -168), (70, -162), (110, -162), (116, -168), (116, -189)], bevel=2.2, mid=(-20, 90, -178))
    f = (F(0) - (F(-2.2) + Pos(0, 0, -8) * F(-2.2))) & box(-200, 200, 0, 200, -187.6, 0)
    f = f - box(-64, -6, 71.6, 109.4, -178, -100) - box(-74, -46, 71.6, 109.4, -170, -100)
    for y0, y1 in ((71.4, 65.6), (109.6, 115.4)): f = fuse(f, slab("side", [(-62, -172), (-8, -172), (-18, -162), (-18, -150), (-27.5, -140.5), (-42.5, -140.5), (-52, -150), (-52, -162)], y0, y1, 1.4))
    TOE = Region("top", rectp(12, 100, 0, 200), -200, -100)
    add("toe_cap", "foot", f & TOE(-.5), DARK, "rubber"); f = f - TOE(0)
    for p in around((-35, -157.4), 7.5, 4, math.pi / 4): f = f - disc("side", p, 1.4, 114, 130)
    add("foot_shell", "foot", f, WHITE)
def left_leg(): leg(1)
def right_leg(): leg(-1)

SECTIONS = [trunk, power, neck, left_leg, right_leg]
def add_head(d):
    """The head's printed parts, and everything in it, but not its screws."""
    sys.path.insert(0, str(kit.HERE.parents[1] / "model"))
    import shapes; from core import turned; from robot import robot
    for item in robot().items:
        if item.on not in ("head", "left_antenna", "right_antenna") or item.part.kind in ("screw", "wire") or item.id.startswith(("head_roll", "head_servo_mount")) or item.id == "head_bearing": continue
        for mesh in shapes.build(item.part).bodies:
            v = mesh.corners @ turned(item.turn).T + item.at
            if item.id == "head_bearing_mount": d.pieces["bearing_mount"].update(v=v, f=mesh.sides)
            elif item.part.kind == "printed": d.add(item.id, item.on, (v, mesh.sides), mesh.color, mesh.finish)
            else: d.pieces[f"{item.id} {mesh.name}"] = dict(body=item.on, v=v, f=mesh.sides, color=mesh.color, finish=mesh.finish, kind="skeleton", new=False)
    del d.pieces["head_board"]   # a board of the published robot that ours doesn't have
    for name in [n for n, (body, *_) in d.boxes.items() if body == "head"]: del d.boxes[name]   # their real shapes are in here already
def make():
    d = Design("Datum", "Clean industrial: closed off-white armour over dark machinery, 15 and 45 degree planes, one accent where hands and drives are")
    d.remove(*[n for n, p in d.pieces.items() if p["kind"] == "shell"])
    for n, p in d.pieces.items():
        if "palonier" in n: d.recolor(n, GREY, "metal")
        elif "foot_bottom" in n: d.recolor(n, DARK, "rubber")
        elif "servo" in n or "middlecase" in n or "switch" in n: d.recolor(n, BLACK)
        else: d.recolor(n, DARK)
    for fn in SECTIONS:
        for name, body, v, f, color, finish in build(fn):
            if name in MODS: d.pieces[name].update(v=v, f=f)   # a frame part with our screw holes in it
            else: d.add(name, body, (v, f), color, finish)
    for n, box in (("charging_jack", "charging jack"), ("button_switch", "power button")): d.pieces[n].update(kind="skeleton", new=False); del d.boxes[box]   # drawn in their real shape instead
    add_head(d)
    return d
def report(d):
    """What pokes out of the armour."""
    for b, H, t in (("trunk", TRUNK, -4.3),):
        pcs = [(n, p["v"]) for n, p in d.pieces.items() if p["body"] == b and p["kind"] == "skeleton"]
        for n, (bb, size, at) in d.boxes.items():
            if bb == b: pcs.append(("box " + n, np.array([[at[i] + size[i] / 2 * (1 if k >> i & 1 else -1) for i in range(3)] for k in range(8)])))
        for e in H.poke(pcs, b, t)[:12]: print("  sticks out", b, *e)
d = make()
if __name__ == "__main__":
    if "--report" in sys.argv: report(d)
    d.save()
