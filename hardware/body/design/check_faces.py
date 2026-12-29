# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""Do the faces fit? Checks what faces.py built, with the real shapes of every part.

    uv run check_faces.py          all three
    uv run check_faces.py duck     only this one

For each face: parts that overlap or are too close, the gaps round everything bought, the neck and the body
through every head pose, what each lens and the lamp have in their way, and whether anything on the face
would touch the floor before the brow and the chin do.
"""

import pickle
import sys
from collections import defaultdict
from itertools import combinations, product

import numpy as np

import faces
import check
import joints
import shapes
from core import Item, Part, Shape, turn_for
from robot import robot

GONE = ("computer", "regulator", "speaker", "camera", "depth_sensor", "head_wiring", "spare_board", "sensor_window", "lens_", "head_hood", "head_cowl", "head_tray",
        "head_face", "head_pad", "left_eye", "right_eye", "left_micro", "right_micro", "left_antenna", "right_antenna")  # fmt: skip
FRAME = ("head_bearing", "head_servo_mount", "head_roll")
CLOSE = 1.0  # mm, between a bought part and anything it isn't fixed to
POSES = dict(head_yaw=np.linspace(-108.9, 108.9, 9), head_pitch=np.linspace(-45, 45, 9), head_roll=np.linspace(-30, 30, 7))
NOD_TILT = 55  # degrees together: the limit the software must keep

# Parts that are meant to touch: screwed, pressed or lying on each other.
JOINED = {
    "face_carrier": "head_face head_mask head_tray left_eye right_eye camera bumper_sensor depth_camera headlamp depth_foam bumper_foam visor_foam camera_ring",
    "head_face": "head_visor head_mask head_tray head_hood camera_ring visor_foam head_bill",
    "head_hood": "head_cowl head_tray head_pad_left head_pad_right head_mask",
    "head_cowl": "head_tray antenna_left_base antenna_right_base",
    "head_tray": "head_bill head_bill_low head_mask",
    "head_mask": "head_bill camera_ring headlamp",
    "head_bill": "head_bill_low",
    "head_visor": "visor_foam camera_ring headlamp",
    "depth_foam": "depth_camera",
    "bumper_foam": "bumper_sensor",
    "heat_plate": "depth_camera headlamp",
}


def together(a, b):
    return b in JOINED.get(a, "").split() or a in JOINED.get(b, "").split()


def solid(id, meshes, on):
    part = Part(id, id, "printed", "shell", "", list, Shape("estimated"), 0)
    return check.Solid(id, meshes, Item(id, part, on, "head"))


def mesh(piece):
    return shapes.Mesh("", "", "", None, None, None, piece["v"], piece["f"], True, 0)


def head(name):
    """The new head's parts by name, one solid each."""
    groups = defaultdict(list)
    found = pickle.load(open(faces.OUT / f"{name}.pkl", "rb"))
    for part, piece in found.items():
        groups[part.split(".")[0]].append((mesh(piece), piece["body"]))
    printed = {part for part, piece in found.items() if not piece["bought"]}
    return {id: solid(id, [m for m, _ in rows], rows[0][1]) for id, rows in groups.items()}, printed


def rest_of_robot():
    items = [i for i in robot().items if i.part.kind != "wire" and not (i.on in ("head", "left_antenna", "right_antenna") and i.id.startswith(GONE))]
    items = [i for i in items if i.on != "head" or i.id.startswith(FRAME)]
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


def moving(new, rest):
    """How often the neck, and then the body, touches the head: in all poses, and in those the software allows."""
    from fcl import CollisionObject, DistanceRequest, DistanceResult, Transform, distance

    skip = ("head_roll",)  # the tilt servo's horns are fixed to the neck and turn in the head's own servo
    parts = {body: lump([s for s in rest if s.item.on == body and not s.id.startswith(skip)]) for body in ("neck_yaw", "neck_upper", "neck_lower")}
    parts["trunk"] = lump([s for s in rest if s.item.on == "trunk" and s.item.part.layer in ("shell", "frame")])
    mine = lump([s for s in new.values() if s.item.on == "head"])
    lines, least = [], {body: (np.inf, None) for body in parts}
    count = {body: [0, 0, 0, 0] for body in parts}  # poses and hits, allowed poses and hits
    for yaw, nod, tilt in product(*POSES.values()):
        for neck in (-20, 0, 33.2) if abs(nod) + abs(tilt) <= NOD_TILT else (33.2,):
            pose = dict(head_yaw=yaw, head_pitch=nod, head_roll=tilt, neck_pitch=neck)
            moved = joints.pose(pose, ("head", "trunk"))
            for body, tree in parts.items():
                if body != "trunk" and neck != 33.2:
                    continue
                move = check.between(moved["head"], moved[body])
                touch, fine = hit(mine, tree, move), abs(nod) + abs(tilt) <= NOD_TILT
                count[body][0] += 1
                count[body][1] += touch
                count[body][2] += fine
                count[body][3] += touch and fine
                if fine and not touch and body != "trunk":
                    d = distance(CollisionObject(mine, Transform()), CollisionObject(tree, Transform(*move)), DistanceRequest(), DistanceResult())
                    least[body] = min(least[body], (d, tuple(round(float(v)) for v in (yaw, nod, tilt))))
    for body, (n, k, m, j) in count.items():
        gap = f", {least[body][0]:.1f} mm at the closest (turn, nod, tilt {least[body][1]})" if np.isfinite(least[body][0]) else ""
        lines.append(f"{body:11} touches in {k} of {n} poses, and in {j} of the {m} where nod and tilt together stay under {NOD_TILT} degrees{gap}")
    return lines


# ---------------------------------------------------------------- light
LOOKS = ("sees", "light", "clear in front", "sound")


def views(new):
    """What stands in front of the lenses, the eyes, the lamp and the speaker, in percent of the view it takes."""
    lines = []
    for id, part, place, x, y in faces.layout():
        for room in shapes.build(part).rooms if part.id not in ("heat_plate",) else []:
            if not any(word in room.name for word in LOOKS) or id == "microphone_ring":
                continue
            item = Item(id, part, "head", "head", tuple(place), turn_for(x, y))
            space = check.Solid(id, [room], item)
            blocked = []
            for name, other in new.items():
                clear_black = name == "head_visor" and id == "depth_camera"  # lets this camera's infrared light through
                if name in (id, "camera_ring" if id == "headlamp" else "") or clear_black or not check.close(space, other.low, other.high, 0):
                    continue
                inside = space.whole ^ other.whole
                if inside.volume() > 0.05:
                    low, high = np.array(inside.bounding_box()).reshape(2, 3)
                    blocked.append(f"{name} ({inside.volume():.1f} mm3 at {np.round((low + high) / 2).astype(int).tolist()})")
            lines.append(f"{id}, {room.name}: " + (", ".join(blocked) or "clear"))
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

    lamp = round_spots((faces.LAMP[0] + 11.9, *faces.LAMP[1:]), 9)
    glass = round_spots((faces.CAMERA[0] + 8.0, *faces.CAMERA[1:]), 2.6)
    starts, ends = np.array([a for a in lamp for _ in glass]), np.array([b for _ in lamp for b in glass])
    dark = np.zeros(len(starts), bool)
    for name, other in new.items():
        if other.item.on == "head" and name not in ("headlamp", "camera") and check.close(other, starts.min(0), ends.max(0), 2):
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
            line = np.array([faces.floor_line(z) for z in points[:, 2]])
            lines.append((round(float((line - points[:, 0]).min()), 1), name))
    return sorted(lines)


def main():
    names = [a for a in sys.argv[1:] if not a.startswith("-")] or list(faces.FACES)
    rest = rest_of_robot()
    frame = [s for s in rest if s.item.on == "head"]
    for name in names:
        new, printed = head(name)
        bad, table = gaps(new, printed, frame)
        lines = [f"==== {name}", "OVERLAPS", *(bad or ["none"]), "", "SMALLEST GAP ROUND EACH BOUGHT PART, to anything it isn't fixed to"]
        lines += [f"{n:24}{d:6.1f}  to {other}{'   TIGHT' if d < CLOSE else ''}" for n, (d, other) in sorted(table.items(), key=lambda row: row[1])]
        lines += ["", "THE NECK AND THE BODY", *moving(new, rest), "", "VIEWS AND LIGHT", *views(new), f"lamp straight into the camera: {lamp_to_camera(new):.1f}% of the lines"]
        lines += ["", "BEHIND THE FLOOR, mm (below 0 it touches first)", ", ".join(f"{n} {d}" for d, n in floor(new)[:8])]
        text = "\n".join(lines)
        (faces.OUT / f"{name}.txt").write_text(text, encoding="utf-8")
        print(text, "\n", flush=True)


if __name__ == "__main__":
    main()
