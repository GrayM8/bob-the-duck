"""Decides what the robot does with everything it is asked to do.

All the safety is here, on the robot, so it holds whatever a page, a phone or the wifi does:
who may drive, stopping when commands stop coming, speed limits and smooth changes.
"""

import math
import threading
from dataclasses import dataclass

import numpy as np

from blocked import Blocked
from care import Care
from edges import Edges
from nearby import Sight
from roaming import ALONE, BLIND, CARRIED, ON_A_TABLE, TIME_UP, UNREACHABLE, Roaming
from robot import Said, State

# When several want something, the first of these that is still sending gets it. Stop beats
# them all. The app and the wandering exist so far. The app always sends, so while he wanders it only
# gets control by moving a stick, and that ends the wandering.
SOURCES = ("controller", "app", "voice", "wandering")

SILENCE = 0.3  # s without a command until it stops walking
PAUSE = 1.0  # s without a command until the controls have to be let go before it walks on
LATE = 0.5  # s, commands based on older news than this are dropped
CAMERA_RESTS = 10.0  # s without anybody wanting anything, then his depth camera may rest
LIGHT_ALONE = 60.0  # s that the headlamp stays on when nobody drives any more
GIVE_UP = 5.0  # s without a command until somebody else can drive without taking over
CENTRED = 0.05  # controls closer to the middle than this count as let go

# Forward, left and turning left, in m/s and rad/s, and how fast that may change. Slowing down
# may be quicker than speeding up. The walk can go a little faster, but its gears take harder
# hits then: see "How the walk was judged" in training/README.md.
FASTEST = np.array([0.3, 0.15, 0.8])
FASTEST_BACK = 0.1
SPEED_UP = np.array([1.0, 0.6, 4.0])  # per second
SLOW_DOWN = np.array([2.5, 1.0, 8.0])

# m/s, and the same numbers for what the walk was judged to do safely.
OVER_RUGS = 0.25  # when the camera sees the edge of a rug ahead
WANDERING = 0.25

LOOK_LIMIT = np.radians([35, 80])  # up or down, and to either side
LOOK_SPEED = np.radians([50, 100])  # per second


@dataclass
class Wish:
    """What one source wants, each from -1 to 1."""

    walk: np.ndarray
    look: np.ndarray
    heard: float  # when, in s
    ready: bool  # it has let go of the controls since it was last held back

    def __init__(self):
        self.forget()

    def forget(self):
        self.walk, self.look = np.zeros(3), np.zeros(2)
        self.heard = -math.inf
        self.ready = False


@dataclass(frozen=True)
class Orders:
    walk: np.ndarray  # m/s, m/s and rad/s
    look: np.ndarray  # rad, up and left
    rest: str = ""  # "sit" or "let go", instead of both


class Control:
    """Pages call this from the web server's thread, and the robot's thread calls step()."""

    def __init__(self, edges: Edges | None = None):
        """edges: what keeps it from walking off things, if the robot has a depth camera."""
        self.lock = threading.RLock()
        self.edges = edges
        self.roaming = Roaming(edges.nearby) if edges else None  # it needs the same eyes
        self.blocked = Blocked()
        self.care = Care()
        self.wishes = {source: Wish() for source in SOURCES}
        self.driver = None  # whichever page is driving
        self.number = -1  # of its last command
        self.stopped = False
        self.down = False
        self.problem, self.asked, self.saw = "", False, True
        self.watched = False  # whether any page is connected. The server says so
        self.camera_rests, self.idle = False, 0.0  # for how many s nobody has wanted anything
        self.light, self.alone = False, 0.0  # the headlamp, and for how many s nobody has been driving
        self.walk = np.zeros(3)
        self.look = np.zeros(2)
        self.look_goal = np.zeros(2)
        self.last_step = None

    @property
    def wandering(self) -> bool:
        return bool(self.roaming and self.roaming.on)

    # --- What pages can do

    def take(self, page, take_over: bool, now: float) -> bool:
        with self.lock:
            if self.driver not in (None, page) and not take_over:
                return False
            if self.driver is not page:
                self.driver, self.number = page, -1
                self.wishes["app"].forget()
                self.wishes["app"].heard = now - SILENCE  # it has GIVE_UP to say something
            return True

    def let_go(self, page):
        with self.lock:
            if self.driver is page:
                self.driver = None
                self.wishes["app"].forget()

    def drive(self, page, message: dict, now: float) -> bool:
        """Takes a drive message, or drops it: not the driver, out of order or too late."""
        age = now - message["seen"] / 1000
        with self.lock:
            if page is not self.driver or message["number"] <= self.number:
                return False
            if not -0.01 <= age <= LATE:
                return False
            self.number = message["number"]
            walk = [message[key] for key in ("forward", "left", "turn_left")]
            look = [message[key] for key in ("look_up", "look_left")]
            self.wish("app", walk, look, now)
            return True

    def look_ahead(self, page):
        with self.lock:
            if page is self.driver:
                self.look_goal[:] = 0
                self.wishes["app"].look[:] = 0  # the last push may still be in there

    def stop(self):
        with self.lock:
            self.stopped = True
            self.stop_wandering()

    def carry_on(self, page):
        with self.lock:
            if page is self.driver:
                self.confirm()

    def confirm(self):
        """Carry on, also from the keyboard of the robot's own computer."""
        with self.lock:
            if self.care.carry_on():
                self.stopped = False

    def walk_on(self, page):
        """Past what edges.py takes for an edge, for a few seconds and slowly."""
        with self.lock:
            if page is self.driver and self.edges and not self.wandering:
                self.edges.walk_on()

    def on_table(self, page, on: bool):
        """The robot stands on something it can fall off. It stays careful until it is told
        that it doesn't any more, also when it is carried in between."""
        with self.lock:
            if page is self.driver and self.edges:
                self.edges.on_table = on
                if on:
                    self.stop_wandering(ON_A_TABLE)

    def switch_light(self, page, on: bool):
        with self.lock:
            if page is self.driver:
                self.light = on

    def wander(self, page, on: bool, minutes: float):
        """He walks around by himself for a while."""
        with self.lock:
            if page is not self.driver or not self.roaming:
                return
            if not on:
                self.stop_wandering()
            elif not self.saw:
                self.roaming.say(BLIND)
            elif self.edges.on_table:
                self.roaming.say(ON_A_TABLE)
            elif not self.stopped and not self.down:
                self.wishes["wandering"].forget()
                self.roaming.start(minutes)

    def stop_wandering(self, why: str = ""):
        if self.wandering:
            self.roaming.end(why)
            self.wishes["wandering"].forget()
            self.look_goal[:] = 0  # he had looked down

    # --- What the robot does with it

    def wish(self, source: str, walk, look, now: float):
        with self.lock:
            wish = self.wishes[source]
            wish.walk, wish.look = np.clip(walk, -1, 1), np.clip(look, -1, 1)
            wish.heard = now
            if np.abs(wish.walk).max() < CENTRED and not self.stopped and not self.down:
                wish.ready = True
            if source != "wandering" and max(np.abs(wish.walk).max(), np.abs(wish.look).max()) >= CENTRED:
                self.stop_wandering()

    def see(self, sight: Sight):
        """A new picture from the depth camera."""
        with self.lock:
            if self.edges and not self.down:
                self.edges.see(sight)

    def in_charge(self, now: float) -> str | None:
        """The first source that is still sending."""
        if self.wandering:
            return "wandering"
        fresh = (one for one, wish in self.wishes.items() if now - wish.heard < SILENCE)
        return next(fresh, None)

    def step(self, state: State, now: float, said: Said = Said()) -> Orders | None:
        """What to do right now, or None to hold still. Call it about 50 times a second."""
        with self.lock:
            passed = min(now - self.last_step, 0.1) if self.last_step is not None else 0.0
            self.last_step = now
            self.care.step(said, passed)
            if self.care.wants:
                self.stopped = True
            self.down = state.down
            self.rest_camera(state, now, passed)
            self.alone = 0.0 if self.driver is not None else self.alone + passed
            self.light = self.light and self.alone < LIGHT_ALONE
            if self.edges and self.saw and not state.sees:
                self.edges.forget()  # when it sees again, it looks around first
            self.saw = state.sees
            # A servo that he can stand without: he stops until the driver has read it.
            if state.stay or (state.problem and not self.problem and not state.down):
                self.stopped = True
            if state.asks and not self.asked:
                self.stopped = True
            self.problem, self.asked = state.problem, state.asks
            if self.driver is not None and now - self.wishes["app"].heard > GIVE_UP:
                self.let_go(self.driver)

            if self.stopped or self.down:
                self.walk[:] = 0
                self.blocked.forget()
                self.stop_wandering()
                if self.roaming:
                    self.roaming.rest(passed)
                for wish in self.wishes.values():
                    wish.ready = False
                if self.down:  # the head comes up looking straight ahead
                    self.look[:] = self.look_goal[:] = 0
                    if self.edges:
                        self.edges.forget()
                else:
                    self.look_goal[:] = self.look
                if self.care.wants:
                    return Orders(self.walk.copy(), self.look.copy(), self.care.wants)
                return None if self.stopped else Orders(self.walk.copy(), self.look.copy())

            if self.roaming:
                self.roam(state, now, passed)
            for wish in self.wishes.values():
                if now - wish.heard > PAUSE:
                    wish.ready = False
            source = self.in_charge(now)
            wish = self.wishes.get(source)
            walk = np.zeros(3)
            if wish:
                if wish.ready:
                    walk = wish.walk * FASTEST
                    walk[0] = max(walk[0], -FASTEST_BACK)
                self.look_goal += wish.look * LOOK_SPEED * passed
                np.clip(self.look_goal, -LOOK_LIMIT, LOOK_LIMIT, out=self.look_goal)

            if state.rests:  # it takes a moment until its camera is awake
                walk = np.zeros(3)
            look = self.look_goal
            if not state.sees and (source == "wandering" or self.edges and self.edges.on_table):
                if self.edges:
                    self.edges.why = "unseen" if walk.any() else ""
                walk = np.zeros(3)
            elif self.edges and state.sees:
                if state.lifted:
                    self.edges.forget()
                walk = self.edges.limit(walk, state.where, passed)
                if self.edges.look:
                    look = np.clip(self.edges.look, -LOOK_LIMIT, LOOK_LIMIT)
            if state.lifted:
                self.blocked.forget()
            walk = self.blocked.limit(walk, self.walk, state.going, state.where[2])
            most = FASTEST[0]
            if self.edges and self.edges.rug:
                most = min(most, OVER_RUGS)
            if source == "wandering":
                most = min(most, WANDERING)
            walk[:2] *= most / max(np.hypot(*walk[:2]), most)

            braking = (np.abs(walk) < np.abs(self.walk)) | (walk * self.walk < 0)
            self.walk = towards(self.walk, walk, np.where(braking, SLOW_DOWN, SPEED_UP) * passed)
            self.look = towards(self.look, look, LOOK_SPEED * passed)
            return Orders(self.walk.copy(), self.look.copy())

    def rest_camera(self, state: State, now: float, passed: float):
        """His depth camera rests when nobody wants anything, but never where he could fall off something."""
        if not self.edges:
            return
        wishes = [wish for wish in self.wishes.values() if now - wish.heard < SILENCE]
        wanted = any(max(np.abs(wish.walk).max(), np.abs(wish.look).max()) >= CENTRED for wish in wishes)
        careful = self.edges.on_table or self.edges.nearby.careful
        busy = wanted or self.wandering or self.walk.any() or state.lifted or careful
        self.idle = 0.0 if busy else self.idle + passed
        self.camera_rests = self.idle > CAMERA_RESTS

    def roam(self, state: State, now: float, passed: float):
        """What the wandering wants, if it is on. It asks like a driver would."""
        roaming, wish = self.roaming, self.wishes["wandering"]
        if not state.sees or state.lifted:
            self.stop_wandering(CARRIED if state.sees else BLIND)
        reachable = state.online or self.watched or now - self.wishes["controller"].heard < PAUSE
        roaming.alone = 0.0 if reachable else roaming.alone + passed
        if roaming.on and roaming.alone > ALONE:
            self.stop_wandering()
            self.care.want("sit", UNREACHABLE)
        if not roaming.on or not passed:
            roaming.rest(passed)
            return
        bump = self.blocked.way - state.where[2] if self.blocked.way is not None else None
        walk, up = roaming.step(state.where, bump, passed, self.edges.held, self.walk[2], state.nose)
        if roaming.left <= 0:
            self.stop_wandering(TIME_UP)
            return
        if not wish.ready:
            walk = np.zeros(3)  # let go once before walking on, like anybody
        self.wish("wandering", walk / FASTEST, (np.array([up, 0.0]) - self.look_goal) / (LOOK_SPEED * passed), now)

    def held_back(self) -> str:
        if self.blocked.way is not None:
            return "blocked"
        return self.edges.why if self.edges else ""

    def report(self, page, now: float) -> dict:
        """The part of the state message that is about driving, for one page."""
        with self.lock:
            if self.in_charge(now) == "controller":
                driver = "controller"
            elif self.driver is None:
                driver = "nobody"
            else:
                driver = "you" if self.driver is page else "someone else"
            up, left = np.degrees(self.look)
            wish = self.wishes["app"]
            return {
                "driver": driver,
                "stopped": self.stopped,
                "let_go_first": bool(not wish.ready and np.abs(wish.walk).max() >= CENTRED),
                "held_back": self.held_back(),
                "on_table": bool(self.edges and self.edges.on_table),
                "wandering": self.roaming.report() if self.roaming else {"on": False, "minutes_left": 0, "says": ""},
                "look_up": round(float(up), 1),
                "look_left": round(float(left), 1),
            }


def towards(now, goal, most):
    return now + np.clip(goal - now, -most, most)
