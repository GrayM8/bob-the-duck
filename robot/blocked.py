"""Notices that the robot wants to walk and gets nowhere, because something is in its way or holds
it. Then it stands, instead of pushing on and wearing its gears.

It compares the walk it was told with what it really walks, counted from its own steps (steps.py).
At the edge of a rug or after a shove it also stands still for a moment, and that looks the same.
So it waits a second before it believes it. judge_blocked.py measures how well that works.

It sits in control.py, so it is the same for everybody who drives, and for the wandering.
Lengths are in m, angles in rad, times in s, ahead and left are positive.
"""

import math
from collections import deque

import numpy as np

TICK = 0.02  # s


class Blocked:
    """Call limit() 50 times a second."""

    STRIDE = round(0.5 / TICK)  # one left and one right step
    LEAST = 0.06  # m/s, slower walks can't be told from standing
    START = 0.8  # s it has to get going, or to change direction
    SHARE = 0.3  # of the walk it was told. If it gets less than this, it gets nowhere
    # The same to the side. At a wall walk v2's feet slide there, and that counts as walking. It fits only a walk that
    # goes sideways about as fast as it is told: test_steps.py says so if a new one doesn't.
    SIDEWAYS = 0.7
    FOR = 1.0  # s that has to last
    AWAY = math.radians(60)  # this far off the way it was blocked is another direction

    def __init__(self):
        self.forget()

    def forget(self):
        """After a fall or a stop."""
        self.way = None  # where the thing is, by the robot's own compass, or None
        self.start_over()

    def start_over(self):
        self.told, self.gone = deque(maxlen=self.STRIDE), deque(maxlen=self.STRIDE)
        self.walking = self.stuck = 0.0  # s

    def limit(self, wanted: np.ndarray, told: np.ndarray, going, facing: float) -> np.ndarray:
        """As much of the wanted walk as makes sense: ahead and left in m/s, turning in rad/s.

        told: how it was told to walk until now. going: how it really went, ahead and left, or
        None if nobody knows."""
        if self.way is None and going is not None:
            self.feel(np.array(told[:2]), np.array(going), facing)
        if self.way is not None:
            speed = math.hypot(*wanted[:2])
            off = math.atan2(wanted[1], wanted[0]) + facing - self.way
            if speed < self.LEAST / 2 or abs(math.remainder(off, 2 * math.pi)) > self.AWAY:
                self.forget()  # it was let go, or goes another way
        if self.way is None:
            return wanted
        return np.array([0.0, 0.0, wanted[2]])  # turning is how it gets another direction

    def feel(self, told: np.ndarray, going: np.ndarray, facing: float):
        speed = np.hypot(*told)
        if speed < self.LEAST or (self.told and told @ self.told[-1] < 0.5 * speed * np.hypot(*self.told[-1])):
            self.start_over()
        if speed < self.LEAST:
            return
        self.told.append(told)
        self.gone.append(going)
        self.walking += TICK
        if self.walking < self.START:
            return
        told, gone = np.mean(self.told, axis=0), np.mean(self.gone, axis=0)
        share = self.SHARE + (self.SIDEWAYS - self.SHARE) * told[1] ** 2 / (told @ told)
        self.stuck = self.stuck + TICK if gone @ told < share * (told @ told) else 0.0
        if self.stuck >= self.FOR:
            # What is missing is what the thing takes away: along a wall it still slides.
            ahead, missing = math.atan2(told[1], told[0]), told - gone
            side = math.remainder(math.atan2(missing[1], missing[0]) - ahead, 2 * math.pi)
            self.way = facing + ahead + max(-self.AWAY / 2, min(self.AWAY / 2, side))
            self.start_over()
