"""The map of the nearest 2 m: where there is floor, where something stands, and where the
floor ends. It is made from what the depth camera sees and how far the robot thinks it has
walked. edges.py and wander.py both use it. Lengths are in m, angles in rad, left is positive.

Nothing here knows about the simulator. The real robot has to hand in the same thing: a Sight
for every picture.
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
    blank: np.ndarray | None = None  # which are in a wide gap, see below

    def add_to(self, nearby: "Nearby"):
        nearby.move_to(*self.at[:2])
        nearby.add(self)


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


def wide_gaps(empty: np.ndarray, wide: int = 15) -> np.ndarray:
    """Which spots are in the middle of a gap of at least so many empty ones side by side.
    Beside a chair leg there is a narrow gap too, but nothing is missing behind that."""
    half = wide // 2
    count = np.pad(empty, ((0, 0), (half + 1, half))).cumsum(axis=1)
    return count[:, wide:] - count[:, :-wide] == wide


class Nearby:
    """The map: squares of 4 cm, up to 2 m from the robot. It stays put while the robot
    walks over it. What falls off one edge makes room for what comes in at the other."""

    CELL, MANY = 0.04, 104
    HEAD = 0.46  # what is higher than this, the robot walks under
    TALL = 0.06  # what is higher than this stops it, and can hide the floor behind it
    SURE = 0.5  # from here on something counts as being there
    HIT, FLOOR = 0.35, 0.03  # quick to believe in trouble, slow to believe it is gone
    GAP = 0.15  # a hint only, so it takes a few pictures
    CLOSE = 1.2  # Further away the picture has gaps of its own, and a small error in how the
    # robot leans looks like a step, so gaps, drops and rugs only count up to there.
    LOWER = 0.03  # what is lower than this by more than the slack is no floor to walk onto
    RUG = 0.004  # m that the floor goes up or down within 8 cm at the edge of a rug
    # Rugs this thick trip it, so their edge is in the way. The walk gets over 8 mm. Closer than
    # NEAR the camera tells the two apart.
    TRIPS, NEAR = 0.010, 0.8
    BEFORE = 0.55  # floor seen this close reaches back to the robot's own feet
    FEET = 0.16  # and this far around its middle it stands on it when somebody puts it down
    SOLES = 0.10  # but only this far when it is careful, or it could shuffle on over an edge
    GUEST = 60.0  # s. What came by itself no longer ago than that, also goes again

    # Spots all over that circle, close enough together to hit every square in it
    UNDER = np.mgrid[-FEET : FEET + 0.01 : 0.03, -FEET : FEET + 0.01 : 0.03].reshape(2, -1)

    # What the map consists of, to send it to another process and back: see seeing.py
    LAYERS = ("there", "floor", "drop", "solid", "tall", "rug", "trips", "blank", "came")
    LAYERS_SHAPE = (len(LAYERS), MANY, MANY)

    def __init__(self):
        self.mark = object()  # another one after it forgot everything
        # Set this where it could fall off something. Then it believes less in floor that it
        # doesn't see any more. At home that would only make it hesitate at black furniture.
        self.careful = False
        self.there = np.zeros((self.MANY, self.MANY))  # 0 nothing to 1 certainly something
        self.floor = np.zeros((self.MANY, self.MANY), bool)  # seen, and it was free
        self.drop = np.zeros((self.MANY, self.MANY))  # like there, but where it goes down
        self.solid = np.zeros((self.MANY, self.MANY), bool)  # it measured something there
        self.tall = np.zeros((self.MANY, self.MANY), bool)  # and it was higher than TALL
        self.rug = np.zeros((self.MANY, self.MANY))  # like there, but the edge of a rug
        self.trips = np.zeros((self.MANY, self.MANY))  # like there, but a thick rug begins
        self.blank = np.zeros((self.MANY, self.MANY))  # like there, but it sees nothing
        self.came = np.full((self.MANY, self.MANY), -1e9)  # when something moved in there
        self.now = 0.0
        self.middle = None
        self.tilt = np.zeros(3)  # how the floor seems to lie: height, and slope ahead and left

    def forget_all(self):
        self.__init__()

    def save(self, layers: np.ndarray) -> dict:
        """Writes the map there, and returns the rest of what it knows."""
        for i, name in enumerate(self.LAYERS):
            layers[i] = getattr(self, name)
        return {"middle": self.middle, "tilt": self.tilt, "now": self.now, "careful": self.careful}

    def load(self, layers: np.ndarray, rest: dict):
        """Takes over a map from save()."""
        for i, name in enumerate(self.LAYERS):
            setattr(self, name, layers[i] > 0.5 if getattr(self, name).dtype == bool else layers[i].copy())
        self.middle, self.tilt, self.now, self.careful = rest["middle"], rest["tilt"], rest["now"], rest["careful"]

    def cells(self, xy: np.ndarray) -> np.ndarray:
        return np.floor(xy / self.CELL).astype(int)

    def cell(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Where these places are in the layers."""
        return np.floor(x / self.CELL).astype(int) % self.MANY, np.floor(y / self.CELL).astype(int) % self.MANY

    def move_to(self, x: float, y: float):
        """Empties the squares that come into reach when the robot moves."""
        self.recenter(self.cells(np.array([x, y])))

    def recenter(self, middle: np.ndarray):
        if self.middle is None:
            self.middle = middle
        for axis in (0, 1):
            step = int(middle[axis] - self.middle[axis])
            if step:
                many = min(abs(step), self.MANY)
                edge = self.middle[axis] + (self.MANY // 2 if step > 0 else -self.MANY // 2 - many)
                new = (edge + np.arange(many)) % self.MANY
                for layer, empty in (
                    (self.there, 0), (self.drop, 0), (self.floor, False), (self.solid, False),
                    (self.came, -1e9), (self.tall, False), (self.rug, 0), (self.blank, 0),
                    (self.trips, 0),
                ):
                    if axis == 0:
                        layer[new] = empty
                    else:
                        layer[:, new] = empty
        self.middle = middle

    def add(self, sight: Sight):
        got = np.isfinite(sight.reach)
        spots = sight.start + sight.ways[got] * sight.reach[got, None]
        away = np.hypot(spots[:, 0], spots[:, 1])
        # The lean is never known exactly, so further away the floor seems to go up and down.
        # With thousands of points it can see how the floor really lies, and trust that.
        slack = 0.03 + 0.03 * away
        high = spots[:, 2]
        if sight.dense:
            self.find_floor(spots, away)
            high = high - self.tilt[0] - spots[:, :2] @ self.tilt[1:]
            slack = 0.015 + 0.015 * away

        # What lies lower is seen past an edge. The floor is missing from where that ray
        # comes through it, which is closer than what it hits.
        lower = high < -self.LOWER - slack
        through = sight.start[2] / (sight.start[2] - high[lower])
        ends = sight.start[:2] + (spots[lower, :2] - sight.start[:2]) * through[:, None]
        ends = ends[np.hypot(ends[:, 0], ends[:, 1]) < self.CLOSE]
        near = away < 1.9
        square = self.squares(spots[near], sight.at)
        high, slack = high[near], slack[near]
        flat = self.count(square[(np.abs(high) <= slack) | ((high < 0) & ~lower[near])]) > 0
        drop = self.count(self.squares(ends, sight.at)) >= sight.points
        self.drop[drop] += self.HIT
        self.drop[flat & ~drop] -= self.GAP
        np.clip(self.drop, 0, 1, out=self.drop)

        # What was free until now, and isn't just the edge of something it knows already.
        known = self.there > 0.1
        for axis in (0, 1):
            known = known | np.roll(known, 1, axis) | np.roll(known, -1, axis)
            known = known | np.roll(known, 1, axis) | np.roll(known, -1, axis)
        was_free = self.floor & ~known
        hit = self.count(square[(high > slack) & (high < self.HEAD)]) >= sight.points
        self.there[hit] += self.HIT
        self.there[flat & ~hit] -= self.FLOOR
        if sight.gaps is not None:
            ways = sight.ways[sight.gaps & (sight.ways[:, 2] < -0.1)]
            spots = sight.start + ways * (sight.start[2] / -ways[:, 2])[:, None]
            spots = spots[np.hypot(spots[:, 0], spots[:, 1]) < self.CLOSE]
            self.there[self.count(self.squares(spots, sight.at)) >= 2] += self.GAP + self.FLOOR
        np.clip(self.there, 0, 1, out=self.there)
        self.came[hit & was_free] = self.now
        self.floor |= flat & ~hit
        self.solid = (self.solid & ~flat) | hit
        tall = self.count(square[(high > self.TALL) & (high < self.HEAD)]) >= sight.points
        self.tall = (self.tall & ~flat) | tall
        if sight.dense:
            some = (away[near] < self.CLOSE) & (np.abs(high) < 0.03)
            self.find_rugs(square[some], high[some])
            free = self.up_to_the_feet(sight)
            self.floor |= free
            # Right in front of its feet it sees nothing go. So somebody's shoe that came there is
            # gone when it sees the floor behind it again. What always stood there stays.
            self.there[free & ~hit & (self.now - self.came < self.GUEST)] -= self.FLOOR
            np.clip(self.there, 0, 1, out=self.there)
        if self.careful and sight.blank is not None:
            # It may be a few cm off with where it saw floor before. So when nothing comes
            # back from there now, that doesn't count any more.
            ways = sight.ways[sight.blank & (sight.ways[:, 2] < -0.1)]
            spots = sight.start + ways * (sight.start[2] / -ways[:, 2])[:, None]
            spots = spots[np.hypot(spots[:, 0], spots[:, 1]) < self.CLOSE]
            self.blank[(self.count(self.squares(spots, sight.at)) >= 3) & ~flat] += self.GAP
            self.blank[flat] -= self.HIT
            np.clip(self.blank, 0, 1, out=self.blank)
            self.floor &= self.blank <= self.SURE
        self.floor &= self.drop <= self.SURE

    def find_rugs(self, square: np.ndarray, high: np.ndarray):
        """Small steps in the floor, by comparing the squares on both sides of each square.
        Only within one picture, because the next one is a few mm higher or lower. A thick rug
        is in the way when it goes up there, so it still gets down from one."""
        many = self.count(square)
        total = np.bincount(square, high, self.MANY**2 + 1)[:-1].reshape(many.shape)
        sure = (many >= 3) & ~self.solid
        mean = np.where(sure, total / np.maximum(many, 1), np.nan)
        up = np.array([np.roll(mean, -1, axis) - np.roll(mean, 1, axis) for axis in (0, 1)])
        known = np.isfinite(up).any(axis=0)
        step = np.fmax(*np.abs(up))
        half = self.MANY // 2
        x, y = (np.arange(self.MANY) - self.middle[:, None] + half) % self.MANY - half
        near = np.hypot(x[:, None], y) * self.CELL < self.NEAR
        away = np.nansum([up[0] * x[:, None], up[1] * y], axis=0) > 0
        for layer, edge in (
            (self.rug, step > self.RUG), (self.trips, (step > self.TRIPS) & near & away)
        ):
            layer[edge] += self.HIT
            layer[known & ~edge] -= self.GAP
            np.clip(layer, 0, 1, out=layer)
        self.there[self.trips > self.SURE] = 1

    def up_to_the_feet(self, sight: Sight) -> np.ndarray:
        """The camera can't see the floor right in front of the feet. But where the closest
        thing it does see is floor, and close enough, there is floor up to there too."""
        near = sight.reach < self.BEFORE + sight.start[2]  # nan isn't
        spots = sight.ways[near] * sight.reach[near, None] + sight.start
        high = spots[:, 2] - self.tilt[0] - spots[:, :2] @ self.tilt[1:]
        away = np.hypot(spots[:, 0], spots[:, 1])
        way = (np.degrees(np.arctan2(spots[:, 1], spots[:, 0])) // 4).astype(int) + 45
        order = np.argsort(-away)  # so the closest one is what stays
        closest, flat = np.full(91, np.inf), np.zeros(91, bool)
        closest[way[order]] = away[order]
        flat[way[order]] = np.abs(high[order]) < 0.03
        ways = np.flatnonzero(flat & (closest < self.BEFORE))
        turn = np.radians((ways - 45) * 4 + np.array([[1], [3]])).ravel()
        far = np.arange(self.FEET, self.BEFORE, 0.03)
        short = far < np.tile(closest[ways], 2)[:, None]
        spots = np.stack([np.cos(turn)[:, None] * far, np.sin(turn)[:, None] * far], axis=-1)
        return self.count(self.squares(spots[short], sight.at)) > 0

    def stand(self, x: float, y: float, new: bool = False):
        """Where the robot stands there is floor, whether it has seen it or not. new is while
        it still stands where it was put down."""
        far = self.SOLES if self.careful and not new else self.FEET
        under = self.UNDER[:, np.hypot(*self.UNDER) <= far]
        cell = tuple(self.cells(under + [[x], [y]]) % self.MANY)
        self.floor[cell] |= self.drop[cell] <= self.SURE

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

        def floor_at(tilt, wide):
            off = high - near @ tilt
            return tilt, off, np.abs(off) < wide * (0.015 + 0.03 * away[some])

        # After a stumble the last one can be far off. So start from level when that fits
        # better, and look further up and down when neither does.
        for wide in (1, 1.8):
            tries = floor_at(self.tilt, wide), floor_at(np.zeros(3), wide)
            tilt, off, floor = max(tries, key=lambda one: one[2].sum())
            if floor.sum() > max(60, 0.4 * len(some)):
                break
        else:
            return
        near, off = near[floor], off[floor]
        # What is a little higher may be the foot of something, so the closer the better.
        count = (1 / (1 + (off / 0.008) ** 2))[:, None]
        steady = np.diag([2.0, 1.0, 1.0])  # don't tip over when it sees only a small patch
        change = np.linalg.solve(near.T @ (count * near) + steady, near.T @ (count[:, 0] * off))
        self.tilt = np.clip(tilt + 0.5 * change, -0.06, 0.06)

    def fade(self, share: float):
        self.there *= share

    def things(self, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
        """Where something is, seen from the robot but not turned with it, and how long ago
        it moved there, if the robot saw that."""
        return self.where(self.there, x, y)

    def drops(self, x: float, y: float) -> np.ndarray:
        """And where the floor ends."""
        return self.where(self.drop, x, y)[0]

    def where(self, layer: np.ndarray, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
        index = np.argwhere(layer > self.SURE)
        cell = (index - self.middle + self.MANY // 2) % self.MANY + self.middle - self.MANY // 2
        return (cell + 0.5) * self.CELL - (x, y), self.now - self.came[tuple(index.T)]

    def seen(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Whether it knows what is at these places."""
        cell = self.cell(x, y)
        return self.floor[cell] | (self.there[cell] > self.SURE) | (self.drop[cell] > self.SURE)

    def rugs(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Whether the edge of a rug is at these places."""
        return self.rug[self.cell(x, y)] > self.SURE

    def missing(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Whether the floor ends at these places."""
        return self.drop[self.cell(x, y)] > self.SURE

    def footing(self, x: np.ndarray, y: np.ndarray) -> tuple:
        """Whether the floor is missing at these places, whether something tall stands there,
        and whether it doesn't know. A gap in the picture is no proof that something stands."""
        cell = self.cell(x, y)
        drop = self.drop[cell] > self.SURE
        return drop, self.tall[cell], ~(drop | self.solid[cell] | self.floor[cell])
