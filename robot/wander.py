"""Wandering: walk where the floor is free, turn away before bumping into anything.

It only knows what the distance sensors see and how far the robot thinks it has walked. From
that it keeps a small map of the nearest 2 m, looks along every direction for the longest
free way, and heads there. Floor it hasn't seen doesn't count as free, so when it isn't sure
it stops and looks around. Lengths are in m, angles in rad, times in s, left is positive.

Nothing here knows about the simulator. The real robot has to hand in the same things: a
Sight for every picture, where it thinks it is, and whether it felt a bump.
"""

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class Sight:
    """One picture from a distance sensor, measured from the floor under the robot."""

    start: np.ndarray  # where the sensor is: ahead, left, up
    ways: np.ndarray  # a unit vector for each reading, in the same directions
    reach: np.ndarray  # how far it is that way, nan where the sensor got nothing back
    at: np.ndarray  # x, y and facing: where the robot thought it was at that moment
    points: int = 2  # how many readings in one spot it takes to believe something is there
    dense: bool = True  # enough readings to find the floor in them
    gaps: np.ndarray | None = None  # which readings are the foot of a gap, see below


def feet_of_gaps(empty: np.ndarray) -> np.ndarray:
    """Black and shiny things leave gaps in a depth camera's picture. Where a gap starts
    above floor that it does see, something probably stands. Takes which spots of a picture
    are empty, row by row from the top, and tells which are such a start."""
    rows = len(empty)
    count = np.vstack([np.zeros((1, empty.shape[1]), int), empty.cumsum(axis=0)])
    row = np.arange(rows)
    above = count[row + 1] - count[np.maximum(row - 5, 0)]
    below = count[np.minimum(row + 4, rows)] - count[row + 1]
    return empty & (above >= 5) & (below <= 1)


@dataclass(frozen=True)
class Settings:
    speed: float = 0.25  # m/s, when the way is free
    turning: float = 0.8  # rad/s, on the spot
    side: float = 0.19  # half the width it needs. Its feet and head reach 0.14 to a side.
    squeeze: float = 0.155  # and with that it makes do when it gets nowhere otherwise
    stop: float = 0.28  # it stops this far from something, measured from its middle
    brake: float = 1.3  # s, how early it slows down: speed = way left / brake
    enough: float = 0.55  # a way at least this long is worth walking
    plenty: float = 1.0  # longer ways than this are all equally good
    fresh: float = 0.4  # how much it prefers going where it hasn't been lately
    near: float = 0.50  # closer than this the camera can't see the floor ahead
    shy: float = 0.10  # m more room for what has just moved, because feet move on
    wait: float = 1.2  # s it stands still when something moves right in front of it
    forget: float = 40.0  # s until something it no longer sees is half forgotten
    blind: bool = False  # takes floor it hasn't seen for free, to see what that does


class Nearby:
    """The map: squares of 4 cm, up to 2 m from the robot. It stays put while the robot
    walks over it. What falls off one edge makes room for what comes in at the other."""

    CELL, MANY = 0.04, 104
    HEAD = 0.46  # what is higher than this, the robot walks under
    SURE = 0.5  # from here on something counts as being there
    HIT, FLOOR = 0.35, 0.03  # quick to believe in trouble, slow to believe it is gone
    GAP = 0.15  # a hint only, so it takes a few pictures
    GAPS_TO = 1.2  # up to this far, further away the floor has holes of its own

    def __init__(self):
        self.there = np.zeros((self.MANY, self.MANY))  # 0 nothing to 1 certainly something
        self.floor = np.zeros((self.MANY, self.MANY), bool)  # seen, and it was free
        self.came = np.full((self.MANY, self.MANY), -1e9)  # when something moved in there
        self.now = 0.0
        self.middle = None
        self.tilt = np.zeros(3)  # how the floor seems to lie: height, and slope ahead and left

    def forget_all(self):
        self.__init__()

    def cells(self, xy: np.ndarray) -> np.ndarray:
        return np.floor(xy / self.CELL).astype(int)

    def move_to(self, x: float, y: float):
        """Empties the squares that come into reach when the robot moves."""
        middle = self.cells(np.array([x, y]))
        if self.middle is None:
            self.middle = middle
        for axis in (0, 1):
            step = int(middle[axis] - self.middle[axis])
            if step:
                many = min(abs(step), self.MANY)
                edge = self.middle[axis] + (self.MANY // 2 if step > 0 else -self.MANY // 2 - many)
                new = (edge + np.arange(many)) % self.MANY
                for layer, empty in ((self.there, 0), (self.floor, False), (self.came, -1e9)):
                    if axis == 0:
                        layer[new] = empty
                    else:
                        layer[:, new] = empty
        self.middle = middle

    def add(self, sight: Sight):
        got = np.isfinite(sight.reach)
        spots = sight.start + sight.ways[got] * sight.reach[got, None]
        away = np.hypot(spots[:, 0], spots[:, 1])
        spots, away = spots[away < 1.9], away[away < 1.9]
        # The lean is never known exactly, so further away the floor seems to go up and down.
        # With thousands of points it can see how the floor really lies, and trust that.
        slack = 0.03 + 0.03 * away
        high = spots[:, 2]
        if sight.dense:
            self.find_floor(spots, away)
            high = high - self.tilt[0] - spots[:, :2] @ self.tilt[1:]
            slack = 0.015 + 0.015 * away
        square = self.squares(spots, sight.at)
        # Things it could hit, and holes in the floor, like a stair down.
        trouble = ((high > slack) & (high < self.HEAD)) | (high < -0.05 - slack)
        flat = self.count(square[np.abs(high) <= slack])
        # What was free until now, and isn't just the edge of something it knows already.
        known = self.there > 0.1
        for axis in (0, 1):
            known = known | np.roll(known, 1, axis) | np.roll(known, -1, axis)
            known = known | np.roll(known, 1, axis) | np.roll(known, -1, axis)
        was_free = self.floor & ~known
        hit = self.count(square[trouble]) >= sight.points
        self.there[hit] += self.HIT
        self.there[(flat > 0) & ~hit] -= self.FLOOR
        if sight.gaps is not None:
            ways = sight.ways[sight.gaps & (sight.ways[:, 2] < -0.1)]
            spots = sight.start + ways * (sight.start[2] / -ways[:, 2])[:, None]
            spots = spots[np.hypot(spots[:, 0], spots[:, 1]) < self.GAPS_TO]
            self.there[self.count(self.squares(spots, sight.at)) >= 2] += self.GAP + self.FLOOR
        np.clip(self.there, 0, 1, out=self.there)
        self.came[hit & was_free] = self.now
        self.floor |= (flat > 0) & ~hit

    def squares(self, spots: np.ndarray, at: np.ndarray) -> np.ndarray:
        """The squares these spots, seen from the robot, are in. Spots off the map are left out
        by giving them a square of their own."""
        c, s = math.cos(at[2]), math.sin(at[2])
        cell = self.cells(np.stack([at[0] + c * spots[:, 0] - s * spots[:, 1],
                                    at[1] + s * spots[:, 0] + c * spots[:, 1]], axis=1))
        inside = (np.abs(cell - self.middle) < self.MANY // 2 - 1).all(axis=1)
        square = (cell[:, 0] % self.MANY) * self.MANY + cell[:, 1] % self.MANY
        return np.where(inside, square, self.MANY**2)

    def count(self, squares: np.ndarray) -> np.ndarray:
        """How many of these fall into each square of the map."""
        return np.bincount(squares, minlength=self.MANY**2 + 1)[:-1].reshape(self.there.shape)

    def find_floor(self, spots: np.ndarray, away: np.ndarray):
        """Lays a plane through what is nearly floor, a little better with every picture."""
        some = np.flatnonzero(away < 1.5)[::8]
        near, high = np.column_stack([np.ones(len(some)), spots[some, :2]]), spots[some, 2]
        off = high - near @ self.tilt
        floor = np.abs(off) < 0.015 + 0.03 * away[some]
        if floor.sum() < 60:
            return
        near, off = near[floor], off[floor]
        steady = np.diag([2.0, 1.0, 1.0])  # don't tip over when it sees only a small patch
        change = np.linalg.solve(near.T @ near + steady, near.T @ off)
        self.tilt = np.clip(self.tilt + 0.5 * change, -0.06, 0.06)

    def fade(self, share: float):
        self.there *= share

    def things(self, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
        """Where something is, seen from the robot but not turned with it, and how long ago
        it moved there, if the robot saw that."""
        index = np.argwhere(self.there > self.SURE)
        cell = (index - self.middle + self.MANY // 2) % self.MANY + self.middle - self.MANY // 2
        return (cell + 0.5) * self.CELL - (x, y), self.now - self.came[tuple(index.T)]

    def seen(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Whether it knows what is at these places."""
        cell = self.cells(np.stack([x, y])) % self.MANY
        return self.floor[cell[0], cell[1]] | (self.there[cell[0], cell[1]] > self.SURE)


class Wander:
    """Call see() for every picture and step() about 50 times a second."""

    THINK = 0.1  # s between decisions
    WAYS = np.radians(np.arange(-180, 180, 5))
    AS_FAR = 1.5  # it doesn't plan further than this
    BLOCK = 0.3  # size of the squares it counts its own visits in
    BACK_OFF = 1.3  # s
    ROOM_TO_TURN = 0.22  # its back and feet reach 0.16 while it turns
    REMEMBER = 300.0  # s that it stays away from where it bumped into something

    def __init__(self, settings: Settings = Settings(), seed: int = 0):
        self.settings = settings
        self.rng = np.random.default_rng(seed)
        self.map = Nearby()
        self.visits = {}  # square: when it was last there
        self.felt = []  # where it bumped into something it can't see: x, y, when
        self.side = settings.side
        self.now = 0.0
        self.next_thought = 0.0
        self.way = None  # the direction it wants to go, by its own compass
        self.spin = 0  # 1 turning left on the spot, -1 right, 0 not
        self.stood = None  # where it was when it last got somewhere, and when: x, y, time
        self.backing = 0.0  # s left
        self.waiting = 0.0  # s left
        self.patience = 0.0  # s it won't wait again
        self.walk = np.zeros(3)
        self.doing = "looking"

    def see(self, sight: Sight):
        self.map.now = self.now
        self.map.move_to(sight.at[0], sight.at[1])
        self.map.add(sight)

    def start_over(self):
        """After a fall it doesn't know exactly where things are any more."""
        self.map.forget_all()
        self.felt.clear()
        self.way, self.spin, self.stood, self.backing = None, 0, None, 0.0

    def step(self, at: np.ndarray, bumped: bool, passed: float) -> np.ndarray:
        """How to walk now: ahead and left in m/s, turning left in rad/s."""
        self.now += passed
        x, y, facing = at
        if bumped and self.backing <= 0 and self.walk[0] > 0:
            self.feel(x, y, facing)
        if self.backing > 0:
            self.backing -= passed
            self.doing = "backing off"
            self.walk = np.array([-0.15, 0.0, 0.0])
        elif self.now >= self.next_thought:
            self.next_thought = self.now + self.THINK
            self.think(x, y, facing)
        return self.walk

    def feel(self, x, y, facing):
        """Something is right ahead that it didn't see. Remember it and step back."""
        for side in (-0.2, -0.1, 0.0, 0.1, 0.2):
            self.felt.append((x + 0.17 * math.cos(facing) - side * math.sin(facing),
                              y + 0.17 * math.sin(facing) + side * math.cos(facing), self.now))
        self.felt = self.felt[-100:]
        behind = np.abs(turn_between(facing + math.pi, self.WAYS)).argmin()
        room = self.look_along(x, y)[0][behind] > 0.15 + 0.15 * self.BACK_OFF + 0.05
        self.backing = self.BACK_OFF if room else 0.2
        self.way = None

    def think(self, x, y, facing):
        want = self.settings
        self.map.move_to(x, y)
        self.map.fade(0.5 ** (self.THINK / want.forget))
        self.visits[self.block(x, y)] = self.now

        if self.stood is None or math.dist((x, y), self.stood[:2]) > 0.4:
            self.stood = x, y, self.now
        self.side = want.side if self.now - self.stood[2] < 8 else want.squeeze
        free, known = self.look_along(x, y)
        way = np.minimum(free, known)  # how far it surely can walk in each direction
        ahead = turn_between(facing, self.WAYS)
        if self.somebody_moves(x, y, facing):
            self.doing, self.walk = "waiting", np.zeros(3)
            return
        best = self.choose(x, y, way, known, free, ahead)
        self.way = self.WAYS[best]
        off, long = ahead[best], way[best]

        straight = way[np.abs(ahead).argmin()]
        # Once it walks it goes on until it has to stop. To set off, the way must be worth it.
        worth = want.stop if self.walk[0] > 0 else want.enough
        if abs(off) < math.radians(35) and long > worth:
            self.doing, self.spin = "walking", 0
            left = min(long, straight if abs(off) > math.radians(10) else long) - want.stop
            speed = np.clip(left / want.brake, 0.0, want.speed)
            speed *= math.cos(off)
            self.walk = np.array([speed if speed > 0.04 else 0.0, 0.0,
                                  np.clip(1.6 * off, -want.turning, want.turning)])
            if self.walk[0] == 0 and abs(off) < math.radians(8):
                self.spin = self.spin or 1  # nowhere to go here, so look around
                self.walk[2] = self.spin * want.turning
        else:
            self.doing = "turning" if long >= want.enough else "looking"
            if not self.spin:
                self.spin = 1 if off > 0 else -1
            # Slow down towards the end of the turn, not to swing past it.
            fast = want.turning if abs(off) > 0.5 else 0.5 * want.turning
            self.walk = np.array([*self.ease_away(x, y, facing), self.spin * fast])

    def ease_away(self, x, y, facing) -> np.ndarray:
        """A slow step ahead, back or sideways, away from what is so close that it would
        touch it while turning."""
        things, _ = self.map.things(x, y)
        far = np.hypot(things[:, 0], things[:, 1])
        close = (far < self.ROOM_TO_TURN) & (far > 0.05)
        if not close.any():
            return np.zeros(2)
        away = -(things[close] / far[close, None] * (self.ROOM_TO_TURN - far[close, None])).sum(axis=0)
        c, s = math.cos(facing), math.sin(facing)
        step = np.array([c * away[0] + s * away[1], -s * away[0] + c * away[1]])
        return 0.08 * step / max(np.linalg.norm(step), 0.03)

    def somebody_moves(self, x, y, facing) -> bool:
        """Something just moved right in front of it. Let it pass, but not forever."""
        self.waiting, self.patience = self.waiting - self.THINK, self.patience - self.THINK
        things, age = self.map.things(x, y)
        ahead = np.abs(turn_between(facing, np.arctan2(things[:, 1], things[:, 0]))) < 1.0
        close = np.hypot(things[:, 0], things[:, 1]) < 0.9
        if (ahead & close & (age < 0.4)).sum() >= 5 and self.patience <= 0:
            self.waiting = self.settings.wait
        if self.waiting <= 0:
            return False
        if self.waiting <= self.THINK:
            self.patience = 3.0
        return True

    def look_along(self, x, y):
        """For every direction: how far until something is in the way, and how far it has
        seen the floor."""
        want = self.settings
        things, age = self.map.things(x, y)
        shy = np.where(age < 10, want.shy, 0.0)
        felt = [(fx - x, fy - y) for fx, fy, when in self.felt if self.now - when < self.REMEMBER]
        if felt:
            things, shy = np.concatenate([things, felt]), np.append(shy, np.zeros(len(felt)))
        c, s = np.cos(self.WAYS)[:, None], np.sin(self.WAYS)[:, None]
        free = np.full(len(self.WAYS), self.AS_FAR + want.stop)
        if len(things):
            along = c * things[:, 0] + s * things[:, 1]
            beside = np.abs(-s * things[:, 0] + c * things[:, 1])
            in_the_way = (beside < self.side + shy) & (along > -0.1)  # its heels swing out too
            free = np.minimum(free, np.where(in_the_way, along - shy, np.inf).min(axis=1))
        if want.blind:
            return free, free
        steps = np.arange(want.near, self.AS_FAR + want.stop, 0.08)
        known = np.ones((len(self.WAYS), len(steps)), bool)
        for beside in (-0.9 * self.side, 0.0, 0.9 * self.side):
            known &= self.map.seen(x + c * steps - s * beside, y + s * steps + c * beside)
        first = np.where(known.all(axis=1), len(steps), (~known).argmax(axis=1))
        far = np.append(steps, self.AS_FAR + want.stop)[first]
        return free, np.where(first == 0, 0.0, far)

    def choose(self, x, y, way, known, free, ahead) -> int:
        """The best direction: a long free way, not far to turn, not where it just was."""
        want = self.settings
        score = np.minimum(way, want.plenty)
        # A direction it hasn't looked at is worth a look, if nothing else is any good.
        unseen = (known == 0) & (free > want.enough)
        score = np.where(way < want.enough, np.where(unseen, 0.45, 0.2 * way), score)
        score = score - 0.12 * np.abs(ahead)
        for out in (0.5, 1.0):
            spots = zip(x + out * np.cos(self.WAYS), y + out * np.sin(self.WAYS))
            age = np.array([self.now - self.visits.get(self.block(*spot), -1e9) for spot in spots])
            score = score - want.fresh * np.exp(-age / 60) * (way >= out)
        if self.way is not None:  # stay with the last choice unless another is clearly better
            score = score + 0.25 * np.exp(-np.square(turn_between(self.way, self.WAYS) / 0.2))
        if self.spin:  # and don't turn back halfway
            score = score - 0.3 * (np.sign(ahead) != self.spin) * (np.abs(ahead) > 0.3)
        return int(score.argmax())

    def block(self, x, y) -> tuple:
        return math.floor(x / self.BLOCK), math.floor(y / self.BLOCK)


def turn_between(start, end):
    """The shortest turn from one direction to another, left is positive."""
    return (end - start + math.pi) % (2 * math.pi) - math.pi
