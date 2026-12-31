"""Several loose loops that lie beside each other across the same joint, found all at once and at all angles.

lead_wire.loop() finds one loop after the other, and each angle from the one before. Where several share a tight place,
the first ones take the room the last one needs, and a loop may flip over between two angles. Here all of them make room
for each other, and the way from angle to angle has to be even, because the model mixes the shapes in between. Those mixed
shapes are looked at too. follow() comes first: it turns the joint step by step, as in the real robot, so that no loop
gets to the other side of its neighbor, where it could never be.

even_out() is for one loop across two joints: it takes shapes that were found one by one and makes them lead over into each
other evenly. neck_cables.py uses the first for the four cables where the head tilts, and the second for the neck's bundle.
"""

import numpy as np
from scipy.optimize import minimize

import check
import joints
from lead_wire import spread, tightest

EVEN = 30.0  # how much a jump from angle to angle counts, against a wire that is too close
RISE = 0.2  # mm that two cables come apart for every mm from where both are held


class Strand:
    """One loop at all angles. points: (angles, points, 3), as the body `on` sees them."""

    def __init__(self, name: str, one, angles, guess: dict, fields: list):
        self.name, self.one = name, one
        self.count = round(one.long / one.piece) + 1
        self.piece = one.long / (self.count - 1)

        def seen(body, back=False):
            moved = [joints.pose({one.joints[0]: float(angle)}) for angle in (angles if back else halves(angles))]
            pairs = [check.between(there[one.on], there[body]) if back else check.between(there[body], there[one.on]) for there in moved]
            return np.array([turn for turn, _ in pairs]), np.array([shift for _, shift in pairs])

        def held(body, place, way):
            turn, shift = seen(body, back=True)
            return turn @ np.array(place, float) + shift, turn @ (np.array(way, float) / np.linalg.norm(way))

        (self.a, first), (self.b, last) = held(*one.start), held(*one.end)
        self.views = [(field, *seen(body), more) for body, field, more in fields]
        known, shapes = np.array(guess["angles"][0], float), np.array([spread(np.array(shape, float), self.count) for shape in guess["points"]])
        self.points = np.array([[np.interp(angle, known, shapes[:, n, k]) for k in range(3)] for angle in angles for n in range(self.count)]).reshape(len(angles), self.count, 3)
        share = np.linspace(0, 1, self.count)[None, :, None]
        self.points += (1 - share) * (self.a - self.points[:, 0])[:, None] + share * (self.b - self.points[:, -1])[:, None]
        self.points[:, 1], self.points[:, -2] = self.a + self.piece * first, self.b - self.piece * last
        along = np.arange(self.count) * self.piece
        self.far = tuple(np.maximum(way - self.piece, 0) for way in (along, along[::-1]))  # the first two points are held
        self.room = np.minimum(one.room, one.ends + 0.5 * np.minimum(along, along[::-1]))  # as lead_wire.loop() has it


class Apart:
    """Keeps the points of one strand `gap` off the lines of another wire, at every angle. gap: (angles or 1, points, lines or 1).

    Only the line a point is closest to counts, measured against its gap. Looks at the pairs within REACH of their gap, and
    finds those again only once something has moved that far."""

    REACH = 2.0

    def __init__(self, gap: np.ndarray):
        self.gap, self.before = gap, None

    def _measure(self, points, begin, way):
        off = points - begin
        share = np.clip((off * way).sum(-1) / np.maximum((way**2).sum(-1), 1e-9), 0, 1)
        off = off - share[..., None] * way
        return off, share, np.sqrt((off**2).sum(-1))

    def _look(self, points, begin, end):
        size = self._measure(points[:, :, None], begin[:, None], (end - begin)[:, None])[2]
        self.at = np.nonzero(size < self.gap + self.REACH)
        rows, columns, _ = self.at
        self.close = np.broadcast_to(self.gap, size.shape)[self.at]
        self.starts = np.flatnonzero(np.r_[True, (np.diff(rows) != 0) | (np.diff(columns) != 0)]) if len(rows) else rows
        self.many = np.diff(np.r_[self.starts, len(rows)])
        self.before = points.copy(), begin.copy(), end.copy()

    def push(self, points, begin, end, firm):
        """The cost, the slope for the points, and the slopes for both ends of the lines."""
        moved = [np.abs(new - old).max() for new, old in zip((points, begin, end), self.before)] if self.before else None
        if moved is None or 1.74 * (moved[0] + max(moved[1:])) > self.REACH:
            self._look(points, begin, end)
        back = np.zeros_like(points), np.zeros_like(begin), np.zeros_like(begin)
        if not len(self.starts):
            return 0.0, *back
        (row, point, line), first = self.at, begin[self.at[0], self.at[2]]
        off, share, size = self._measure(points[row, point], first, end[row, line] - first)
        lack = self.close - size
        most = np.maximum.reduceat(lack, self.starts)
        pick = np.flatnonzero((lack == np.repeat(most, self.many)) & (lack > 0))
        pick = pick[np.r_[True, (np.diff(row[pick]) != 0) | (np.diff(point[pick]) != 0)]] if len(pick) else pick  # one line only, also where two meet
        row, point, line, share = row[pick], point[pick], line[pick], share[pick][:, None]
        pull = (2 * firm * lack[pick] / np.maximum(size[pick], 1e-6))[:, None] * off[pick]
        np.add.at(back[0], (row, point), -pull)
        np.add.at(back[1], (row, line), (1 - share) * pull)
        np.add.at(back[2], (row, line), share * pull)
        return firm * (lack[pick] ** 2).sum(), *back


def halves(angles) -> np.ndarray:
    """The angles and the ones halfway between them, in the order that _mix() makes them."""
    angles = np.array(angles, float)
    return np.r_[angles, (angles[1:] + angles[:-1]) / 2]


def _mix(points):
    return np.concatenate([points, (points[1:] + points[:-1]) / 2])


def _part(slope, count: int):
    """The slope for the mixed shapes, told as one for the shapes they are made of."""
    own, between = slope[:count].copy(), slope[count:] / 2
    own[:-1] += between
    own[1:] += between
    return own


def follow(loops: dict, angles, guesses: dict, fields: dict, gaps, still: list, core, begin: float, say=print) -> dict:
    """The loops at every angle, each found from the one before, in half steps from the angle `begin` on to both sides."""
    order, told = np.argsort(halves(angles)), {}
    fine = [float(angle) for angle in halves(angles)[order]]
    first = fine.index(begin)
    for way in (range(first, len(fine)), range(first - 1, -1, -1)):
        for k in way:
            before = guesses if k == first else told[k - 1 if k > first else k + 1]
            near = [(name, points[order[k]][None]) for name, points in still]
            rounds = ((50, 100, 1000),) * (k == first) + ((500, 500, 600), (3000, 1000, 1200))
            told[k] = solve(loops, (fine[k],), before, fields, gaps, near, (*core[:2], {name: wide[order[k]][None] for name, wide in core[2].items()}), rounds, lambda *_, **__: None)
            say(f"  {fine[k]:g}", end="", flush=True)
    say()
    for name in loops:
        shapes = np.array([told[k][name]["points"][0] for k in range(len(fine))])
        moves = np.linalg.norm(np.diff(shapes, axis=0), axis=2).max(1)
        say(f"{name}: followed, bends {min(map(tightest, shapes)):.1f} mm, moves most from {fine[moves.argmax()]:.1f} degrees on: {moves.max():.1f} mm in {fine[1] - fine[0]:.1f}", flush=True)
    return {name: told[0][name] | {"angles": (tuple(fine[::2]),), "points": [told[k][name]["points"][0] for k in range(0, len(fine), 2)]} for name in loops}


def solve(loops: dict, angles, guesses: dict, fields: dict, gaps, still: list[tuple[str, np.ndarray]], core: tuple, rounds=((50, 100, 1500), (500, 300, 1500), (3000, 1000, 4000)), say=print) -> dict:
    """The loops, as they go into the file. loops: name -> hip_cables.Loose. guesses: name -> shapes to begin with, as in the file.
    fields: name -> [(body, Field, mm more room)]. gaps(one, other): mm from middle to middle, for names of loops and still ones.
    still: wires that are not ours to move: name and points, (angles and the ones in between, points, 3), as the loops' body sees them.
    core: what turns inside of them, round an upright axis: the axis's x and y, heights 1 mm apart, and by name how far from the
    axis that loop has to stay there, (angles and the ones in between, heights)."""
    strands = [Strand(name, one, angles, guesses[name], fields[name]) for name, one in loops.items()]
    sizes = np.cumsum([0, *((strand.count - 4) * len(angles) * 3 for strand in strands)])

    def apart(strand, other_start, other_end, gap):
        """The gap for each of its points: where both are held side by side, they are closer."""
        near = np.minimum(other_start + RISE * strand.far[0], other_end + RISE * strand.far[1])
        return np.minimum(gap, near)

    pairs = []
    for i, one in enumerate(strands):
        for j, other in enumerate(strands):
            if i != j:
                ends = [float(np.linalg.norm(p - q, axis=1).min()) for p, q in ((one.a, other.a), (one.b, other.b))]
                pairs.append((i, j, Apart(apart(one, *ends, gaps(one.name, other.name))[None, :, None])))
    walls = []
    for one in strands:
        begin, end, gap = [], [], []
        for name, points in still:
            ends = [float(np.linalg.norm(points - _mix(held)[:, None], axis=2).min()) for held in (one.a, one.b)]
            begin.append(points[:, :-1])
            end.append(points[:, 1:])
            gap.append(np.repeat(apart(one, *ends, gaps(one.name, name))[:, None], points.shape[1] - 1, 1))
        walls.append((np.concatenate(begin, 1), np.concatenate(end, 1), Apart(np.concatenate(gap, 1)[None])) if still else None)

    def cost(x, hold, push):
        for k, one in enumerate(strands):
            one.points[:, 2:-2] = x[sizes[k] : sizes[k + 1]].reshape(len(angles), -1, 3)
        total, slopes, firm = 0.0, [np.zeros_like(one.points) for one in strands], max(push, 2000)
        mixed = [_mix(one.points) for one in strands]
        wide = [np.zeros_like(p) for p in mixed]
        for one, slope, q, side in zip(strands, slopes, mixed, wide):
            p, piece = one.points, one.piece
            kink = (p[:, :-2] - 2 * p[:, 1:-1] + p[:, 2:]) / piece**2
            sharp = np.maximum(np.linalg.norm(kink, axis=2), 1e-9)
            lack = np.maximum(sharp * one.one.soft - 1, 0)
            total += 1620 * (kink**2).sum() + push * 100 * (lack**2).sum()
            pull = (3240 + 200 * push * lack * one.one.soft / sharp)[..., None] * kink / piece**2
            slope[:, :-2] += pull
            slope[:, 1:-1] -= 2 * pull
            slope[:, 2:] += pull
            step = np.diff(p, axis=1)
            size = np.maximum(np.linalg.norm(step, axis=2), 1e-9)
            total += hold * ((size - piece) ** 2).sum()
            pull = (2 * hold * (size - piece) / size)[..., None] * step
            slope[:, 1:] += pull
            slope[:, :-1] -= pull
            jump = p[:-2] - 2 * p[1:-1] + p[2:]
            total += EVEN * (jump**2).sum()
            slope[:-2] += 2 * EVEN * jump
            slope[1:-1] -= 4 * EVEN * jump
            slope[2:] += 2 * EVEN * jump
            for field, turn, shift, more in one.views:
                there = np.einsum("apk,alk->apl", q, turn) + shift[:, None]
                flat = there.reshape(-1, 3)
                lack = np.maximum(one.room + more - field.at(flat).reshape(q.shape[:2]), 0)
                total += push * (lack**2).sum()
                close = np.flatnonzero(lack.ravel())
                if len(close):
                    pull = np.zeros_like(flat)
                    pull[close] = -2 * push * lack.ravel()[close, None] * field.slope(flat[close])
                    side += np.einsum("apl,alk->apk", pull.reshape(q.shape), turn)
            (x0, y0), high, wide_there = core[0], core[1], core[2][one.name]
            step = np.clip(q[:, :, 2] - high[0], 0, len(high) - 1.001)
            row, low = np.arange(len(q))[:, None], step.astype(int)
            rise = wide_there[row, low + 1] - wide_there[row, low]
            off = q[:, :, :2] - (x0, y0)
            far = np.linalg.norm(off, axis=2)
            lack = np.maximum(wide_there[row, low] + (step - low) * rise - far, 0)
            total += push * (lack**2).sum()
            side[:, :, :2] -= (2 * push * lack / far)[..., None] * off
            side[:, :, 2] += 2 * push * lack * rise * ((step > 0) & (step < len(high) - 1.001))
        for i, j, near in pairs:
            more, pull, a, b = near.push(mixed[i], mixed[j][:, :-1], mixed[j][:, 1:], firm)
            total += more
            wide[i] += pull
            wide[j][:, :-1] += a
            wide[j][:, 1:] += b
        for k, wall in enumerate(walls):
            if wall:
                more, pull, *_ = wall[2].push(mixed[k], *wall[:2], firm)
                total += more
                wide[k] += pull
        slopes = [slope + _part(side, len(angles)) for slope, side in zip(slopes, wide)]
        return total, np.concatenate([slope[:, 2:-2].ravel() for slope in slopes])

    x = np.concatenate([one.points[:, 2:-2].ravel() for one in strands])
    for hold, push, most in rounds:
        found = minimize(cost, x, args=(hold, push), jac=True, method="L-BFGS-B", options={"maxiter": most, "maxfun": 2 * most, "maxcor": 20})
        x = found.x
        say(f"  cost {found.fun:,.0f} after {found.nit} steps", flush=True)
    cost(x, *rounds[-1][:2])
    told = {}
    for one in strands:
        between = _mix(one.points)
        room = min(float(field.at((np.einsum("apk,alk->apl", between, turn) + shift[:, None])[:, 3:-3].reshape(-1, 3)).min()) for field, turn, shift, _ in one.views)
        long = [check.length(shape) for shape in one.points]
        say(f"{one.name}: tightest bend {min(map(tightest, between)):.1f} mm, least room {room:.1f} mm, {min(long):.1f} to {max(long):.1f} mm long, moves up to {np.linalg.norm(np.diff(one.points, axis=0), axis=2).max(initial=0):.1f} mm from angle to angle", flush=True)
        told[one.name] = {"joints": one.one.joints, "on": one.one.on, "angles": (tuple(map(float, angles)),), "points": [shape.round(2).tolist() for shape in one.points]}
    for i, j, near in pairs:
        if i < j:
            size = _nearest(_mix(strands[i].points), _mix(strands[j].points))
            say(f"  {strands[i].name} and {strands[j].name}: {(size - near.gap[0, :, 0]).min():+.2f} mm against the gap")
    return told


def even_out(points: np.ndarray, ticks: tuple, views, room: np.ndarray, long: float, soft: float, even: float = 10.0, rounds=((500, 500, 1500), (3000, 1000, 3000), (20000, 1000, 3000)), say=print) -> np.ndarray:
    """One loop across two joints: the shapes that were found for each pair of angles, changed so that they lead over into
    each other evenly, and that the mixed ones between them stay clear too. points: (first joint's angles, second one's, points, 3).
    ticks: those angles. even: how much a sudden change counts. views(a, b): what counts there, as (Field, turn, shift, mm more room). room: mm, for each point."""
    piece = long / (points.shape[2] - 1)

    def finer(ticks):
        """Makes the shapes at the angles and halfway between them."""
        count = len(ticks)
        mix = np.zeros((2 * count - 1, count))
        mix[np.arange(count) * 2, np.arange(count)] = 1
        for side in (0, 1):
            mix[np.arange(count - 1) * 2 + 1, np.arange(count - 1) + side] = 0.5
        return mix, mix @ np.array(ticks, float)

    def uneven(ticks):
        """How the change from angle to angle changes."""
        gap = np.diff(np.array(ticks, float))
        change = np.zeros((len(ticks) - 2, len(ticks)))
        for k in range(len(ticks) - 2):
            change[k, k : k + 3] = np.array([1 / gap[k], -1 / gap[k] - 1 / gap[k + 1], 1 / gap[k + 1]]) * (gap[k] + gap[k + 1]) / 2
        return change

    (first, fine), (second, fine_too) = map(finer, ticks)
    turns = [uneven(tick) for tick in ticks]
    seen = {}
    for i, a in enumerate(fine):
        for j, b in enumerate(fine_too):
            for field, turn, shift, more in views(float(a), float(b)):
                seen.setdefault(id(field), (field, []))[1].append((i, j, turn, shift, more))
    seen = [(field, *(np.array(column) for column in zip(*rows))) for field, rows in seen.values()]
    p = points.copy()

    def cost(x, hold, push):
        p[:, :, 2:-2] = x.reshape(*p.shape[:2], -1, 3)
        slope = np.zeros_like(p)
        kink = (p[:, :, :-2] - 2 * p[:, :, 1:-1] + p[:, :, 2:]) / piece**2
        sharp = np.maximum(np.linalg.norm(kink, axis=3), 1e-9)
        lack = np.maximum(sharp * soft - 1, 0)
        total = 1620 * (kink**2).sum() + push * 100 * (lack**2).sum()
        pull = (3240 + 200 * push * lack * soft / sharp)[..., None] * kink / piece**2
        slope[:, :, :-2] += pull
        slope[:, :, 1:-1] -= 2 * pull
        slope[:, :, 2:] += pull
        step = np.diff(p, axis=2)
        size = np.maximum(np.linalg.norm(step, axis=3), 1e-9)
        total += hold * ((size - piece) ** 2).sum()
        pull = (2 * hold * (size - piece) / size)[..., None] * step
        slope[:, :, 1:] += pull
        slope[:, :, :-1] -= pull
        for change, how in zip(turns, ("ka,abnd->kbnd", "kb,abnd->aknd")):
            jump = np.einsum(how, change, p)
            total += even * (jump**2).sum()
            slope += 2 * even * np.einsum("ka,kbnd->abnd" if how[1] == "a" else "kb,aknd->abnd", change, jump)
        q = np.einsum("ia,jb,abnd->ijnd", first, second, p, optimize=True)
        side = np.zeros_like(q)
        for field, i, j, turn, shift, more in seen:
            there = np.einsum("anc,adc->and", q[i, j], turn) + shift[:, None]
            lack = np.maximum(room + more[:, None] - field.at(there.reshape(-1, 3)).reshape(there.shape[:2]), 0)
            total += push * (lack**2).sum()
            close = np.nonzero(lack)
            if len(close[0]):
                pull = np.zeros_like(there)
                pull[close] = -2 * push * lack[close][:, None] * field.slope(there[close])
                np.add.at(side, (i, j), np.einsum("and,adc->anc", pull, turn))
        slope += np.einsum("ia,jb,ijnd->abnd", first, second, side, optimize=True)
        return total, slope[:, :, 2:-2].ravel()

    x = p[:, :, 2:-2].ravel()
    for hold, push, most in rounds:
        found = minimize(cost, x, args=(hold, push), jac=True, method="L-BFGS-B", options={"maxiter": most, "maxfun": 2 * most, "maxcor": 20})
        x = found.x
        say(f"  evened out, cost {found.fun:,.0f} after {found.nit} steps", flush=True)
    cost(x, *rounds[-1][:2])
    return p


def _nearest(points, other) -> np.ndarray:
    """How far each point is from another strand, at every angle."""
    begin, way = other[:, None, :-1], np.diff(other, axis=1)[:, None]
    off = points[:, :, None] - begin
    share = np.clip((off * way).sum(-1) / (way**2).sum(-1), 0, 1)
    return np.sqrt(((off - share[..., None] * way) ** 2).sum(-1)).min(-1)
