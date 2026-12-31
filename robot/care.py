"""Looks after his battery, his fuse and his servos: when it gets too much, he sits down or lets go, and says why.

The numbers and the reasons are in power_board.toml. What he does, from the calm to the last way out:

- **Sits down** and rests, servos on: he crouches, because that takes no more current than standing, and nobody has
  to pick him up. After he worked too hard, a hot servo, or with the battery almost empty.
- **Lets go** of everything: when the servos take far too much current, because something is jammed, and when the
  battery is really empty.
- **Switches his computer off** a minute after that, before the battery's own protection cuts it off in the middle of
  something. And after half an hour without news from the servos, because only they know how full the battery is.

servo_watch.py looks after servos that go silent. This is only the thinking: control.py asks it in every round.
"""

import tomllib
from collections import deque
from pathlib import Path

import numpy as np

from robot import Said
from servo_watch import PLUGS, named

RULES = tomllib.loads((Path(__file__).parent / "power_board.toml").read_text(encoding="utf-8"))
CURRENT, BATTERY, HEAT, BAD = (RULES[name] for name in ("too_much_current", "battery", "too_hot", "bad_answers"))
# What a cell gives at rest, by how much is left of what he can use: from 4.1 V, where his charger stops, down to 3.2.
# Somebody measured this kind of cell: see hardware/power-board-v3/empty.py
CELLS = {0: 3.2, 5: 3.34, 10: 3.44, 20: 3.52, 30: 3.6, 40: 3.66, 50: 3.72, 60: 3.8, 70: 3.9, 80: 3.98, 90: 4.04, 100: 4.1}
OHMS, HEAD_AMPS = 0.29, 1.0  # from the cells to the servos, and what the head takes. Calculated there, too

JAMMED = (
    f"His servos took more than {CURRENT['stuck_above']:.0f} A for {CURRENT['stuck_for']:.0f} s, so he let go of everything. "
    "Something holds him, or a joint is jammed. Have a look, then press Carry on."
)
ALMOST_EMPTY = "The battery is almost empty, so he sat down. Switch him off and charge him."
EMPTY = "The battery is empty, so he let go. In a minute his computer switches itself off. Then press the key on his back, and charge him soon."
SWITCHED_OFF = "His computer is off, and the light on his back is still on. Press the key there, and charge him soon."
NO_NEWS = (
    f"No servo has answered for {(BATTERY['no_news'] - BATTERY['warn_before']) / 60:.0f} minutes, so he doesn't know how full his battery is. "
    f"In {BATTERY['warn_before'] / 60:.0f} minutes his computer switches itself off. Carry on gives him more time."
)
RESTED = "He has rested. Press Carry on to let him get up."


def volts_at(percent: float) -> float:
    """What the whole battery gives at rest."""
    return 3 * float(np.interp(percent, list(CELLS), list(CELLS.values())))


def percent_at(volts: float, amps: float = -HEAD_AMPS) -> float:
    """The other way round. amps: what the servos take, because the battery sags under that. Without it: at rest."""
    return float(np.interp((volts + OHMS * (amps + HEAD_AMPS)) / 3, list(CELLS.values()), list(CELLS)))


class Care:
    def __init__(self):
        self.wants = ""  # "sit" or "let go". Then he does that until somebody carries on
        self.why, self.warning = "", ""
        self.rest, self.left = 0.0, 0.0  # s he has to rest, and still has to
        self.final = False  # only switching him off helps
        self.off_in = None  # s until his computer switches itself off
        self.silent = 0.0  # s without news from any servo
        self.over = 0.0  # s with too much current, without a break
        self.passed, self.sums = 0.0, [0.0, 0.0]
        self.amps = deque(maxlen=round(CURRENT["over"]))  # means of a second each
        self.volts = deque(maxlen=round(BATTERY["over"]))
        self.counts = deque(maxlen=round(BAD["over"]) + 1)

    @property
    def problem(self) -> str:
        if self.off:
            return SWITCHED_OFF
        if self.silent >= BATTERY["no_news"] - BATTERY["warn_before"]:
            return NO_NEWS
        if not self.wants or self.final or self.wants == "let go":
            return self.why
        if self.left <= 0:
            return RESTED if self.rest else self.why
        minutes = max(1, round(self.left / 60))
        return f"{self.why} He can get up again in {minutes} minute{'s' * (minutes > 1)}."

    @property
    def ending(self) -> bool:
        """Whether his computer switches itself off soon. Then that's the first thing to say."""
        return self.off_in is not None or self.silent >= BATTERY["no_news"] - BATTERY["warn_before"]

    @property
    def off(self) -> bool:
        """Time to switch his computer off."""
        return self.off_in is not None and self.off_in <= 0 or self.silent >= BATTERY["no_news"]

    def carry_on(self) -> bool:
        """Somebody wants him to go on. Whether he may."""
        self.silent = 0.0
        if self.final or self.left > 0:
            return False
        self.wants, self.why = "", ""
        self.over = 0.0
        self.amps.clear()
        return True

    def step(self, said: Said, passed: float):
        self.left = max(0.0, self.left - passed)
        if self.off_in is not None:
            self.off_in -= passed
        there = {joint: reading for joint, reading in said.readings.items() if reading}
        self.silent = 0.0 if there else self.silent + passed
        if not there:
            self.volts.clear()
            self.over = 0.0
            return
        amps = sum(reading.from_battery for reading in there.values())
        volts = max(reading.volts for reading in there.values())
        self.over = self.over + passed if amps > CURRENT["stuck_above"] else 0.0
        self.passed += passed
        self.sums = [self.sums[0] + amps * passed, self.sums[1] + volts * passed]
        if self.over >= CURRENT["stuck_for"]:
            self.want("let go", JAMMED)
        if self.passed >= 1.0:
            self.every_second(said, there)

    def every_second(self, said: Said, there: dict):
        self.amps.append(self.sums[0] / self.passed)
        self.volts.append(self.sums[1] / self.passed)
        self.counts.append((dict(said.asked), dict(said.bad)))
        self.passed, self.sums = 0.0, [0.0, 0.0]
        self.warning = " ".join(filter(None, (self.garbled(), self.dipped(said), self.gave_way(there))))

        volts = sum(self.volts) / len(self.volts) if len(self.volts) == self.volts.maxlen else 99.0
        if volts < BATTERY["let_go_below"]:
            self.want("let go", EMPTY, final=True)
            self.off_in = BATTERY["switch_off_after"] if self.off_in is None else self.off_in
        elif volts < BATTERY["sit_below"]:
            self.want("sit", ALMOST_EMPTY, final=True)
        hottest = max(there, key=lambda joint: there[joint].celsius)
        if there[hottest].celsius >= HEAT["sit_above"]:
            heat = f"{named([hottest]).capitalize()} is {there[hottest].celsius:.0f} °C hot, so he sat down."
            self.want("sit", heat, rest=HEAT["rest"])
        if len(self.amps) == self.amps.maxlen and sum(self.amps) / len(self.amps) > CURRENT["warm_above"]:
            self.want("sit", "He worked hard for a whole minute, so he sat down.", rest=CURRENT["rest"])
            self.amps.clear()

    def want(self, what: str, why: str, rest: float = 0.0, final: bool = False):
        """The stricter wish wins, and what was said first stays."""
        if self.final and not (final and what == "let go") or self.wants == "let go" and not final:
            return
        if self.wants != what or final:
            self.why = why
        self.wants, self.final = what, final
        self.rest, self.left = rest, max(self.left, rest)

    # --- Warnings

    def garbled(self) -> str:
        """Plugs with too many wrong or missing answers in the last 10 s."""
        (asked, bad), (asked_now, bad_now) = self.counts[0], self.counts[-1]
        found = []
        for plug, joints in PLUGS.items():
            of = sum(asked_now.get(joint, 0) - asked.get(joint, 0) for joint in joints)
            wrong = sum(bad_now.get(joint, 0) - bad.get(joint, 0) for joint in joints)
            if len(self.counts) == self.counts.maxlen and of and wrong / of > BAD["warn_above"]:
                found.append(f"1 of {of // wrong} answers from the {plug} plug is garbled or missing. Check that plug and its cable soon.")
        return " ".join(found)

    def dipped(self, said: Said) -> str:
        again = [joint for joint, count in said.forgot.items() if count]
        return f"{named(again).capitalize()} started again after the volts dipped. Check the plugs there soon." if again else ""

    def gave_way(self, there: dict) -> str:
        let_go = [joint for joint, reading in there.items() if "let go" in reading.trouble]
        return f"{named(let_go).capitalize()} pushed against something for 2 s and gave way." if let_go else ""
