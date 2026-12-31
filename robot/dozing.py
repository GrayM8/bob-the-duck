"""Lets his legs doze while nobody wants anything from him: the walk's policy pauses, and his servos hold still.

First his legs keep the goals they had. Then every goal creeps towards where its joint is, until the joint starts to
give: the friction in the gears then carries most of him, and the motors stay cool. The first sign of a touch wakes
him, and the policy goes on from what it has felt all along.

Angles in rad, in the order of mind.LEGS.
"""

import math

import numpy as np

TICK = 0.02  # s between two calls of Dozing.step()


class Dozing:
    AFTER = 3.0  # s of quiet before he dozes off
    # What wakes him, and what doesn't count as quiet
    SPIN = 0.1  # rad/s that his body turns, around any axis
    LEAN = math.radians(1.0)  # from how he leaned when it got quiet
    PUSHED = math.radians(1.0)  # the same for each joint of his legs
    LOOK = math.radians(10)  # and for where his head should point
    EASE = math.radians(0.5)  # rad/s that a goal creeps
    GIVE = math.radians(0.15)  # a joint that has moved so far gives
    BACK = math.radians(0.5)  # then its goal goes back by so much and stays there

    def __init__(self):
        self.wake()

    def wake(self):
        self.quiet = 0.0  # s
        self.goals = self.since = self.eased = None

    @property
    def asleep(self) -> bool:
        return self.eased is not None

    def step(self, allowed: bool, down, turning, angles, look, goals) -> np.ndarray | None:
        """Goals for his legs while he dozes, or None. goals: the policy's last ones."""
        now = np.array(down), np.array(angles), np.array(look)
        if not allowed or np.abs(turning).max() > self.SPIN or self.since and self.moved(*now):
            self.wake()
            return None
        if self.since is None:
            self.since, self.goals = now, goals.copy()
        self.quiet += TICK
        if self.quiet < self.AFTER:
            self.goals += (goals - self.goals) * TICK / 0.5
            return None
        if self.eased is None:
            self.eased, self.lay, self.end = self.goals.copy(), now[1], np.full(len(goals), np.nan)
        gives = np.isnan(self.end) & (np.abs(now[1] - self.lay) > self.GIVE)
        back = np.clip(self.goals - self.eased, -self.BACK, self.BACK)
        self.end = np.where(gives, self.eased + back, self.end)
        aim = np.where(np.isnan(self.end), now[1], self.end)
        self.eased += np.clip(aim - self.eased, -self.EASE * TICK, self.EASE * TICK)
        return self.eased

    def moved(self, down, angles, look) -> bool:
        before, joints, looked = self.since
        return (
            np.linalg.norm(down - before) > self.LEAN
            or np.abs(angles - joints).max() > self.PUSHED
            or np.abs(look - looked).max() > self.LOOK
        )
