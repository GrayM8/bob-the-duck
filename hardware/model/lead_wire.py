"""Finds a real way for a wire past everything solid: tools for whoever leads the wires. board_cables.py, hip_cables.py and neck_cables.py use them.

A Field says how far each place is from the nearest solid, as one moving body sees it. Whatever moves past that body
counts wherever it gets to. find() gives the shortest way that keeps some room, and rod() bends a strand of a given
length between two held ends as little as it can, without touching anything. wire_check.py has the last word: it takes
the wire's true shape and every part's.
"""

from functools import cached_property

import numpy as np
from scipy import ndimage
from scipy.optimize import minimize
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

import check
import joints
import shapes
import wire_check
from core import Robot


# ---------------------------------------------------------------- where there is room
def _dots(points: np.ndarray, faces: np.ndarray, step: float) -> np.ndarray:
    """Points all over a surface, close enough together to leave no hole in a grid of this step."""
    a, b, c = (points[faces[:, k]] for k in range(3))
    long = np.max([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1), np.linalg.norm(c - b, axis=1)], 0)
    rows, found, fine = np.ceil(long / (0.8 * step)).astype(int) + 1, [], step / 3
    for n in np.unique(rows):
        some = np.flatnonzero(rows == n)
        u, v = np.meshgrid(np.arange(n + 1) / n, np.arange(n + 1) / n)
        inside = u + v <= 1 + 1e-9
        u, v = u[inside][None, :, None], v[inside][None, :, None]
        for part in np.array_split(some, max(1, len(some) * u.size // 2_000_000)):
            spots = a[part][:, None] + u * (b - a)[part][:, None] + v * (c - a)[part][:, None]
            found.append(np.unique(np.round(spots.reshape(-1, 3) / fine).astype(np.int32), axis=0))
    return np.unique(np.vstack(found), axis=0) * fine


class Field:
    """How far it is to the nearest solid, in mm, on a grid from low to high in the robot's frame."""

    def __init__(self, robot: Robot, body: str, low, high, skip=(), step: float = 0.5, count: int = 24, moving=None, poses=None, rooms=()):
        """body: whose view it is. skip: parts to leave out. count: of random poses. moving: which other bodies count, wherever they get to. All of them if left out.
        poses: these instead of random ones. rooms: parts whose rooms for plugs count as solid too."""
        self.low, self.step = np.array(low, float), step
        self.high = np.array(high, float)
        taken = np.zeros(np.ceil((self.high - self.low) / step).astype(int) + 1, bool)
        named = {name: [joint["name"] for joint in check.chain(body, name)] for name in {item.on for item in robot.items}}
        moves = {name: self._moves(body, name, joints_between, poses or wire_check.poses(count)) for name, joints_between in named.items()}
        for item in robot.items:
            if item.id in skip or item.part.kind == "wire" or (named[item.on] and moving is not None and item.on not in moving):
                continue
            for mesh in [*shapes.build(item.part).bodies, *(check.kept(item) if item.id in rooms else ())]:
                corners = shapes.put(item, mesh.corners)
                box = np.array([[(corners.min(0), corners.max(0))[i >> k & 1][k] for k in range(3)] for i in range(8)])
                near = [(turn, shift) for turn, shift in moves[item.on] if self._inside(box @ turn.T + shift)]
                if not near:
                    continue
                spots = _dots(corners, mesh.sides, step)
                if not named[item.on]:
                    self._fill(taken, spots)
                for turn, shift in near:
                    self._mark(taken, spots @ turn.T + shift)
        self.far = (ndimage.distance_transform_edt(~taken) * step - 0.5 * step).astype(np.float32)

    @staticmethod
    def _moves(body, name, between, poses):
        """Every way that other body gets to stand, as this one sees it."""
        seen = {}
        for pose in poses if between else ({},):
            angles = tuple(pose.get(joint, 0.0) for joint in between)
            if angles not in seen:
                moved = joints.pose(pose, (body, name))
                seen[angles] = check.between(moved[body], moved[name])
        return list(seen.values())

    def _inside(self, points) -> bool:
        return bool((points.max(0) > self.low).all() and (points.min(0) < self.high).all())

    def _mark(self, taken, points):
        cells = np.round((points - self.low) / self.step).astype(np.int32)
        cells = cells[((cells >= 0) & (cells < taken.shape)).all(1)]
        taken[tuple(cells.T)] = True

    def _fill(self, taken, points):
        """The inside of a solid part is taken too."""
        cells = np.round((points - self.low) / self.step).astype(np.int32)
        first, last = cells.min(0), cells.max(0)
        alone = np.zeros(last - first + 1, bool)
        alone[tuple((cells - first).T)] = True
        alone = ndimage.binary_fill_holes(alone)
        start, stop = np.maximum(first, 0), np.minimum(last + 1, taken.shape)
        taken[tuple(map(slice, start, stop))] |= alone[tuple(map(slice, start - first, stop - first))]

    def shut(self, low, high):
        """Counts this box as solid."""
        lines = [first + self.step * np.arange(count) for first, count in zip(self.low, self.far.shape)]
        x, y, z = (np.maximum(np.maximum(a - line, line - b), 0).astype(np.float32) ** 2 for a, line, b in zip(low, lines, high))
        self.far = np.minimum(self.far, np.sqrt(x[:, None, None] + y[None, :, None] + z[None, None, :]))
        self.__dict__.pop("slopes", None)

    @cached_property
    def slopes(self) -> list[np.ndarray]:
        return [slope.astype(np.float32) for slope in np.gradient(self.far, self.step)]

    def at(self, points: np.ndarray) -> np.ndarray:
        """Distances there. Outside the grid counts as free."""
        return ndimage.map_coordinates(self.far, ((points - self.low) / self.step).T, order=1, mode="constant", cval=99)

    def slope(self, points: np.ndarray) -> np.ndarray:
        cells = ((points - self.low) / self.step).T
        return np.column_stack([ndimage.map_coordinates(slope, cells, order=1, mode="constant", cval=0) for slope in self.slopes])


# ---------------------------------------------------------------- the shortest way
def find(fields: list[Field], start, end, room: float, shy: float = 6.0) -> list[tuple[int, np.ndarray]] | None:
    """The shortest way from start to end that stays `room` mm off everything, and likes to stay farther off.

    fields: the same box as seen by each body the wire passes, in order. The wire changes over from one to the next at
    a place where both have room. Gives the points with the number of the field each belongs to."""
    size, step, low = fields[0].far.shape, fields[0].step, fields[0].low
    count = int(np.prod(size))
    number = np.arange(count).reshape(size)

    def nearest(field, point):
        cells = np.argwhere(field.far > room)
        return number[tuple(cells[np.linalg.norm(cells * step + low - point, axis=1).argmin()])]

    befores, long = [], np.full(count, np.inf)
    long[nearest(fields[0], np.array(start, float))] = 1e-3
    for field in fields:
        free, rows, columns, cost = field.far > room, [], [], []
        for way in np.argwhere(np.ones((3, 3, 3))) - 1:
            if tuple(way) <= (0, 0, 0):
                continue
            here = tuple(slice(max(0, -d), n - max(0, d)) for d, n in zip(way, size))
            there = tuple(slice(max(0, d), n + min(0, d)) for d, n in zip(way, size))
            good = free[here] & free[there]
            rows.append(number[here][good])
            columns.append(number[there][good])
            cost.append(np.linalg.norm(way) * step * (1 + shy / np.minimum(field.far[here][good], field.far[there][good]) ** 2))
        rows, columns, cost = map(np.concatenate, (rows, columns, cost))
        begins = np.flatnonzero(np.isfinite(long) & free.ravel())  # one more node leads to wherever the last body's part can end
        if not len(begins):
            return None
        rows, columns = np.r_[rows, columns, np.full(len(begins), count)], np.r_[columns, rows, begins]
        graph = coo_matrix((np.r_[cost, cost, long[begins]], (rows, columns)), (count + 1,) * 2).tocsr()
        long, before = dijkstra(graph, indices=count, return_predecessors=True)
        long = long[:count]
        befores.append(before)
    spot = nearest(fields[-1], np.array(end, float))
    if not np.isfinite(long[spot]):
        return None
    path = []
    for layer in range(len(fields) - 1, -1, -1):
        while spot != count:
            path.append((layer, np.array(np.unravel_index(spot, size)) * step + low))
            last, spot = spot, befores[layer][spot]
        spot = last
    return path[::-1]


# ---------------------------------------------------------------- a strand that is free between its ends
def spread(points: np.ndarray, count: int) -> np.ndarray:
    """The same line with evenly spaced points."""
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return np.column_stack([np.interp(np.linspace(0, far[-1], count), far, column) for column in points.T])


def rod(guess: np.ndarray, first, last, long: float | None, room, views, soft: float = 0.0, others=(), flat=None, upright=None, formed=0.0, rounds=((50, 20), (500, 100), (3000, 300))) -> np.ndarray:
    """The least bent strand near the guess. first, last: its headings at both ends. long: its length in mm, or None for as short as it likes.

    soft: the smallest bending radius it should have, in mm. room: how far its middle stays off everything solid, for all of it or for each point. views: (field, turn, shift,
    more) for each body whose solids count: a point p of the strand is at turn @ p + shift there, and keeps so much more
    room. others: wires it lies beside, as
    (points close together, how far apart the two middles stay). flat: where it is a flat cable that lies flat, as (which
    points, the way its thin side faces, mm from its middle to its outer wires): those wires keep the room too. That way
    is one for all points, one for each, or a function that tells it for a whole strand.
    upright: the same where it stands on edge, as (which points, mm from its middle to its outer wires, a function that says
    for places how high it stands there, how that rises along x and y, and how far out of bounds they are along x and y).
    formed: how it is bent when nothing pulls at it, as the change of its heading per mm at every point between the ends."""
    p, n = guess.copy(), len(guess)
    piece = (long or check.length(guess)) / (n - 1)
    first, last = (np.array(way, float) / np.linalg.norm(way) for way in (first, last))
    p[1], p[-2] = p[0] + piece * first, p[-1] - piece * last
    free = np.arange(2, n - 2)

    def cost(x, hold, push):
        p[free] = x.reshape(-1, 3)
        slope = np.zeros_like(p)
        bent = ((p[:-2] - 2 * p[1:-1] + p[2:]) / piece**2 - formed) * 9
        total = 20 * (bent**2).sum()
        pull = 40 * bent / piece**2 * 9
        slope[:-2] += pull
        slope[1:-1] -= 2 * pull
        slope[2:] += pull
        if soft:
            kink = (p[:-2] - 2 * p[1:-1] + p[2:]) / piece**2
            sharp = np.maximum(np.linalg.norm(kink, axis=1), 1e-9)
            lack = np.maximum(sharp * soft - 1, 0)  # a tenth over the limit counts like a tenth of a mm too close
            total += push * 100 * (lack**2).sum()
            pull = (200 * push * lack * soft / sharp / piece**2)[:, None] * kink
            slope[:-2] += pull
            slope[1:-1] -= 2 * pull
            slope[2:] += pull
        step = np.diff(p, axis=0)
        size = np.maximum(np.linalg.norm(step, axis=1), 1e-9)
        off = size - piece
        if long is None:  # only keeps the points evenly apart, and pulls a little
            off = size - size.mean()
            tight = 3240 / piece / max(1.5 * soft, 8) ** 2  # so that the pull alone bends it no more than that
            total += tight * size.sum()
            slope[1:] += tight * step / size[:, None]
            slope[:-1] -= tight * step / size[:, None]
        total += hold * (off**2).sum()
        pull = (2 * hold * off / size)[:, None] * step
        slope[1:] += pull
        slope[:-1] -= pull
        for field, turn, shift, more in views:
            there = p @ turn.T + shift
            lack = np.maximum(room + more - field.at(there), 0)
            total += push * (lack**2).sum()
            slope -= (2 * push * lack)[:, None] * (field.slope(there) @ turn)
            for side in (-1, 1) if flat else ():
                here, _, half = flat
                across = np.cross(p[here + 1] - p[here - 1], thin) / (2 * piece) * side * half
                there = (p[here] + across) @ turn.T + shift
                lack = np.maximum((room if np.isscalar(room) else room[here]) + more - field.at(there), 0)
                total += push * (lack**2).sum()
                pull = -(2 * push * lack)[:, None] * (field.slope(there) @ turn)
                slope[here] += pull
                pull = np.cross(thin, pull) * side * half / (2 * piece)
                slope[here + 1] += pull
                slope[here - 1] -= pull
            for side in (-1, 1) if upright else ():
                here, half, _ = upright
                there = (p[here] + [0, 0, side * half]) @ turn.T + shift
                lack = np.maximum((room if np.isscalar(room) else room[here]) + more - field.at(there), 0)
                total += push * (lack**2).sum()
                slope[here] -= (2 * push * lack)[:, None] * (field.slope(there) @ turn)
        if upright:
            here, _, lies = upright
            high, rises, outside = lies(p[here])
            total += push * (outside**2).sum()
            slope[here, :2] += 2 * push * outside
            off = p[here, 2] - high
            total += push * (off**2).sum()
            slope[here, 2] += 2 * push * off
            slope[here, :2] -= (2 * push * off)[:, None] * rises
        firm = max(push, 2000)  # from the start, or it slips through to the other side
        for line, gap in others:
            for part in (0, 1 / 3, 2 / 3):  # between the points too, or two wires could cross there
                away = ((1 - part) * p[:-1] + part * p[1:])[:, None] - line[None]
                size = np.linalg.norm(away, axis=2)
                nearest, every = size.argmin(1), np.arange(n - 1)
                lack = np.maximum(gap - size[every, nearest], 0)
                total += firm * (lack**2).sum() / 3
                pull = (2 / 3 * firm * lack / np.maximum(size[every, nearest], 1e-6))[:, None] * away[every, nearest]
                slope[:-1] -= (1 - part) * pull
                slope[1:] -= part * pull
        return total, slope[free].ravel()

    for hold, push in rounds:
        thin = flat and (flat[1](p)[flat[0]] if callable(flat[1]) else flat[1])
        p[free] = minimize(cost, p[free].ravel(), args=(hold, push), jac=True, method="L-BFGS-B", options={"maxiter": 1500, "maxfun": 3000}).x.reshape(-1, 3)
    return p


def tightest(points: np.ndarray) -> float:
    """The smallest bending radius along the strand."""
    step = np.diff(points, axis=0)
    size = np.linalg.norm(step, axis=1)
    turn = np.arccos(np.clip((step[:-1] * step[1:]).sum(1) / size[:-1] / size[1:], -1, 1))
    return float(((size[:-1] + size[1:]) / 2 / np.maximum(turn, 1e-9)).min())


def twist(field: Field, line: np.ndarray, half: float, first, last, most: float = 9.0) -> tuple[np.ndarray, float]:
    """How a flat cable best turns about its own way: which way its thin side faces at each point, and the least room its
    outer wires then have. half: mm from its middle to those. first, last: how it faces at both ends. most: degrees per mm it may twist."""
    turns = 72
    along = np.gradient(line, axis=0)
    along /= np.linalg.norm(along, axis=1)[:, None]
    up = [np.array(first, float)]
    for way in along:  # a frame that goes along without turning about the way
        side = up[-1] - way * (up[-1] @ way)
        up.append(side / np.linalg.norm(side))
    up = np.array(up[1:])
    across = np.cross(up, along)
    angles = np.arange(turns) * np.pi / turns  # both faces are the same, so half a turn is all there is
    thin = np.cos(angles)[None, :, None] * up[:, None] + np.sin(angles)[None, :, None] * across[:, None]
    out = np.cross(along[:, None], thin) * half
    free = np.min([field.at((line[:, None] + side * out).reshape(-1, 3)).reshape(len(line), turns) for side in (-1, 1)], axis=0)
    wrong = 20 * np.maximum(1.5 - free, 0) ** 2
    for n, way in ((0, first), (1, first), (-2, last), (-1, last)):
        wrong[n] = 1e3 * (1 - (thin[n] @ np.array(way, float)) ** 2)
    size = np.linalg.norm(np.diff(line, axis=0), axis=1)
    step = np.abs(angles[:, None] - angles[None])
    step = np.degrees(np.minimum(step, np.pi - step))
    total, back = wrong[0], []
    for n in range(1, len(line)):
        rate = step / size[n - 1]
        every = total[None] + (rate / most) ** 2 * size[n - 1] * 0.3 + 1e3 * np.maximum(rate / most - 1, 0) ** 2
        back.append(every.argmin(1))
        total = every.min(1) + wrong[n]
    best = [int(total.argmin())]
    for came in reversed(back):
        best.append(int(came[best[-1]]))
    best = best[::-1]
    every = np.arange(len(line))
    return thin[every, best], float(free[every, best][3:-3].min())


# ---------------------------------------------------------------- all of it, for a wire that stays on one body
def lead(field: Field, start, out, end, into, d: float, others=(), rooms=(3.0, 2.5, 2.0, 1.6, 1.3, 1.0), every: float = 3.0, wide: float | None = None) -> tuple[np.ndarray, float]:
    """A soft way from port to port, and how much room its middle has. out, into: the ways out of both ports. d: how thick, wide: how wide if it is flat."""
    straight = max(2 * d, 3)
    start, end = (np.array(at, float) + straight * np.array(way, float) for at, way in ((start, out), (end, into)))
    best = np.empty((0, 3)), -np.inf, -np.inf
    for room in rooms:
        found = find([field], start + 3 * np.array(out, float), end + 3 * np.array(into, float), room)
        if found is None:
            continue
        line = np.vstack([start, *(point for _, point in found), end])
        line = spread(line, max(8, round(check.length(line) / every) + 1))
        far = np.arange(len(line)) * every
        near_a_plug = 0.6 * d + 0.4 * np.minimum(far, far[::-1])  # between the pins of a plug there is less room
        line = rod(line, out, -np.array(into, float), None, np.minimum(room, near_a_plug), [(field, np.eye(3), np.zeros(3), 0.0)], soft=4.3 * d, others=others)
        bends, free = tightest(line), float(field.at(line[4:-4]).min()) if len(line) > 10 else room
        good = min(bends / (4 * d), 1) + min(free / (0.5 * (wide or d) + 0.3), 1)
        if good > best[2]:
            best = line, free, good
        if good == 2:
            break
    return best[:2]


def flat_lead(field: Field, start, out, end, into, guess, long: float, half: float, sides, others=(), room: float = 1.25, every: float = 2.0, soft: float = 6.6) -> tuple[np.ndarray, np.ndarray, float]:
    """The same for a flat cable in a tight place, with a length and a guess to begin with. Its way and how it twists are found in turns.

    half: mm from its middle to its outer wires. sides: how its thin side faces at both ends. Gives the points, how the thin
    side faces at each, and the outer wires' least room."""
    out, into = np.array(out, float), np.array(into, float)
    line = np.vstack([start + 3 * out, *guess, end + 3 * into])
    line = spread(line, round(long / every) + 1)
    far = np.arange(len(line)) * every
    room, here, thin = np.minimum(room, 0.9 + 0.4 * np.minimum(far, far[::-1])), np.arange(2, len(line) - 2), None
    for _ in range(4):
        flat = None if thin is None else (here, thin[here], half)
        line = rod(line, out, -into, long, room, [(field, np.eye(3), np.zeros(3), 0.0)], soft=soft, others=others, flat=flat)
        thin, free = twist(field, line, half, *sides)
    return line, thin, free


# ---------------------------------------------------------------- a loose bit across one or two joints
def loop(names, angles, on: str, start, end, long: float, room: float, fields: list[tuple[str, Field, float]], guess: np.ndarray, soft: float, others=lambda at: (), flat=None, upright=None, ends: float = 0.5, limp: float = 0.0) -> tuple[dict, list]:
    """The strand's shape at every combination of the joints' angles, as the body `on` sees it. It keeps its length.

    start, end: (body it is held on, place, heading of the strand there). fields: what counts, as (body, field, mm more
    room than `room`): parts that move against the wire need more than those it is tied to. angles: small steps keep the
    strand from jumping through a thin wall.
    others: gives the wires it goes round at some angles, as rod() wants them. ends: the room at both ends, where it is held.
    limp: 0 for a springy strand, which straightens as far as it can at every angle. 1 for a soft one, which keeps the
    shape it has at rest and shares the joint's turn out over all of its length.
    guess: a first shape at rest. Each other shape grows out of its neighbor's. Gives {angles: points} and, for each,
    (angles, tightest bend, least room, length)."""
    from scipy.spatial.transform import Rotation, Slerp

    grid = [tuple(at) for at in np.stack(np.meshgrid(*angles, indexing="ij"), -1).reshape(-1, len(names))]
    grid.sort(key=lambda at: sum(abs(angle) for angle in at))
    shapes, told = {}, []
    for at in grid:
        moved = joints.pose(dict(zip(names, at)))
        views = [(field, *check.between(moved[body], moved[on]), more) for body, field, more in fields]

        def held(body, place, heading):
            turn, shift = check.between(moved[on], moved[body])
            return turn @ np.array(place, float) + shift, turn @ np.array(heading, float)

        (a, first), (b, last) = held(*start), held(*end)
        near = min(shapes, key=lambda other: np.linalg.norm(np.subtract(other, at)), default=None)
        line = spread(guess, len(guess)) if near is None else shapes[near].copy()
        share = np.linspace(0, 1, len(line))[:, None]
        hold = lambda line: line + (1 - share) * (a - line[0]) + share * (b - line[-1])  # noqa: E731
        line = hold(line)
        for (was, gap), (now, _) in zip(others(near), others(at)) if near is not None else ():  # stay on the same side of the other wires
            apart = np.linalg.norm(shapes[near][:, None] - was[None], axis=2)
            spot = apart.argmin(1)
            along = shapes[near] + now[np.round(spot * (len(now) - 1) / (len(was) - 1)).astype(int)] - was[spot]
            line = hold(line + np.clip(2 - apart.min(1) / gap, 0, 1)[:, None] * (along - line))
        far = np.minimum(np.arange(len(line)), np.arange(len(line))[::-1]) * long / (len(line) - 1)
        turns = [check.between(moved[on], moved[body])[0] for body in (start[0], end[0])]
        if near is None:
            still, formed = turns, 0.0
        else:  # how it was bent at rest, turned along with what holds it
            rest = shapes[grid[0]]
            ends_turned = Rotation.from_matrix([turn @ was.T for turn, was in zip(turns, still)])
            formed = limp * Slerp([0, 1], ends_turned)(share[1:-1, 0]).apply((rest[:-2] - 2 * rest[1:-1] + rest[2:]) / (long / (len(rest) - 1)) ** 2)
        line = rod(line, first, last, long, np.minimum(room, ends + 0.5 * far), views, soft=soft, others=others(at), flat=flat, upright=upright, formed=formed)
        shapes[at] = line
        told.append((at, tightest(line), min(float(field.at(line[3:-3] @ turn.T + shift).min()) for field, turn, shift, _ in views), check.length(line)))
    return shapes, told
