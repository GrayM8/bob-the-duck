"""Lets the simulated robot wander through many furnished homes and counts what goes wrong.

    uv run judge_wander.py                       # the depth camera, with and without the small one
    uv run judge_wander.py --with depth --homes 10 --minutes 2
    uv run judge_wander.py --set speed=0.3 down=25    # try other settings
    uv run judge_wander.py --with depth --sole v2.1   # count hard hits on the gears, much slower

Does a new walk get over the edges of rugs and sills as well as the one in use, and is it as easy
on the gears? Run this with --save old.json first, then with the new walk as training/walk.onnx
and --against old.json. Everything else has to stay as it was, because heavier parts alone give
more hard hits:

    uv run judge_wander.py --with depth --sole v2.1 --homes 96 --first 900 --minutes 4 --set stroll=1 rugs=8 sills=8

With --sole that takes hours, and without it the answer can be wrong: walk v2 never falls there.

It drives through the same rules and speed limits as somebody at the web page.
"""

import argparse
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

import mujoco
import numpy as np

from control import FASTEST, LOOK_SPEED, Control
from edges import Edges
from robot import State
from senses import Senses  # finds the training folder too
from steady import Steady
from unlike import Unlike
from wander import Settings, Wander

import rooms
from judge import strain
from sensors import World, mount
from sim import SIM_DT, STEPS_PER_TICK, TICK, build_model, our_robot
from sole import SOLES, STEPS, fit

SETS = {
    "depth": ["depth camera"],
    "depth+small": ["depth camera", "small sensor"],
    "small": ["small sensor"],
    "blind": [],  # only feels bumps
}
# It may walk over these, so touching them is no bump.
FLAT = ("rug", "sill", "cable", "sunlight", "ground")
AGAIN = 3.0  # s without touching before the same kind of thing counts as a new bump
STUCK = 20.0, 0.15  # s in which it got no further than this many m
HARD_HIT = 3.0  # N·m on a leg servo's gears, which wears them out
HELD = math.radians(7), 1.0, 0.3  # its nose is down by more than this for longer than so many s, with gaps of up to so many
TIP = 6.0, 4.0  # degrees it leans any way. Below the second, that lean is over
MORE = 1.5  # times as often as with the walk in use, a new one may turn back at an edge


@dataclass(frozen=True)
class Trial:
    home: int
    sensors: str
    minutes: float = 5.0
    down: float = 15.0  # degrees the depth camera is tilted in the head. nod adds to it.
    small_down: float = 15.0  # and the small sensor
    steady: bool = True  # the neck counters the sway of the body
    measured: bool = True  # servos that move like real ones did, see training/servo.py
    tape: bool = False  # across the glass door
    dark: bool = False  # everything black or shiny
    stroll: bool = False  # the person walks about
    busy: bool = False  # and keeps walking past its feet
    sun: bool = False  # bright patches on the floor in which the camera sees nothing
    rugs: float = 0.0  # mm that rugs are thick, 0 for all kinds
    sills: float = 0.0  # mm that the sill in the doorway is high, 0 for none
    page: bool = False  # started like from the page, through roaming.py, instead of by tick() below
    guard: bool = True  # whether edges.py keeps it from walking off things
    sole: str | None = None  # a version in training/sole.py instead of MuJoCo's floor
    unlike: Unlike = Unlike()  # what is different about the robot
    settings: Settings = Settings()
    options: dict = field(default_factory=dict)


@dataclass
class Bump:
    kind: str
    stuff: str
    part: str  # of the robot
    when: float
    speed: float  # m/s when they touched
    side: float  # degrees from straight ahead, by where it was touched
    moving: bool  # the person's foot was on its way when they touched
    doing: str  # what the robot was doing: walking, curving, turning...
    last: float  # s, when they last touched
    push: float = 0.0  # N, the hardest 10 ms
    recent: np.ndarray = field(default_factory=lambda: np.zeros(5))


class Wandering:
    """One robot in one home. Call tick() until you have seen enough."""

    def __init__(self, trial: Trial, home: rooms.Home | None = None):
        self.trial = trial
        self.home = home or rooms.make_home(
            trial.home, trial.tape, trial.dark, trial.sun, trial.rugs / 1000, trial.sills / 1000
        )
        self.person = None
        if (trial.stroll or trial.busy) and self.home.standing:
            self.person = (rooms.Busy if trial.busy else rooms.Stroll)(self.home, trial.home)
        names = SETS[trial.sensors]

        def furnish(spec):
            for name in names:
                down = trial.down if name == "depth camera" else trial.small_down
                mount(spec, name, math.radians(down))
            rooms.furnish(spec, self.home)
            if trial.sole:
                fit(spec, forward)
            trial.unlike.build(spec)

        robot = our_robot()
        forward = robot["feet_forward"] / 1000
        robot["servo"]["model"] = "measured" if trial.measured else "datasheet"
        trial.unlike.robot(robot)
        self.bob = bob = trial.unlike.bob(build_model(robot, furnish), robot)
        if trial.sole:
            bob.model.opt.timestep = SIM_DT / STEPS
            bob.soles = trial.unlike.soles(bob, trial.sole, forward, self.rug_height)
        rooms.stand_at(bob, *self.home.start)
        self.world = World(self.home)
        self.senses = Senses(bob, self.world, names, trial.home, trial.options)
        trial.unlike.fool(self.senses, trial.home)
        self.edges = Edges()
        guard = trial.guard and "depth camera" in names  # it needs to see the floor
        self.control = Control(self.edges if guard else None)
        self.wander = Wander(self.edges.nearby, trial.settings)
        if not trial.unlike.nose_rule:
            self.wander.TIPS = math.inf
        if trial.page:
            self.control.roaming.wander = self.wander
            self.control.take(self, True, 0.0)
        else:
            self.control.roaming = None
        self.steady = Steady()
        self.thing = np.full(bob.model.ngeom, -1)  # which thing a shape is, or -1
        for i in range(len(self.home.things)):
            self.thing[bob.model.geom(f"home {i}").id] = i
        self.bumps, self.touching = [], {}
        self.falls, self.rescues, self.down_for = [], 0, 0.0
        self.path, self.stuck, self.stuck_since = [], 0, None
        self.stuck_for, self.waited_for = 0, 0  # s he stood stuck although there was a way out, and until there was room
        self.now, self.was_down = 0.0, False
        self.spent, self.hits = Counter(), Counter()  # s and hard hits, by what it was doing
        self.hangs, self.hanging = [], False  # when it got nowhere although it touched nothing
        self.crossed, self.on_it = 0, False  # how often it stepped onto a rug or a sill
        self.gave_up, self.was_doing = 0, ""  # how often it stepped back from one it hung at
        self.by_nose = 0  # and how often of these because its nose went down twice there
        self.over = False  # which of its gears carry more than HARD_HIT
        self.held, self.leaning = [], None  # s that somebody's shoe held it with its nose down
        self.tips, self.tip = [], 0.0  # degrees, the most of every time it leaned more than TIP

    def tick(self):
        bob = self.bob
        if self.person:
            self.person.tick(TICK, bob.position)
            self.person.show(bob.model, bob.data)
            self.person.show(self.world.model, self.world.data)
            mujoco.mj_kinematics(self.world.model, self.world.data)
        for sight in self.senses.tick():
            if not bob.down:
                self.edges.see(sight)
        where = self.senses.where
        if bob.down:
            if not self.was_down:
                self.falls.append((self.now, self.near()))
            self.edges.forget()
        if self.trial.page:  # roaming.py asks for the walk
            self.control.wish("app", [0, 0, 0], [0, 0], self.now)
            if not bob.down and not self.control.wandering:
                self.control.wander(self, True, 60)
        else:
            self.ask(where)
        self.was_down = bob.down

        state = State("fallen" if bob.down else "walking", 0, 0, 0, "", 0, tuple(where), tuple(self.senses.going), self.bob.nose)
        orders = self.control.step(state, self.now)
        bob.drive(*orders.walk)
        look = np.array([0, *orders.look, 0])
        if bob.down:
            self.steady.reset()
        elif self.trial.steady:
            turning, down, *_ = bob.sense()
            bob.head_pose[:] = self.steady.step(look, down, turning, orders.walk[2])
        else:
            bob.head_pose[:] = look

        bob.think()
        for _ in range(STEPS_PER_TICK):
            bob.step()
            self.touch()
            self.count_hits()
        self.now += TICK
        self.keep_track()

    def ask(self, where: np.ndarray):
        """What roaming.py does on the robot, here for whatever drive() is."""
        walk, up = np.zeros(3), 0.0
        if not self.bob.down:
            if self.was_down:
                self.wander.start_over()
            walk, up = self.drive(where)
        if not self.control.wishes["wandering"].ready:
            walk = np.zeros(3)  # after a fall, let go once before walking on, like anybody
        look = [(up - self.control.look_goal[0]) / (LOOK_SPEED[0] * TICK), 0]
        self.control.wish("wandering", walk / FASTEST, look, self.now)

    def drive(self, where: np.ndarray) -> tuple[np.ndarray, float]:
        """How to walk, and how far up to look."""
        way = self.control.blocked.way
        bump = way - where[2] if way is not None else None
        return self.wander.step(where, bump, TICK, self.edges.held, self.bob.nose), self.wander.head()

    # --- What really happens, which the robot doesn't know

    def rug_height(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """How high the floor is at these places, in mm, for the soft soles."""
        high = 0.0 * x
        for rug in (thing for thing in self.home.things if thing.kind in ("rug", "sill")):
            c, s = math.cos(rug.turn), math.sin(rug.turn)
            dx, dy = x - rug.at[0], y - rug.at[1]
            on = (abs(c * dx + s * dy) < rug.half[0]) & (abs(c * dy - s * dx) < rug.half[1])
            high = np.where(on, 2000 * rug.half[2], high)
        return high

    def count_hits(self):
        doing = "getting up" if self.bob.down else self.wander.doing
        over = strain(self.bob) > HARD_HIT
        self.hits[doing] += int((over & ~np.bool_(self.over)).sum())
        self.spent[doing] += SIM_DT
        self.over = over

    def touch(self):
        """Notes everything the robot touches, and how hard."""
        data = self.bob.data
        pairs = data.contact.geom[: data.ncon]
        things = self.thing[pairs].max(axis=1) if len(pairs) else np.empty(0, int)
        push, force = {}, np.zeros(6)
        for i in np.flatnonzero(things >= 0):
            kind = self.home.things[things[i]].kind
            if kind not in FLAT:
                mujoco.mj_contactForce(self.bob.model, data, i, force)
                push[kind] = push.get(kind, 0.0) + force[0]
                if kind not in self.touching:
                    self.touching[kind] = self.first_touch(things[i], pairs[i], data.contact.pos[i])
        self.pushing = sum(push.values())
        for kind, bump in list(self.touching.items()):
            bump.recent = np.append(bump.recent[1:], push.get(kind, 0.0))
            bump.push = max(bump.push, bump.recent.mean())
            if kind in push:
                bump.last = self.now
            elif self.now - bump.last > AGAIN:
                del self.touching[kind]

    def first_touch(self, thing: int, pair: np.ndarray, place: np.ndarray) -> Bump:
        model, bob = self.bob.model, self.bob
        shape = pair[0] if self.thing[pair[0]] < 0 else pair[1]
        body = model.geom_bodyid[shape]
        while not model.body_dofnum[body] and model.body(body).name != "trunk_assembly":
            body = model.body_parentid[body]
        off = place - bob.position
        side = math.degrees(math.atan2(off[1], off[0]) - bob.heading)
        what = self.home.things[thing]
        bump = Bump(
            what.kind, what.stuff, model.body(body).name, self.now,
            float(np.hypot(*bob.data.qvel[:2])), (side + 180) % 360 - 180,
            bool(what.kind == "person" and self.person and self.person.swing),
            self.wander.doing, self.now,
        )
        self.bumps.append(bump)
        return bump

    def edge(self) -> tuple[str, float]:
        """The rug or sill whose edge is nearest, and how far its middle is from that, in m.
        Less than 0 when it stands on it."""
        x, y = self.bob.position[:2]
        nearest = "open floor", math.inf
        for thing in self.home.things:
            if thing.kind in ("rug", "sill"):
                c, s = math.cos(thing.turn), math.sin(thing.turn)
                dx, dy = x - thing.at[0], y - thing.at[1]
                along, beside = abs(c * dx + s * dy), abs(c * dy - s * dx)
                beyond = max(along - thing.half[0], beside - thing.half[1])
                if abs(beyond) < abs(nearest[1]):
                    nearest = thing.kind, beyond
        return nearest

    def near(self) -> str:
        """What it touches as it falls, or else what stands nearest: the likely cause."""
        if self.touching:
            return next(iter(self.touching))
        x, y = self.bob.position[:2]
        return min(self.home.things, key=lambda t: distance_to(t, x, y)).kind

    def nose(self) -> float:
        """How far it really leans ahead, in rad, whatever its motion sensor says."""
        return math.asin(max(-1.0, min(1.0, -float(self.bob.data.body("base").xmat[6]))))

    def count_tips(self):
        lean = math.degrees(math.acos(min(self.bob.upright, 1.0)))
        if lean > TIP[0]:
            self.tip = max(self.tip, lean)
        elif self.tip and lean < TIP[1]:
            self.tips.append(self.tip)
            self.tip = 0.0

    def count_held(self):
        down, longer, gap = HELD
        if self.nose() > down and not self.bob.fallen:
            began, _, touched = self.leaning or (self.now, 0, False)
            self.leaning = began, self.now, touched
        if self.leaning:
            began, last, touched = self.leaning
            self.leaning = began, last, touched or "person" in self.touching
            if self.bob.fallen or self.now - last > gap:
                if self.leaning[2] and last - began > longer:
                    self.held.append(last - began)
                self.leaning = None

    def keep_track(self):
        bob = self.bob
        self.count_held()
        self.count_tips()
        self.down_for = self.down_for + TICK if bob.down else 0.0
        if self.down_for > bob.PATIENCE:
            self.rescues += 1
            rooms.stand_at(bob, *self.home.start)
            self.senses.last = bob.position[:2], bob.heading
            self.down_for = 0.0
        self.path.append((*bob.position[:2], bob.heading))
        near, beyond = self.edge()
        blocked = self.control.blocked.way is not None
        if blocked and not self.hanging and not self.touching:
            self.hangs.append((self.now, near if abs(beyond) < 0.2 else "open floor"))
        self.hanging = blocked
        doing, before = self.wander.doing, self.was_doing
        if doing == "backing off" != before and abs(beyond) < 0.2 and not self.touching:
            self.gave_up += 1
            self.by_nose += self.wander.now - self.wander.tipped[2] < 0.1
        self.was_doing = doing
        self.crossed += (beyond < 0) and not self.on_it
        self.on_it = beyond < 0
        many = round(STUCK[0] / TICK)
        if len(self.path) > many and len(self.path) % 50 == 0:
            recent = np.array(self.path[-many::25])[:, :2]
            still = np.ptp(recent, axis=0).max() < STUCK[1]
            if still and self.stuck_since is None:
                self.stuck, self.stuck_since = self.stuck + 1, self.now
            elif not still:
                self.stuck_since = None
            if self.stuck_since is not None and still and not bob.down:
                way_out = self.way_out() >= self.wander.settings.enough
                self.stuck_for += way_out
                self.waited_for += not way_out

    def way_out(self) -> float:
        """How far he could really walk on from here in the best direction, whatever he believes: between the furniture
        and the person's shoes as they stand."""
        x, y, _ = self.bob.position
        things = [outline(t.at[:2], floor_half(t), t.turn) for t in self.home.things
                  if t.kind not in (*FLAT, "person") and t.at[2] - low_half(t) < 0.44]
        for foot in self.person.feet if self.person else []:
            ahead = np.array([math.cos(foot[2]), math.sin(foot[2])])
            things.append(outline(foot[:2] + 0.05 * ahead, (0.14, 0.05), foot[2]))
        points = np.concatenate(things) - (x, y)
        points = points[np.hypot(*points.T) < 2.2]
        off = self.senses.where[2] - self.bob.heading  # his own compass is a little off
        c, s = math.cos(off), math.sin(off)
        points = points @ np.array([[c, s], [-s, c]])
        wander, here = self.wander, self.senses.where
        wander.in_the_way = lambda *_: (points, np.zeros(len(points)))
        free, _ = wander.look_along(here[0], here[1])
        del wander.in_the_way
        return float(free.max())


def distance_to(thing, x: float, y: float) -> float:
    c, s = math.cos(thing.turn), math.sin(thing.turn)
    dx, dy = x - thing.at[0], y - thing.at[1]
    along, beside = abs(c * dx + s * dy), abs(-s * dx + c * dy)
    half = floor_half(thing)
    return math.hypot(max(along - half[0], 0), max(beside - half[1], 0))


def floor_half(thing) -> tuple:
    """Half its length and width on the floor."""
    if thing.shape == rooms.BOX:
        return thing.half[:2]
    return (thing.half[1], thing.half[0]) if thing.lying else (thing.half[0], thing.half[0])


def outline(at, half, turn: float) -> np.ndarray:
    """Points round a rectangle, at most 3 cm apart."""
    x, y = (np.linspace(-1, 1, int(each / 0.015) + 2) * max(each, 0.005) for each in half)
    sides = [np.stack([x, 0 * x + y[i]], 1) for i in (0, -1)] + [np.stack([0 * y + x[i], y], 1) for i in (0, -1)]
    c, s = math.cos(turn), math.sin(turn)
    return np.concatenate(sides) @ np.array([[c, s], [-s, c]]) + np.asarray(at)


def reachable(home: rooms.Home, cell: float = 0.1) -> np.ndarray:
    """Middles of all the squares of floor the robot could get to, 0.17 m from everything."""
    west, east, south, north = home.size
    xs, ys = np.arange(west + cell / 2, east, cell), np.arange(south + cell / 2, north, cell)
    solid = [t for t in home.things if t.kind not in FLAT and t.at[2] - low_half(t) < 0.44]
    free = np.array([[all(distance_to(t, x, y) > 0.17 for t in solid) for y in ys] for x in xs])
    x, y, _ = home.start
    todo, found = [(int((x - west) / cell), int((y - south) / cell))], set()
    while todo:
        i, j = one = todo.pop()
        if one in found or not (0 <= i < len(xs) and 0 <= j < len(ys)) or not free[i, j]:
            continue
        found.add(one)
        todo += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    return np.array([(xs[i], ys[j]) for i, j in sorted(found)])


def low_half(thing) -> float:
    if thing.lying:
        return thing.half[0]
    return thing.half[2] if thing.shape == rooms.BOX else thing.half[1]


def run(trial: Trial) -> dict:
    one = Wandering(trial)
    for _ in range(round(trial.minutes * 60 / TICK)):
        one.tick()
    path = np.array(one.path)[::10, :2]
    floor = reachable(one.home)
    close = np.array([np.hypot(*(path - spot).T).min() < 0.2 for spot in floor])
    return {
        "home": trial.home,
        "sensors": trial.sensors,
        "minutes": trial.minutes,
        "bumps": [
            {key: value for key, value in vars(bump).items() if key not in ("last", "recent")}
            for bump in one.bumps
        ],
        "falls": one.falls,
        "held": one.held,
        "tips": one.tips,
        "rescues": one.rescues,
        "stuck": one.stuck,
        "stuck for": int(one.stuck_for),
        "waited for room": int(one.waited_for),
        "hangs": one.hangs,
        "crossed": int(one.crossed),
        "gave up": one.gave_up,
        "by nose": int(one.by_nose),
        "spent": one.spent,
        "hits": one.hits,
        "walked": float(np.hypot(*np.diff(np.array(one.path)[::25, :2], axis=0).T).sum()),
        "covered": float(close.sum() * 0.01),
        "floor": float(len(floor) * 0.01),
    }


# --- Many homes at once


def rate(results: list[dict], count, per: str = "minutes") -> tuple[float, float, float]:
    """Events per 10 minutes (or per 100 m walked), with the range that holds in 95 % of
    random picks of the same number of homes."""
    events = np.array([count(one) for one in results], float)
    amount = np.array([one[per] for one in results], float) / (10 if per == "minutes" else 100)
    picks = np.random.default_rng(0).integers(0, len(results), (4000, len(results)))
    many = events[picks].sum(axis=1) / amount[picks].sum(axis=1)
    return events.sum() / amount.sum(), *np.percentile(many, [2.5, 97.5])


def report(name: str, results: list[dict]):
    def bumps(test=lambda bump: True):
        return lambda one: sum(test(bump) for bump in one["bumps"])

    def glass(bump):
        return bump["kind"] == "glass door"

    def show(label, value, unit=""):
        print(f"  {label:34}{value[0]:7.2f}   ({value[1]:.2f} to {value[2]:.2f}) {unit}")

    def hard(bump):
        return bump["push"] > 20 and not glass(bump)

    minutes = sum(one["minutes"] for one in results)
    speed = sum(one["walked"] for one in results) / minutes / 60
    covered = np.mean([one["covered"] / one["floor"] for one in results])
    print(f"\n{name}: {len(results)} homes, {minutes:.0f} minutes")
    show("bumps in 10 min, without glass", rate(results, bumps(lambda b: not glass(b))))
    show("  of these harder than 20 N", rate(results, bumps(hard)))
    show("bumps in 100 m, without glass", rate(results, bumps(lambda b: not glass(b)), "walked"))
    show("bumps into the glass door in 10 min", rate(results, bumps(glass)))
    show("falls in 10 min", rate(results, lambda one: len(one["falls"])))
    show("held by a shoe in 10 min", rate(results, lambda one: len(one["held"])))
    show("times stuck in 10 min", rate(results, lambda one: one["stuck"]))
    show("  s stuck in 10 min, with a way out", rate(results, lambda one: one.get("stuck for", 0)))
    show("  s waiting until there was room", rate(results, lambda one: one.get("waited for room", 0)))
    show("hangs in 10 min, touching nothing", rate(results, lambda one: len(one["hangs"])))
    pushes = [bump["push"] for one in results for bump in one["bumps"]] or [0]
    print(f"  how hard, middle and worst        {np.median(pushes):7.0f} N {max(pushes):.0f} N")
    print(f"  average speed                     {speed:7.2f} m/s")
    print(f"  share of the floor it got to      {covered:7.0%}")
    kinds = Counter(bump["kind"] for one in results for bump in one["bumps"])
    print("  what it bumped into:", ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
    causes = Counter(near for one in results for _, near in one["falls"])
    print("  what it fell near:", ", ".join(f"{k} {n}" for k, n in causes.most_common()) or "-")
    spots = Counter(near for one in results for _, near in one["hangs"])
    print("  what it hung near:", ", ".join(f"{k} {n}" for k, n in spots.most_common()) or "-")
    print("  rugs and sills it stepped onto:", sum(one["crossed"] for one in results),
          "and where it turned back:", sum(one["gave up"] for one in results),
          "of these because its nose went down:", sum(one.get("by nose", 0) for one in results))
    show("hard hits on the gears in 10 min", rate(results, lambda one: sum(one["hits"].values())))
    spent = sum((Counter(one["spent"]) for one in results), Counter())
    hits = sum((Counter(one["hits"]) for one in results), Counter())
    for doing, long in spent.most_common():
        print(f"    {doing:12} {long / sum(spent.values()):4.0%} of the time, "
              f"{hits[doing] / long * 60:4.0f} a minute, {hits[doing]:6} in all")


def turned_back(results: list[dict]) -> tuple[int, int]:
    """At how many edges of rugs and sills it turned back, and how many it came to."""
    back = sum(one["gave up"] for one in results)
    return back, back + sum(one["crossed"] for one in results)


def as_good(new: list[dict], old: list[dict]) -> bool:
    """Whether a new walk falls no more often than the old one, turns back at edges at most half
    again as often, and hits the gears no harder."""
    if [(one["home"], one["minutes"], one["sensors"]) for one in new] != [
        (one["home"], one["minutes"], one["sensors"]) for one in old
    ]:
        raise SystemExit("These runs can't be compared: they weren't in the same homes for as long.")
    (back, edges), (old_back, old_edges) = turned_back(new), turned_back(old)
    hits, old_hits = (rate(some, lambda one: sum(one["hits"].values()))[0] for some in (new, old))
    falls, old_falls = (sum(len(one["falls"]) for one in some) for some in (new, old))
    over = back * old_edges <= MORE * old_back * edges
    print(f"\n  falls {falls}, before {old_falls}:", "good enough" if falls <= old_falls else "too many")
    print(f"  turned back at {back} of {edges} edges, before at {old_back} of {old_edges}:",
          "good enough" if over else "too often")
    print(f"  hard hits in 10 min {hits:.0f}, before {old_hits:.0f}:",
          "good enough" if hits <= old_hits else "too many")
    return falls <= old_falls and over and hits <= old_hits


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--with", dest="sensors", nargs="+", choices=SETS,
                        default=["depth", "depth+small"])
    parser.add_argument("--homes", type=int, default=20)
    parser.add_argument("--first", type=int, default=0, help="number of the first home")
    parser.add_argument("--minutes", type=float, default=5, help="in each home")
    parser.add_argument("--set", nargs="+", default=[], metavar="NAME=VALUE",
                        help="settings of the wandering, or stroll, dark, tape, rugs, sills, down, measured, and page=1: started like from the page")
    parser.add_argument("--rate", type=int, help="pictures a second from the depth camera")
    parser.add_argument("--no-glass", action="store_true",
                        help="let the small sensor look through glass even head-on")
    parser.add_argument("--sole", choices=list(SOLES),
                        help="stand on springs like this version of the sole")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--save", help="file to write everything to, as JSON")
    parser.add_argument("--against", metavar="FILE",
                        help="what --save wrote with the walk in use. Fails if the new one is worse")
    args = parser.parse_args()

    wander, other = {}, {}
    for one in args.set:
        name, value = one.split("=")
        (wander if name in Settings.__dataclass_fields__ else other)[name] = float(value)
    options = {"small sensor": {"glass": not args.no_glass}}
    if args.rate:
        options["depth camera"] = {"rate": args.rate}
    trial = Trial(0, "", args.minutes, settings=Settings(**wander), options=options,
                  sole=args.sole, **other)
    homes = range(args.first, args.first + args.homes)
    trials = [replace(trial, home=home, sensors=name) for name in args.sensors for home in homes]
    with ProcessPoolExecutor(args.jobs) as pool:
        results = list(pool.map(run, trials))
    for name in args.sensors:
        report(name, [one for one in results if one["sensors"] == name])
    if args.save:
        Path(args.save).write_text(json.dumps(results), encoding="utf-8")
    if args.against and not as_good(results, json.loads(Path(args.against).read_text("utf-8"))):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
