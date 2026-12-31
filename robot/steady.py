"""Keeps the head calm while the body sways under it.

The head leans the same way as the body, only less, and never the other way, which looks odd. For
that the neck turns against the body's lean, around whatever direction somebody wants to look in. A
lean forward or back that stays, because the walk holds the body that way, it takes out fully but slowly. It
is a plain formula, once every 20 ms: from which way is down, how fast the body turns and the
wanted neck angles to the neck angles for the servos. Servos and sensors are late, so it aims
for where the body will be a moment later.

The same formula runs on the robot, in the simulator and, for thousands of robots at once, in
the training. It takes numpy arrays, or torch tensors with xp=torch, or a single robot's with xp=Plain,
which is ten times as fast for one. The last axis is the sensor's x, y, z or the four neck joints. Angles in rad, left, back and up are positive, tilting
to the left too.
"""

import math
from dataclasses import dataclass

import numpy as np

# How far the head may lean and tilt before its shell meets the neck: hardware/body/README.md
TILT, NOD = 0.524, 0.785  # as far as these joints turn
TURN = 1.9
TICK = 0.02  # s between two calls of Steady.step()
BACK, FRONT, BOTH = np.radians([30, 55, 60]).tolist()


class Plain:
    """What the formula needs of numpy, for plain numbers."""

    cos, sin, abs, minimum, maximum, stack = math.cos, math.sin, abs, min, max, staticmethod(lambda parts, _: np.array(parts))

    @staticmethod
    def clip(value, low, high):
        value = value if low is None or value > low else low
        return value if high is None or value < high else high

    @staticmethod
    def where(this, yes, no):
        return yes if this else no


@dataclass(frozen=True)
class Settings:
    """How much to counter for each way the body moves, and how early. Aiming ahead makes quick
    movements count more: at the rhythm of our steps, 0.2 counters about 0.3 of the lean. Our walk
    hardly sways, so more would only make the head look stiff. From about 0.5 on, it would lean
    against the body if the servos are quicker than we think. training/level_head.py measures it."""

    tilt: float = 0.2  # leaning left and right
    nod: float = 0.2  # leaning forward and back
    turn: float = 0.0  # swinging around its course with every step. Ours hardly does
    ahead: float = 0.15  # s
    lasting: float = 1.0  # leaning forward or back all the time, as every walk does a little


def steady(look, down, turning, swung, want=Settings(), xp=np, leans=0.0):
    """The neck angles for the servos: neck, nod, turn and tilt.

    look: the wanted ones, in the same order. down: which way is down, seen from the body, 1 long.
    turning: how fast the body turns, in rad/s, from the gyro. swung: how far it will have swung
    to the left of its course. leans: how far it leans forward on average, as the sine."""
    if xp is Plain:
        neck, nod, turn, tilt = look.tolist()
        down, turning = down.tolist(), turning.tolist()
        (right, forward, up), (tilting, nodding) = (-down[1], down[0], -down[2]), turning[:2]
    else:
        neck, nod, turn, tilt = (look[..., i] for i in range(4))
        right, forward, up = -down[..., 1], down[..., 0], -down[..., 2]
        tilting, nodding = turning[..., 0], turning[..., 1]
    # How far the body leans to the right and forward, a moment from now.
    right = want.ahead * tilting + right
    forward = want.ahead * nodding + forward
    # When it falls, the head should not flail: full up to 20 degrees of lean, nothing from 35.
    standing = xp.clip((up - 0.82) / 0.12, 0, 1)

    # What each joint has to do about it. The more the head looks to the side, the less the tilt
    # can do against a lean to the side. Past 60 degrees it stops trying harder.
    lean, ahead, aside = neck + nod, xp.cos(turn), xp.sin(turn)
    right = want.tilt * standing * right
    more_tilt = right * xp.cos(lean) * ahead / xp.clip(ahead, 0.5, None) ** 2
    more_nod = standing * (want.nod * forward + want.lasting * (1 - want.nod) * leans) - more_tilt * aside
    more_turn = right * xp.sin(lean) - want.turn * standing * swung

    # Never further than the shells allow. The wanted look comes first, then the tilt, then the nod.
    most = xp.minimum(xp.minimum((lean + FRONT) / 2, 2 * (BACK - lean)), BOTH - xp.abs(nod))
    most = xp.clip(most, 0, TILT)
    tilt = tilt + ease(more_tilt, -most - tilt, most - tilt, xp)
    tip = xp.abs(tilt)
    low = xp.maximum(2 * tip - FRONT - neck, xp.clip(tip - BOTH, -NOD, None))
    high = xp.minimum(BACK - tip / 2 - neck, xp.clip(BOTH - tip, None, NOD))
    nod = nod + ease(more_nod, low - nod, high - nod, xp)
    turn = turn + ease(more_turn, -TURN - turn, TURN - turn, xp)
    return xp.stack([neck, nod, turn, tilt], -1)


def ease(change, low, high, xp):
    """The same change while there is plenty of room, and less and less towards the limits."""
    room = xp.clip(xp.where(change > 0, high, -low), 1e-4, None)
    return change / (1 + (change / room) ** 4) ** 0.25


class Steady:
    """Remembers what the formula can't see: how the body leans on average, and which way it has swung, since
    the motion sensor only feels turning. Call reset() whenever something else moves the neck."""

    COURSE = 0.5  # s, slower swings than this count as a change of course
    START = 0.5  # s until it counters fully
    LASTING = 2.0  # s, a lean forward or back that stays longer than this counts as the walk's own
    MOST = 0.2  # and up to this much of it, as the sine: 12 degrees

    def __init__(self, want=Settings(), xp=np):
        self.want, self.xp = want, xp
        self.reset()

    def reset(self):
        self.swung = 0.0
        self.leans = 0.0
        self.on = 0.0

    def step(self, look, down, turning, asked):
        """asked: how fast the body is meant to turn left, in rad/s."""
        lean, spin = (float(down[0]), float(turning[2])) if self.xp is Plain else (down[..., 0], turning[..., 2])
        extra = spin - asked
        self.swung = (self.swung + extra * TICK) * (1 - TICK / self.COURSE)
        self.leans = self.leans + (self.xp.clip(lean, -self.MOST, self.MOST) - self.leans) * TICK / self.LASTING
        self.on = min(self.on + TICK / self.START, 1.0)
        soon = self.swung + self.want.ahead * extra
        neck = steady(look, down, turning, soon, self.want, self.xp, self.leans)
        return look + self.on * (neck - look)
