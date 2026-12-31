"""Keeps him going straight.

Every walk turns a little by itself, and differently on every floor. The motion sensor feels that,
so this asks the walk to turn the other way. It does so slowly, because he also swings a little with
every step, and the walk shouldn't answer that.

It only helps him go straight. When he is told to turn, or somebody turns him by hand, it does
nothing, and goes on from wherever he looks after that.
"""

import numpy as np

TICK = 0.02  # s between two calls of Course.step()


class Course:
    GAIN = 1.0  # rad/s of turning for every rad off course
    SMOOTH = 0.5  # s, about one step of each foot
    MOST = 0.2  # rad/s it asks for. The fastest drift we saw was 0.12
    STRAIGHT = 0.05  # rad/s, told to turn faster than this he isn't going straight
    BY_HAND = 0.4  # rad/s. Smoothed over a step he never turns faster than 0.27 by himself

    def __init__(self):
        self.turns = 0.0  # rad/s, smoothed
        self.start()

    def start(self):
        self.off = 0.0  # rad, how much further to the left he should look
        self.more = 0.0  # rad/s

    def step(self, asked: float, turning: float) -> float:
        """How fast to ask the walk to turn left. asked: what he is told. turning: how fast he does, from the
        motion sensor. All in rad/s."""
        self.turns += (turning - self.turns) * TICK / self.SMOOTH
        if abs(asked) > self.STRAIGHT or abs(self.turns) > self.BY_HAND:
            self.start()
            return asked
        most = self.MOST / self.GAIN
        self.off = float(np.clip(self.off + (asked - turning) * TICK, -most, most))
        self.more += (self.GAIN * self.off - self.more) * TICK / self.SMOOTH
        return asked + self.more
