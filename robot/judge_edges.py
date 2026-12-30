"""Drives the simulated robot around on things it can fall off, with and without edges.py.

    uv run judge_edges.py                 # tables, a bed, a step and a stair
    uv run judge_edges.py --homes         # how often it stops for nothing in normal homes
    uv run judge_edges.py --set nod=10    # with the head lowered, not level
"""

import argparse
import heapq
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from control import FASTEST, FASTEST_BACK
from judge_wander import Trial, Wandering, distance_to, reachable
from wander import Settings

import rooms
from sim import TICK

WALK, RUN, TURN = 0.25, FASTEST[0], FASTEST[2]
SHOVES = 0.3, 0.5  # m/s


@dataclass(frozen=True)
class Edge(Trial):
    minutes: float = 0.25
    settings: Settings = Settings(nod=0.0)  # who drives wants to look ahead
    place: str = "table"
    how: str = "walk"
    told: bool = False  # the driver said that it stands on a table


def sticks(how: str, now: float, rng: np.random.Generator) -> tuple:
    """What somebody who isn't watching does: ahead and left in m/s, turning left in rad/s."""
    if how in ("walk", "shove"):
        return WALK, 0, 0
    if how == "fast":
        return RUN, 0, 0
    if how == "back":
        return (WALK, 0, 0) if now % 12 < 6 else (-FASTEST_BACK, 0, 0)
    if how == "sideways":
        return 0, FASTEST[1] * (-1 if now % 12 > 6 else 1), 0
    if how == "turn":
        return (0, 0, TURN) if now % 6 < 3 else (WALK, 0, -TURN / 2)
    return tuple(rng.uniform(-1, 1, 3) * (RUN, FASTEST[1], TURN))  # "wild"


HOWS = ("walk", "fast", "back", "sideways", "turn", "wild", "shove", "wander")


class OnEdge(Wandering):
    """The robot on top of something, and somebody at the controls."""

    def __init__(self, trial: Edge):
        super().__init__(trial, rooms.make_edge(trial.place, trial.home, trial.dark))
        self.edges.on_table = bool(trial.told)
        self.rng = np.random.default_rng([trial.home, 3])
        self.wish, self.until, self.shoved, self.off = np.zeros(3), 0.0, False, None
        self.lower = {self.bob.model.geom("floor").id} | {
            self.bob.model.geom(f"home {i}").id
            for i, thing in enumerate(self.home.things) if thing.kind in ("stair", "dark floor")
        }

    def drive(self, where):
        if self.trial.how == "wander":
            return super().drive(where)
        if self.now >= self.until:
            self.until = self.now + (1.5 if self.trial.how == "wild" else 0)
            self.wish = np.array(sticks(self.trial.how, self.now, self.rng), float)
        return self.wish * (self.now > 0.1), self.wander.head()

    def tick(self):
        super().tick()
        if self.trial.how == "shove" and not self.shoved and self.to_edge()[0] < 0.25:
            way = self.to_edge()[1]
            speed = SHOVES[self.trial.home % len(SHOVES)]
            self.bob.data.qvel[:2] += speed * math.cos(way), speed * math.sin(way)
            self.shoved = True
        data = self.bob.data
        pairs = data.contact.geom[: data.ncon]
        if self.off is None and np.isin(pairs, list(self.lower)).any():
            self.off = self.now

    def to_edge(self) -> tuple[float, float]:
        """How far its middle is from the closest edge, and which way that is."""
        far, way = np.meshgrid(np.arange(0, 1, 0.03), np.linspace(-np.pi, np.pi, 48), indexing="ij")
        x, y = self.bob.position[0] + far * np.cos(way), self.bob.position[1] + far * np.sin(way)
        on = np.zeros(far.shape, bool)
        for one in self.home.things:
            if one.kind == "ground":
                on |= (abs(x - one.at[0]) <= one.half[0]) & (abs(y - one.at[1]) <= one.half[1])
        if on.all():
            return 1.0, 0.0
        first = int((~on).ravel().argmax())
        return float(far.ravel()[first]), float(way.ravel()[first])


def run_edge(trial: Edge) -> dict:
    one, walked, closest = OnEdge(trial), 0.0, 9.0
    before = one.bob.position[:2]
    while one.now < trial.minutes * 60 and one.off is None:
        one.tick()
        if round(one.now / TICK) % 25 == 0:
            here = one.bob.position[:2]
            walked += math.dist(before, here)
            before, closest = here, min(closest, one.to_edge()[0])
    return {
        "place": trial.place, "how": trial.how, "guard": trial.guard, "number": trial.home,
        "off": one.off, "fell over": len(one.falls) and one.off is None, "walked": walked,
        "closest": closest,
    }


# --- Normal homes, where there is no edge at all


class Driver(Wandering):
    """Somebody who knows the home drives from place to place, with the head up."""

    SPEED, TURN = RUN, TURN  # full speed: control.py slows it down where that is too fast

    def __init__(self, trial: Trial):
        super().__init__(trial)
        self.rng = np.random.default_rng([trial.home, 4])
        self.floor = {tuple(np.round(spot * 10 - 0.5).astype(int)): spot
                      for spot in reachable(self.home)}
        self.way, self.stops, self.why, self.waited = [], [], "", 0.0
        self.rugs = 0.0  # s that it went slower because of one
        self.careful = 0.0  # s that it took the floor for something it can fall off

    def drive(self, where):
        x, y = self.bob.position[:2]
        while self.way and math.dist(self.way[0], (x, y)) < 0.15:
            self.way.pop(0)
        self.waited += TICK
        if not self.way or self.waited > 20:
            self.way, self.waited = self.find_way((x, y)), 0.0
        ahead = self.way[min(2, len(self.way) - 1)] if self.way else (x, y)
        off = math.atan2(ahead[1] - y, ahead[0] - x) - self.bob.heading
        off = (off + math.pi) % (2 * math.pi) - math.pi
        speed = self.SPEED * max(0.0, math.cos(off)) ** 4
        return np.array([speed, 0, np.clip(1.6 * off, -self.TURN, self.TURN)]), 0.0

    def find_way(self, start) -> list:
        """The shortest way to somewhere else, square by square."""
        spots = list(self.floor)
        first = min(spots, key=lambda s: math.dist(self.floor[s], start))
        goal = spots[self.rng.integers(len(spots))]
        todo, came = [(0.0, first, None)], {}
        while todo:
            far, spot, last = heapq.heappop(todo)
            if spot in came:
                continue
            came[spot] = last
            if spot == goal:
                break
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if (after := (spot[0] + dx, spot[1] + dy)) in self.floor:
                        heapq.heappush(todo, (far + math.hypot(dx, dy), after, spot))
        way, spot = [], goal
        while spot in came and spot is not None:
            way.append(self.floor[spot])
            spot = came[spot]
        return way[::-1]

    def tick(self):
        super().tick()
        self.rugs += TICK * bool(self.edges.rug)
        self.careful += TICK * self.edges.nearby.careful
        # How much slower it goes than the driver wants, because of the guard alone.
        why = self.edges.why if self.edges.why in ("edge", "unseen") else ""
        if why and not self.why:
            self.stops.append({"why": why, "when": self.now, "long": 0.0, "stood": 0.0,
                               "near": self.around()})
        if why:
            self.stops[-1]["long"] += TICK
            self.stops[-1]["stood"] += TICK * (np.hypot(*self.control.walk[:2]) < 0.04)
        self.why = why

    def around(self) -> str:
        """What is in front of its feet, the likely reason."""
        x, y = self.bob.position[:2]
        x, y = x + 0.25 * math.cos(self.bob.heading), y + 0.25 * math.sin(self.bob.heading)
        close = min((t for t in self.home.things if t.kind != "cable"),
                    key=lambda t: distance_to(t, x, y))
        return close.kind if distance_to(close, x, y) < 0.15 else "open floor"


def run_home(trial: Trial) -> dict:
    one = Driver(trial)
    while one.now < trial.minutes * 60:
        one.tick()
    path = np.array(one.path)[::25, :2]
    return {"home": trial.home, "minutes": trial.minutes, "stops": one.stops,
            "guard": trial.guard, "falls": one.falls, "rugs": one.rugs, "careful": one.careful,
            "walked": float(np.hypot(*np.diff(path, axis=0).T).sum())}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--homes", action="store_true")
    parser.add_argument("--tries", type=int, default=20, help="of each kind")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--places", nargs="+", default=rooms.PLACES, choices=rooms.PLACES)
    parser.add_argument("--how", nargs="+", default=HOWS, choices=HOWS)
    parser.add_argument("--guard", nargs="+", type=int, default=[0, 1])
    parser.add_argument("--set", nargs="+", default=[], metavar="NAME=VALUE",
                        help="down, nod, glance, dark, sun, minutes or measured")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--save", help="file to write everything to, as JSON")
    args = parser.parse_args()
    options = {name: float(value) for name, value in (one.split("=") for one in args.set)}
    head = Settings(nod=options.pop("nod", 0.0), glance=options.pop("glance", 0.0))
    trial = Edge(0, "depth", settings=head, **options)
    numbers = range(args.first, args.first + args.tries)

    with ProcessPoolExecutor(args.jobs) as pool:
        if args.homes:
            trials = [replace(trial, home=n, guard=bool(guard), minutes=options.get("minutes", 3))
                      for guard in args.guard for n in numbers]
            results = list(pool.map(run_home, trials))
        else:
            trials = [replace(trial, home=n, place=place, how=how, guard=bool(guard))
                      for guard in args.guard for place in args.places for how in args.how
                      for n in numbers]
            results = list(pool.map(run_edge, trials, chunksize=4))
    if args.save:
        Path(args.save).write_text(json.dumps(results), encoding="utf-8")

    for guard in args.guard:
        some = [one for one in results if one["guard"] == bool(guard)]
        print("\nWith the edge guard" if guard else "\nWithout it")
        if args.homes:
            minutes = sum(one["minutes"] for one in some)
            stops = [stop for one in some for stop in one["stops"]]
            print(f"  {minutes:.0f} minutes, {sum(one['walked'] for one in some):.0f} m, "
                  f"{sum(len(one['falls']) for one in some)} falls")
            stood = [stop for stop in stops if stop["stood"] > 0.3]
            print(f"  slowed down for nothing {len(stops) / minutes * 10:.1f} times in 10 "
                  f"minutes, {sum(s['long'] for s in stops) / minutes / 60:.1%} of the time")
            print(f"  stood still for nothing {len(stood) / minutes * 10:.1f} times, "
                  f"{np.median([s['stood'] for s in stood] or [0]):.1f} s each:",
                  dict(Counter((stop["why"], stop["near"]) for stop in stood)))
            print(f"  slower for a rug {sum(o['rugs'] for o in some) / minutes / 60:.0%} "
                  "of the time")
            continue
        print(f"  {'fell off, of ' + str(args.tries):14}", *(f"{how:>9}" for how in args.how))
        for place in args.places:
            row = [[one for one in some if (one["place"], one["how"]) == (place, how)]
                   for how in args.how]
            print(f"  {place:14}", *(f"{sum(o['off'] is not None for o in r):9}" for r in row))
        off = sum(one["off"] is not None for one in some)
        print(f"  {off} of {len(some)} fell off, {sum(bool(o['fell over']) for o in some)} fell "
              f"over on top, walked {np.mean([one['walked'] for one in some]):.2f} m each")


if __name__ == "__main__":
    main()
