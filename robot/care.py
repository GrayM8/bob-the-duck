"""Looks after his battery, his fuse and his servos: when it gets too much, he sits down or lets go, and says why.

The numbers and the reasons are in power_board.toml. What he does, from the calm to the last way out:

- **Sits down** and rests, servos on: he crouches, because that takes no more current than standing, and nobody has
  to pick him up. After he worked too hard, a hot servo, or with the battery almost empty.
- **Lets go** of everything: when the servos take far too much current, because something is jammed, and when the
  battery is really empty, before it switches itself off.

servo_watch.py looks after servos that go silent. This is only the thinking: control.py asks it in every round.
"""

import tomllib
from collections import deque
from pathlib import Path

from robot import Said
from servo_watch import PLUGS, named

RULES = tomllib.loads((Path(__file__).parent / "power_board.toml").read_text(encoding="utf-8"))
CURRENT, BATTERY, HEAT, BAD = (RULES[name] for name in ("too_much_current", "battery", "too_hot", "bad_answers"))
# What a cell gives at rest, by how full it is. Usual for lithium cells like these, not measured on his
CELLS = {0: 3.0, 5: 3.3, 10: 3.45, 20: 3.55, 30: 3.62, 40: 3.68, 50: 3.75, 60: 3.84, 70: 3.93, 80: 4.02, 90: 4.1, 100: 4.2}

JAMMED = (
    f"His servos took more than {CURRENT['stuck_above']:.0f} A for {CURRENT['stuck_for']:.0f} s, so he let go of everything. "
    "Something holds him, or a joint is jammed. Have a look, then press Carry on."
)
ALMOST_EMPTY = "The battery is almost empty, so he sat down. Switch him off and charge him."
EMPTY = "The battery is empty, so he let go. Switch him off and charge him."
RESTED = "He has rested. Press Carry on to let him get up."


def volts_at(percent: float) -> float:
    """What the whole battery gives at rest."""
    full = sorted(CELLS)
    above = next((level for level in full if level >= percent), 100)
    below = full[max(full.index(above) - 1, 0)]
    share = (percent - below) / (above - below) if above > below else 0.0
    return 3 * (CELLS[below] + min(max(share, 0.0), 1.0) * (CELLS[above] - CELLS[below]))


def percent_at(volts: float) -> float:
    """The other way round. Too low while he works, because the battery sags then."""
    return next((p / 10 for p in range(1000, 0, -1) if volts_at(p / 10) <= volts), 0.0)


class Care:
    def __init__(self):
        self.wants = ""  # "sit" or "let go". Then he does that until somebody carries on
        self.why, self.warning = "", ""
        self.left = 0.0  # s he still has to rest
        self.final = False  # only switching him off helps
        self.over = 0.0  # s with too much current, without a break
        self.passed, self.sums = 0.0, [0.0, 0.0]
        self.amps = deque(maxlen=round(CURRENT["over"]))  # means of a second each
        self.volts = deque(maxlen=round(BATTERY["over"]))
        self.counts = deque(maxlen=round(BAD["over"]) + 1)

    @property
    def problem(self) -> str:
        if not self.wants or self.final or self.wants == "let go":
            return self.why
        if self.left <= 0:
            return RESTED
        minutes = max(1, round(self.left / 60))
        return f"{self.why} He can get up again in {minutes} minute{'s' * (minutes > 1)}."

    def carry_on(self) -> bool:
        """Somebody wants him to go on. Whether he may."""
        if self.final or self.left > 0:
            return False
        self.wants, self.why = "", ""
        self.over = 0.0
        self.amps.clear()
        return True

    def step(self, said: Said, passed: float):
        self.left = max(0.0, self.left - passed)
        there = {joint: reading for joint, reading in said.readings.items() if reading}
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
        elif volts < BATTERY["sit_below"]:
            self.want("sit", ALMOST_EMPTY, final=True)
        hottest = max(there, key=lambda joint: there[joint].celsius)
        if there[hottest].celsius >= HEAT["sit_above"]:
            heat = f"The {named([hottest])} servo is {there[hottest].celsius:.0f} °C hot, so he sat down."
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
        self.left = max(self.left, rest)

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
        return f"The {named(again)} servo started again by itself, because its volts dipped. Check its plugs soon." if again else ""

    def gave_way(self, there: dict) -> str:
        let_go = [joint for joint, reading in there.items() if "let go" in reading.trouble]
        return f"The {named(let_go)} servo pushed against something for 2 s and gave way." if let_go else ""
