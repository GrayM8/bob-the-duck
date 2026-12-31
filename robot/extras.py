"""His antennas and his headlamp: nice to have, and never in the way of his round.

A thread of its own talks to them, ten times a second. The robot's loop only says what he is doing and whether the lamp
should be on. When an antenna or its adapter is missing, he carries on without it, and the page says so.

What the antennas do: small, slow movements while he stands or sits, and now and then a twitch. While he walks they stand
still. In a fall and while he gets up they are limp, so that they give way.

**Nobody has tried this on real parts yet.**
"""

import logging
import math
import random
import subprocess
import threading
import time
import tomllib
from pathlib import Path

from antennas import Antennas, find_port

log = logging.getLogger("extras")

LAMP_PIN = tomllib.loads((Path(__file__).parent / "pins.toml").read_text(encoding="utf-8"))["headlamp"]["gpio"]
EVERY = 0.1  # s
AGAIN = 10.0  # s between two looks for the antennas' adapter

LEAN = {"standing": 0.0, "walking": 0.0, "sitting": math.radians(20)}  # how far they tip forward
BREATH = math.radians(4), 5.0  # how far they sway, and s for once back and forth
TWITCH = math.radians(14), 0.8  # how far one tips forward now and then, and s until it is back
PAUSE = 8.0, 25.0  # s between two twitches


class Play:
    """Where the antennas should point. Only thinks."""

    def __init__(self, seed: int | None = None):
        self.dice = random.Random(seed)
        self.next, self.which, self.began = self.dice.uniform(*PAUSE), [], None

    def step(self, doing: str, now: float) -> dict[str, float] | None:
        """How far each one tips forward, in rad, or None: let them hang."""
        if doing not in LEAN:
            self.began = None
            return None
        lean = LEAN[doing]
        if doing == "walking":
            return {"left_antenna": lean, "right_antenna": lean}
        if self.began is None:
            self.began, self.next = now, now + self.dice.uniform(*PAUSE)
        far, long = BREATH
        ease = min((now - self.began) / 2, 1.0)  # so that it doesn't begin with a jump
        angles = {
            "left_antenna": lean + ease * far * math.sin(2 * math.pi * (now - self.began) / long),
            "right_antenna": lean + ease * far * math.sin(2 * math.pi * (now - self.began) / (1.13 * long)),
        }
        if now >= self.next:
            if not self.which:
                self.which = self.dice.choice([["left_antenna"], ["right_antenna"], ["left_antenna", "right_antenna"]])
            share = (now - self.next) / TWITCH[1]
            for name in self.which:
                angles[name] += TWITCH[0] * math.sin(math.pi * min(share, 1.0))
            if share >= 1:
                self.next, self.which = now + self.dice.uniform(*PAUSE), []
        return angles


def switch_lamp(on: bool):
    """The transistor on the head's little board. Without the computer it is off by itself."""
    subprocess.run(["pinctrl", "set", str(LAMP_PIN), "op", "dh" if on else "dl"], check=True, capture_output=True, timeout=2)


class Extras:
    def __init__(self, find=find_port, lamp=switch_lamp, clock=time.monotonic):
        self.find, self.lamp, self.clock = find, lamp, clock
        self.doing, self.light = "fallen", False  # what the robot's loop says
        self.lit = None  # what the lamp was told
        self.antennas, self.tried, self.awake = None, -math.inf, False
        self.play = Play()
        self.missing, self.dark = "", ""  # what is wrong with the antennas and the lamp
        self.running = True

    @property
    def warning(self) -> str:
        return " ".join(filter(None, (self.missing, self.dark)))

    def start(self) -> "Extras":
        self.thread = threading.Thread(target=self.run, name="extras", daemon=True)
        self.thread.start()
        return self

    def run(self):
        while self.running:
            self.step()
            time.sleep(EVERY)
        self.doing, self.light = "fallen", False
        self.step()

    def close(self):
        """Antennas limp, lamp off."""
        self.running = False
        self.thread.join(3)

    def step(self):
        if self.light != self.lit:
            self.lit = self.light
            try:
                self.lamp(self.light)
                self.dark = ""
            except (OSError, subprocess.SubprocessError) as error:
                log.warning("The lamp can't be switched: %s", error)
                self.dark = "The headlamp can't be switched."
        try:
            self.move()
        except OSError as error:  # the adapter's cable came off
            log.warning("The antennas: %s", error)
            self.antennas, self.missing = None, "The antennas don't answer any more. Check their adapter's cable."

    def move(self):
        now, doing = self.clock(), self.doing
        if not self.antennas:
            if now - self.tried < AGAIN:
                return
            self.tried, self.awake = now, False
            if not (port := self.find()):
                self.missing = "The antennas' adapter isn't there. Check its USB cable."
                return
            self.antennas = Antennas(port, self.clock)
        angles = self.play.step(doing, now)
        if angles is None:
            if self.awake:
                self.antennas.let_go()
                self.awake = False
            return
        if not self.awake:
            self.antennas.wake()
            self.missing = " ".join(self.antennas.problems.values())
            self.awake = True
        self.antennas.turn(**angles)
