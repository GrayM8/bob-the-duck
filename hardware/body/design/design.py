# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#     "build123d==0.15.0", "trimesh==5.2.6", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1",
#     "pillow==13.0.0", "numpy==2.6.0", "mujoco==4.2.0", "onnxruntime==1.32.0",
# ]
# ///
"""The robot's printed shell: clean industrial armour in off-white and black. All in mm.

    uv run design.py    rebuild every part, check it, and draw it into _out/
    uv run export.py    then write the parts and weights the simulator uses
    uv run design.py --new    the same for the next version of body, thigh covers and neck, into _out/new/

Where the electronics sit comes from training/our_robot.toml. The engraved "02" uses a Windows font.
"""
import sys, math, inspect, hashlib, pickle, time
from pathlib import Path
import numpy as np
from scipy.spatial import HalfspaceIntersection
import kit
from kit import MODS, OUT, Design, triangles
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
SWITCH = Plane((-134.92, -.65, 88.25), x_dir=(1, 0, 1), z_dir=(0, 1, 0))   # switch board: middle of the edge its slider sticks out of, y pointing into the body, parts on the robot's left
def on_switch(a, b): return SWITCH.origin.X + (a + b) * math.sqrt(.5), SWITCH.origin.Z + (a - b) * math.sqrt(.5)   # side view point, from the board's own x and y

P_ = []
def put(name, body, shape, color, finish="plastic"):
    L = sorted(shape.solids(), key=lambda x: -x.volume)
    if len(L) > 1: print(f"   {name}: {len(L)} solids, dropping", [round(x.volume) for x in L[1:8]])
    if not L[0].is_valid: print("   BROKEN SOLID", name)
    P_.append((name, body, *triangles(L[0]), color, finish))
def build(fn, new=False):
    global P_
    here = OUT / "parts"; here.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5((LIB_SRC + repr([(np.round(n, 6).tolist(), round(float(k), 5)) for h in (HELM, TRUNK) for n, k in h.pl]) + repr((XH, STEP, EYE_Y, EYE_Z, XF, XT)) + inspect.getsource(fn) + (inspect.getsource(leg) if "leg" in fn.__name__ else "") + repr(new)).encode()).hexdigest()[:16]; name = fn.__name__ + "_new" * new; f = here / f"{name}_{key}.pkl"
    if f.exists(): return pickle.load(open(f, "rb"))
    t = time.time(); P_ = []; fn(new) if fn in CHANGED else fn(); print(f"built {name}: {len(P_)} parts, {time.time() - t:.1f} s", flush=True)
    for o in here.glob(f"{name}_{'?' * 16}.pkl"): o.unlink()
    pickle.dump(P_, open(f, "wb")); return P_
LIB_SRC = Path(__file__).read_text(encoding="utf-8").split("# === PARTS ===")[0]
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

# ------------------------------------------------------------------ head: a visor hood over a rear cowl, both sitting on a dark tray
XH, STEP = 6, 2.2   # hood ends at the roof break; the cowl and tray sit one wall further in, so parts overlap
HELM = Hull(side=[(118, 226), (106, 239), (XH, 240), (-94, 240 - 100 * T15), (-106, 200), (-106, 196.4), (-86, 170 + 24 * T15), (-62, 170), (118 - 56 * T15, 170)],
            top=[(118, -80), (100, -98), (-90, -68.5), (-106, -52), (-106, 52), (-90, 68.5), (100, 98), (118, 80)],
            front=[(98, 214), (72, 240), (-72, 240), (-98, 214), (-98, 190), (-78, 170), (78, 170), (98, 190)], bevel=2.4, mid=(0, 0, 205),
            extra=[((-.15, s, -1), (-62, s * 62, 170)) for s in (1, -1)])
EYE_Y, EYE_Z = 51, 207.5
def head():
    SPLIT = 183; far = box(-300, 300, -300, 300, SPLIT, 400)
    FACE = Region("front", [(-89, 150), (89, 150), (89, 211.5), (68.5, 232), (-68.5, 232), (-89, 211.5)], 80, 140)
    hood = HELM.layer(-2.6, 0) - FACE(0)
    hood = fuse(hood, (FACE(2.4) - FACE(0)) & HELM(-2.5) & box(96.6, 140, -200, 200, 100, 300)) & far & box(XH, 300, -300, 300, 0, 400)
    cowl = fuse(HELM.layer(-STEP - 2.4, -STEP) & box(-300, XH - .4, -300, 300, SPLIT - .5, 400), HELM.layer(-STEP - 2.4, -STEP - .7) & far & box(-300, XH + 8, -300, 300, 0, 400))   # with a lip under the hood
    hood = hood - loop(HELM, Region("top", cut45(26, 90, -44, 44, 12), 200, 300)); hood = screws(HELM, hood, "top", [(36, -34), (36, 34), (80, -34), (80, 34)], 200, 300)
    # vents over the computer, in the slope of the cowl
    for q in slots(7, -26, -66, -34): cowl = cowl - Region("top", [(y - 1, x + 6) for x, y in []] or [(b, a) for a, b in q], 205, 300)(0)
    for s in (1, -1):
        lo, hi = sorted((s * 40, s * 120)); R = lambda pts: Region("side", pts, lo, hi)
        hood = hood - HELM.skin(R(cut45(14, 66, 189.5, 212.5, 6)), -.9, 5)
        for q in slots(5, 20, 193.5, 208.5): hood = hood - R(q)(0)
        hood = hood - disc("side", (78, 193), 1.2, lo, hi); cowl = cowl - disc("side", (-74.5, 194.6), 7, lo, hi)
        cowl = fuse(cowl, (mirror_y if s < 0 else (lambda q: q))(ring("side", (-74.5, 66.5, 194.6), [(7, 0), (12.4, 0), (12.4, 4.1), (7, 4.1)])))   # flat boss the antenna turns on
        cowl = screws(HELM, cowl, "side", [(-20, 192)], lo, hi)
        PAD = Region("front", [(s * 73.5, 232.5), (s * 88, 218), (s * 100, 230), (s * 85.5, 244.5)], 50, 104)
        hood = fuse(hood, HELM.skin(PAD, -3.6, -2.5, 1.5)); put(f"head_pad_{'left' if s > 0 else 'right'}", "head", HELM.skin(PAD, -1.1, 1.2, -.5), ACCENT); hood = hood - HELM.skin(PAD, -1.2, 5)
    put("head_hood", "head", hood, WHITE); put("head_cowl", "head", cowl, WHITE)
    low = lambda x0, x1, z1: box(x0, x1, -300, 300, 100, z1)
    tray = fuse(HELM.layer(-2.4, 0) & low(XH, 300, SPLIT - .8), HELM.layer(-STEP - 2.2, -STEP) & low(-300, XH + 3, SPLIT - .8), HELM.layer(-STEP - 2.8, -2) & low(XH - 4, XH + 3, SPLIT - .8),   # flush with the part above it
                HELM.layer(-5, -3) & low(XH + 9, 90, SPLIT + 4) & box(0, 300, -300, 300, 177, 300), HELM.layer(-5, -2.2) & low(XH + 9, 90, 181) & box(0, 300, -300, 300, 177, 300),   # lips inside the hood and cowl
                HELM.layer(-STEP - 4.6, -STEP - 2.8) & low(-46, XH - 1, SPLIT + 4) & box(-300, 300, -300, 300, 177, 300), HELM.layer(-STEP - 4.6, -STEP - 2) & low(-46, XH - 1, 181) & box(-300, 300, -300, 300, 177, 300),
                (HELM(0) - Pos(-6, 0, 0) * HELM(-1)) & low(90, 300, SPLIT - .8)) - disc("top", (0, 0), 50, 150, 178) - box(12, 60, -100, -58, SPLIT - .4, 300)
    put("head_tray", "head", tray, DARK)
    face = prism("front", FACE.p, 94.4, 96.4, 2.4) & HELM(-3) & box(0, 200, -200, 200, 181, 300)
    for y in (-EYE_Y, EYE_Y): face = face - disc("front", (y, EYE_Z), 16.9, 80, 100)
    put("head_face", "head", face - prism("front", cut45(-21, 21, 192, 223, 5.1), 80, 100), WHITE)   # hole stays 1.5 mm inside the sensor cover, so no gap shows
    # wide lens (his left) and long lens (his right)
    w = ring("front", (96.5, EYE_Y, EYE_Z), [(16.1, -1.5), (16.8, -1.5), (16.8, 0), (23, 0), (23, 5.5), (20.8, 7.7), (20, 7.7), (16.1, 2)])
    put("lens_left", "head", w, WHITE)
    q = 22.6; f = slab("front", [(-EYE_Y + a, EYE_Z + b) for a, b in cut45(-q, q, -q, q, 9)], 96.5, 100.5, 1.2) - disc("front", (-EYE_Y, EYE_Z), 17, 90, 120)
    f = fuse(f, ring("front", (100, -EYE_Y, EYE_Z), [(16.5, 0), (20, 0), (20, 9.5), (18.8, 10.7), (16.5, 10.7)]), ring("front", (95, -EYE_Y, EYE_Z), [(16.1, 0), (16.8, 0), (16.8, 1.5), (17.2, 1.5), (17.2, 4), (16.1, 4)]))
    put("lens_right", "head", f, WHITE)
    win = slab("front", cut45(-22.5, 22.5, 190.5, 224.5, 6), 96.5, 101, 1.2) - ring("front", (96.5, 10.2, 207.5), [(0, -1), (6.5, -1), (6.5, .8), (9, 5), (0, 5)]) - prism("front", cut45(-18.5, -6.5, 195, 220, 3), 80, 120)   # solid cover, open where the camera and depth sensor look out
    put("sensor_window", "head", win, WHITE)
    for s, L in ((1, "left"), (-1, "right")):
        m = (lambda q: q) if s > 0 else mirror_y; u = np.array([-math.sin(math.radians(15)), 0, math.cos(math.radians(15))]); c = np.array([-74.5, s * 76.5, 194.6]); p = lambda t: tuple(c + u * t)
        hub = fuse(ring("side", (-74.5, 71.2 if s > 0 else -80.7, 194.6), [(0, 0), (11, 0), (11, 7.5), (9, 9.5), (0, 9.5)] if s > 0 else [(0, 0), (9, 0), (11, 2), (11, 9.5), (0, 9.5)]), rod(p(3), p(24), 4.2))
        put(f"antenna_{L}_base", f"{L}_antenna", hub, DARK)
        put(f"antenna_{L}_rod", f"{L}_antenna", fuse(rod(p(24.4), p(46), 2.6), rod(p(46), p(138), 1.5)), DARK)

# ------------------------------------------------------------------ body: chest and tail lap over a middle section, dark pan underneath
XF, XT = 14, -62   # shut lines, on the edges of the hip opening
BODY = dict(side=[(70, 92), (52, 110), (XT, 110), (-136, 110 - 74 * T15), (-150, 76), (-150, 0), (-136, -14), (-56, -30), (29, -30), (70 - 103 * T15, -11)],
            top=[(76, -44), (60, -60), (-134, -60), (-152, -42), (-152, 42), (-134, 60), (60, 60), (76, 44)],
            front=[(60, 90), (40, 110), (-40, 110), (-60, 90), (-50, -34), (50, -34)], bevel=2.4, mid=(-40, 0, 45))
TAPER = [((-1 / 16, s, z), (XT, s * 60, 90)) for s in (1, -1) for z in (-10 / 124, 1)]   # the tail narrows towards the back, so the thighs clear it when the hips turn
TRUNK = Hull(**BODY, extra=TAPER)
def trunk(new=False):
    """new: 3 mm of room for the legs at every hip angle the rules in training/sim.py allow."""
    front_x, arch_x, lean, flat = (25.5, 7, 24, 35.5) if new else (22, 4, 17.5, 39)   # front edge of the hip opening, front end of its flat top, how far the rear belly leans in, half the width of its flat floor
    KEEL = Hull(**BODY, extra=TAPER + [((-1 / 16, s, -math.tan(math.radians(lean))), (XT, s * 52.3, 4.6)) for s in (1, -1)])   # the rear pan leans in below its top edge, for the same reason
    HIP = Region("side", [(XT, -90), (XT, 14), (-44, 32), (arch_x, 32), (front_x, 32 + arch_x - front_x), (front_x, -90)], -90, 90)
    NECK = Region("top", cut45(-42, 45, -31, 31, 6.5 if new else 9), 80, 140); up = box(-300, 300, -300, 300, 6, 300)   # new: more room at the corners for the neck cover
    skin = (TRUNK.layer(-2.4, 0) & up) - NECK(0) - HIP(4.4)
    front, tail = skin & box(XF, 300, -300, 300, -300, 300), skin & box(-300, XT, -300, 300, -300, 300)
    # the tail slides back 5 mm to clear the lip, then lifts off over the switch and the charging jack, which stay on the cradle
    # the dark saddle the neck and hips hang from: middle section, hip arch and a hidden flange behind the white edges
    arch = lambda a, b, t: (HIP(t) - HIP(0)) & TRUNK.layer(a, b) & box(-300, 300, -300, 300, 5.4, 300)
    mid = fuse(((TRUNK.layer(-STEP - 2.4, -STEP) & up) - NECK(0) - HIP(2)) & box(XT + .4, XF - .4, -300, 300, 20, 300), ((TRUNK.layer(-STEP - 2.4, -STEP - .5) & up) - NECK(0) - HIP(2)) & box(XT - 4.4, XF + 7, -300, 300, 20, 300), arch(-STEP - 2.4, -STEP - .5, 9), arch(-3.6, -1, 3.8)) - box(front_x - 2, front_x + 6, -90, 90, 0, 7.4)
    pan = lambda h, w=39: (h(0) - h(-2.4) - (h(-2.2) & box(-300, 300, -w, w, -90, 90))) & box(-300, 300, -90, 90, -90, 4.6)   # 2.4 mm sides on a 2.2 mm floor
    wall = lambda x0, x1, z: box(x0, x1, -90, 90, -90, z) & TRUNK(-1)
    rear = fuse(pan(KEEL, flat) & box(-300, XT, -90, 90, -90, 90), wall(XT - 2.2, XT, 4.6) & KEEL(-1), KEEL.layer(-4.2, -2.8) & box(-300, XT - 9, -90, 90, 0, 9.5), KEEL.layer(-4.2, -2) & box(-300, XT - 9, -90, 90, 0, 4))
    pan = fuse(pan(TRUNK) & box(front_x, 300, -90, 90, -90, 90), wall(front_x, front_x + 2.2, 4.6))
    # chest: one raised cover; under it the dark pan climbs into the armour as the air intake for the hip drives
    CP = Region("front", [(-29, 86), (29, 86), (39, 76), (45, 53), (36, 44), (-36, 44), (-45, 53), (-39, 76)], 20, 100)
    front = fuse(front, TRUNK.skin(CP, -1, 1.8)); front = screws(TRUNK, front, "front", [(-35, 53), (35, 53), (-29.5, 77), (29.5, 77)], 20, 100, depth=-.5)
    IN = Region("front", [(-60, 6.8), (-60, 0), (60, 0), (60, 6.8), (46, 6.8), (30, 36), (-30, 36), (-46, 6.8)], front_x if new else 20, 100)
    front = front - TRUNK.skin(IN, -5, 5); lv = fuse(TRUNK.skin(IN, -2.8, 0, -.8), TRUNK.skin(IN, -4.4, -2.7, 3) & box(26.6, 300, -46, 46, 8, 60))
    for k in range(3): lv = lv - Region("front", rectp(-25 - k * 4, 25 + k * 4, 26 - k * 8, 29.4 - k * 8), 20, 100)(0)
    pan = fuse(pan, lv, TRUNK.skin(Region("front", rectp(-50, 50, 0, 38), 26, 100), -7.6, -5.8) & box(front_x + 2, 100, -50, 50, 0, 60), box(front_x + 2, 100, -46, 46, 1, 3) & TRUNK(-1))
    put("pan_front", "trunk", pan, DARK); put("pan_rear", "trunk", rear, DARK)
    for s in (1, -1):
        lo, hi = sorted((s * 20, s * 90)); R = lambda pts: Region("side", pts, lo, hi)
        mid = fuse(mid, TRUNK.skin(R(cut45(-57, 9, 42, 81, 7)), -STEP - 3.3, -STEP - 2)) - TRUNK.skin(R(cut45(-54, 6, 44, 78, 7)), -STEP - .9, 5)
        out, cut, top = (1.3, 12, 48.4) if new else (1.9, 5, 49)   # raised over the hip block, which swings out when the leg turns. New: lower and more cut off, because the leg swings past outside
        mid = fuse(mid, TRUNK.skin(R(cut45(-47, 9, 25, top, cut, "0011")), -STEP - 1, out) - HIP(0)) - (prism("side", cut45(-43.6, 5.6, 24, 46.5, 9.4, "0011"), *sorted((s * 20, s * 54.8))) if new else box(-43.6, 5.6, *sorted((s * 20, s * 54.8)), 24, 46.5))
        for q in slots(6, -46 + 3 * T15, 53, 72): mid = mid - R(q)(0)
        # grips to pull the tail off by
        for k in range(4): tail = fuse(tail, TRUNK.skin(R(rectp(-124 + k * 7, -120.6 + k * 7, 34, 62)), -1, 1.4))
        front = screws(TRUNK, front, "side", [(24, 84)], lo, hi)
    LT = Region("front", cut45(-24, 24, 57, 73, 5), -200, -118)
    put("battery_latch", "trunk", TRUNK.skin(LT, -1.4, 3.4, -.5) - TRUNK.skin(Region("front", rectp(-18, 18, 59, 62.5), -200, -118), 1.6, 5), ACCENT); tail = fuse(tail, TRUNK.skin(LT, -3.6, -2.3, 2)) - TRUNK.skin(LT, -1.5, 5)
    POD = Region("side", [(-104, 92), (-112.5, 101.2), (-126.2, 101.2), (-147, 80.4), (-135, 68.4), (-104, 80)], -9.5, 9.5)
    pod = POD(); pod = chamfer(pod.faces().sort_by(Axis.Y)[0].edges() + pod.faces().sort_by(Axis.Y)[-1].edges(), 1.4)
    tail = fuse(tail, pod - TRUNK(-1.5)) - (POD(-2.4) & box(-200, 0, -7, 7, 0, 200))   # pod: hollow, over the top of the switch board
    slot = lambda q, d: Plane((SWITCH.origin.X, 0, SWITCH.origin.Z), x_dir=(1, 0, 1), z_dir=(-1, 0, 1)).offset(d) * prof(cut45(-q - 2, q + 2, -q, q, 1.5))
    tail = tail - loft([slot(2.2, .5), slot(4.7, 3)])   # a fingernail reaches the slider in its 45 degree face
    tail = fuse(tail, slab("front", cut45(JACK[0] - 11.5, JACK[0] + 11.5, JACK[1] - 10.5, JACK[1] + 12.5, 6), -149, -151.4, 1.2)) - disc("front", (JACK[0], JACK[1] + 1), 8.7, -160, -140)   # raised rim round the charging port, open wide enough for a 14 mm plug
    mark = extrude(Plane((-170, 30, 47), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)) * Text("02", font_size=15, font_path="C:/Windows/Fonts/bahnschrift.ttf"), amount=40, dir=(1, 0, 0))   # unit marking, engraved
    tail = tail - (TRUNK.layer(-1, 5) & mark)
    put("trunk_front", "trunk", front, WHITE); put("trunk_mid", "trunk", mid, DARK); put("trunk_tail", "trunk", tail, WHITE)
    put("neck_collar", "trunk", slab("top", cut45(-48, 51, -37.5, 37.5, 12), 106, 114.5, 2) - NECK(-.6) - (TRUNK(0) & box(XF, 300, -90, 90, 0, 200)) - TRUNK(-STEP), DARK)

def power():
    """The battery cradle, which also carries the charging jack and the switch board. It prints standing on its back plate."""
    (px, _, pz), (lx, ly, lz) = PACK; g, t = 1.5, 2.4   # foam round the pack, wall
    x0, x1, y1, z0, z1 = px - lx / 2 - g, px + lx / 2 + g, ly / 2 + g, pz - lz / 2 - g, pz + lz / 2 + g; back, bay, deck = -145.1, x0 - 5.6, 47.75
    lug = [(back, y1), (back, y1 + 8.5), (back + 2.7, y1 + 11.2), (bay - .9, y1 + 11.2), (bay - .9, y1)]; at = ((back + bay - .9) / 2, y1 + 6.8)   # where the bar is screwed down, beside the tube
    c = fuse(box(back, x1 + t, -y1 - t, y1 + t, z0 - t, z1 + t), prism("front", [(-41, z1 - 6), (9, z1 - 6), (9, 71), (5, 75), (-5, 75), (-9, 71), (-9, JACK[1] + 7), (-13, JACK[1] + 11), (-36, JACK[1] + 11), (-41, JACK[1] + 6)], back, back + 3),
             prism("side", [(back, z1), (back, 75), on_switch(-14, 1.5), on_switch(12.8, 1.5), on_switch(12.8, 25.5), on_switch(-8.7, 25.5), (-116, 58.8), (-116, z1)], -6.1, -3.7) - prism("side", cut45(-137.5, -122.5, 42, 58, 5), -9, 0),   # fin up to the switch
             prism("top", lug, z0 - t, pz - 6.05),
             *[prism("side", [(x - 4.75 - deck + z1, z1), (x + 4.75, z1), (x + 4.75, deck), (x - 4.75, deck)], *sorted((s * 15.75, s * 25))) for x in (-101, -73) for s in (1, -1)],   # feet up to the frame
             *[SWITCH * box(*sorted((s * 8.7, s * 12.8)), 1.5, 25.5, -3.2, 2.55) for s in (1, -1)])
    c = c - box(back - 1, x1, -y1, y1, z0, z1) - box(bay - .25, x0 + .25, -50, 50, pz - 6.25, pz + 6.25)   # the pack slides out backward once the bar is out
    c = c - box(back - 1, bay - .3, 10, 27, z1 - 1, z1 + t + 1) - disc("front", JACK, 4.2, back - 1, back + 4)   # wires up to the switch; the jack's 5/16 inch thread
    c = c - SWITCH * box(-10.31, 10.31, 0, 23.1, -1.72, .15) - SWITCH * box(-8.7, 8.7, 17, 26, -8, 0) - SWITCH * box(-10.31, 10.31, 18.5, 23.1, -8, 3)   # groove for the board, room for its solder and wires
    for s in (1, -1):
        for a in (-122, -89): c = c - prism("side", cut45(a, a + 25, pz - 7.5, pz + 7.5, 5), *sorted((s * (y1 - 1), s * (y1 + t + 1))))
        for x in (-101, -73): c = c - disc("top", (x, s * 20.5), 2, deck - 9.5, deck + 1)   # M3 inserts, 4 mm holes
    put("battery_cradle", "trunk", c - disc("top", at, 2, pz - 12, pz), DARK)
    bar = fuse(box(bay, x0, -y1 - t, y1 + 11.2, pz - 6, pz + 6), prism("top", lug[1:4] + [(bay + 1, y1 + 11.2), (bay + 1, y1 + t + .3), (back, y1 + t + .3)], pz - 6, pz - 3.6)) - prism("top", [(x0 + 1, -17), (x0, -17), (x0 - 2.9, -14), (x0 - 2.9, 14), (x0, 17), (x0 + 1, 17)], 0, 60)   # hollow, so it can't pinch the wires
    put("battery_bar", "trunk", bar - disc("top", at, 1.7, 0, 60), DARK)
    put("trunk_top_back", "trunk", kit.solid("trunk_top_back") - fuse(*[disc("top", (x, y), 1.7, 40, 70) for x in (-101, -73) for y in (-20.5, 20.5)]), DARK)
    # the bought parts, only to look at and to check against
    f = back + 3.05; put("charging_jack", "trunk", fuse(disc("front", JACK, 3.97, f - 5.7, f + 1), disc("front", JACK, 5.5, f, f + 2.7), disc("front", JACK, 4.2, f, f + 7.8), disc("front", JACK, 4, f, f + 15.2), disc("front", JACK, 5.8, back - 2.45, back - .05)) - disc("front", JACK, 2.85, f - 6, f + 3.3) + disc("front", JACK, 1, f - 3.9, f + 4), BLACK)   # Same Sky PJ-005A: goes in from inside, washer and nut outside
    put("switch_board", "trunk", fuse(SWITCH * box(-10.16, 10.16, 0, 22.86, -1.57, 0), SWITCH * box(-7, 7.1, 9, 17.5, -.1, 2.4), SWITCH * box(-3.85, 3.85, .6, 4.2, -.1, 1.4), SWITCH * box(.1, 1.4, -.9, 1, .1, 1.2)), "#1f5a34")

NECK_SCREW = 1, 107   # side view: where a screw holds each half of the neck cover to its neck plate
def neck(new=False):
    if new: return neck_halves()
    arc = Pos(1, 0, 90) * Rot(90, 0, 0) * (Cylinder(39.5, 55) - Cylinder(37.3, 60))   # shutter: a drum round the neck pivot closes the slot at every angle
    arc = arc & prism("side", [(1, 90)] + [(1 + 90 * math.sin(a), 90 + 90 * math.cos(a)) for a in np.linspace(math.radians(-58), math.radians(73), 7)], -40, 40)
    P = [(-20, 109), (22, 109), (15, 141), (15, 156), (-13, 156), (-13, 141)]
    mid = prism("side", [(-20, 122), (22, 122), (19.5, 137), (-17.5, 137)], -25, 25) - prism("side", [(-18, 100), (20, 100), (17.2, 140), (-15.2, 140)], -23.8, 23.8)
    arc = arc - box(-15, 17, -23.8, 23.8, 100, 140)
    barrel = Pos(1, 0, 90) * Rot(90, 0, 0) * Cylinder(39.5, 80) & prism("side", [(1, 92)] + [(1 + 90 * math.sin(a), 90 + 90 * math.cos(a)) for a in np.linspace(math.radians(-58), math.radians(73), 7)], -40, 40)
    body = fuse(arc, *[fuse(barrel & box(-60, 60, *sorted((s * 24, s * 28.4)), 0, 200), prism("side", P, *sorted((s * 24, s * 28.4))), disc("side", (1, 156), 15, *sorted((s * 24, s * 28.4)))) for s in (1, -1)], mid)
    for s in (1, -1):
        body = body.fuse(ring("side", (1, 28 if s > 0 else -30.6, 156), [(0, 0), (12, 0), (12, 2.6), (0, 2.6)]))
        for p in around((1, 156), 8.2, 6): body = body - disc("side", p, 1.3, *sorted((s * 29.4, s * 40)))
    for z in (126, 132): body = body - prism("side", rectp(-60, 60, z, z + 2.2), -21, 21).intersect(fuse(box(-40, -18, -30, 30, 90, 150), box(20, 40, -30, 30, 90, 150)))
    put("neck_yoke", "neck_lower", body, DARK)

def neck_halves():
    """The neck cover in a left and a right half that meet on a fine line down the middle. They go on last, over the plugs and
    the horns' screws. Each prints lying on its cheek, without supports."""
    at, seam, c = (1, 0, 90), .15, 2   # neck pivot, half the gap between the halves, the bevel round the cheeks
    fan = lambda x, z, a0, a1: prism("side", [(x, z)] + [(x + 90 * math.sin(a), 90 + 90 * math.cos(a)) for a in np.linspace(math.radians(a0), math.radians(a1), 7)], -40, 40)
    drum = lambda r0, r1, y0, y1: ring("side", at, [(r0, y0), (r1, y0), (r1, y1), (r0, y1)])
    shutter = drum(37.3, 39.5, -26, 26) & fan(1, 90, -58, 73)
    cheek = ring("side", at, [(0, 24), (39.5, 24), (39.5, 28.4 - c), (39.5 - c, 28.4), (0, 28.4)]) & fan(1, 92, -58, 73)
    P = [(-20, 109), (22, 109), (15, 141), (15, 156), (-13, 156), (-13, 141)]
    blade = fuse(slab("side", P, 24, 28.4, 1), slab("side", around((1, 156), 15.13, 48), 24, 28.4, 1))
    band = prism("side", [(-20, 122), (22, 122), (19.5, 137), (-17.5, 137)], -25, 25) - prism("side", [(-18, 100), (20, 100), (17.2, 140), (-15.2, 140)], -23.8, 23.8)
    shutter = shutter - box(-15, 17, -23.8, 23.8, 100, 140)
    for s, side in ((1, "left"), (-1, "right")):
        m = (lambda q: q) if s > 0 else mirror_y; plate = 23.15 if s > 0 else 21.75   # how far out this side's neck plate reaches
        half = fuse(shutter, band) & box(-60, 60, seam, 60, 0, 200)
        half = fuse(half, cheek, blade)
        x, z = NECK_SCREW; half = fuse(half, disc("side", (x, z), 4.5, plate + .1, 25), prism("side", rectp(-11, 13, 129, 135), plate + .1, 25),   # rests on the plate at the screw and at the top
                    *[prism("side", [(x0, 105), (x0 + 2 * k, 105), (x0 + 3.7 * k, 117), (x0 + 1.7 * k, 117)], plate - 2, 25) for x0, k in ((14.8, 1), (-12.8, -1))])   # and grips its two edges, so one screw is enough
        half = half - disc("side", (x, z), 1.7, 20, 30) - disc("side", (x, z), 3.05, 26.6, 30)
        for z0 in (126, 132): half = half - prism("side", rectp(-60, 60, z0, z0 + 2.2), 3.5, 21).intersect(fuse(box(-40, -18, -30, 30, 90, 150), box(20, 40, -30, 30, 90, 150)))   # the vents leave a rib beside the seam
        for x0, x1 in ((-60, 1), (1, 60)):   # a fine line where the halves meet
            half = half - (fuse(drum(38.9, 41, -1, .75) & fan(1, 90, -58, 73), prism("side", [(-21, 122), (23, 122), (20.5, 138), (-18.5, 138)], -1, .75) - prism("side", [(-19.35, 118), (21.35, 118), (18.75, 140), (-16.75, 140)], -2, 2)) & box(x0, x1, -5, 5, 0, 200))
        half = half - (ring("side", (1, 0, 156), [(11.4, 27.8), (12.6, 27.8), (12.6, 30), (11.4, 30)]))   # the hub, drawn with a line
        for p in around((1, 156), 8.2, 6): half = half - disc("side", p, 1.3, 27.6, 30)
        if s < 0: half = half - box(-9.6, 11.6, 23, 26.8, 139.3, 144.6)   # the nod servo's two plugs
        else: half = fuse(half, *[(drum(35.3, 37.4, -4, 5) & fan(1, 90, a, a + 14)) - drum(36, 38, -5, seam) for a in (30, -44)],
                         *[fuse(prism("side", [(x - k * 1.1, 126.5), (x, 126.5), (x - k * .28, 130.5), (x - k * 1.38, 130.5)], -4, 5), prism("side", [(x - k, 126.5), (x + k * .6, 126.5), (x + k * .32, 130.5), (x - k * 1.28, 130.5)], seam, 5)) for x, k in ((17.93, 1), (-15.93, -1))])   # tongues that slide under the other half
        put(f"neck_yoke_{side}", "neck_lower", m(half), DARK)

THIGH = [(-50, 46), (-11, 46), (15, 20), (-6, -96), (-20, -110), (-49, -110), (-63, -96), (-78, 18)]   # side view, corners of the thigh cover
THIGH_SCREWS = [(-56.5, -34), (-9.6, -34)]   # they go into posts on the outer thigh plate, see ../frame/thighs.py
THIGH_EDGE = 9   # its bevel. The flat face inside it is this much smaller all round
KNEE, LIP = (-35.06, -78.72), 32   # the knee's axis, and how far from it the thigh cover's lip ends
def thigh_hull(): return Hull(side=THIGH, top=[(100, 67), (100, 124), (-160, 124), (-160, 67)], front=[(67, 60), (67, -140), (124, -140), (124, 60)], extra=chamfer_ring(THIGH, 124, THIGH_EDGE), bevel=2, mid=(-35, 95, -30))
def leg(side, new=False):
    s, L = (1, "left") if side > 0 else (-1, "right"); m = (lambda q: q) if s > 0 else mirror_y
    def add(name, body, shape, *a): put(f"{L}_{name}", f"{L}_{body}", m(shape), *a)
    arm = slab("side", cut45(-46.1, 9.2, -19, 19, 4.5) if new else cut45(-49, 10, -19, 21, 8), 63, 66.4, 1.4) - prism("side", rectp(-42.8, 5.8, -15.6, 15.6), 40, 80)
    add("hip_collar", "bracket", arm, DARK)
    # thigh: one wedge from hip to knee, open inside
    S, TH = THIGH, thigh_hull()
    th = TH.layer(-2.2, 0) - box(-200, 200, 0, 69.4, -200, 200)
    for i in (6, 7, 0, 1) if new else (6, 7, 0):   # the open side slopes back towards the rear and top edges, to clear the body when the hip turns and leans
        (x0, z0), (x1, z1) = S[i], S[(i + 1) % 8]; k = T15 / math.hypot(x1 - x0, z1 - z0)
        th = split(th, bisect_by=Plane(origin=(x0, 69.4 + 12, z0), z_dir=((z0 - z1) * k, -1, (x1 - x0) * k)), keep=Keep.BOTTOM)
    th = th - box(-61, 100, 0, 117, -200, -48) - box(-200, 100, 0, 117, -200, -86 if new else -88)   # new: 2 mm more for the shin plates with the knee all the way back
    if new: th = fuse(th, (disc("side", KNEE, LIP, 117.2, 118.4) - TH(-2.2)) & box(-200, 100, 0, 200, -200, -48))   # a thin lip at an even distance round the knee, so the shin guard can close the gap under the cover
    out = lambda pts: Region("side", pts, 110, 140)
    R = 28 if new else 33   # the hip ring
    if not new: th = lines(TH, th, out(strip([(-120, -44), (-64, -44), (-53, -55), (-17, -55), (-6, -44), (40, -44)], 1.3)))
    for c, r in (((-35, 0), R + .6), ((-35, -79), 17.6)): th = th - disc("side", c, r, 123, 130)
    if new:   # a seat round each screw, resting on its post, and three pegs that rest on the plate itself
        for c in THIGH_SCREWS: th = fuse(th, disc("side", c, 5, 119.8, 122.5)) - disc("side", c, 1.7, 115, 130) - disc("side", c, 3.15, 122.4, 130)
        th = fuse(th, *[disc("side", c, 2.5, 114.7, 122.5) for c in ((-46, 6), (-24, 6), (-45, -52.5))])
    else: th = screws(TH, th, "side", [(-62, -34), (-8, -34)], 110, 140)
    inner = 83 if new else 78   # the panel's inner edge. New: clear of the slope on the front upper edge
    FP = Region("front", cut45(inner, 110, -38, 14, 6), -20, 60); th = th - loop(TH, FP); th = screws(TH, th, "front", [(inner / 2 + 55, 7), (inner / 2 + 55, -31)], -20, 60)
    add("thigh_shell", "thigh", th, WHITE)
    k = R / 33; add("hip_ring", "thigh", ring("side", (-35, 123, 0), [(25 * k, 0), (R, 0), (R, 4), (R - 2.5, 6.5), (25 * k, 6.5)]), ACCENT)
    cap = ring("side", (-35, 123, 0), [(0, 0), (24.5 * k, 0), (24.5 * k, 6), (24.5 * k - 2.5, 8.5), (12 * k, 8.5), (12 * k - 1.5, 7), (0, 7)])
    for p in around((-35, 0), 17.3 * k, 6): cap = cap - disc("side", p, 2 * k, 130, 140)
    add("hip_cap", "thigh", cap, GREY)
    kn = ring("side", (-35, 123, -79), [(0, 0), (17, 0), (17, 4), (14.8, 6.2), (7.6, 6.2), (6.4, 5), (0, 5)])
    for p in around((-35, -79), 11.2, 6): kn = kn - disc("side", p, 1.4, 127.8, 140)
    add("knee_cap", "thigh", kn, GREY)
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
def left_leg(new=False): leg(1, new)
def right_leg(new=False): leg(-1, new)
CHANGED = {trunk, neck, left_leg, right_leg}   # what looks different in the next version

SECTIONS = [head, trunk, power, neck, left_leg, right_leg]
def make(new=False):
    d = Design("Datum", "Clean industrial: closed off-white armour over dark machinery, 15 and 45 degree planes, one accent where hands and drives are")
    d.remove(*[n for n, p in d.pieces.items() if p["kind"] == "shell"])
    for n, p in d.pieces.items():
        if "palonier" in n: d.recolor(n, GREY, "metal")
        elif "foot_bottom" in n: d.recolor(n, DARK, "rubber")
        elif "servo" in n or "middlecase" in n or "switch" in n: d.recolor(n, BLACK)
        else: d.recolor(n, DARK)
    for fn in SECTIONS:
        for name, body, v, f, color, finish in build(fn, new):
            if name in MODS: d.pieces[name].update(v=v, f=f)   # a frame part with our screw holes in it
            else: d.add(name, body, (v, f), color, finish)
    for n, box in (("charging_jack", "charging jack"), ("switch_board", "power switch")): d.pieces[n].update(kind="skeleton", new=False); del d.boxes[box]   # drawn in their real shape instead
    d.blank_screens(); d.recolor("left_screen", BLACK); d.recolor("right_screen", BLACK)
    return d
def report(d):
    """What pokes out of the armour."""
    for b, H, t in (("head", HELM, -4.3), ("trunk", TRUNK, -4.3)):
        pcs = [(n, p["v"]) for n, p in d.pieces.items() if p["body"] == b and p["kind"] == "skeleton"]
        for n, (bb, size, at) in d.boxes.items():
            if bb == b: pcs.append(("box " + n, np.array([[at[i] + size[i] / 2 * (1 if k >> i & 1 else -1) for i in range(3)] for k in range(8)])))
        for e in H.poke(pcs, b, t)[:12]: print("  sticks out", b, *e)
d = make("--new" in sys.argv)
if __name__ == "__main__":
    if "--report" in sys.argv: report(d)
    d.save(OUT / "new" if "--new" in sys.argv else OUT)
