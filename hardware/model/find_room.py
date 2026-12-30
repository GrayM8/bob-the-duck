"""Finds where something fits inside the robot, and how much space it has there.

    uv run find_room.py raspberry_pi_5 --in head --without computer regulator
    uv run find_room.py 66x31x10 --in head --without computer
    uv run find_room.py lipo_3s_pack --in trunk --without battery --behind -20
    uv run find_room.py 31x21x13 --in head --plugs     # keeps the room free that plugs, cables and lenses need

Give a part from parts/ or a size in mm. It tries the box around it in all six straight ways and
prints the roomiest place for each: the space on every side and where the middle of the box goes,
in robot coordinates. Parts of the neighboring links count wherever their joints can take them.
Good to 1 mm, so put the part in robot.py afterwards and let check.py have the last word.
"""

import argparse
import importlib
import inspect
import re
from itertools import permutations
from math import ceil
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_fill_holes

import check
import joints
import shapes
from core import Part
from robot import robot

GRID = 1.0  # mm
MOST = 25  # mm of space all round is as good as it needs to get


def parts_by_id() -> dict[str, Part]:
    """Every part that a function in parts/ makes without being told anything more."""
    found = {}
    for file in sorted((Path(__file__).parent / "parts").glob("*.py")):
        if file.name.startswith("test_"):
            continue
        for thing in list(vars(importlib.import_module(f"parts.{file.stem}")).values()):
            if callable(thing) and getattr(thing, "__module__", "") == f"parts.{file.stem}":
                needs = inspect.signature(thing).parameters.values()
                if thing.__name__.startswith("_") or any(p.default is p.empty for p in needs):
                    continue
                thing = thing()
            if isinstance(thing, Part):
                found[thing.id] = thing
    return found


def dots(points: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Points all over the surface, close enough together to leave no hole in the grid."""
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    longest = np.max([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1), np.linalg.norm(c - b, axis=1)], 0)
    steps = np.ceil(longest / (0.6 * GRID)).astype(int) + 1
    found = []
    for count in np.unique(steps):
        some = steps == count
        u, v = np.meshgrid(np.arange(count + 1) / count, np.arange(count + 1) / count)
        inside = u + v <= 1 + 1e-9
        u, v = u[inside][None, :, None], v[inside][None, :, None]
        spread = a[some][:, None] + u * (b - a)[some][:, None] + v * (c - a)[some][:, None]
        found.append(np.unique(np.round(spread.reshape(-1, 3) / GRID).astype(int), axis=0))
    return np.unique(np.vstack(found), axis=0)


def inside(corners: np.ndarray, sides: np.ndarray, shape) -> np.ndarray:
    """Which points of a grid of this shape are in a closed shape: those with an odd number of its sides below them."""
    flips = np.zeros((shape[0], shape[1], shape[2] + 1), bool)
    for a, b, c in corners[sides] + (0.00013, 0.00021, 0):  # so that no edge lies exactly on a grid line
        low, high = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
        x, y = np.meshgrid(*(np.arange(max(0, ceil(low[i])), min(shape[i], ceil(high[i]))) for i in (0, 1)), indexing="ij")
        (e, f, _), (g, h, _) = b - a, c - a
        area = e * h - f * g
        if not x.size or abs(area) < 1e-12:
            continue
        u, v = ((x - a[0]) * h - (y - a[1]) * g) / area, ((y - a[1]) * e - (x - a[0]) * f) / area
        hit = (u >= 0) & (v >= 0) & (u + v < 1)
        z = np.ceil(a[2] + u * (b - a)[2] + v * (c - a)[2]).clip(0, shape[2]).astype(int)
        flips[x[hit], y[hit], z[hit]] ^= True
    return np.logical_xor.accumulate(flips, axis=2)[:, :, :-1]


class Space:
    """What is taken on one link, on a grid. Index [i, j, k] is the place low + (i, j, k) mm."""

    def __init__(self, own: list[np.ndarray], moving=(), rooms=()):
        """Grid points on the surface of each of the link's own parts, points of what moves past it, and meshes of rooms to keep free."""
        every = np.vstack(own)
        self.low = every.min(0) - 1
        self.taken = np.zeros(every.max(0) + 2 - self.low, bool)
        for part in own:
            alone = np.zeros_like(self.taken)
            alone[tuple((part - self.low).T)] = True
            self.taken |= binary_fill_holes(alone)  # the inside of a solid part is taken too
        for points in moving:
            spots = np.round(points / GRID).astype(int) - self.low
            spots = spots[((spots >= 0) & (spots < self.taken.shape)).all(1)]
            self.taken[tuple(spots.T)] = True
        for corners, sides in rooms:
            self.taken |= inside(corners / GRID - self.low, sides, self.taken.shape)
        # Sums from the corner, so counting what is in a box takes eight lookups.
        self.sums = np.pad(self.taken.astype(np.int32).cumsum(0).cumsum(1).cumsum(2), ((1, 0),) * 3)

    def places(self, size) -> np.ndarray:
        """The middles of all empty boxes of this size with walls around them on at least five sides."""
        a, b, c = np.ceil(np.array(size) / GRID).astype(int)
        if (np.array([a, b, c]) >= self.taken.shape).any():
            return np.empty((0, 3))
        s = self.sums
        s = s[a:] - s[:-a]
        s = s[:, b:] - s[:, :-b]
        s = s[:, :, c:] - s[:, :, :-c]
        middles = np.argwhere(s == 0) + np.array([a, b, c]) / 2 - 0.5
        i, j, k = np.round(middles).astype(int).T
        walls = np.zeros(len(middles), int)
        for axis, (x, y) in enumerate(((j, k), (i, k), (i, j))):
            along = np.moveaxis(self.taken, axis, 0)
            before = np.logical_or.accumulate(along)
            after = np.logical_or.accumulate(along[::-1])[::-1]
            at = (i, j, k)[axis]
            walls += before[at, x, y].astype(int) + after[at, x, y]
        return (middles[walls >= 5] + self.low) * GRID


def space_on(link: str, without: set[str], plugs: bool = False) -> Space:
    own, beside, rooms = [], {}, []
    for item in robot().items:
        if item.id in without or item.part.kind == "wire":
            continue
        built = shapes.build(item.part)
        if item.on == link:
            own.append(np.vstack([dots(shapes.put(item, body.corners), body.sides) for body in built.bodies]))
            rooms += [(shapes.put(item, room.corners), room.sides) for room in built.rooms if plugs]
        elif len(check.chain(link, item.on)) <= 2:
            beside.setdefault(item.on, []).extend(dots(shapes.put(item, body.corners), body.sides) for body in built.bodies)

    def sweep():
        for other, parts in beside.items():
            points = np.unique(np.vstack(parts), axis=0) * GRID
            for pose in check.poses(check.chain(link, other)):
                moved = joints.pose(pose, (link, other))
                turn, shift = check.between(moved[link], moved[other])
                yield points @ turn.T + shift

    return Space(own, sweep(), rooms)


def roomiest(space: Space, size, keep=lambda places: places) -> tuple[int, np.ndarray] | None:
    """The most space this box can have on every side, in mm, and the places that give it."""
    best = None
    for room in range(MOST + 1):
        places = keep(space.places(np.array(size) + 2 * room))
        if not len(places):
            break
        best = room, places
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", help="a part's id, or a size like 66x31x10")
    parser.add_argument("--in", dest="link", default="head", choices=[body["id"] for body in joints.bodies()], metavar="LINK", help="head (if left out), trunk, left_shin...")
    parser.add_argument("--without", nargs="+", default=[], metavar="ITEM", help="ids of parts in robot.py to take out first")
    parser.add_argument("--behind", type=float, metavar="X", help="only places with their middle behind this x")
    parser.add_argument("--ahead", type=float, metavar="X", help="only places with their middle ahead of this x")
    parser.add_argument("--plugs", action="store_true", help="keep the room free that plugs, cables and lenses need")
    args = parser.parse_args()

    if re.fullmatch(r"[\d.]+x[\d.]+x[\d.]+", args.what):
        size = np.array([float(side) for side in args.what.split("x")])
    else:
        parts = parts_by_id()
        if args.what not in parts:
            parser.error(f"no part called {args.what}. There are: {', '.join(sorted(parts))}")
        corners = shapes.build(parts[args.what]).corners
        size = corners.max(0) - corners.min(0)
        print(f"{parts[args.what].name}: {' x '.join(f'{side:.1f}' for side in size)} mm, plugs and cables not counted")
    if unknown := set(args.without) - {item.id for item in robot().items}:
        parser.error(f"not in robot.py: {', '.join(unknown)}")

    def keep(places):
        places = places if args.behind is None else places[places[:, 0] < args.behind]
        return places if args.ahead is None else places[places[:, 0] > args.ahead]

    space = space_on(args.link, set(args.without), args.plugs)
    ways = {tuple(np.round(way, 1)): way for way in permutations(size)}
    found = [(way, roomiest(space, way, keep)) for way in ways.values()]
    print("front to back x side to side x up and down: mm of space on every side, and where the middle goes")
    for way, best in sorted(found, key=lambda entry: -1 if entry[1] is None else -entry[1][0] - 2):
        name = " x ".join(f"{side:5.1f}" for side in way)
        if best is None:
            print(f"  {name}: doesn't fit")
            continue
        room, places = best
        middle = places[np.argmin(np.linalg.norm(places - places.mean(0), axis=1))]
        spread = " to ".join(str(tuple(end.round().astype(int).tolist())) for end in (places.min(0), places.max(0)))
        print(f"  {name}: {room:2} mm at {tuple(middle.round().astype(int).tolist())}" + (f", or elsewhere from {spread}" if len(places) > 1 else ""))


if __name__ == "__main__":
    main()
