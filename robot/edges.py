"""Keeps the robot from walking off anything: a table, a bed, a step, the top of a stair.

It sits in control.py, below everything that can drive the robot, and only ever makes a walk
slower. A place is safe when the depth camera saw floor there, at about the height the robot
stands on, or measured something it can't fall through. What it hasn't seen isn't safe.
Lengths are in m, angles in rad, times in s, forward and left are positive.
"""

import math

import numpy as np

from nearby import Nearby, Sight


class Edges:
    """Call see() for every picture and limit() about 50 times a second."""

    AHEAD = 0.8  # s to the edge at which it starts to slow down. It stops within 0.1 m.
    STEP = 0.05  # s between the places it checks on the way
    # What has to stay on the floor, from its middle: the circle its feet stay in.
    BODY = np.mgrid[-0.14:0.15:0.04, -0.14:0.15:0.04].reshape(2, -1)
    BODY = BODY[:, np.hypot(*BODY) < Nearby.FEET]
    ROOM = 1.25  # and so much larger where it knows of a drop, because it shuffles as it turns
    FEW = 2  # so many of those may be over floor it missed, or it would never get anywhere
    SHUFFLED = 0.2  # share of them it may not know when it turns, about 5 cm of shuffling
    SLOWEST = 0.04  # m/s, below this it stands

    # What to do about floor it doesn't see. First look there.
    DOWN, SIDE = math.radians(-35), math.radians(80)  # how far the head can go
    LOOK = 0.8  # s for one look
    LOOK_AGAIN = 2.5  # s, long enough to correct what it remembers
    # At a new place it first finds its balance, and then looks down to the left, to the right
    # and ahead: until when, in s, and where to.
    AROUND = (
        (0.7, (0.0, 0.0)), (1.5, (DOWN, 0.75 * SIDE)), (2.8, (DOWN, -0.75 * SIDE)),
        (3.7, (DOWN, 0.0)),
    )
    # Black or shiny floor and bright sunlight may stay empty. When there is floor again behind
    # it, at the same height, it creeps on. At a real edge there isn't.
    FAR_SIDE = 1.6  # m
    CREEP = 0.08  # m/s

    EDGE = 8  # squares without floor on the map, then it is careful, see nearby.py

    ANYWAY = 5.0, 0.15  # s and m/s, when the driver says to walk on anyway

    def __init__(self, nearby: Nearby | None = None):
        self.nearby = nearby or Nearby()
        self.on_table = False  # the driver says that it stands on something it can fall off
        self.forget()

    def forget(self):
        """After a fall, or when it was carried, nothing it remembers is where it was."""
        self.nearby.forget_all()
        self.first = 0.0  # s it has looked around at the new place, None when it is done
        self.rug = False  # whether it is about to walk over the edge of a rug
        self.why = ""  # what holds it back: "edge", "unseen", "looking" or nothing
        self.look = None  # where the head should point for a moment: up and left
        self.looked = 0.0  # s it has looked at the same unseen floor
        self.anyway = 0.0  # s left
        self.held = 0.0  # s it has been held back without a break

    def see(self, sight: Sight):
        sight.add_to(self.nearby)
        edge = (self.nearby.drop > self.nearby.SURE).sum() >= self.EDGE
        self.nearby.careful = self.on_table or edge

    def walk_on(self):
        """The driver knows better."""
        self.anyway = self.ANYWAY[0]

    def limit(self, walk: np.ndarray, where: np.ndarray, passed: float) -> np.ndarray:
        """As much of this walk (ahead and left in m/s, turning left in rad/s) as is safe."""
        self.held = self.held + passed if self.why in ("edge", "unseen") else 0.0
        self.nearby.move_to(*where[:2])
        self.nearby.stand(*where[:2], new=self.first is not None)
        way = self.path(walk, where)
        self.rug = np.count_nonzero(self.nearby.rugs(*way[1])) >= 3
        self.anyway = max(self.anyway - passed, 0.0)
        if self.anyway:
            self.why, self.look = "", None
            fastest = self.ANYWAY[1]
            return walk * min(1.0, fastest / max(np.hypot(*walk[:2]), fastest))
        if not walk.any():
            self.why, self.look, self.looked = "", None, 0.0
            return walk
        if self.first is not None:
            return self.look_around(passed)

        safe = walk.copy()
        turn = np.array([0.0, 0.0, walk[2]])
        stuck = ""
        if walk[2] and self.time_left(turn, where)[1] == "edge":
            stuck = "edge"  # its feet would swing out over it
        elif walk[2] and self.unknown_under(where):
            stuck = "unseen"  # it has shuffled away from the floor it knows
        if stuck:
            safe[2] = 0.0
        left, why, spot = self.time_left(np.array([*walk[:2], safe[2]]), where, None if stuck else way)
        if why == "unseen":
            self.looked += passed
            if self.looked > self.LOOK and self.floor_behind(walk, where):
                speed = np.hypot(*walk[:2])
                self.why, self.look = "unseen", self.towards(spot, where)
                safe[:2] *= min(1.0, self.CREEP / max(speed, 1e-9))
                return safe
        else:
            self.looked = max(self.looked - passed, 0.0)
        safe[:2] *= min(1.0, left / self.AHEAD)
        if np.hypot(*safe[:2]) < self.SLOWEST and np.hypot(*walk[:2]) >= self.SLOWEST:
            safe[:2] = 0.0
        held = left < self.AHEAD / 2
        self.why = why if held else stuck
        # Look there, also at an edge: it may have been wrong. Then the driver may look on.
        again = held and self.held < self.LOOK_AGAIN
        self.look = self.towards(spot, where) if again else None
        return safe

    def look_around(self, passed: float) -> np.ndarray:
        self.first += passed
        self.look = next((look for until, look in self.AROUND if self.first < until), None)
        self.why = "looking"
        if not self.look:
            self.first = None
        return np.zeros(3)

    def time_left(self, walk: np.ndarray, where: np.ndarray, way: tuple | None = None) -> tuple:
        """How long it can walk like this until its feet leave the safe floor, why not
        longer, and where that is. way: what path() said, if somebody asked it already."""
        times, (at_x, at_y), (wide_x, wide_y) = way or self.path(walk, where)
        _, tall, unseen = self.nearby.footing(at_x, at_y)
        drop = self.nearby.missing(wide_x, wide_y)
        # Only what gets worse counts, or it couldn't step back from an edge.
        drops, gaps = drop.sum(axis=1), unseen.sum(axis=1)
        over = drops > drops[0]
        # It never sees the floor behind a wall, but it can't get there either.
        lost = (gaps > max(gaps[0], self.FEW)) & (tall.sum(axis=1) < 2)
        if not (over | lost).any():
            return self.AHEAD, "", None
        first = int((over | lost).argmax())
        why, bad, places = "unseen", unseen[first], (at_x, at_y)
        if over[first]:
            why, bad, places = "edge", drop[first], (wide_x, wide_y)
        spot = np.array([place[first][bad].mean() for place in places])
        return max(times[first] - self.STEP, 0.0), why, spot

    def unknown_under(self, where: np.ndarray) -> bool:
        """Whether it doesn't know a good part of the floor around its feet."""
        x, y = self.BODY + np.reshape(where[:2], (2, 1))
        return self.nearby.footing(x, y)[2].mean() > self.SHUFFLED

    def path(self, walk: np.ndarray, where: np.ndarray) -> tuple:
        """Where its feet can be in the next moments if it walks like this: the times, x and y
        with a row for each time, and the same with the larger circle around them."""
        times = np.arange(0, self.AHEAD + self.STEP, self.STEP)
        x, y, facing = where
        turned = facing + walk[2] * times
        c, s = np.cos(turned), np.sin(turned)
        middle = np.cumsum(np.stack([c * walk[0] - s * walk[1], s * walk[0] + c * walk[1]]), axis=1)
        middle = (middle - middle[:, :1]) * self.STEP
        ahead, left = self.BODY[:, None]
        c, s = c[:, None], s[:, None]
        feet = c * ahead - s * left, s * ahead + c * left
        at = x + middle[0, :, None], y + middle[1, :, None]
        return times, *([way + room * foot for way, foot in zip(at, feet)] for room in (1.0, self.ROOM))

    def towards(self, spot: np.ndarray, where: np.ndarray) -> tuple:
        left = math.atan2(spot[1] - where[1], spot[0] - where[0]) - where[2]
        left = (left + math.pi) % (2 * math.pi) - math.pi
        return self.DOWN, max(-self.SIDE, min(self.SIDE, left))

    def floor_behind(self, walk: np.ndarray, where: np.ndarray) -> bool:
        """Whether there is floor again behind what it doesn't see, and no drop before that."""
        way = where[2] + math.atan2(walk[1], walk[0])
        out = np.arange(0.1, self.FAR_SIDE, self.nearby.CELL)
        beside = np.array([-0.1, 0.0, 0.1])[:, None]
        x = where[0] + np.cos(way) * out - np.sin(way) * beside
        y = where[1] + np.sin(way) * out + np.cos(way) * beside
        drop, tall, unseen = self.nearby.footing(x, y)
        known = (~unseen & ~tall).all(axis=0)
        gap = int((~known).argmax())
        return not drop.any() and known[gap:].sum() >= 5
