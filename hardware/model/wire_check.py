"""Does every wire have a real way? Looks for wires that go through solid parts, standing and while the robot moves.

    uv run wire_check.py                          every wire
    uv run wire_check.py --only neck --poses 200  wires with "neck" in their id, in more poses

A wire has its real thickness here, and the way that the web viewer and the simulator draw. A flat cable is its wires side
by side. It may not touch a part, except the one it is plugged into, close to that plug. This ends with an error if one
does. Poses keep to the rules the robot keeps to: the joints' limits and those in training/sim.py.
"""

import argparse
import sys
from dataclasses import dataclass, field
from functools import lru_cache

import fcl
import numpy as np

import check
import joints
import shapes
from core import Robot, Wire
from wire_shape import STEPS, curve, places

PLUG = 9.0  # mm from a socket that belong to its plug
BESIDE = {"button_on": "button_switch", "button_on_2": "button_switch", "neck_ground": "head_roll_servo", "computer_5v": "pin_plug", "computer_ground": "pin_plug"}  # ends in or right beside this part, so it may touch it there
EDGE = 0.1  # mm. Less than this could be either way
BITS = 8  # so many of a wire's bits are first tried together
CLOSE = 0.4  # mm from one looked-at point of a wire to the next, where wires are held against wires


# ---------------------------------------------------------------- poses
@lru_cache
def poses(count: int = 64) -> tuple[dict, ...]:
    """Straight, standing, every joint at both of its ends, where a wire once was in a part, and a spread of poses with all joints turned at once."""
    from scipy.stats import qmc

    sys.path.append(str(joints.TRAINING))
    import sim

    every = [body["joint"] for body in joints.bodies() if body["joint"]]
    names = [joint["name"] for joint in every]
    low, high = np.array([(joint["min"], joint["max"]) for joint in every], float).T

    def keep(pose: dict) -> dict:
        """The nearest pose the software allows."""
        turned = sim.rein_in(np.radians([pose.get(name, 0.0) for name in sim.JOINTS]))
        kept = {**pose, **dict(zip(sim.JOINTS, map(float, np.degrees(turned))))}
        kept["head_pitch"] = float(np.degrees(sim.keep_head(*(np.radians(np.array(kept[name])) for name in ("neck_pitch", "head_pitch", "head_roll")))))
        return {name: round(kept.get(name, 0.0), 2) for name in names}

    spread = qmc.scale(qmc.Sobol(len(names), scramble=True, seed=1).random(count), low, high)
    ends = [{name: float(end)} for name, two in zip(names, zip(low, high)) for end in two]
    stand = {joint["name"]: joint["stand"] for joint in every}
    once = {"left_hip_yaw": 20.0, "left_hip_roll": -4.0, "right_hip_yaw": -20.0, "right_hip_roll": 4.0}  # the knees' cables at the cover's edge
    return tuple(keep(pose) for pose in ({}, stand, once, *ends, *(dict(zip(names, map(float, row))) for row in spread)))


@lru_cache
def tilts(step: float = 1.0) -> tuple[dict, ...]:
    """The head tilted in fine steps, also between the angles that the loops there were found for. At some of them it is turned
    all the way round too, with the neck and the nod wherever the software lets them be then."""
    ends = {body["joint"]["name"]: (body["joint"]["min"], body["joint"]["max"]) for body in joints.bodies() if body["joint"]}
    (first, last), turns = ends["head_roll"], np.linspace(*ends["head_yaw"], 19)
    found = [{"head_roll": float(tilt)} for tilt in np.arange(first, last + 0.01, step)]
    for tilt in np.arange(first + 1, last, 7):
        may = [(lean, nod) for lean in np.linspace(*ends["neck_pitch"], 6) for nod in np.linspace(*ends["head_pitch"], 9) if joints.head_may(lean, nod, tilt)]
        for number, turn in enumerate(turns):  # another lean and nod at each turn
            lean, nod = may[(5 * number + int(tilt)) % len(may)]
            found.append({"head_roll": float(tilt), "head_yaw": float(turn), "neck_pitch": float(lean), "head_pitch": float(nod)})
    return tuple({name: 0.0 for name in ends} | pose for pose in found)


@lru_cache
def leans() -> tuple[dict, ...]:
    """Every lean and nod of the neck that the software allows, in fine steps."""
    names = [body["joint"]["name"] for body in joints.bodies() if body["joint"]]
    every = ((float(lean), float(nod)) for lean in np.arange(-20, 33.3, 1.9) for nod in np.arange(-45, 45.1, 3) if joints.head_may(lean, nod, 0))
    return tuple(dict.fromkeys(names, 0.0) | {"neck_pitch": lean, "head_pitch": nod} for lean, nod in every)


# ---------------------------------------------------------------- the shape of a wire
def strands(wire: Wire) -> tuple[float, list[float]]:
    """How thick each round wire of a cable is, and how far to the side it lies. A flat cable is its wires side by side."""
    if not wire.flat:
        return wire.d, [0.0]
    wide, thick = wire.flat
    return thick, list(np.linspace(thick - wide, wide - thick, round(wide / thick)) / 2)


# ---------------------------------------------------------------- wires against parts
@dataclass
class Hit:
    """One wire that goes into one part."""

    wire: str
    part: str
    joints: list[str]  # that move the two against each other
    poses: list[dict] = field(default_factory=list)  # in which it does
    tried: int = 0
    at: np.ndarray | None = None  # where, in the first of them
    sure: bool = False  # by more than EDGE
    through: bool = False  # its middle too, not only its edge

    def __str__(self):
        when = "always" if len(self.poses) == self.tried else f"in {len(self.poses)} of {self.tried} poses"
        bent = {name: angle for name, angle in self.poses[0].items() if name in self.joints and abs(angle) >= 1}
        return (f"{self.wire} {'goes through' if self.through else 'cuts into' if self.sure else 'grazes'} {self.part} {when}, at {np.round(self.at).astype(int).tolist()}"
                f"{f', such as {check.told(bent)}' if bent else ''}")  # fmt: skip


def solids(robot: Robot) -> list[check.Solid]:
    return [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in robot.items if item.part.kind != "wire"]


def hits(robot: Robot, wires: list[Wire], count: int = 64, room: float = 0.0, parts: list[check.Solid] | None = None, at=None) -> list[Hit]:
    """Every wire and part that meet. room: mm that must stay free round the wire. at: other poses than those of poses()."""
    items, parts = {item.id: item for item in robot.items}, parts or solids(robot)
    corners = np.array([part.corners for part in parts])
    on = [part.item.on for part in parts]
    bodies = {wire.id: {body for body, _ in check.way_points(wire, items)} for wire in wires}
    between = {(wire.id, body): sorted({joint["name"] for own in bodies[wire.id] for joint in check.chain(own, body)}) for wire in wires for body in set(on)}
    found: dict[tuple[str, str], Hit] = {}
    tried: dict[tuple[str, str], set] = {}
    for pose in at or poses(count):
        moved = joints.pose(pose)
        turns, shifts = (np.array([moved[body][k] for body in on]) for k in (0, 1))
        placed = np.einsum("pij,pcj->pci", turns, corners) + shifts[:, None]
        lows, highs = placed.min(1), placed.max(1)
        there = [fcl.CollisionObject(part.tree, fcl.Transform(turn, shift)) for part, turn, shift in zip(parts, turns, shifts)]
        for wire in wires:
            fresh = set()  # bodies that haven't been in this place before, seen from the wire
            for body in set(on):
                angles, seen = tuple(pose[name] for name in between[wire.id, body]), tried.setdefault((wire.id, body), set())
                if angles not in seen:
                    seen.add(angles)
                    fresh.add(body)
            thick, sides = strands(wire)
            line = curve(check.path(wire, items, pose, moved))
            turned, middle, long = places(line, [(number * STEPS, side) for number, side in check.thin_sides(wire, items, moved)])
            far, size = np.cumsum(long), thick + 2 * (room + EDGE)
            reach = sides[-1] + size / 2
            low, high = np.minimum(line[:-1], line[1:]) - reach, np.maximum(line[:-1], line[1:]) + reach
            near = (low[:, None] < highs).all(2) & (high[:, None] > lows).all(2)
            balls = []  # round a few bits at a time: what doesn't touch the ball can't touch them
            for a in range(0, len(line) - 1, BITS):
                some = line[a : a + BITS + 1]
                at_once = (some.min(0) + some.max(0)) / 2
                balls.append(fcl.CollisionObject(fcl.Sphere(np.linalg.norm(some - at_once, axis=1).max() + reach), fcl.Transform(at_once)))

            def touches(k, b, d):
                """Where this bit of the wire, d thick, meets the part, or None."""
                around = fcl.CollisionObject(fcl.Capsule(sides[-1] + d / 2, long[b]), fcl.Transform(turned[b], middle[b]))
                if len(sides) > 1 and not fcl.collide(around, there[k], fcl.CollisionRequest(), fcl.CollisionResult()):
                    return None
                for side in sides:
                    bit = fcl.CollisionObject(fcl.Capsule(d / 2, long[b]), fcl.Transform(turned[b], middle[b] + side * turned[b][:, 0]))
                    result = fcl.CollisionResult()
                    if fcl.collide(bit, there[k], fcl.CollisionRequest(enable_contact=True), result):
                        return np.array(result.contacts[0].pos)

            for k in np.flatnonzero(near.any(0)):
                part = parts[k]
                if on[k] not in fresh:
                    continue
                close = np.flatnonzero(near[:, k])
                close = [b for a in np.unique(close // BITS) if fcl.collide(balls[a], there[k], fcl.CollisionRequest(), fcl.CollisionResult()) for b in close[close // BITS == a]]
                for b in close:
                    if part.id in (wire.start.partition(".")[0], BESIDE.get(wire.id)) and far[b] - long[b] < PLUG or part.id in (wire.end.partition(".")[0], BESIDE.get(wire.id)) and far[b] > far[-1] - PLUG:
                        continue
                    at = touches(k, b, size)
                    if at is None:
                        continue
                    hit = found.setdefault((wire.id, part.id), Hit(wire.id, part.id, between[wire.id, on[k]], at=at))
                    if not hit.poses or hit.poses[-1] is not pose:
                        hit.poses.append(pose)
                    hit.sure = hit.sure or touches(k, b, size - 4 * EDGE) is not None
                    hit.through = hit.through or touches(k, b, 0.1) is not None
    for hit in found.values():
        hit.tried = len(tried[hit.wire, items[hit.part].on])
    return list(found.values())


# ---------------------------------------------------------------- wires against wires
@dataclass
class Crossing:
    """Two wires that are in the same place. Real ones are soft and push each other aside, so a little is fine."""

    wires: tuple[str, str]
    deep: float  # mm
    at: np.ndarray
    pose: dict
    thick: float = 1.4  # mm, the thinner one of the two

    @property
    def sure(self) -> bool:
        """They don't only lean on each other: the way of one goes through the other."""
        return self.deep > self.thick / 2

    def __str__(self):
        bent = {name: angle for name, angle in self.pose.items() if abs(angle) >= 1}
        return f"{self.wires[0]} and {self.wires[1]} {'go through' if self.sure else 'lean on'} each other, {self.deep:.1f} mm deep at {np.round(self.at).astype(int).tolist()}{f', such as {check.told(bent)}' if bent else ''}"


def _laid(wires: list[Wire], items: dict, pose: dict):
    """Every single wire at this pose, as many points: which cable, its points, how thick, and how far along each point is from its ends."""
    moved = joints.pose(pose)
    for wire in wires:
        thick, sides = strands(wire)
        line = curve(check.path(wire, items, pose, moved))
        turned, middle, long = places(line, [(number * STEPS, side) for number, side in check.thin_sides(wire, items, moved)])
        far = np.cumsum(long) - long / 2
        spots = np.linspace(0, long.sum(), int(long.sum() / CLOSE) + 2)  # evenly, for a long straight piece has only few points of its own
        for side in sides:
            points = np.vstack([line[:1], middle + side * turned[:, :, 0], line[-1:]])
            yield wire, np.column_stack([np.interp(spots, np.r_[0, far, long.sum()], points[:, k]) for k in range(3)]), thick, np.minimum(spots, long.sum() - spots)


def crossings(robot: Robot, wires: list[Wire], count: int = 64, at=None) -> list[Crossing]:
    """For each two cables where they are deepest inside each other. Not close to their plugs, where they come together anyway.
    at: other poses than those of poses()."""
    from scipy.spatial import cKDTree

    items, found = {item.id: item for item in robot.items}, {}
    for pose in at or poses(count):
        laid = list(_laid(wires, items, pose))
        number = np.repeat(np.arange(len(laid)), [len(points) for _, points, *_ in laid])
        cable = np.array([wires.index(wire) for wire, *_ in laid])[number]
        thick = np.array([thick for _, _, thick, _ in laid])[number]
        points, free = np.vstack([points for _, points, *_ in laid]), np.concatenate([far for *_, far in laid]) > PLUG
        pairs = cKDTree(points).query_pairs(thick.max(), output_type="ndarray")
        a, b = pairs[(cable[pairs[:, 0]] != cable[pairs[:, 1]]) & free[pairs].all(1)].T
        deep = (thick[a] + thick[b]) / 2 - np.linalg.norm(points[a] - points[b], axis=1)
        for k in np.argsort(-deep):
            if deep[k] < EDGE:
                break
            two = tuple(sorted((wires[cable[a[k]]].id, wires[cable[b[k]]].id)))
            if two not in found or deep[k] > found[two].deep:
                found[two] = Crossing(two, float(deep[k]), points[a[k]], pose, float(min(thick[a[k]], thick[b[k]])))
    return sorted(found.values(), key=lambda one: -one.deep)


def fullness(robot: Robot, wires: list[Wire], along: str, count: int = 24, every: float = 6.0, wide: float = 11.0, step: float = 0.7) -> list[tuple]:
    """How much of the free room the wires take, in cuts across the cable `along`, the fullest first: share, mm2 of wire, mm2
    of room, place, pose. Room is what a wire could reach within `wide` mm of the cable, without going through a part."""
    from scipy import ndimage

    items, parts, told = {item.id: item for item in robot.items}, solids(robot), []
    grid = np.arange(-wide, wide + step / 2, step)
    across, up = np.meshgrid(grid, grid, indexing="ij")
    ball = fcl.Sphere(step / 2)
    for pose in poses(count):
        moved, laid = joints.pose(pose), list(_laid(wires, items, pose))
        way = next(points for wire, points, *_ in laid if wire.id == along)
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
        for spot in np.arange(20, far[-1] - 20, every):
            k = int(np.searchsorted(far, spot))
            ahead = (way[k + 1] - way[k - 1]) / np.linalg.norm(way[k + 1] - way[k - 1])
            x = np.cross(ahead, (0, 0, 1) if abs(ahead[2]) < 0.9 else (1, 0, 0))
            x /= np.linalg.norm(x)
            y, used, inside = np.cross(ahead, x), 0.0, np.hypot(across, up) < wide
            for _, points, thick, _ in laid:
                off = points - way[k]
                side = off @ ahead
                for n in np.flatnonzero(side[:-1] * side[1:] < 0):  # goes through the cut here
                    lean = abs((points[n + 1] - points[n]) @ ahead) / np.linalg.norm(points[n + 1] - points[n])
                    if np.linalg.norm(off[n]) < wide and lean > 0.3:  # one that only grazes the cut would count far too much
                        used += np.pi / 4 * thick**2 / lean
            free = inside.copy()
            for part in parts:
                turn, shift = moved[part.item.on]
                place = fcl.CollisionObject(part.tree, fcl.Transform(turn, shift))
                if not fcl.collide(fcl.CollisionObject(fcl.Sphere(wide), fcl.Transform(way[k])), place, fcl.CollisionRequest(), fcl.CollisionResult()):
                    continue
                for i, j in np.argwhere(free):
                    if fcl.collide(fcl.CollisionObject(ball, fcl.Transform(way[k] + across[i, j] * x + up[i, j] * y)), place, fcl.CollisionRequest(), fcl.CollisionResult()):
                        free[i, j] = False
            names, _ = ndimage.label(free)
            middle = names[np.hypot(across, up) < 1.5]
            room = (names == np.bincount(middle[middle > 0]).argmax()).sum() * step**2 if (middle > 0).any() else 0.0
            told.append((used / max(room, 1e-9), used, room, way[k].round(0).tolist(), pose))
    return sorted(told, key=lambda one: -one[0])


def main():
    from robot import robot

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", default="", help="part of a wire's id")
    parser.add_argument("--poses", type=int, default=64)
    parser.add_argument("--room", type=float, default=0.0, help="mm that must stay free round every wire")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    plan = robot()
    wires = [wire for wire in plan.wires if args.only in wire.id]
    found = hits(plan, wires, args.poses, args.room)
    for wire in wires:
        mine = sorted((hit for hit in found if hit.wire == wire.id), key=lambda hit: (not hit.through, -len(hit.poses)))
        for hit in mine:
            print(hit)
    through = [] if args.only else crossings(plan, wires, args.poses)
    for one in through:
        print(one)
    bad = {hit.wire for hit in found}
    print(f"{len(bad)} of {len(wires)} wires go into a part somewhere: {len(found)} pairs, {sum(hit.through for hit in found)} of them with the wire's middle. {len(poses(args.poses))} poses.")
    raise SystemExit(any(one.sure for one in (*found, *through)))


if __name__ == "__main__":
    main()
