# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""Does the head fit? Checks what new_head.py built, with the real shapes of every part.

    uv run check_new_head.py

Parts that overlap or are too close, the gaps round everything bought, the neck and the body through every
head pose, what each lens and the lamp have in their way, whether every panel stays flat on its own face, and
whether anything on the face would touch the floor before the brow and the chin do.
"""

import pickle
import sys
from collections import Counter, defaultdict
from itertools import combinations, product

import numpy as np
from scipy.spatial import ConvexHull

import new_head as design  # first: it knows where hardware/model is

import check
import joints
import shapes
from core import Item, Part, Shape, turn_for
from parts import head_shell
from robot import robot

MINE = ("head", "left_antenna", "right_antenna")  # the bodies that new_head.py fills
FRAME = ("head_bearing", "head_servo_mount", "head_roll")  # except for these
CLOSE = 1.0  # mm, between a bought part and anything it isn't fixed to
POSES = dict(head_yaw=np.linspace(-108.9, 108.9, 9), head_pitch=np.linspace(-45, 45, 9), head_roll=np.linspace(-30, 30, 7))


# Parts that are meant to touch: screwed, pressed or lying on each other.
JOINED = {
    "face_carrier": "head_face head_tray left_eye right_eye camera depth_camera reflector depth_foam camera_ring",
    "head_face": "head_tray head_hood camera_ring left_eye_foam right_eye_foam",
    "head_hood": "head_cowl head_tray head_deck head_pad_left head_pad_right " + " ".join(f"washer_{name}" for name in design.WASHERS if not name.startswith("back")),
    "head_cowl": "head_tray antenna_left_base antenna_right_base left_antenna_servo right_antenna_servo speaker speaker_clamp speaker_foam bearing_mount washer_back_left washer_back_right",
    "speaker": "speaker_clamp speaker_foam",
    "head_tray": "computer ears_board antenna_adapter head_board regulator split_5v split_ground washer_side_left washer_side_right washer_low_left washer_low_right",
    "head_deck": "computer ears_board microphone_ring head_servo_mount washer_roof_0 washer_roof_1 washer_roof_2 washer_roof_3",
    "antenna_left_base": "antenna_left_rod left_antenna_horn",
    "antenna_right_base": "antenna_right_rod right_antenna_horn",
    "left_antenna_horn": "left_antenna_servo",
    "right_antenna_horn": "right_antenna_servo",
    "bearing_mount": "head_bearing washer_back_left washer_back_right",
    "depth_foam": "depth_camera",
    "left_eye_foam": "left_eye",
    "right_eye_foam": "right_eye",
    "heat_plate": "depth_camera headlamp",
}


def together(a, b):
    return b in JOINED.get(a, "").split() or a in JOINED.get(b, "").split()


def solid(id, meshes, on):
    part = Part(id, id, "printed", "shell", "", list, Shape("estimated"), 0)
    return check.Solid(id, meshes, Item(id, part, on, "head"))


def mesh(piece):
    return shapes.Mesh("", "", "", None, None, None, piece["v"], piece["f"], True, 0)


def head(found=None):
    """The head's parts by name, one solid each, and which of them are printed."""
    found = found or pickle.load(open(design.OUT / f"{design.NAME}.pkl", "rb"))
    groups = defaultdict(list)
    for part, piece in found.items():
        groups[part.split(".")[0]].append((mesh(piece), piece["body"]))
    printed = {part for part, piece in found.items() if not piece["bought"]}
    return {id: solid(id, [m for m, _ in rows], rows[0][1]) for id, rows in groups.items()}, printed


def rest_of_robot():
    items = [i for i in robot().items if i.part.kind != "wire" and (i.on not in MINE or i.id.startswith(FRAME) and i.id != "head_bearing_mount")]
    return [check.Solid(i.id, shapes.build(i.part).bodies, i) for i in items]


# ---------------------------------------------------------------- at rest
def gaps(new, printed, frame):
    """Overlaps between any two parts of the head, and the smallest gap round every bought part."""
    bad, table = [], {}
    everything = {**new, **{s.id: s for s in frame}}
    for a, b in combinations(everything, 2):
        if a not in new and b not in new or "screw" in a and "screw" in b:
            continue
        one, two = everything[a], everything[b]
        if not check.close(one, two.low, two.high, 12):
            continue
        distance, where = check.gap(one, two)
        if distance == 0:
            deep, size, where = check.overlap(one.whole, two.whole)
            distance = -deep
        meant = together(a, b) or "screw" in a or "screw" in b
        if distance < (-0.36 if "screw" in a + b else -0.05 if meant else 0):
            bad.append(f"{a} and {b} overlap by {-distance:.2f} mm at {np.round(where).astype(int).tolist()}")
        bought = [n for n in (a, b) if n not in printed and n in new]
        if bought and not meant:
            for n in bought:
                other = b if n == a else a
                table.setdefault(n, []).append((round(distance, 1), other))
    return bad, {n: min(rows) for n, rows in table.items()}


# ---------------------------------------------------------------- moving
def lump(solids):
    """Many solids as one, for quick collisions."""
    import fcl

    points = [p for s in solids for p, _ in s.pieces]
    count = np.cumsum([0] + [len(p) for p in points])
    sides = [f for s in solids for _, f in s.pieces]
    tree = fcl.BVHModel()
    v, f = np.vstack(points), np.vstack([f + c for f, c in zip(sides, count)])
    tree.beginModel(len(v), len(f))
    tree.addSubModel(v, f)
    tree.endModel()
    return tree


def hit(a, b, move):
    import fcl

    return fcl.collide(fcl.CollisionObject(a, fcl.Transform()), fcl.CollisionObject(b, fcl.Transform(*move)), fcl.CollisionRequest(), fcl.CollisionResult()) > 0


def forward(side, degrees):
    """The joint angle that turns an antenna this far forward: the two joints turn opposite ways."""
    return -degrees if side == "left" else degrees


def antennas(new):
    """How far an antenna can turn forward and back before it meets the head itself."""
    lines = []
    for side in ("left", "right"):
        body = f"{side}_antenna"
        turning = lump([s for s in new.values() if s.item.on == body])
        still = lump([s for s in new.values() if s.item.on == "head" and not s.id.startswith((f"{side}_antenna_servo", f"screw_servo_{side}"))])
        free = []
        for angle in range(-90, 91, 1):
            moved = joints.pose({body: forward(side, angle)}, ("head", body))
            if not hit(still, turning, check.between(moved["head"], moved[body])):
                free.append(angle)
        around = [a for a in free if all(b in free for b in range(min(a, 0), max(a, 0) + 1))]
        lines.append(f"{side} antenna: free of the head from {-min(around)} degrees back to {max(around)} forward")
    return lines


def moving(new, rest, count=8000):
    """Random poses the software allows: does the head or an antenna touch the neck or the body, and how close does it get?"""
    from fcl import CollisionObject, DistanceRequest, DistanceResult, Transform, distance

    random = np.random.default_rng(0)
    limits = {b["joint"]["name"]: (b["joint"]["min"], b["joint"]["max"]) for b in joints.bodies() if b["joint"]}
    around = {body: lump([s for s in rest if s.item.on == body and not s.id.startswith("head_roll")]) for body in ("trunk", "neck_lower", "neck_upper", "neck_yaw")}
    mine = {body: lump([s for s in new.values() if s.item.on == body]) for body in ("head", "left_antenna", "right_antenna")}
    touched, least, done = 0, {}, 0
    while done < count:
        pose = {name: random.uniform(*limits[name]) for name in ("neck_pitch", "head_pitch", "head_yaw", "head_roll")}
        if random.random() < 0.5:  # half of them right at the edge of what is allowed
            pose["head_pitch"] = random.choice([-(54.9 - 2 * abs(pose["head_roll"])), 29.9 - abs(pose["head_roll"]) / 2]) - pose["neck_pitch"]
        if not joints.head_may(pose["neck_pitch"], pose["head_pitch"], pose["head_roll"]) or not limits["head_pitch"][0] <= pose["head_pitch"] <= limits["head_pitch"][1]:
            continue
        pose |= {f"{side}_antenna": forward(side, random.uniform(-joints.ANTENNA_TURN, joints.ANTENNA_TURN)) for side in ("left", "right")}
        done += 1
        moved, touch = joints.pose(pose, (*around, *mine)), False
        for (a, one), (b, two) in product(mine.items(), around.items()):
            if a != "head" and b != "trunk":
                continue
            move = check.between(moved[a], moved[b])
            if hit(one, two, move):
                touch = True
                gap = 0.0
            elif done % 25 == 0:
                gap = distance(CollisionObject(one, Transform()), CollisionObject(two, Transform(*move)), DistanceRequest(), DistanceResult())
            else:
                continue
            if gap < least.get((a, b), (np.inf,))[0]:
                least[a, b] = gap, ", ".join(f"{k.replace('_', ' ')} {v:.0f}" for k, v in pose.items() if "antenna" not in k or a in k)
        touched += touch
    lines = [f"{touched} of {count} random poses inside the rule touch"]
    return lines + [f"{a} to {b}: {gap:.1f} mm at the closest, with {told}" for (a, b), (gap, told) in sorted(least.items(), key=lambda row: row[1][0]) if gap < 8]


def near_neck(new, rest):
    """The computer and the hearing board stand beside the moving neck: their smallest gap to it, in the poses the software allows."""
    from fcl import CollisionObject, DistanceRequest, DistanceResult, Transform, distance

    necks = {body: lump([s for s in rest if s.item.on == body and not s.id.startswith("head_roll")]) for body in ("neck_yaw", "neck_upper", "neck_lower")}
    lines = []
    for id in ("computer", "ears_board", "head_deck"):
        tree, least = lump([new[id]]), (np.inf, None)
        for yaw, nod, tilt in product(*POSES.values()):
            if not joints.may(dict(head_pitch=nod, head_roll=tilt)):
                continue
            moved = joints.pose(dict(head_yaw=yaw, head_pitch=nod, head_roll=tilt), ("head", *necks))
            for body, neck in necks.items():
                d = distance(CollisionObject(tree, Transform()), CollisionObject(neck, Transform(*check.between(moved["head"], moved[body]))), DistanceRequest(), DistanceResult())
                least = min(least, (d, f"{body} at turn {yaw:.0f}, nod {nod:.0f}, tilt {tilt:.0f}"))
        lines.append(f"{id}: {least[0]:.1f} mm to {least[1]}")
    return lines


# ---------------------------------------------------------------- taking it apart
def take_off(new, rest):
    """Can every piece come off in a straight line, in the order of TAKE_OFF? Slides each 40 mm."""
    there = {id: s for id, s in {**new, **{s.id: s for s in rest}}.items() if not id.startswith("screw") and not s.item.part.kind == "screw"}
    lines = []
    for names, way in design.TAKE_OFF:
        way = np.array(way, float) / np.linalg.norm(way)
        moving = [there[n] for n in names if n in there]
        others = [s for id, s in there.items() if id not in names]
        worst = {}
        for far in (0.5, *range(1, 41)):
            move = np.eye(3), way * far
            for part, other in product(moving, others):
                if check.close(other, part.low + move[1], part.high + move[1], 0) and check.gap(other, part, move)[0] == 0:
                    deep, _, where = check.overlap(other.whole, part.whole, move)
                    if deep > max(0.05, worst.get((part.id, other.id), (0,))[0]):
                        worst[part.id, other.id] = deep, far, where.round().astype(int).tolist()
        lines.append(f"{names[0]}{' and what it carries' if len(names) > 1 else ''}, straight {'up' if way[2] > 0.9 else 'forward' if way[0] > 0 else 'back' if way[0] < 0 else 'out'}: " + ("; ".join(f"{a} caught by {b}, {d:.1f} mm deep after {f} mm at {w}" for (a, b), (d, f, w) in worst.items()) or "free"))
        there = {id: s for id, s in there.items() if id not in names or names[0].startswith("head_pad")}
    return lines


# ---------------------------------------------------------------- printing
def printing(new, printed):
    """For every printed part: its size on the printer, walls that are too thin, and faces that hang in the air."""
    import trimesh
    from walls import spots

    lines = []
    for name in sorted(printed):
        if name.startswith("screw") or name.endswith("_foam"):
            continue
        points, sides = new[name].pieces[0]
        part = trimesh.Trimesh(points, sides, process=True)
        up = np.array(design.PRINT_UP[name], float)
        up /= np.linalg.norm(up)
        walls = spots(part, 2500)
        thin = walls[walls[:, 3] < 1.15][:, :3]
        crowd = sorted(((np.linalg.norm(thin - p, axis=1) < 8).sum(), *np.round(p).astype(int).tolist()) for p in thin)[-1:]  # where most of them are
        tall = part.triangles_center @ up
        bed = part.vertices @ up
        hang = (part.face_normals @ up < -np.cos(np.radians(44))) & (tall > bed.min() + 0.3)
        patches = trimesh.graph.connected_components(part.face_adjacency[hang[part.face_adjacency].all(1)], nodes=np.flatnonzero(hang), min_len=1)
        big = sorted(((part.area_faces[p].sum(), p) for p in patches), key=lambda row: -row[0])
        where = [f"{a:.0f} mm2 at {np.round((part.triangles_center[p] * part.area_faces[p][:, None]).sum(0) / a).astype(int).tolist()}" for a, p in big[:4] if a > 60]
        lines.append(f"{name:20} {np.ptp(bed):4.0f} mm tall, walls under 1.6 mm {(walls[:, 3] < 1.55).mean():4.0%}, under 1.2 mm {len(thin) / len(walls):4.0%} {crowd or ''}, hangs in the air {sum(a for a, _ in big):5.0f} mm2: {', '.join(where) or 'only small spots'}")
    return lines


# ---------------------------------------------------------------- light
LOOKS = ("sees", "light", "clear in front", "ribbon", "plug", "wires", "card")


def views(new):
    """What stands in the way of lenses, eyes, lamp, plugs, ribbons and the memory card."""
    lines = []
    tilt = next(item for item in robot().items if item.id == "head_roll_servo")
    for item in [*design.layout(), tilt]:
        id = item.id
        for room in shapes.build(item.part).rooms if id != "heat_plate" else []:
            if not any(word in room.name for word in LOOKS) or id == "speaker":
                continue
            space, fine = check.Solid(id, [room], item), (id, *head_shell.FINE_IN.get((id, room.name), ()))
            blocked = []
            for name, other in new.items():
                if name in fine or not check.close(space, other.low, other.high, 0):
                    continue
                inside = space.whole ^ other.whole
                if inside.volume() > 0.05:
                    low, high = np.array(inside.bounding_box()).reshape(2, 3)
                    blocked.append(f"{name} ({inside.volume():.1f} mm3 at {np.round((low + high) / 2).astype(int).tolist()})")
            near = min((check.gap(space, other)[0], name) for name, other in new.items() if name not in fine and other.item.on == "head" and check.close(space, other.low, other.high, 15)) if not blocked else None
            lines.append(f"{id}, {room.name}: " + (", ".join(blocked) or f"clear, {near[0]:.1f} mm to {near[1]}"))
    return lines


def stopped(starts, ends, points, sides):
    """Which straight lines from starts to ends go through any of these triangles."""
    way, found = ends - starts, np.zeros(len(starts), bool)
    a, ab, ac = points[sides[:, 0]], points[sides[:, 1]] - points[sides[:, 0]], points[sides[:, 2]] - points[sides[:, 0]]
    for i, (start, d) in enumerate(zip(starts, way)):
        p = np.cross(d, ac)
        det = np.einsum("ij,ij->i", ab, p)
        det[np.abs(det) < 1e-12] = np.inf
        u = np.einsum("ij,ij->i", start - a, p) / det
        q = np.cross(start - a, ab)
        v, t = q @ d / det, np.einsum("ij,ij->i", ac, q) / det
        found[i] = ((u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0.001) & (t < 0.999)).any()
    return found


def lamp_to_camera(new):
    """Straight lines from the lamp's mouth to the camera's glass that nothing stops, in percent."""
    turn = np.linspace(0, 2 * np.pi, 12, endpoint=False)

    def round_spots(place, r):
        return [np.array(place) + [0, q * r * np.cos(a), q * r * np.sin(a)] for q in (0.4, 0.8, 1) for a in turn]

    lamp = round_spots((design.REFLECTOR + 9.8, *design.LAMP[1:]), 8.3)
    glass = round_spots((design.CAMERA[0] + 8.0, *design.CAMERA[1:]), 2.6)
    starts, ends = np.array([a for a in lamp for _ in glass]), np.array([b for _ in lamp for b in glass])
    dark = np.zeros(len(starts), bool)
    for name, other in new.items():
        if other.item.on == "head" and name not in ("headlamp", "reflector", "camera") and check.close(other, starts.min(0), ends.max(0), 2):
            for points, sides in other.pieces:
                dark |= stopped(starts, ends, points, sides)
    return 100 - dark.mean() * 100


# ---------------------------------------------------------------- the floor
def floor(new):
    """How far each part of the face stays behind the floor when the robot lies on its brow and chin, or on brow and bill."""
    lines = []
    for name, part in new.items():
        if name.startswith(("head_face", "camera", "head_visor", "head_mask", "screw_face", "head_bill")) and part.item.on == "head":
            points = np.vstack([p for p, _ in part.pieces])
            line = np.array([design.floor_line(z) for z in points[:, 2]])
            lines.append((round(float((line - points[:, 0]).min()), 1), name))
    return sorted(lines)


# ---------------------------------------------------------------- panels
def outline(points):
    """The corners round a flat, convex shape, without the ones that lie on a straight edge."""
    ring = points[ConvexHull(points).vertices]
    while True:
        before, after = ring - np.roll(ring, 1, 0), np.roll(ring, -1, 0) - ring
        turn = before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0]
        keep = turn > 0.002 * np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1)
        if keep.all():
            return ring
        ring = ring[keep]


def edges(ring):
    """Middle, direction and length of every edge."""
    way = np.roll(ring, -1, 0) - ring
    long = np.linalg.norm(way, axis=1)
    return ring + way / 2, way / long[:, None], long


def cap(solids, side):
    """The black cap on one upper corner, measured on the finished parts: how far its front and its back are from
    flat, how much of its front lies in that one plane, and its margin to each edge of the sloped face."""
    s = 1 if side == "left" else -1
    out = np.array([0, s, 1]) / np.sqrt(2)
    flat = np.array([[1, 0, 0], np.cross(out, [1, 0, 0])]).T

    def facing(points, sides, way, height=None):
        """Corners of the triangles that look this way, and how high they are."""
        a, b, c = (points[sides[:, i]] for i in range(3))
        n = np.cross(b - a, c - a)
        look = n @ way > 0.9999 * np.linalg.norm(n, axis=1)
        found = points[np.unique(sides[look])]
        tall = found @ out
        return found, tall if height is None else np.abs(tall - height)

    points, sides = solids[f"head_pad_{side}"].pieces[0]
    front, height = facing(points, sides, out)
    top = height.max()
    front = front[height > top - 0.8]  # without the seats of the screws, which are deeper
    back, low = facing(points, sides, -out)
    whole = outline(points @ flat)
    middle, _, _ = edges(whole)
    reach = outline(front @ flat)
    middle2, way2, _ = edges(reach)
    short = max(np.abs((m - middle2) @ np.array([1, 0]) * way2[:, 1] - (m - middle2) @ np.array([0, 1]) * way2[:, 0]).min() for m in middle)
    points, sides = solids["head_hood"].pieces[0]
    face, off = facing(points, sides, out, max((facing(points, sides, out)[1]).max(), 0))
    face = outline(face[off < 0.02] @ flat)
    margins = []
    for m, w, _ in zip(*edges(face), strict=True):
        same = [abs(w[0] * (c - m)[1] - w[1] * (c - m)[0]) for c, v, long in zip(*edges(whole), strict=True) if v @ w > 0.99999]
        margins.append(min(same) if same else np.nan)
    return dict(front=float(np.ptp(front @ out)), back=float(np.ptp(low)), short=float(short), margins=[round(float(m), 2) for m in margins])


def folded(solids, hull=None, parts=None):
    """Places where a groove, vent or panel runs over an edge: the edge isn't there on the finished part. Without a hull it
    looks at the head. parts: for each part, how far its face is outside the hull, and which points are on that face."""
    hull, parts, found = hull or design.HELM, parts or head_faces(), []
    for name, (grown, mine) in parts.items():
        planes = [(n, k + grown) for n, k in hull.pl]
        corners = hull.verts(planes)
        on = np.array([np.abs(corners @ n - k) < 1e-4 for n, k in planes])
        points, sides = solids[name].pieces[0]
        for i, j in combinations(range(len(planes)), 2):
            ends = corners[on[i] & on[j]]
            if len(ends) < 2 or np.ptp(ends, 0).max() < 2:
                continue
            line = ends[0] + np.linspace(0.03, 0.97, 120)[:, None] * (ends[-1] - ends[0])
            line = line[mine(line)]
            gone = [p for p in line if off_surface(p, points, sides) > 0.15]
            if gone:
                found.append(f"{name}: edge gone at {np.round(np.mean(gone, 0)).astype(int).tolist()}, {len(gone)} of {len(line)} spots")
    return found


def head_faces():
    """Which part of the head shows which part of its hull."""
    wide, tall = np.array(design.OPENING)[2:4].T  # upper right corner of the opening for the face
    opening = lambda p: (np.abs(p[:, 1]) < 90) & (p[:, 2] < tall[1] + 1) & (np.abs(p[:, 1]) + p[:, 2] < wide[0] + tall[0] + 1) & (p[:, 0] > design.SKIN)  # noqa: E731
    return {
        "head_hood": (0, lambda p: (p[:, 0] > design.ROOF + 1) & (p[:, 2] > design.SPLIT + 1) & ~opening(p)),
        "head_cowl": (-design.STEP, lambda p: (p[:, 0] < design.ROOF - 1.5) & (p[:, 2] > design.SPLIT + 1)),
        "head_tray": (0, lambda p: (p[:, 0] > design.ROOF + 1) & (p[:, 2] < design.SPLIT - 2)),
    }


DEEP = 4.5  # mm: what stands closer than this behind an opening closes it


def openings(solids):
    """Every way through the walls of the hood, the back and the floor. It looks at each flat face of the head, straight on and
    along the robot's axes, because rooms are cut along those, and lists what the part leaves uncovered there: its name, or "?"
    if nobody asked for it, its size in mm2 and its middle."""
    import manifold3d

    screws = [np.vstack([p for p, _ in solid.pieces]) for id, solid in solids.items() if id.startswith("screw")]
    found = []
    for name, hull, grown, ends in walls():
        planes = [(n, k + grown) for n, k in hull.pl]
        body = manifold3d.Manifold.hull_points(hull.verts(planes))
        for way, far in ends:
            body = body.trim_by_plane(way, far)
        for n, k in planes:
            side = np.cross(n, (0, 1, 0) if abs(n[1]) < 0.9 else (1, 0, 0))
            side /= np.linalg.norm(side)
            across, known = np.array([side, np.cross(n, side)]), []  # two directions in this face, and the holes seen in it so far
            for look in (n, *(axis for axis in np.eye(3) if 0.5 < abs(n @ axis) < 0.999)):
                lean = across @ look / (n @ look)  # moves everything along the line of sight onto the face
                turn = np.c_[np.vstack([across - np.outer(lean, n), n]), np.r_[lean * k, 0]]

                def seen(shape, low, high):
                    return shape.transform(turn).trim_by_plane((0, 0, 1), low).trim_by_plane((0, 0, -1), -high).project()

                face = seen(body, k - 0.05, k + 0.05).offset(-0.3, manifold3d.JoinType.Miter)
                for hole in (face - seen(solids[name].whole, k - DEEP, k + 5)).decompose():
                    x0, y0, x1, y1 = hole.bounds()
                    x, y = (x0 + x1) / 2, (y0 + y1) / 2
                    if hole.area() < 0.05 or any(a0 - 1 < x < a1 + 1 and b0 - 1 < y < b1 + 1 for a0, b0, a1, b1 in known):
                        continue
                    known.append((x0, y0, x1, y1))
                    middle = np.array([x, y]) @ across + n * k
                    what = wanted(name, middle, n)
                    if what == "?" and any(np.linalg.norm((p - middle) @ across.T, axis=1).min() < 1.2 for p in screws):
                        what = "screw"
                    found.append((name, what, round(hole.area(), 2), middle.round(1).tolist()))
    return found


def walls():
    """The parts whose walls openings() looks at: name, hull, how far the part is outside it, and where the part ends."""
    back, front, up, down = (-1, 0, 0), (1, 0, 0), (0, 0, 1), (0, 0, -1)
    roof, split, step = design.ROOF, design.SPLIT, design.STEP
    return (
        ("head_hood", design.HELM, 0, ((front, roof + 1), (up, split + 1.5))),
        ("head_cowl", design.HELM, -step, ((back, 1 - roof), (up, split + 1))),
        ("head_tray", design.HELM, 0, ((front, roof + 4), (down, 2 - split))),
        ("head_tray", design.FLAT, -step, ((back, 1 - roof), (down, 2 - split))),
    )


def wanted(name, at, out):
    """Which of the openings we drew this is, or "?"."""
    x, y, z = at
    if name == "head_hood":
        if out[0] > 0.5:
            return "face"
        if abs(y) > 80 and 38 < x < 80 and 193 < z < 213:
            return "fan vent"
        if abs(out[1]) > 0.5 and out[2] > 0.5 and abs(x - design.EYE[0] + 8.1) < 5:
            return "eye's USB socket"
        if any(np.hypot(x - a, y - b) < 4 for a, b in design.MIC_SPOTS):
            return "microphone hole"
    if name == "head_cowl":
        if out[2] > 0.5 and abs(y) < 27 and -89 < x < -57:
            return "speaker slot"
        if np.hypot(x - design.ANTENNA[0], z - design.ANTENNA[1]) < 3 and abs(y) > 60:
            return "antenna"
    if name == "head_tray":
        if out[0] > 0.5 and abs(y) < 27:
            return "air slot"
        if out[2] < -0.5 and abs(x) < 35 and abs(y) < 1:
            return "neck"  # in two halves: hood and back each have their part of the floor
    return "?"


def off_surface(p, points, sides):
    """Distance from a point to the nearest triangle."""
    import fcl

    key = id(points)
    if key not in TREES:
        tree = fcl.BVHModel()
        tree.beginModel(len(points), len(sides))
        tree.addSubModel(points, sides)
        tree.endModel()
        TREES[key] = tree
    return fcl.distance(fcl.CollisionObject(fcl.Sphere(1e-4), fcl.Transform(p)), fcl.CollisionObject(TREES[key], fcl.Transform()), fcl.DistanceRequest(), fcl.DistanceResult())


TREES = {}


def main():
    rest = rest_of_robot()
    frame = [s for s in rest if s.item.on == "head"]
    new, printed = head()
    bad, table = gaps(new, printed, frame)
    lines = ["OVERLAPS", *(bad or ["none"]), "", "SMALLEST GAP ROUND EACH BOUGHT PART, to anything it isn't fixed to"]
    lines += [f"{n:24}{d:6.1f}  to {other}{'   TIGHT' if d < CLOSE else ''}" for n, (d, other) in sorted(table.items(), key=lambda row: row[1])]
    lines += ["", "PANELS"]
    for side in ("left", "right"):
        found = cap(new, side)
        lines.append(f"{side} corner cap: front flat within {found['front']:.3f} mm, back within {found['back']:.3f}, chamfer {found['short']:.1f}, margins to the face's edges {found['margins']} mm")
    lines += folded(new) or ["no groove, vent or panel runs over an edge"]
    holes = openings(new)
    lines += ["ways through the walls: " + ", ".join(f"{count} x {what} in {name}" for (name, what), count in sorted(Counter(hole[:2] for hole in holes).items()))]
    lines += [f"NOBODY ASKED FOR THIS HOLE in {name}: {size} mm2 at {at}" for name, what, size, at in holes if what == "?"]
    lines += ["", "THE NECK AND THE BODY", *antennas(new), *moving(new, rest), *near_neck(new, rest)]
    lines += ["", "TAKING IT APART", *take_off(new, rest), "", "PRINTING", *printing(new, printed)]
    lines += ["", "VIEWS, LIGHT, PLUGS AND RIBBONS", *views(new), f"lamp straight into the camera: {lamp_to_camera(new):.1f}% of the lines"]
    lines += ["", "BEHIND THE FLOOR, mm (below 0 it touches first)", ", ".join(f"{n} {d}" for d, n in floor(new)[:8])]
    text = "\n".join(lines)
    (design.OUT / f"{design.NAME}.txt").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
