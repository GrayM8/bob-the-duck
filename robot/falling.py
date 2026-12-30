"""Notices a fall early enough to let go before the robot hits the floor.

A leg that is held stiff in a fall passes the hit on to its gears. So once a fall can't be
stopped any more, the robot takes the force out of its servos (register 48 = 0) and leaves them
switched on. The motors then only brake, like a door closer. When it lies still, it holds its
pose again and gets up.

The same few lines run on the robot and in the simulator, 50 times a second. They need the
motion sensor's two answers: which way is down, seen from the body and 1 long, and how fast the
body turns, in rad/s. x points forward, y left and z up.
"""

import math

LEAN = math.radians(30)  # less than this is never a fall
SOON = 0.15  # s, how far ahead it looks
TOO_FAR = math.radians(50)  # where it will lean by then, if nothing stops it
AGAIN = 2  # times in a row, so that one bad reading can't drop him


def lean(down) -> float:
    """How far it leans, in rad. 0 is upright, whichever way it leans."""
    return math.acos(min(1.0, max(-1.0, -float(down[2]))))


def tipping(down, turning) -> float:
    """How fast that grows, in rad/s. Less than 0 while it comes back up."""
    sideways = max(math.hypot(float(down[0]), float(down[1])), 0.05)
    return float(turning[1] * down[0] - turning[0] * down[1]) / sideways


class Falling:
    def __init__(self):
        self.reset()

    def reset(self):
        self.count = 0

    def step(self, down, turning) -> bool:
        """True once it can't be caught any more."""
        now, faster = lean(down), tipping(down, turning)
        going = now > LEAN and faster > 0 and now + SOON * faster > TOO_FAR
        self.count = self.count + 1 if going else 0
        return self.count >= AGAIN
