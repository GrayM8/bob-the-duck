"""How his motion sensor sits. Two screws and a board on foam are easily two degrees off, and then he walks as if he leaned.

Once, on a flat floor, he stands still for about 15 seconds. He never stands quite straight, but his legs say how his body
leans over his flat feet, and the sensor should say the same. What is left is how the sensor sits, and that gets stored.

While the sensor is wrong he puts his weight on one edge of his soles, and they give way there. So he corrects it at once
and looks again, until it stays the same. A servo's zero that is off gets in here too, and should: what the walk needs is
that the sensor and the soles agree about what is flat.

    level = Level()
    level.step(turning, down, angles)     # 50 times a second, until level.done
    level.askew                           # rad that the sensor says too much, ahead and left. Correct it from the first moment on
"""

import math
import tomllib
from pathlib import Path

import numpy as np

from steps import sole

TICK = 0.02  # s
SETTLE, MEASURE = 1.5, 3.0  # s he stands before it counts, and that it counts
SAME, TRIES = math.radians(0.3), 5  # looks again until it changes by less than this, or so often
SHARE = 0.65  # of what he finds he corrects at once. With all of it he would sway from one edge of his soles to the other
MOST = math.radians(5)  # more than this is no matter of screws any more
ALIKE = math.radians(6)  # that his two soles may differ, by the servos
CALM = 0.15, math.radians(3)  # rad/s that he may turn, and rad that his legs may move

ASK = "He doesn't know his level yet. He needs a flat floor, both feet on it and nobody touching him. Press Carry on, and he stands still for 10 to 25 seconds."
MOVED = "He didn't stand still, so he couldn't find his level. Let go of him, and press Carry on to try again."
FEET = "His feet don't stand flat, so he couldn't find his level. Put him on an even floor with nothing under his feet, and press Carry on to try again."
ASKEW = "His motion sensor leans by more than 5 degrees. Switch him off and look whether it is screwed on properly."

FILE = Path.home() / ".bob" / "level.toml"


def turned(nose: float, left: float) -> np.ndarray:
    """What a motion sensor makes of a direction when it is screwed on leaning ahead and to the left by so many rad."""
    cn, sn, cl, sl = math.cos(nose), math.sin(nose), math.cos(left), math.sin(left)
    return np.array([[cn, 0, -sn], [0, 1, 0], [sn, 0, cn]]) @ np.array([[1, 0, 0], [0, cl, -sl], [0, sl, cl]])


def flat(angles) -> list[np.ndarray]:
    """Which way is up for each of his soles, seen from the body. angles: of steps.LEGS."""
    ways = []
    for side, leg in ((1, angles[:5]), (-1, angles[5:])):
        back_in, back_out, front_in, front_out = np.array(sole([float(angle) for angle in leg], side))
        up = np.cross(front_in + front_out - back_in - back_out, side * (back_out + front_out - back_in - front_in))
        ways.append(up / np.linalg.norm(up))
    return ways


class Level:
    def __init__(self):
        self.askew = np.zeros(2)
        self.trouble = ""  # why it didn't work, in words for whoever stands beside him
        self.done = False
        self.time, self.looks, self.seen = 0.0, 0, []

    def step(self, turning, down, angles):
        """turning, down: what the sensor says by itself, without any correction. angles: of steps.LEGS."""
        self.time += TICK
        if self.done or self.time < SETTLE:
            return
        self.seen.append((*turning, *down, *np.concatenate(flat(angles))))
        if len(self.seen) * TICK >= MEASURE:
            self.look(np.array(self.seen))
            self.time, self.seen = 0.0, []

    def look(self, seen: np.ndarray):
        # A tenth of a second at a time, or the sensor's own noise would count as moving
        calm = seen.reshape(-1, 5, 12).mean(1)
        down, one, other = np.split(seen[:, 3:].mean(0), 3)
        off = down[:2] / np.linalg.norm(down) + (one + other)[:2] / np.linalg.norm(one + other)
        if np.abs(calm[:, :3]).max() > CALM[0] or np.ptp(calm[:, 6:], axis=0).max() > CALM[1]:
            self.trouble = MOVED
        elif one @ other < math.cos(ALIKE):
            self.trouble = FEET
        elif np.hypot(*off) > MOST:
            self.trouble = ASKEW
        more, self.looks = off - self.askew, self.looks + 1
        self.done = bool(self.trouble) or np.hypot(*more) < SAME or self.looks == TRIES
        self.askew = self.askew + more * (0.5 if self.done else SHARE)


def correct(askew) -> np.ndarray:
    """Puts right what the sensor says: its turning and its down."""
    return turned(*askew).T


def load(path: Path) -> np.ndarray | None:
    """None: he has never found his level, or the file is broken."""
    try:
        found = tomllib.loads(path.read_text(encoding="utf-8"))
        askew = np.radians([float(found["ahead"]), float(found["left"])])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return askew if np.hypot(*askew) <= MOST + 0.01 else None  # nan isn't either


def save(askew, path: Path):
    ahead, left = np.degrees(askew)
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_suffix(".new")
    fresh.write_text(f"# How far his motion sensor leans, in degrees. level.py found it\nahead = {ahead:.2f}\nleft = {left:.2f}\n", encoding="utf-8")
    fresh.replace(path)
