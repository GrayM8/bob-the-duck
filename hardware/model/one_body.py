"""Finds the ways of many wires that all stay on one body, such as the trunk or the head. They are found one after the
other, and each goes round everything solid and round the wires before it. board_cables.py shows how to use it: a list of
Ways, a Room, and find_all().
"""

import copy
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import hip_cables
from hip_cables import read, write

AIR = 0.25  # mm between two wires, and to anything solid
Z = (0, 0, 1)


@dataclass(frozen=True)
class Way:
    start: str | tuple  # a socket, or a place
    end: str | tuple
    d: float  # mm
    half: float = 0  # mm from its middle to its outer wires, for a flat one
    soft: float | None = None  # the tightest bend asked for, in mm. 4 times its thickness if left out
    by: tuple = ()  # places it goes by
    long: float | None = None  # mm between its two ends' straight bits, or as short as it likes
    out: tuple | None = None  # the way out of the start, if that is a place
    into: tuple | None = None  # out of the end, the same
    sides: tuple = (None, None)  # which way its thin side faces at both ends, where the sockets don't say so


def strands(line, thin, half) -> list[np.ndarray]:
    """A flat cable's middle and its outer wires."""
    line = np.array(line, float)
    if not half:
        return [line]
    across = np.cross(np.gradient(line, axis=0), np.array(thin))
    across *= half / np.linalg.norm(across, axis=1)[:, None]
    return [line, line + across, line - across]


class Room:
    """How far it is to anything solid, or to a wire that is already there, as one body sees it."""

    def __init__(self, body: str, low, high, moving: tuple[str, ...]):
        """low, high: the corners of the space that counts. moving: the bodies that move past it."""
        from lead_wire import Field

        still = Field(hip_cables.whole(), body, low, high, count=2, moving=())
        past = Field(hip_cables.whole(), body, low, high, count=48, moving=moving, skip={item.id for item in hip_cables.whole().items if item.on == body})
        self.body, self.field = body, still
        self.field.far = np.minimum(still.far, past.far - 1)  # parts that move get more room

    def add(self, lines: list, thick: float):
        """Another wire is there now. thick: mm from the lines' middle to their outside."""
        from scipy import ndimage

        from check import length
        from lead_wire import spread

        spots = np.vstack([spread(np.array(line, float), int(length(line) / 0.4) + 2) for line in lines])
        reach = 9.0  # mm: farther off, it doesn't matter
        cells = np.round((spots - self.field.low) / self.field.step).astype(int)
        far = int(reach / self.field.step)
        a, b = np.maximum(cells.min(0) - far, 0), np.minimum(cells.max(0) + far + 1, self.field.far.shape)
        if (a >= b).any():
            return
        free = np.ones(b - a, bool)
        inside = cells[((cells >= a) & (cells < b)).all(1)] - a
        free[tuple(inside.T)] = False
        here = tuple(map(slice, a, b))
        near = ndimage.distance_transform_edt(free) * self.field.step - thick
        self.field.far[here] = np.minimum(self.field.far[here], near.astype(np.float32))
        self.field.__dict__.pop("slopes", None)

    def add_loop(self, one: dict, thick: float):
        """A loose loop at a joint, as one of the .json files tells it, in every one of its shapes."""
        import joints
        from check import between

        for angles, shape in zip(np.stack(np.meshgrid(*one["angles"], indexing="ij"), -1).reshape(-1, len(one["joints"])), one["points"]):
            moved = joints.pose(dict(zip(one["joints"], angles.tolist())))
            turn, shift = between(moved[self.body], moved[one["on"]])
            self.add([np.array(shape) @ turn.T + shift], thick)

    def fill(self, low, high):
        """Nothing may run through this box."""
        a, b = (np.round((np.array(corner) - self.field.low) / self.field.step).astype(int) for corner in (low, high))
        self.field.far[tuple(map(slice, a, b))] = 0
        self.field.__dict__.pop("slopes", None)

    def part(self, points, wide: float = 22, every: int = 2):
        """A smaller and coarser piece of it round these points, to look for a way in."""
        points, piece = np.array(points), copy.copy(self.field)
        a = np.maximum(((points.min(0) - wide - piece.low) / piece.step).astype(int), 0)
        b = np.minimum(((points.max(0) + wide - piece.low) / piece.step).astype(int) + 1, piece.far.shape)
        piece.far = self.field.far[tuple(slice(i, j, every) for i, j in zip(a, b))]
        piece.low, piece.step = piece.low + a * piece.step, piece.step * every
        piece.__dict__.pop("slopes", None)
        return piece


def _port(at, way, side):
    from core import turned

    if way is not None:
        return np.array(at, float), np.array(way, float), side
    item, _, name = at.partition(".")
    item = next(one for one in hip_cables.whole().items if one.id == item)
    port, turn = next(one for one in item.part.ports if one.name == name), turned(item.turn)
    return turn @ port.at + item.at, turn @ port.out, turn @ np.cross(port.out, port.row) if port.row else side


def _across(way):
    """Any way across this one: where nothing says how a flat cable begins."""
    side = np.cross(way, Z if abs(way[2]) < 0.9 else (1, 0, 0))
    return side / np.linalg.norm(side)


def solve(name: str, one: Way, room: Room) -> dict:
    """The best of a few tries, from much room to little."""
    from check import length
    from lead_wire import find, rod, spread, tightest, twist

    (start, out, first), (end, into, last) = _port(one.start, one.out, one.sides[0]), _port(one.end, one.into, one.sides[1])
    straight, soft, best = max(2 * one.d, 3), one.soft or 4 * one.d, (None, None, -np.inf)  # as in check.way_points()
    a, b = start + straight * out, end + straight * into
    every = 2.0 if soft > 5.2 else 1.0  # mm between its points
    piece, view = room.part([a, b, *one.by]), [(room.field, np.eye(3), np.zeros(3), 0.0)]
    for wide in (4.5, 3.5, 2.7, 2.0, 1.5, 1.1, 0.8):
        if wide < one.d / 2 + 0.2:
            break
        stops, path = [a + 3 * out, *map(np.array, one.by), b + 3 * into], []
        for here, there in zip(stops, stops[1:]):
            found = find([piece], here, there, wide)
            path = None if found is None or path is None else path + [point for _, point in found]
        if not path:
            continue
        line = np.vstack([a, *path, b])
        line = spread(line, max(9, round((one.long or length(line)) / every) + 1))
        far = np.arange(len(line)) * every
        near = np.minimum(max(one.d / 2 + AIR + 0.25, min(wide, 2.5)), one.d / 2 + 0.1 + 0.35 * np.minimum(far, far[::-1]))
        thin, here = None, np.arange(2, len(line) - 2)
        for _ in range(4 if one.half else 1):
            line = rod(line, out, -into, one.long, near if thin is None else np.minimum(near, one.d / 2 + AIR + 0.35), view, soft=1.05 * soft, flat=None if thin is None else (here, thin[here], one.half))
            if one.half:
                thin, free = twist(room.field, line, one.half, first if first is not None else _across(out), last if last is not None else _across(into))
            else:
                free = float(room.field.at(line[3:-3]).min())
        good = min(tightest(line) / soft, 1) + min(free / (one.d / 2 + AIR), 1)
        if good > best[2]:
            best = line, thin, good
            told = f"{name}: tightest bend {tightest(line):.1f} of {soft:.1f} mm, least room {free - one.d / 2:.1f} mm, {length(line) + 2 * straight:.0f} mm long"
        if good > 1.99:
            break
    if best[0] is None:
        raise SystemExit(f"{name}: no way found")
    print(told, flush=True)
    return {"on": room.body, "points": [best[0].round(2).tolist()]} | ({"thin": best[1].round(3).tolist()} if one.half else {})


def find_all(ways: dict[str, Way], file: Path, room: Room):
    """The ways named on the command line, or all, in the order of the list. Those that stay count as solid."""
    wanted = [name for name in ways if name in sys.argv[1:]] or list(ways)
    known = {name: one for name, one in read(file).items() if name in ways and name not in wanted}
    for name in [*known, *wanted]:
        if name not in known:
            known[name] = solve(name, ways[name], room)
            write({key: one for key, one in read(file).items() if key in ways} | {name: known[name]}, file)
        room.add(strands(known[name]["points"][0], known[name].get("thin"), ways[name].half), ways[name].d / 2)


def way(file: Path, wire: str) -> tuple:
    """A wire's way, for its `via`."""
    one = read(file).get(wire)
    if not one:
        return ()
    points = [tuple(point) for point in one["points"][0][1:-1]]
    return tuple((one["on"], point, tuple(side)) for point, side in zip(points, one["thin"][1:])) if "thin" in one else tuple((one["on"], point) for point in points)
