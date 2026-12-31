"""Finds what doesn't fit: parts that overlap or nearly touch, at rest and while the joints move, plugs
and screwdrivers that can't get in, and wires that bend too sharply or are too short.

    uv run check.py      check everything, print the report and add it to robot.json

A part may touch the ones in its `may_touch`, and whatever holds it. Even those may only overlap by
PRESS, as a screw does in its hole. Gaps below NEAR that are fine stand in close_parts.py, each with its reason.
It ends with an error if two parts overlap, so that no such change gets into main. All else is only reported.
"""

import json
import sys
import time
from dataclasses import dataclass, field
from functools import cached_property
from itertools import combinations, permutations

import fcl
import manifold3d
import numpy as np

import close_parts
import joints
import shapes
from core import Item, Loop, Robot, Wire, left_behind, turned
from new_legs import EMPTY_SOCKETS
from parts import printed
from parts.head_shell import FINE_IN
from wire_shape import between as loop_at

NEAR = 1.0  # mm: closer than this is reported
TOUCH = 0.05  # overlapping by less than this is only touching
PRESS = 0.35  # how far parts that may touch can overlap: threads, press fits
DRIVER = (4.0, 100.0)  # a screwdriver's width and length
BEND = 4  # a wire's tightest bend where it moves, in times its thickness, from the European guide for flexible cables up to
LYING = 3  # 8 mm, HD 516: https://nexans.fr/.rest/eservice/dam/v1/file/223982/RADIUS%20CURVES%20%20FOR%20%20FLEXIBLE%20%20RUBBER%20CABLES%20%20table%20HD516.pdf
# LYING is for a bend that never moves. Makers of silicone wire ask for up to 6 there, but allow 3 for one bend at the wire's end.

# How much room a plug needs beside and behind its port: across and along the way in.
PLUGS = {
    "Molex 5264": (5, 12), "SH1.0": (3, 8), "JST SH": (3, 8), "JST": (4, 10), "USB-C": (7, 25), "USB-A": (8, 35),
    "HDMI": (8, 30), "round plug": (11, 35), "XT30": (6, 20), "2 x 20": (5, 14), "Dupont": (2.6, 14),
}  # fmt: skip


@dataclass
class Clash:
    a: str
    b: str
    gap: float  # mm between them; below 0 is how deep they overlap
    at: tuple
    note: str = ""
    pose: dict = field(default_factory=dict)  # joint angles where it is worst, if not at rest
    ok: bool = False
    size: float = 0  # cubic mm of overlap
    rough: bool = False  # it takes several joints turned far at once
    wire: str = ""  # the wire it is about, if it isn't about two parts
    about: str = ""  # the open question that decides it, if one does: a key of robot.questions

    def excused(self) -> bool:
        """Whether close_parts.py says that this gap is fine. Then the reason goes into the note."""
        row = None if self.ok else close_parts.row(self.a, self.b, self.gap)
        if row:
            self.ok, self.note = True, f"{row.why} {self.note}".strip()
        return bool(row)


class Solid:
    """Closed triangles ready for checking, in robot coordinates at rest."""

    def __init__(self, id: str, bodies: list[shapes.Mesh], item: Item):
        way = turned(item.turn)
        self.id, self.item = id, item
        self.pieces = [(body.corners @ way.T + item.at, body.sides) for body in bodies]
        count = np.cumsum([0] + [len(points) for points, _ in self.pieces])
        points = np.vstack([points for points, _ in self.pieces])
        faces = np.vstack([faces + start for (_, faces), start in zip(self.pieces, count)])
        self.low, self.high = points.min(0), points.max(0)
        self.corners = np.array([[(self.low, self.high)[i >> k & 1][k] for k in range(3)] for i in range(8)])
        self.tree = fcl.BVHModel()
        self.tree.beginModel(len(points), len(faces))
        self.tree.addSubModel(points, faces)
        self.tree.endModel()

    @cached_property
    def whole(self) -> manifold3d.Manifold:
        """The part as one solid, for measuring how much of it is inside another."""
        solids = []
        for points, faces in self.pieces:
            solid = manifold3d.Manifold(manifold3d.Mesh(points.astype(np.float32), faces.astype(np.uint32)))
            if solid.status() != manifold3d.Error.NoError:
                print(f"   {self.id}: one of its pieces isn't a closed shape, using its outline")
                solid = manifold3d.Manifold.hull_points(points)
            solids.append(solid)
        return manifold3d.Manifold.batch_boolean(solids, manifold3d.OpType.Add)


STILL = np.eye(3), np.zeros(3)


def between(a, b):
    """How body b sits in body a's own frame, when both have moved from rest."""
    (turn_a, shift_a), (turn_b, shift_b) = a, b
    return turn_a.T @ turn_b, turn_a.T @ (shift_b - shift_a)


def placed(solid: Solid, move=STILL) -> fcl.CollisionObject:
    return fcl.CollisionObject(solid.tree, fcl.Transform(*move))


def gap(a: Solid, b: Solid, move=STILL) -> tuple[float, np.ndarray]:
    """The distance between two parts (0 if they touch) and a point halfway, with b moved."""
    one, two = placed(a), placed(b, move)
    if fcl.collide(one, two, fcl.CollisionRequest(), fcl.CollisionResult()):
        return 0.0, np.zeros(3)
    result = fcl.DistanceResult()
    distance = fcl.distance(one, two, fcl.DistanceRequest(enable_nearest_points=True), result)
    return max(distance, 0.0), np.mean(result.nearest_points, axis=0)


def width(points: np.ndarray) -> float:
    """How thick a lump is where it is thinnest."""
    from scipy.spatial import ConvexHull, QhullError

    try:
        ways = np.unique(np.round(ConvexHull(points).equations[:, :3], 2), axis=0)
    except (QhullError, ValueError):
        return 0.0
    along = points @ np.vstack([ways, np.eye(3)]).T
    return float(np.ptp(along, axis=0).min())


def overlap(a: manifold3d.Manifold, b: manifold3d.Manifold, move=STILL) -> tuple[float, float, np.ndarray]:
    """How deep b is inside a, how many cubic mm, and the middle of the biggest lump."""
    inside = a ^ (b if move is STILL else b.transform(np.column_stack(move)))
    lumps = [lump for lump in inside.decompose() if lump.volume() > 1e-3] if not inside.is_empty() else []
    if not lumps:
        return 0.0, 0.0, np.zeros(3)
    points = [lump.to_mesh().vert_properties[:, :3].astype(float) for lump in lumps]
    depths = []
    for lump, corners in zip(lumps, points):
        depth = width(corners)
        if lump.volume() < 0.5 * manifold3d.Manifold.hull_points(corners).volume():  # a ring or a bent sheet
            depth = min(depth, 2 * lump.volume() / lump.surface_area())
        depths.append(depth)
    biggest = int(np.argmax(depths))
    return depths[biggest], inside.volume(), points[biggest].mean(0)


def close(a: Solid, low, high, room=NEAR) -> bool:
    return bool((a.low - room < high).all() and (low < a.high + room).all())


def allowed(a: Item, b: Item) -> bool:
    return b.id in a.may_touch + a.held_by or a.id in b.may_touch + b.held_by


# ---------------------------------------------------------------- parts against parts


def at_rest(solids: list[Solid], pairs) -> list[Clash]:
    found = []
    for a, b in pairs:
        if not close(a, b.low, b.high):
            continue
        distance, middle = gap(a, b)
        size = 0.0
        inside = (a.low < b.low).all() and (b.high < a.high).all() or (b.low < a.low).all() and (a.high < b.high).all()
        if distance == 0 or inside:
            depth, size, where = overlap(a.whole, b.whole)
            if depth > TOUCH:
                distance, middle = -depth, where
            elif distance == 0:
                middle = touching_point(a, b)
        if "screw" in (a.item.part.kind, b.item.part.kind) and distance > -TOUCH:
            continue  # a screw may sit close to what it holds
        if distance < NEAR:
            fine = allowed(a.item, b.item)
            if not fine or distance < -TOUCH:
                found.append(Clash(a.id, b.id, distance, tuple(middle), ok=fine and distance > -PRESS, size=size))
                found[-1].excused()
    return found


def touching_point(a: Solid, b: Solid, move=STILL) -> np.ndarray:
    result = fcl.CollisionResult()
    fcl.collide(placed(a), placed(b, move), fcl.CollisionRequest(num_max_contacts=200, enable_contact=True), result)
    return np.mean([contact.pos for contact in result.contacts], axis=0)


def chain(a: str, b: str) -> list[dict]:
    """The joints between two moving bodies."""
    parent = {body["id"]: body for body in joints.bodies()}

    def up(body):
        found = []
        while parent[body]["joint"]:
            found.append(parent[body]["joint"])
            body = parent[body]["parent"]
        return found

    one, two = up(a), up(b)
    return [j for j in one if j not in two] + [j for j in two if j not in one]


def poses(between_them: list[dict]) -> list[dict]:
    """Joint angles to try, without those the robot's software keeps its head out of, and with the legs held where it holds them."""
    straight = {joint["name"]: 0.0 for joint in between_them}
    return [joints.reined_in(pose) for pose in every_pose(between_them) if joints.may(straight | pose)]


def every_pose(between_them: list[dict]) -> list[dict]:
    """Every 3 degrees for one joint, a grid for two, and a spread for more."""
    names = [joint["name"] for joint in between_them]
    ends = [(joint["min"], joint["max"]) for joint in between_them]
    if len(names) == 1:
        (low, high), = ends
        return [{names[0]: float(v)} for v in np.linspace(low, high, int(np.ceil((high - low) / 3)) + 1)]
    if len(names) == 2:
        grid = np.meshgrid(*(np.linspace(low, high, 11) for low, high in ends))
        return [dict(zip(names, map(float, point))) for point in np.stack(grid, -1).reshape(-1, 2)]
    from scipy.stats import qmc

    spread = qmc.scale(qmc.Sobol(len(names), scramble=False).random(512), *np.array(ends).T)
    alone = [{name: float(end)} for name, two in zip(names, ends) for end in two]
    return alone + [dict(zip(names, map(float, point))) for point in spread]


def told(pose: dict) -> str:
    return ", ".join(f"{name.replace('_', ' ')} {angle:.0f}°" for name, angle in pose.items())


LOWER = ("_thigh", "_shin", "_foot")  # the parts of a leg that can reach the other one


def moving(solids: list[Solid]) -> list[Clash]:
    """Parts on different bodies, over the whole range of the joints between them."""
    on: dict[str, list[Solid]] = {}
    for solid in solids:
        on.setdefault(solid.item.on, []).append(solid)
    found = []
    for one, two in combinations(on, 2):
        if one.endswith(LOWER) and two.endswith(LOWER) and one.split("_")[0] != two.split("_")[0]:
            continue  # nothing stops him from crossing his legs, whatever their shape. feet_apart.py checks real walking
        joined = chain(one, two)
        lows, highs = (np.array([getattr(a, end) for a in on[one]]) for end in ("low", "high"))
        corners = np.array([b.corners for b in on[two]])
        least: dict[tuple[int, int], tuple[float, dict, tuple, np.ndarray]] = {}
        hits: dict[tuple[int, int], list] = {}
        for pose in poses(joined):
            moved = joints.pose(pose, (one, two))
            move = between(moved[one], moved[two])
            spots = corners @ move[0].T + move[1]
            low, high = spots.min(1) - NEAR, spots.max(1) + NEAR
            maybe = (lows[:, None] < high[None]).all(2) & (low[None] < highs[:, None]).all(2)
            for i, j in zip(*np.nonzero(maybe)):
                a, b = on[one][i], on[two][j]
                if allowed(a.item, b.item) and len(joined) > 1:
                    continue
                distance, middle = gap(a, b, move)
                if distance == 0:
                    hits.setdefault((i, j), []).append((pose, move))
                if distance < least.get((i, j), (NEAR,))[0]:
                    least[i, j] = distance, pose, move, middle
        entries = []
        for (i, j), (distance, pose, move, middle) in least.items():
            a, b, size = on[one][i], on[two][j], 0.0
            touched = hits.get((i, j), [])
            for try_pose, try_move in touched[:: max(1, len(touched) // 6)]:
                depth, volume, where = overlap(a.whole, b.whole, try_move)
                if depth > TOUCH and -depth < distance:
                    distance, pose, move, middle, size = -depth, try_pose, try_move, where, volume
            if distance == 0:
                middle = touching_point(a, b, move)
            fine = allowed(a.item, b.item)
            if fine and distance > -TOUCH:
                continue
            turn, shift = joints.pose(pose, (one,))[one]
            note = f"With {told(pose)}."
            if len(joined) == 1 and touched:
                angles = [next(iter(p.values())) for p, _ in touched]
                low, high, name = min(angles), max(angles), joined[0]["name"].replace("_", " ")
                note = f"At {low:.0f}° of {name}." if high - low < 1 else f"From {low:.0f}° to {high:.0f}° of {name}."
            entries.append(Clash(a.id, b.id, distance, tuple(turn @ middle + shift), note, pose, fine and distance > -PRESS, size))
        found += [clash for clash in entries if clash.excused()]
        entries = [clash for clash in entries if clash not in found]
        if len(joined) > 2 and entries:  # these only meet in odd poses, so the worst one says enough
            worst = min(entries, key=lambda clash: clash.gap)
            worst.rough = True
            worst.note = f"The {one.replace('_', ' ')} and {two.replace('_', ' ')} can reach each other. " + worst.note
            entries = [worst]
        found += entries
    return found


# ---------------------------------------------------------------- room for plugs, lenses and screwdrivers


def rod(start, way, d: float, long: float) -> manifold3d.Manifold:
    """A round bar from a point along a direction."""
    from scipy.spatial.transform import Rotation

    way = np.array(way, float) / np.linalg.norm(way)
    turn = Rotation.align_vectors([way], [[0, 0, 1]])[0].as_matrix()
    return manifold3d.Manifold.cylinder(long, d / 2, circular_segments=24).transform(np.column_stack([turn, start]))


def in_the_way(room: manifold3d.Manifold, solids: list[Solid], skip=()) -> list[tuple[Solid, float, np.ndarray]]:
    x0, y0, z0, x1, y1, z1 = room.bounding_box()
    found = []
    for solid in solids:
        if solid.id not in skip and close(solid, np.array([x0, y0, z0]), np.array([x1, y1, z1]), 0):
            depth, _, where = overlap(room, solid.whole)
            if depth > 0.2:
                found.append((solid, depth, where))
    return found


def kept(item: Item) -> list:
    """The rooms a part needs, without those for plugs nobody uses."""
    return [room for room in shapes.build(item.part).rooms if (item.id, room.name) not in EMPTY_SOCKETS]


def fine(id: str, room: str) -> set[str]:
    """What may stand in this room, because it is out of the way whenever somebody needs the room."""
    return set({**FINE_IN, **printed.FINE_IN}.get((id, room), ()))


def rooms(solids: list[Solid]) -> list[Clash]:
    """Parts standing where another part needs space."""
    found = []
    for solid in solids:
        item = solid.item
        for room in kept(item):
            space = Solid(f"{item.id} {room.name}", [room], item)
            skip = gone(item, solids) if "screwdriver" in room.name or "levers" in room.name else set()  # needed only while it is open
            if room.name.startswith(("other half", "wires")):  # what belongs in there
                skip |= set(item.may_touch)
            skip |= fine(item.id, room.name)
            for other, depth, where in in_the_way(space.whole, solids, {item.id} | skip):
                found.append(Clash(item.id, other.id, -depth, tuple(where), f"In the room kept for: {room.name}."))
    return found


def swinging_plugs(solids: list[Solid], still: list[Clash]) -> list[Clash]:
    """Plugs move with the part they are in, so nothing may swing into them. Tries every part up to two joints
    away over the joints' whole range, and leaves out what `still` already tells about the robot at rest."""
    known = {(clash.a, clash.b, clash.note): -clash.gap for clash in still}
    on: dict[str, list[Solid]] = {}
    for solid in solids:
        on.setdefault(solid.item.on, []).append(solid)
    spaces = [Solid(room.name, [room], solid.item) for solid in solids for room in kept(solid.item) if "plug" in room.name]
    found = []
    for here, there in permutations(on, 2):
        plugs, joined = [space for space in spaces if space.item.on == here], chain(here, there)
        if not plugs or len(joined) > 2:
            continue
        worst: dict[tuple, Clash] = {}
        for pose in poses(joined):
            moved = joints.pose(pose, (here, there))
            move = between(moved[here], moved[there])
            for other in on[there]:
                spots = other.corners @ move[0].T + move[1]
                for plug in plugs:
                    if other.item.id in fine(plug.item.id, plug.id) or not close(plug, spots.min(0), spots.max(0), 0) or not fcl.collide(placed(plug), placed(other, move), fcl.CollisionRequest(), fcl.CollisionResult()):
                        continue
                    depth, _, where = overlap(plug.whole, other.whole, move)
                    note, key = f"In the room kept for: {plug.id}.", (plug.item.id, other.id, plug.id)
                    if depth > max(0.2, known.get((plug.item.id, other.id, note), 0) + 0.2) and (key not in worst or -worst[key].gap < depth):
                        turn, shift = moved[here]
                        worst[key] = Clash(plug.item.id, other.id, -depth, tuple(turn @ where + shift), f"{note} With {told(pose)}.", pose)
        found += worst.values()
    return found


def ports(solids: list[Solid]) -> list[Clash]:
    """Plugs that can't get into their port. Parts with their own room for a plug are checked by rooms()."""
    found = []
    for solid in solids:
        item = solid.item
        if any("plug" in room.name for room in shapes.build(item.part).rooms):
            continue
        way = turned(item.turn)
        for port in item.part.ports:
            size = next((size for name, size in PLUGS.items() if name in port.plug), None)
            if size:
                start, out = way @ port.at + item.at, way @ port.out
                for other, depth, where in in_the_way(rod(start + 0.5 * out, out, *size), solids, {item.id, *item.may_touch}):
                    found.append(Clash(item.id, other.id, -depth, tuple(where), f"In the way of the plug for {port.name}."))
    return found


def is_screw(item: Item) -> bool:
    return item.part.id.startswith(("screw_", "servo_case_screw"))


def gone(item: Item, solids: list[Solid]) -> set[str]:
    """What has come off before this item is taken out: the earlier parts of its area, and every cover."""
    if item.rides:
        return left_behind(item, [s.item for s in solids])
    before = {s.id for s in solids if s.item.area == item.area and s.item.order < item.order}
    return before | {s.id for s in solids if s.item.part.layer == "shell" and item.part.layer != "shell"}


def on_the_bench(robot: Robot) -> dict[str, set[str]]:
    """For each item, what it is already joined to when its own step begins."""
    built, there, made = {}, {}, {}  # each separate piece so far, and all that was ever made on each bench
    for step in robot.steps:
        if not step.bench:  # everything made so far comes together
            built = {"": set().union(*built.values())}
        piece = built.setdefault(step.bench, set())
        there |= {id: piece - (made[step.aside] if step.aside else set()) for id in step.adds}
        piece |= set(step.adds)
        made.setdefault(step.bench, set()).update(step.adds)
    return there


def screwdrivers(robot: Robot, solids: list[Solid]) -> list[Clash]:
    """Screws a straight screwdriver can't reach when their step comes, however the joints are turned."""
    there, known = on_the_bench(robot), {solid.id: solid for solid in solids}
    found = []
    for solid in solids:
        item = solid.item
        if not is_screw(item):
            continue
        out = turned(item.turn)[:, 2]
        top = np.array(item.at) + out * (solid.pieces[0][0] @ out - np.array(item.at) @ out).max()
        driver = rod(top + 0.2 * out, out, *DRIVER)
        present = there.get(item.id, set(known) - gone(item, solids)) | set(item.may_touch)
        # the inserts are pressed in first of all, but each only comes along with the part it sits in
        present = {id for id in present if id in known and not (known[id].item.part.id.startswith("insert_") and known[id].item.held_by[0] not in present)}
        others = [known[id] for id in sorted(present) if id != item.id]
        nearby = [body["joint"] for body in joints.bodies() if body["joint"] and item.on in (body["id"], body["parent"])]
        tries = [{}, *({joint["name"]: float(angle)} for joint in nearby for angle in np.linspace(joint["min"], joint["max"], 15))]
        best = None
        for pose in tries:
            moved = joints.pose(pose)
            blocked = []
            for body in {other.item.on for other in others}:
                move = between(moved[body], moved[item.on])  # where the screwdriver is, seen from that body
                for other, depth, where in in_the_way(driver.transform(np.column_stack(move)), [o for o in others if o.item.on == body]):
                    blocked.append((depth, other.id, moved[body][0] @ where + moved[body][1], pose))
            if best is None or len(blocked) < len(best):
                best = blocked
            if not best:
                break
        for depth, other, where, pose in best:
            found.append(Clash(item.id, other, -depth, tuple(where), "In the way of the screwdriver.", pose))
    return found


# ---------------------------------------------------------------- wires


def path(wire: Wire, items: dict[str, Item], pose: dict | None = None, moved=None) -> np.ndarray:
    """The points a wire goes through at these joint angles, in degrees. moved: the same as joints.pose gives, if you have it."""
    moved = moved or joints.pose(pose or {})
    return np.array([moved[on][0] @ place + moved[on][1] for on, place in way_points(wire, items, pose)])


def way_points(wire: Wire, items: dict[str, Item], pose: dict | None = None) -> list[tuple[str, np.ndarray]]:
    """Every point of a wire with the body it moves with: port, a bit straight out, the way, and back in. Only loops need the pose."""

    def end(name):
        item_id, _, port_name = name.partition(".")
        item = items[item_id]
        port = next(port for port in item.part.ports if port.name == port_name)
        way = turned(item.turn)
        start = way @ port.at + item.at
        straight = max(2 * (wire.flat[1] if wire.flat else wire.d), 3)
        return [(item.on, start), (item.on, start + straight * (way @ port.out))]

    middle = []
    for point in wire.via:
        if isinstance(point, Loop):
            middle += [(point.on, place) for place in loop_at(point.angles, point.shapes, [(pose or {}).get(joint, 0.0) for joint in point.joints])]
        else:
            middle.append((point[0], np.array(point[1], float)))
    return [*end(wire.start), *middle, *reversed(end(wire.end))]


def thin_sides(wire: Wire, items: dict[str, Item], moved: dict) -> list[tuple[int, np.ndarray]]:
    """Where it is known which way a flat cable's thin side faces: the number of the point, and that way."""
    if not wire.flat:
        return []

    def end(name, number):
        item_id, _, port_name = name.partition(".")
        item = items[item_id]
        port = next(port for port in item.part.ports if port.name == port_name)
        return [(number, moved[item.on][0] @ turned(item.turn) @ np.cross(port.out, port.row))] if port.row else []

    found, number = end(wire.start, 0) + end(wire.start, 1), 2
    for point in wire.via:
        if isinstance(point, Loop):
            count = len(point.shapes[0])
            found += [(number + k, moved[point.on][0] @ point.thin) for k in range(count)] if point.thin else []
            number += count
        else:
            found += [(number, moved[point[0]][0] @ point[2])] if len(point) > 2 else []
            number += 1
    return found + end(wire.end, number) + end(wire.end, number + 1)


def bends(points: np.ndarray) -> np.ndarray:
    """How tightly a line through these points bends at each but the first and the last: the radius of the circle through three in a row."""
    a, b, c = points[:-2], points[1:-1], points[2:]
    one, two, across = (np.linalg.norm(side, axis=1) for side in (b - a, c - b, c - a))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    radius = np.where(area < 1e-6, np.inf, one * two * across / (4 * np.maximum(area, 1e-6)))
    back = ((b - a) * (c - b)).sum(1) < 0  # it doubles back
    return np.where(back, np.minimum(radius, np.minimum(one, two) / 2), radius)


def length(points: np.ndarray) -> float:
    return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())


def wires(robot: Robot) -> list[Clash]:
    items = {item.id: item for item in robot.items}
    found = []
    for wire in robot.wires:
        ends = wire.start.partition(".")[0], wire.end.partition(".")[0]
        on = list(dict.fromkeys(body for body, _ in way_points(wire, items)))
        used = {joint["name"]: joint for a, b in combinations(on, 2) for joint in chain(a, b)}
        thick = wire.flat[1] if wire.flat else wire.d
        more = {"wire": wire.id, "about": "" if wire.decided else "wires"}
        tried = [{}, *(poses(list(used.values())) if used else [])]
        lines = [path(wire, items, pose) for pose in tried]
        radius = np.array([bends(points) for points in lines])
        still = np.ptp(1 / radius, axis=0) < 0.005  # per mm: there it lies the same way in every pose
        needs = np.where(still, LYING, BEND) * thick
        pose, spot = np.unravel_index((radius / needs).argmin(), radius.shape)
        if radius[pose, spot] < needs[spot]:
            found.append(Clash(*ends, radius[pose, spot] - needs[spot], tuple(lines[pose][spot + 1]), f"{wire.name} bends to a {radius[pose, spot]:.1f} mm radius; it needs {needs[spot]:.1f}.", tried[pose], **more))
        longest = max(((length(points), points[len(points) // 2], pose) for points, pose in zip(lines, tried)), key=lambda one: one[0])
        if wire.long and longest[0] > wire.long:
            found.append(Clash(*ends, wire.long - longest[0], tuple(longest[1]), f"{wire.name} is {longest[0] - wire.long:.0f} mm too short.", longest[2], **more))
    return found


# ---------------------------------------------------------------- all of it


def check(robot: Robot, say=lambda text: None) -> list[Clash]:
    parts = [item for item in robot.items if item.part.kind != "wire"]  # room kept for wires isn't a part
    solids = [Solid(item.id, shapes.build(item.part).bodies, item) for item in parts]
    found = []
    for name, look in (
        ("parts side by side", lambda: at_rest(solids, [p for p in combinations(solids, 2) if p[0].item.on == p[1].item.on])),
        ("parts that move", lambda: moving(solids)),
        ("room for plugs and lenses", lambda: (still := rooms(solids)) + swinging_plugs(solids, still) + ports(solids)),
        ("screwdrivers", lambda: screwdrivers(robot, solids)),
        ("wires", lambda: wires(robot)),
    ):
        start = time.time()
        found += look()
        say(f"{name}: {time.time() - start:.0f} s")
    kinds = {item.id: item.part.id for item in robot.items}
    for clash in found:
        for part, question in robot.questions.items():
            if part in (kinds[clash.a], kinds[clash.b]) and clash.gap > -question.slack:
                clash.about = part
    return sorted(found, key=lambda clash: (clash.ok, clash.rough, clash.gap))  # worst first


def entry(clash: Clash) -> dict:
    """What robot.json says about it. `at` is in the robot frame, with the joints as in `pose`."""
    about = {"a": clash.a, "b": clash.b, "gap": round(clash.gap, 2) + 0.0, "at": [round(float(v), 1) + 0.0 for v in clash.at], "ok": clash.ok, "note": clash.note}
    if clash.pose:
        about["pose"] = {name: round(angle, 1) for name, angle in clash.pose.items()}
    return about


def questions(robot: Robot, found: list[Clash]) -> list[dict]:
    """The open questions, each with the pairs of parts that hang on the answer."""
    return [
        {"ask": q.ask, "why": q.why, "part": part, "pairs": [[c.a, c.b, round(c.gap, 2) + 0.0, c.note] for c in found if c.about == part and not c.ok]}
        for part, q in robot.questions.items()
    ]


def report(found: list[Clash], names: dict[str, str], asked: list[dict] = ()) -> str:
    lines = []
    for clash in found:
        if clash.ok or clash.about:
            continue
        what = f"overlap by {-clash.gap:.1f} mm" if clash.gap < -TOUCH else "touch" if clash.gap <= 0 else f"are {clash.gap:.1f} mm apart"
        said = clash.note if clash.wire else f"{names[clash.a]} and {names[clash.b]} {what}. {clash.note}"
        lines.append(f"{said}  [{clash.a}, {clash.b}]")
    text = "\n".join(lines) or "Everything fits."
    for question in asked:
        text += f"\n\nOPEN QUESTION: {question['ask']}\n{question['why']}"
        for a, b, distance, note in question["pairs"]:
            said = note if question["part"] == "wires" else f"{names[a]} and {names[b]}: {distance:.1f} mm as drawn"
            text += f"\n   {said}  [{a}, {b}]"
    return text


def inside(found: list[Clash]) -> list[Clash]:
    """The parts that overlap and may not."""
    return [clash for clash in found if clash.gap < -TOUCH and not (clash.ok or clash.about or clash.wire)]


def main() -> int:
    import export
    from robot import robot

    args = export.chosen()
    model = robot()
    found = check(model, print)
    export.CLASHES.write_text(json.dumps({"mark": export.mark(model), "clashes": [entry(clash) for clash in found if not clash.about], "questions": questions(model, found)}), encoding="utf-8")
    export.main(args.to)
    text = report(found, {item.id: item.part.name for item in model.items}, questions(model, found))
    for row in close_parts.unused([(clash.a, clash.b) for clash in found if clash.gap > 0]):
        text += f"\n\nclose_parts.py excuses {row.a} and {row.b}, but nothing like that is close any more. Take the row out."
    (shapes.OUT / "clashes.txt").write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if inside(found):
        print(f"\n{len(inside(found))} overlaps. They have to go before this can get into main.")
    return 1 if inside(found) else 0


if __name__ == "__main__":
    sys.exit(main())
