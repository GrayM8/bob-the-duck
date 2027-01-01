"""Writes down how he is doing while he is used, so nobody has to test him for it.

One line a minute with the current, volts and heat of his servos, wrong answers and late rounds, and one line for
every fall and every problem. No pictures, no sound, not where he was, and nothing leaves the robot. All of it stays
below 5 MB: that is about 100 hours, then the oldest day goes.

    uv run diary.py                # what is in there
    uv run diary.py --looked       # somebody has looked at cables and soles, so count 20 hours from here again

The control loop only adds up. A thread of its own writes the files, because a memory card can take a second for that.
"""

import argparse
import json
import logging
import math
import os
import queue
import threading
from collections import Counter
from datetime import datetime
from pathlib import Path

from robot import Said, State
from servo_watch import CALLED, PLUGS

log = logging.getLogger("diary")

FOLDER = Path.home() / "bob-diary"
EVERY = 60.0  # s
KEEP = 5_000_000  # bytes
LATE = 0.03  # s. A round should take 0.02
LOOK_EVERY = 20.0  # hours of walking
LOOK = (
    "He has walked {:.0f} hours since somebody looked at his cables and soles. Look where the cables bend, at hips and "
    "neck, for bare or kinked spots, and change both soles if one has a hole. Then run: uv run diary.py --looked"
)


class Minute:
    """Adds up what happens until the next line."""

    def __init__(self, before: Said | None = None):
        self.on = self.walked = self.longest = 0.0  # s
        self.rounds = self.late = 0
        self.amps, self.most_amps = 0.0, 0.0  # A x s and A, from the battery
        self.volts, self.least_volts = 0.0, math.inf  # V x s and V, of the servo that gets the most
        self.known = 0.0  # s in which the servos said something
        self.servos: dict[str, list] = {}  # A x s and A through the motor, °C and V
        self.before = before  # its counts so far

    def add(self, state: State, said: Said, passed: float):
        self.on += passed
        self.rounds += 1
        self.longest = max(self.longest, passed)
        self.late += passed > LATE
        if state.doing == "walking":
            self.walked += passed
        there = {joint: reading for joint, reading in said.readings.items() if reading}
        if not there:
            return
        self.known += passed
        amps = sum(reading.from_battery for reading in there.values())
        volts = max(reading.volts for reading in there.values())
        self.amps, self.most_amps = self.amps + amps * passed, max(self.most_amps, amps)
        self.volts, self.least_volts = self.volts + volts * passed, min(self.least_volts, volts)
        for joint, reading in there.items():
            one = self.servos.setdefault(joint, [0.0, 0.0, -math.inf, math.inf])
            one[0] += reading.amps * passed
            one[1] = max(one[1], reading.amps)
            one[2] = max(one[2], reading.celsius)
            one[3] = min(one[3], reading.volts)

    def line(self, said: Said) -> dict:
        line = {"on": round(self.on, 1), "walked": round(self.walked, 1), "late": self.late, "longest_ms": round(1000 * self.longest)}
        if self.known:
            line |= {
                "amps": [round(self.amps / self.known, 2), round(self.most_amps, 2)],
                "volts": [round(self.volts / self.known, 1), self.least_volts],
                "servos": {
                    joint: [round(one[0] / self.known, 2), round(one[1], 2), round(one[2]), one[3]] for joint, one in self.servos.items()
                },
            }
        before = self.before or Said()
        asked, bad = ({plug: sum(now.get(joint, 0) - then.get(joint, 0) for joint in joints) for plug, joints in PLUGS.items()}
                      for now, then in ((said.asked, before.asked), (said.bad, before.bad)))  # fmt: skip
        if any(bad.values()):
            line["bad_answers"] = {plug: [bad[plug], asked[plug]] for plug in PLUGS if bad[plug]}
        forgot = {joint: count - before.forgot.get(joint, 0) for joint, count in said.forgot.items()}
        if any(forgot.values()):
            line["started_again"] = {joint: count for joint, count in forgot.items() if count}
        return line


class Diary:
    """The robot's own thread calls step() in every round."""

    def __init__(self, folder: Path = FOLDER, now=datetime.now):
        self.folder, self.now = folder, now
        self.minute = Minute()
        self.doing, self.told = "", {"problem": "", "warning": ""}
        self.fell = None  # s since he did
        self.tries = self.touches = 0
        self.warning = ""
        self.lines = queue.SimpleQueue()
        self.total = read_total(folder)
        self.writer = threading.Thread(target=self.write, name="diary", daemon=True)
        self.writer.start()

    def step(self, state: State, said: Said, passed: float, touches: int = 0):
        """passed: s since the last round. touches: how often his foot has met something while he wandered."""
        self.minute.add(state, said, passed)
        self.events(state, passed)
        if touches != self.touches:
            self.touches = touches
            self.say({"touched": "something at his foot"}, touched=1)
        if self.minute.on >= EVERY:
            self.turn_over(said)

    def events(self, state: State, passed: float):
        for kind in ("problem", "warning"):
            if (text := getattr(state, kind)) != self.told[kind]:
                self.told[kind] = text
                if text:
                    self.say({kind: text})
        if self.fell is not None:
            self.fell += passed
        if state.doing != self.doing:
            if state.doing == "fallen" and self.doing in ("standing", "walking") and not state.problem:
                self.fell, self.tries = 0.0, 0
                self.say({"fell": "while " + self.doing}, falls=1)
            elif state.doing == "getting up":
                self.tries += 1
            elif not state.down and self.fell is not None:
                self.say({"got_up_after": round(self.fell, 1), "tries": self.tries}, got_up=1)
                self.fell = None
            self.doing = state.doing

    def say(self, line: dict, **count):
        self.lines.put(({"at": self.now().isoformat(timespec="seconds")} | line, count))

    def turn_over(self, said: Said):
        minute, self.minute = self.minute, Minute(said)
        self.say(minute.line(said), on=minute.on, walked=minute.walked)

    def close(self, said: Said | None = None):
        if self.minute.on > 1:
            self.turn_over(said or Said())
        self.lines.put(None)
        self.writer.join(5)

    # --- In the writer's thread

    def write(self):
        while (one := self.lines.get()) is not None:
            line, count = one
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                with open(self.folder / f"{line['at'][:10]}.jsonl", "a", encoding="utf-8") as file:
                    file.write(json.dumps(line, separators=(",", ":")) + "\n")
                self.total.update(count)
                save(self.folder / "total.json", {key: round(value, 1) for key, value in self.total.items()})
                walked = (self.total["walked"] - looked_at(self.folder)) / 3600
                self.warning = LOOK.format(walked) if walked >= LOOK_EVERY else ""
                throw_away(self.folder)
            except OSError as error:
                log.warning("Can't write the diary: %s", error)


# --- The files


def save(file: Path, what: dict):
    """In one go, so a power cut can't leave half of it."""
    new = file.with_suffix(".new")
    new.write_text(json.dumps(what), encoding="utf-8")
    os.replace(new, file)


def load(file: Path) -> dict:
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def read_total(folder: Path) -> Counter:
    return Counter(load(folder / "total.json"))


def looked_at(folder: Path) -> float:
    """How many s he had walked when somebody last looked at his cables and soles."""
    return load(folder / "cables.json").get("walked", 0.0)


def days(folder: Path) -> list[Path]:
    return sorted(folder.glob("????-??-??.jsonl"))


def throw_away(folder: Path):
    """The oldest days, by their size and not by the date: his clock can be wrong after a long time without power."""
    size = [(file, file.stat().st_size) for file in days(folder)]
    while sum(bytes_ for _, bytes_ in size) > KEEP and len(size) > 1:
        size.pop(0)[0].unlink()


def summary(folder: Path) -> str:
    total = read_total(folder)
    if not total:
        return f"Nothing in {folder} yet."
    walked = (total["walked"] - looked_at(folder)) / 3600
    said = [
        f"On for {total['on'] / 3600:.1f} hours, walked {total['walked'] / 3600:.1f}. "
        f"Falls: {total['falls']:.0f}. Got up again: {total['got_up']:.0f}.",
        f"{walked:.1f} hours of walking since somebody looked at cables and soles. Look every {LOOK_EVERY:.0f}.",
        "",
        "Day          walked   falls   A mean/most   least V   hottest                 late rounds   bad answers",
    ]
    for file in days(folder)[-14:]:
        lines = []
        for line in file.read_text(encoding="utf-8").splitlines():
            try:
                lines.append(json.loads(line))
            except ValueError:
                pass  # the power went while it was written
        minutes = [line for line in lines if "servos" in line]
        walked = sum(line.get("walked", 0) for line in lines) / 60
        row = f"{file.stem}   {walked:4.0f} min   {sum('fell' in line for line in lines):5}"
        if minutes:
            mean = sum(line["amps"][0] * line["on"] for line in minutes) / sum(line["on"] for line in minutes)
            most, least = max(line["amps"][1] for line in minutes), min(line["volts"][1] for line in minutes)
            celsius, hot = max((one[2], joint) for line in minutes for joint, one in line["servos"].items())
            bad = Counter()
            for line in minutes:
                bad.update({plug: count for plug, (count, _) in line.get("bad_answers", {}).items()})
            worst = ", ".join(f"{plug} {count}" for plug, count in bad.most_common(2)) or "0"
            hottest = f"{CALLED[hot]} {celsius} °C"
            row += f"   {mean:4.1f} / {most:4.1f}   {least:7.1f}   {hottest:21}   {sum(line['late'] for line in minutes):11}   {worst}"
        said.append(row)
    return "\n".join(said)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--folder", type=Path, default=FOLDER)
    parser.add_argument("--looked", action="store_true", help="somebody has just looked at cables and soles")
    options = parser.parse_args()
    if options.looked:
        options.folder.mkdir(parents=True, exist_ok=True)
        save(options.folder / "cables.json", {"walked": read_total(options.folder)["walked"]})
    print(summary(options.folder))


if __name__ == "__main__":
    main()
