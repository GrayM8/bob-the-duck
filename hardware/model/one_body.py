"""Finds the ways of many wires that all stay on one body, such as the trunk or the head. They are found one after the
other, and each goes round everything solid and round the wires before it. board_cables.py shows how to use it: a list of
Ways, a Room, and find_all().
"""

import copy
import sys
from dataclasses import dataclass, replace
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
    by: tuple = ()  # places it goes by. Where a tie holds it, or the way is long, say which way it runs too: ((x, y, z), (0, 0, 1)), and for a flat one its thin side
    long: float | None = None  # mm between its two ends' straight bits, or as short as it likes
    straight: float | None = None  # mm it runs straight out of its start, if more than usual
    out: tuple | None = None  # the way out of the start, if that is a place
    into: tuple | None = None  # out of the end, the same
    sides: tuple = (None, None)  # which way its thin side faces at both ends, where the sockets don't say so


def strands(line, thin, half) -> list[np.ndarray]:
    """A flat cable as lines side by side, at most 1 mm apart, so that nothing slips through between them. The first one is its middle."""
    line = np.array(line, float)
    if not half:
        return [line]
    across = np.cross(np.gradient(line, axis=0), np.array(thin))
    across *= half / np.linalg.norm(across, axis=1)[:, None]
    return [line, *(line + share * across for share in np.linspace(-1, 1, 2 * int(np.ceil(half)) + 1) if abs(share) > 0.01)]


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
        self.field.shut(low, high)

    def outside(self, points: np.ndarray) -> np.ndarray:
        """Those of the points that are not in this space."""
        cells = (points - self.field.low) / self.field.step
        return points[((cells < 0) | (cells > np.array(self.field.far.shape) - 1)).any(1)]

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
    """The way from one end to the other, in pieces from tie to tie."""
    pieces, rest = [], one
    for k, place in enumerate(one.by):
        if isinstance(place[0], tuple):
            (at, way), side = place[:2], place[2] if len(place) > 2 else None
            pieces.append(replace(rest, end=at, into=tuple(-x for x in way), by=rest.by[: k - len(one.by)], sides=(rest.sides[0], side)))
            rest = replace(one, start=at, out=way, by=one.by[k + 1 :], sides=(side, one.sides[1]), straight=None)
    lines, thins, bends, rooms, longs = zip(*_all_pieces(name, [*pieces, rest], room))
    print(f"{name}: tightest bend {min(bends):.1f} of {one.soft or 4 * one.d:.1f} mm, least room {min(rooms):.1f} mm, {sum(longs):.0f} mm long", flush=True)
    if len(gone := room.outside(np.vstack(lines))):
        print(f"{name}: WATCH OUT, it leaves the room at {gone[0].round()}, and what is out there counts as free. Make the room bigger", flush=True)
    return {"on": room.body, "points": [np.vstack(lines).round(3).tolist()]} | ({"thin": np.vstack(thins).round(3).tolist()} if one.half else {})


def _all_pieces(name: str, pieces: list[Way], room: Room) -> list[tuple]:
    return [_piece(name, piece, room) for piece in pieces]


def _fold(one: Way) -> tuple | None:
    """A flat cable that turns square to the side between two places is folded there. Drawn as a small round corner in its own plane."""
    if not one.half or isinstance(one.start, str) or isinstance(one.end, str) or None in one.sides:
        return None
    a, b, out, on, thin = (np.array(v, float) for v in (one.start, one.end, one.out, [-x for x in one.into], one.sides[0]))
    size = out @ (b - a)
    if abs(out @ on) > 0.01 or abs(thin @ np.array(one.sides[1], float)) < 0.99 or np.linalg.norm(a + size * (out + on) - b) > 0.01:
        return None
    turn = np.linspace(0, np.pi / 2, 7)[:, None]
    return a + size * (np.sin(turn) * out + (1 - np.cos(turn)) * on), np.tile(thin, (7, 1)), size, 9.0, size * np.pi / 2


def _corner(a, out, b, into, soft):
    """Straight on, one round corner, straight again: the plainest way, where the lines out of both ends meet. None if the bend would be too tight."""
    (along, back), *_ = np.linalg.lstsq(np.stack([out, -into], axis=1), b - a, rcond=None)
    meet, turn = a + along * out, np.arccos(np.clip(-out @ into, -1, 1))
    cut = soft * np.tan(turn / 2)  # from where they meet to where the bend begins
    if np.linalg.norm(meet - b - back * into) > 0.05 or not 0.1 < turn < 3 or min(along, back) < cut:
        return None
    side = (into @ out) * out - into
    angles = np.linspace(0, turn, max(4, round(soft * turn) + 1))[:, None]
    bend = meet - cut * out + soft * (np.sin(angles) * out + (1 - np.cos(angles)) * side / np.linalg.norm(side))
    straight = [np.linspace(*ends, max(2, round(np.linalg.norm(ends[1] - ends[0])) + 1)) for ends in ((a, bend[0]), (bend[-1], b))]
    line = np.vstack([straight[0], bend[1:-1], straight[1]])
    return line[np.r_[True, np.linalg.norm(np.diff(line, axis=0), axis=1) > 0.01]]


def _swing(a, out, b, into):
    """A smooth curve from a to b that leaves both the way it should."""
    t, reach = np.linspace(0, 1, 40)[:, None], 1.2 * np.linalg.norm(b - a)
    return (2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * reach * out + (3 * t**2 - 2 * t**3) * b - (t**3 - t**2) * reach * into


def _piece(name: str, one: Way, room: Room) -> tuple:
    """The best of a few tries, from much room to little: its points and thin sides, tightest bend, least room and length."""
    if fold := _fold(one):
        return fold
    from check import length
    from lead_wire import find, rod, spread, tightest, twist

    (start, out, first), (end, into, last) = _port(one.start, one.out, one.sides[0]), _port(one.end, one.into, one.sides[1])
    soft, best = 1.03 * (one.soft or 4 * one.d), (-np.inf,)
    straight = [max(2 * one.d, 3) if isinstance(at, str) else 1.5 for at in (one.start, one.end)]  # out of a socket as in check.way_points(), behind a tie less
    a, b = start + (one.straight or straight[0]) * out, end + straight[1] * into
    every = 1.0  # mm between its points
    piece, view = room.part([a, b, *one.by]), [(room.field, np.eye(3), np.zeros(3), 0.0)]
    least = one.d / 2 + AIR + 0.1
    if not one.by and (line := _corner(a, out, b, into, soft)) is not None and len(line) > 7:
        thin, free = twist(room.field, line, one.half, first if first is not None else _across(out), last if last is not None else _across(into)) if one.half else (None, float(room.field.at(line)[3:-3].min()))
        share = free / (one.d / 2 + AIR)
        best = 1 + min(share, 1), line, thin, tightest(line), free - one.d / 2, length(line) + sum(straight)
        if share > 0.93:
            return best[1:]
    for wide in (None, 4.5, 3.5, 2.7, 2.0, 1.5, 1.1, 0.8):
        if wide is None:  # first a simple swing from one end to the other
            guess = _swing(a, out, b, into)
            if one.by:
                continue
        elif wide < one.d / 2 + 0.2:
            break
        else:
            stops, path = [a + 3 * out, *map(np.array, one.by), b + 3 * into], []
            for here, there in zip(stops, stops[1:]):
                found = find([piece], here, there, wide)
                path = None if found is None or path is None else path + [point for _, point in found]
            if not path:
                continue
            guess = np.vstack([a, *path, b])
        guess = spread(guess, max(9, round((one.long or length(guess)) / every) + 1))
        far = np.arange(len(guess)) * every
        for most, firm in ((max(least, min(wide or 2.5, 2.5)), 1.25), (least, 1.25), (least, 1.7)):  # with room to spare, then only as much as it needs, then with more weight on the bend
            near = np.minimum(most, one.d / 2 + 0.1 + 0.03 * np.minimum(far, far[::-1]))  # at a plug or a tie it may lie close
            line, thin, here = guess if firm < 1.5 else line, None, np.arange(2, len(guess) - 2)
            for _ in range(4 if one.half else 1):
                line = rod(line, out, -into, one.long, near if thin is None else np.minimum(near, least), view, soft=firm * soft, rounds=((50, 60), (500, 300), (3000, 900)), flat=None if thin is None else (here, thin[here], one.half))
                if one.half:
                    thin, free = twist(room.field, line, one.half, first if first is not None else _across(out), last if last is not None else _across(into))
                    share = free / (one.d / 2 + AIR)
                else:
                    free = room.field.at(line)[3:-3]
                    share, free = float((free / np.minimum(near, one.d / 2 + AIR)[3:-3]).min()), float(free.min())  # it may lie close at a tie or a plug
            good = min(tightest(line) / soft, 1.02) + min(share, 1)
            if good > best[0]:
                best = good, line, thin, tightest(line), free - one.d / 2, length(line) + sum(straight)
            if share > 0.93 and tightest(line) > 1.01 * soft:
                return best[1:]
    if len(best) == 1:
        raise SystemExit(f"{name}: no way found from {start.round(1)} to {end.round(1)}")
    return best[1:]


def find_all(ways: dict[str, Way], file: Path, room: Room):
    """The ways named on the command line, or all, in the order of the list. Those that stay count as solid."""
    wanted = [name for name in ways if name in sys.argv[1:]] or list(ways)
    known = {name: one for name, one in read(file).items() if name in ways and name not in wanted}
    ends = [one.end for one in ways.values()]
    for name in [*known, *wanted]:
        if name not in known:
            known[name] = solve(name, ways[name], room)
            write({key: one for key, one in read(file).items() if key in ways} | {name: known[name]}, file)
        line = known[name]["points"][0]
        if ends.count(ways[name].end) > 1:
            line = line[:-9]  # two wires share this pin, so the other one has to get there too
        room.add(strands(line, known[name].get("thin"), ways[name].half), ways[name].d / 2)


def way(file: Path, wire: str) -> tuple:
    """A wire's way, for its `via`."""
    one = read(file).get(wire)
    if not one:
        return ()
    points = [tuple(point) for point in one["points"][0][1:-1]]
    return tuple((one["on"], point, tuple(side)) for point, side in zip(points, one["thin"][1:])) if "thin" in one else tuple((one["on"], point) for point in points)
