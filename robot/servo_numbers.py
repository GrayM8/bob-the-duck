"""Gives every servo its number, its middle and its limits. One servo at a time, before anything is built.

    uv run servo_numbers.py COM5                       # the 14 big ones, one after the other
    uv run servo_numbers.py COM5 --only "left knee"    # one of them, for example a new one
    uv run servo_numbers.py COM5 --from "neck"         # carry on where you stopped
    uv run servo_numbers.py COM5 --move "neck"         # move one that has its number slowly both ways
    uv run servo_numbers.py COM5 --antennas            # the two small ones, on their own adapter with 5 V
    uv run servo_numbers.py COM5 --only "right antenna"

COM5 stands for the adapter's port, on the robot's own computer /dev/ttyACM0. Leave it out if there is only one adapter.

The big ones are done on the loose adapter: both yellow caps on B, a USB cable to the computer, and 12.6 V from the
battery charger's round plug. The charger gives 2 A, so everything here moves slowly and with little force.

It only ever writes to a servo after it has seen that there is exactly one, of the right kind, with the right volts.
"""

import argparse
import math
import sys
import time

import antennas
from servo_bus import Bus, NoAnswer
from servos import (
    ANGLE, BAUD, CHUNKS, CURRENT, GOAL, LIMIT, LIMITS, MAP, MIDDLE, MODEL, NUMBER, SCS0009, SPEED, STATUS, STEP, STORED, STS3215, SWITCH, TROUBLE, VOLTS,
    to_steps,
)  # fmt: skip

NEW = 1  # the number they come with
RIGHT_VOLTS = {STS3215: (9.0, 13.0), SCS0009: (4.0, antennas.TOO_MANY_VOLTS)}
MARGIN = math.radians(5)  # that a servo's own limits lie outside those of the program
GENTLE, SLOW = 300, 450  # thousandths of its force, and steps/s: 40 degrees a second
SWING = math.radians(15)  # both ways, to see it move
NEAR = 12  # steps, one degree
P = 21
OUR_P = dict(CHUNKS)[P][0]  # not the 32 that is stored in new ones
LOCK = {STS3215: 55, SCS0009: 48}
CALLED = {about["called"]: joint for joint, about in MAP["joints"].items()}
ANTENNAS = {about["called"]: name for name, about in antennas.SERVOS.items()}
CAPS = "at both yellow caps, which belong on B, and at the charger"


class Wrong(Exception):
    """Something isn't as it should be. Nothing was written after that."""


class Bench:
    def __init__(self, port, small=False, ask=input, say=print, clock=time.monotonic, sleep=time.sleep):
        self.bus = Bus(port, high_first=small, clock=clock)
        self.small, self.ask, self.say, self.clock, self.sleep = small, ask, say, clock, sleep
        self.kind = SCS0009 if small else STS3215

    # --- Who is there

    def find(self) -> int:
        """The number of the only servo. It has only been asked so far, never told anything."""
        for _ in range(3):
            self.bus.garbled.clear()
            there = {}
            for number in range(254):
                try:
                    there[number] = tuple(self.bus.read(number, MODEL, 3))
                except NoAnswer:
                    pass
            if there or self.bus.garbled:
                break
        crowd = {*there, *self.bus.garbled}
        if not crowd:
            raise Wrong(f"No servo answers. Look at its plug{'' if self.small else ' and ' + CAPS}.")
        if len(there) != 1 or len(crowd) != 1:
            numbers = " and ".join(map(str, sorted(crowd)))
            raise Wrong(f"More than one servo answers, or a plug is loose (number {numbers}). Leave only one plugged in.")
        number, (*kind, _) = there.popitem()
        self.look_at(number, tuple(kind))
        return number

    def look_at(self, number: int, kind: tuple):
        """Whether it is the right kind with the right volts, and really alone."""
        volts = self.bus.read(number, VOLTS, 1)[0] / 10
        low, high = RIGHT_VOLTS.get(kind, (0, 99))
        if kind == SCS0009 and volts > high:
            raise Wrong(f"This is an antenna servo, and it gets {volts:.1f} V. It stands {high}. PULL THE CHARGER NOW.")
        if kind != self.kind:
            should = "an antenna servo, SCS0009," if self.small else "a big one, STS3215,"
            raise Wrong(f"This isn't {should} but kind {kind[0]}.{kind[1]}. Nothing was written to it.")
        if not low <= volts <= high:
            raise Wrong(f"It gets {volts:.1f} V, and should get {low:.0f} to {high:.0f}. Look at the {'5 V' if self.small else 'charger'}.")
        for _ in range(20):  # two with the same number talk at once, and that is rubbish as soon as they say different things
            try:
                self.bus.read(number, ANGLE, 8)
            except NoAnswer:
                raise Wrong("Its answers are garbled. Either two servos are plugged in, or a plug is loose.") from None

    # --- Reading and writing

    def get(self, number: int, register: int, size: int = 2, sign=None) -> int:
        return self.bus.unpack(self.bus.read(number, register, size), sign)

    def put(self, number: int, register: int, value: int, size: int = 2):
        self.bus.write(number, register, self.bus.pack(value, size))

    def store(self, number: int, new: int, values: dict[str, int], about: dict):
        """Writes these for good, its new number last, and reads all of it back."""
        lock = LOCK[self.kind]
        self.put(number, SWITCH, 0, 1)
        self.put(number, lock, 0, 1)
        try:
            for name, value in values.items():
                self.put(number, about[name]["register"], value, about[name].get("bytes", 1))
                self.sleep(0.02)
            self.bus.write_many(STORED["number"]["register"], {number: bytes([new])})  # who should answer to this?
            self.sleep(0.05)
        finally:
            self.bus.write_many(lock, {number: b"\1", new: b"\1"})
        self.check(new, values, about)

    def check(self, number: int, values: dict[str, int], about: dict):
        for name, value in values.items():
            try:
                there = self.get(number, about[name]["register"], about[name].get("bytes", 1))
            except NoAnswer:
                raise Wrong(f"It doesn't answer as number {number}. Start again with this servo.") from None
            if there != value:
                raise Wrong(f"It didn't keep {name.replace('_', ' ')}: {there} instead of {value}. Try again, or take another servo.")

    # --- Moving

    def go(self, number: int, goal: int, speed=SLOW) -> list[tuple[float, int, int]]:
        """Slowly to there. Returns when, where and how fast it said it was."""
        said, start = [], self.clock()
        self.put(number, GOAL, goal)
        far = abs(self.get(number, ANGLE) - goal)
        while self.clock() - start < far / speed + 1.0:
            at = self.get(number, ANGLE)
            said.append((self.clock(), at, self.get(number, SPEED, sign=None if self.small else 15)))
            if abs(at - goal) <= 2:
                break
            self.sleep(0.02)
        if abs(said[-1][1] - goal) > NEAR:
            trouble = self.get(number, STATUS, 1)
            why = ", ".join(what for bit, what in TROUBLE.items() if trouble >> bit & 1)
            raise Wrong(f"It doesn't get where it should, {abs(said[-1][1] - goal)} steps are missing{f' ({why})' if why else ''}. Is something in its way?")
        return said

    def get_ready(self, number: int):
        """The settings it has while he runs, but little force and speed, and its force on where it is."""
        for register, values in CHUNKS:
            self.bus.write(number, register, values)
        self.put(number, 46, SLOW)
        self.put(number, LIMIT, GENTLE)
        self.put(number, GOAL, self.get(number, ANGLE))
        self.put(number, SWITCH, 1, 1)

    def swing(self, number: int, joint: str):
        """Both ways, and then to the middle. Does what it says about its speed fit?"""
        low, high = LIMITS[joint]
        said = []
        for angle in (max(-SWING, low), min(SWING, high), 0.0):
            said.append(self.go(number, to_steps(joint, angle)))
        way = [one for one in said[1] if abs(one[1] - to_steps(joint, min(SWING, high))) > NEAR]
        steps = (way[-1][1] - way[0][1]) / (way[-1][0] - way[0][0])
        most = max((speed for _, _, speed in way), key=abs)
        if not 0.4 < most / steps < 2.5:
            self.say(
                f"NOTE: it moves at {steps:.0f} steps a second, but says {most}. The servo is fine, but he may not walk "
                "before servos.py knows it: see SPEED there."
            )

    # --- One big servo

    def one(self, joint: str, again=False, first=False):
        about, new = MAP["joints"][joint], NUMBER[joint]
        number = self.find()
        if number not in (NEW, new) and not again:
            named = {value: name for name, value in NUMBER.items()}.get(number)
            owner = f"the {MAP['joints'][named]['called']} servo" if named else "an unknown one"
            raise Wrong(f"This one already has number {number}, {owner}. Take a new one, or use --only to change it.")
        ends = sorted(to_steps(joint, angle) for angle in (LIMITS[joint][0] - MARGIN, LIMITS[joint][1] + MARGIN))
        values = {name: one["value"] for name, one in STORED.items() if "value" in one} | {"least": ends[0], "most": ends[1]}
        self.store(number, new, values, STORED)
        self.get_ready(new)
        if first:
            self.first_one(new, values)
        self.swing(new, joint)
        self.put(new, SWITCH, 0, 1)
        self.say(f"Good. This is number {new}, {about['called']}: write that on it. It stands in the middle, so don't turn it before its horn is on.")

    def first_one(self, number: int, values: dict[str, int]):
        """What nobody has seen on a real one yet, and what all of them have in common."""
        self.ask("Stick a bit of tape on the toothed shaft, like a flag. Then press Enter and look straight at the shaft: it makes a quarter turn. ")
        for register, end in ((9, 0), (11, 4095)):  # only until the power goes: it is locked again
            self.put(number, register, end)
        self.go(number, MIDDLE)
        self.sleep(1)
        self.go(number, MIDDLE + 1024)
        answer = self.ask("Which way did it turn? c = like a clock, a = against it: ").strip().lower()[:1]
        self.go(number, MIDDLE)
        up = MAP["counts_up"]
        if answer not in ("c", "a") or (answer == "c") != (up == "clockwise"):
            raise Wrong(f'joints.toml says {up}. If you are sure that it is wrong, change counts_up there, and start again with this servo.')
        for _ in range(3):
            self.ask("Now pull the charger's round plug, count to three, and put it in again. Then press Enter. ")
            self.find()
            if self.get(number, P, 1) != OUR_P:
                break
        else:
            raise Wrong("Without power it should forget what it was told last, and it didn't. Did it really lose its power? If so, its lock doesn't work.")
        self.check(number, values, STORED)
        self.say("It remembers its number and limits, and forgets the rest, as it should.")
        self.get_ready(number)

    def move(self, joint: str):
        number = self.find()
        if number != NUMBER[joint]:
            raise Wrong(f"This is number {number}, not the {MAP['joints'][joint]['called']} servo, which is {NUMBER[joint]}.")
        self.ask("It now moves 15 degrees both ways, slowly. Fingers away, and press Enter. ")
        self.get_ready(number)
        self.swing(number, joint)
        amps = self.get(number, CURRENT) * 0.0065
        self.put(number, SWITCH, 0, 1)
        self.say(f"It moved both ways and stands in the middle again. Holding still took {amps:.2f} A.")

    # --- One antenna

    def antenna(self, name: str):
        about, limits = antennas.SERVOS[name], STORED["antennas"]
        number, new, middle = self.find(), about["number"], limits["middle"]
        values = {name: one["value"] for name, one in limits.items() if name != "middle"}
        if number not in (NEW, new):
            raise Wrong(f"This one already has number {number}. Take the other one.")
        self.store(number, new, values, limits)
        self.put(new, GOAL, self.get(new, ANGLE))
        self.put(new, 46, antennas.SPEED)
        self.put(new, SWITCH, 1, 1)
        self.go(new, middle, antennas.SPEED)
        self.ask(f"This is number {new}, the {about['called']}. It holds its middle. Push the horn on so that the rod stands as straight as it can, put in the screws, then press Enter. ")
        self.put(new, SWITCH, 0, 1)
        self.ask("It is limp now. Hold the rod exactly upright, and press Enter. ")
        upright = self.get(new, ANGLE)
        if abs(upright - middle) > 34:
            raise Wrong("That is more than 10 degrees off. Take the horn off, start again with this servo, and put it on another tooth.")
        shift = upright - middle
        values |= {"least": values["least"] + shift, "most": values["most"] + shift}
        self.store(new, new, values, limits)
        self.say(f"Good. The {about['called']} can turn 60 degrees both ways from there, and no further.")


def run(bench: Bench, jobs: dict, please: str) -> int:
    """One after the other, each as often as it takes. How many are done."""
    done = 0
    for k, (called, job) in enumerate(jobs.items()):
        while True:
            bench.say(f"\n{k + 1} of {len(jobs)}: {called}")
            if bench.ask(f"{please} Then press Enter, or q to stop. ").strip().lower() == "q":
                return done
            try:
                job()
                done += 1
                break
            except Wrong as why:
                bench.say(f"STOP. {why}")
            except NoAnswer as why:
                bench.say(f"STOP. {why} Is its plug loose, or did its volts sag? Then it starts anew.")
    return done


def the_port(name: str | None):
    import serial
    from serial.tools import list_ports

    if not name:
        found = [port.device for port in list_ports.comports() if port.vid == antennas.ADAPTER]
        if len(found) != 1:
            sys.exit(f"I see {len(found)} adapters. Name the port of the right one: uv run servo_numbers.py COM5")
        name = found[0]
    return serial.Serial(name, BAUD, timeout=0.01, write_timeout=0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("port", nargs="?", help="the adapter's port, such as COM5 or /dev/ttyACM0")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--only", choices=[*CALLED, *ANTENNAS], metavar="SERVO", help="number a single one, whatever number it has now")
    which.add_argument("--from", dest="start", choices=[*CALLED, *ANTENNAS], metavar="SERVO", help="begin with this one")
    which.add_argument("--move", choices=CALLED, metavar="SERVO", help="move one slowly both ways, to test it")
    which.add_argument("--antennas", action="store_true", help="the two small ones, on their own adapter with 5 V")
    options = parser.parse_args()
    small = options.antennas or (options.only or options.start or options.move) in ANTENNAS

    bench = Bench(the_port(options.port), small)
    please = "Pull the charger's round plug. Plug in one new servo and nothing else. Put the charger back in."
    if small:
        please = "Switch the 5 V off. Plug in this antenna servo and nothing else. Switch the 5 V back on."
        jobs = {called: lambda name=name: bench.antenna(name) for called, name in ANTENNAS.items()}
    else:
        first = None if options.only else next(iter(CALLED))
        jobs = {name: lambda name=name: bench.one(CALLED[name], again=name == options.only, first=name == first) for name in CALLED}
    if options.move:
        please = "Plug in only this servo, with the charger pulled. Put the charger back in."
        jobs = {options.move: lambda: bench.move(CALLED[options.move])}
    elif options.only:
        jobs = {options.only: jobs[options.only]}
    elif options.start:
        jobs = dict(list(jobs.items())[list(jobs).index(options.start) :])
    done = run(bench, jobs, please)
    print(f"\n{done} of {len(jobs)} done." + ("" if small else " Pull the charger now."))


if __name__ == "__main__":
    main()
