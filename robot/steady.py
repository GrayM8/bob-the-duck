"""Keeps the head calm while the body sways under it.

The head leans the same way as the body, only less, and never the other way, which looks odd. For
that the neck turns against the body's lean, around whatever direction somebody wants to look in. It
is a plain formula, once every 20 ms: from which way is down, how fast the body turns and the
wanted neck angles to the neck angles for the servos. Servos and sensors are late, so it aims
for where the body will be a moment later.

The same formula runs on the robot, in the simulator and, for thousands of robots at once, in
the training. It takes numpy arrays, or torch tensors with xp=torch. The last axis is the
sensor's x, y, z or the four neck joints. Angles in rad, left, back and up are positive, tilting
to the left too.
"""

from dataclasses import dataclass

import numpy as np

# How far the head may lean and tilt before its shell meets the neck: hardware/body/README.md
TILT, NOD = 0.524, 0.785  # as far as these joints turn
TURN = 1.9
TICK = 0.02  # s between two calls of Steady.step()
BACK, FRONT, BOTH = np.radians([30, 55, 60]).tolist()


@dataclass(frozen=True)
class Settings:
    """How much to counter for each way the body moves, and how early. Aiming ahead makes quick
    movements count more: at the rhythm of our steps, 0.35 counters about 0.6 of the lean. With
    more, the head would lean against the body on a robot whose servos are quicker than we think.
    training/level_head.py measures it."""

    tilt: float = 0.35  # leaning left and right
    nod: float = 0.35  # leaning forward and back
    turn: float = 0.0  # swinging around its course with every step. Ours hardly does
    ahead: float = 0.15  # s
    keep: float = 0.38  # of the body's leaning to the sides, that the head should at least show


def steady(look, down, turning, swung, want=Settings(), xp=np):
    """The neck angles for the servos: neck, nod, turn and tilt.

    look: the wanted ones, in the same order. down: which way is down, seen from the body, 1 long.
    turning: how fast the body turns, in rad/s, from the gyro. swung: how far it will have swung
    to the left of its course."""
    neck, nod, turn, tilt = (look[..., i] for i in range(4))
    # How far the body leans to the right and forward, a moment from now.
    right = want.ahead * turning[..., 0] - down[..., 1]
    forward = want.ahead * turning[..., 1] + down[..., 0]
    # When it falls, the head should not flail: full up to 20 degrees of lean, nothing from 35.
    standing = xp.clip((-down[..., 2] - 0.82) / 0.12, 0, 1)

    # What each joint has to do about it. The more the head looks to the side, the less the tilt
    # can do against a lean to the side. Past 60 degrees it stops trying harder.
    lean, ahead, aside = neck + nod, xp.cos(turn), xp.sin(turn)
    right = want.tilt * standing * right
    more_tilt = right * xp.cos(lean) * ahead / xp.clip(ahead, 0.5, None) ** 2
    more_nod = want.nod * standing * forward - more_tilt * aside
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
    """Remembers what the formula can't see: which way the body has swung, since the motion
    sensor only feels turning, and how well the neck follows. Call reset() whenever something
    else moves the neck."""

    COURSE = 0.5  # s, slower swings than this count as a change of course
    START = 0.5  # s until it counters fully

    def __init__(self, want=Settings(), xp=np):
        self.want, self.xp = want, xp
        self.eased = 1.0  # how much of the shares it uses
        self.rolling = 0.0  # how strongly the body sways, (rad/s)²
        self.reset()

    def reset(self):
        self.swung = 0.0
        self.on = 0.0

    def step(self, look, down, turning, asked, tilting=None):
        """asked: how fast the body is meant to turn left, in rad/s. tilting: how fast the tilt
        joint really turns, also in rad/s. With that it eases off by itself where needed."""
        if tilting is not None:
            self.listen(look, turning[..., 0], tilting)
        extra = turning[..., 2] - asked
        self.swung = (self.swung + extra * TICK) * (1 - TICK / self.COURSE)
        self.on = min(self.on + TICK / self.START, 1.0)
        soon = self.swung + self.want.ahead * extra
        neck = steady(look, down, turning, soon, self.want, self.xp)
        return look + self.on * self.eased * (neck - look)

    def listen(self, look, rolling, tilting):
        """If the servos are quicker than we think, the head leans too little, or even the other
        way. The robot can feel that: the head sways as the body does, less what the neck does.
        So within some seconds it eases off until the head leans enough again."""
        xp = self.xp
        own = rolling - tilting * xp.cos(look[..., 0] + look[..., 1]) * xp.cos(look[..., 2])
        self.rolling = self.rolling + (rolling**2 - self.rolling) * TICK / 2
        missing = (own - self.want.keep * rolling) * rolling / (self.rolling + 0.02)
        self.eased = xp.clip(self.eased + 0.15 * TICK * missing, 0.4, 1.0)
