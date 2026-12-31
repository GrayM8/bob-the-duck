"""Lets him wander by himself when somebody asks for it, and only for a while.

wander.py decides where to walk, and control.py has the same rules for it as for a driver. What is here is when it may:
only after somebody switched it on, never blind and never on a table, and until the time is up. Everything that stops a
driver ends it: Stop, a fall, the battery, a servo's trouble, no pictures. Any push on a stick ends it too.
"""

from collections import deque

import numpy as np

from nearby import Nearby
from wander import Wander

LONGEST = 60  # minutes that one can ask for. The battery lasts about as long

RUGS = "He doesn't know where thick rugs are. Move them or close the door."
STOPS = "Stop works from here and with the button on his back."
TIME_UP = "He wandered for as long as you said."
BLIND = "He doesn't wander without his depth camera's pictures."
ON_A_TABLE = "He doesn't wander on a table."
UNREACHABLE = "He had no network for a minute, so nobody could stop him. He stopped wandering and sat down. Press Carry on, and he gets up."
TOUCHED = "He touched something at his foot, so he steps back and goes round it."
CARRIED = "Somebody picked him up, so he doesn't wander any more."
SAY_FOR = 15.0  # s
ALONE = 60.0  # s without a network, an open page or a controller, until he stops. A page that was only closed is no reason

# In somebody's hand he would go on walking, and then his knees can't tell. But sooner or later he wants to turn, and his
# motion sensor says that he doesn't: when he should have turned by TURN, at FAST or more, and got less than SHARE of it.
# Then he stands for a moment, and his knees say which it is: a hand, or only a glass door that he rubs along.
TURN, FAST, SHARE = 1.5, 0.3, 0.25  # rad, rad/s
LATE = 0.5  # s that he goes on turning, and that it takes him to begin
STAND = 2.5  # s


class Roaming:
    def __init__(self, nearby: Nearby):
        self.wander = Wander(nearby)
        self.on, self.left = False, 0.0  # s
        self.forget_turns()
        self.stand_for = 0.0  # s left
        self.lines, self.say_for = [], 0.0  # what the page says, one after the other, and s left of the first
        self.alone = 0.0  # s that nobody could have reached him

    def start(self, minutes: float):
        self.wander.start_over()
        self.forget_turns()
        self.stand_for = self.alone = 0.0
        self.on, self.left = True, 60 * min(minutes, LONGEST)
        self.say(RUGS, STOPS)

    def end(self, why: str = ""):
        self.on, self.left = False, 0.0
        self.say(*[why] * bool(why))

    def say(self, *lines: str):
        self.lines, self.say_for = list(lines), SAY_FOR

    @property
    def says(self) -> str:
        return self.lines[0] if self.lines else ""

    def forget_turns(self):
        self.turns, self.facing = deque(), None  # how far he should turn and did in every round, in rad, for the last TURN
        self.wanted, self.got, self.slow_for = 0.0, 0.0, LATE  # their sums, and for how many s he hasn't turned fast

    def held(self, turning: float, facing: float, passed: float) -> bool:
        """Whether he wants to turn, in rad/s, and doesn't get around. facing: in rad. Small corrections don't count, because his walk
        drifts as much as those. Nor do pauses: with nothing but air below him the edge guard keeps stopping him."""
        did, self.facing = facing - self.facing if self.facing is not None else 0.0, facing
        self.slow_for = self.slow_for + passed if abs(turning) < FAST else 0.0
        if self.slow_for > LATE:
            return False
        wants = 0.0 if self.slow_for else turning * passed
        if wants * self.wanted < 0:  # only one way counts
            self.turns.clear()
            self.wanted = self.got = 0.0
        self.turns.append((wants, did))
        self.wanted, self.got = self.wanted + wants, self.got + did
        while abs(self.wanted - self.turns[0][0]) >= TURN:
            wants, did = self.turns.popleft()
            self.wanted, self.got = self.wanted - wants, self.got - did
        return abs(self.wanted) >= TURN and self.got / self.wanted < SHARE

    def rest(self, passed: float):
        """While he doesn't wander. Its clock has to go on, because the map notes with it when things moved in."""
        self.wander.now += passed
        self.wander.map.now = self.wander.now
        self.tell(passed)

    def step(self, where, bump: float | None, passed: float, held: float, turning: float, nose: float = 0.0) -> tuple[np.ndarray, float]:
        """How to walk, in m/s and rad/s, and how far up to look, in rad. turning: what he was told last, in rad/s. nose:
        how far he leans ahead, in rad."""
        self.left -= passed
        if self.held(turning, where[2], passed):
            self.stand_for = STAND
            self.forget_turns()
        if self.stand_for > 0:
            self.stand_for -= passed
            self.rest(passed)
            return np.zeros(3), self.wander.head()
        self.tell(passed)
        before = self.wander.touches
        walk = self.wander.step(np.asarray(where, float), bump, passed, held, nose)
        if self.wander.touches > before:
            self.say(TOUCHED)
        return walk, self.wander.head()

    def tell(self, passed: float):
        self.say_for -= passed
        if self.say_for <= 0:
            self.lines, self.say_for = self.lines[1:], SAY_FOR

    def report(self) -> dict:
        return {"on": self.on, "minutes_left": -int(-self.left // 60), "says": self.says}
