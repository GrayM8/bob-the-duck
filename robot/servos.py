"""The real servos: 14 STS3215 in legs and neck, two SCS0009 for the antennas.

Servos.round() is for the 14 what PretendBoard.round() in simulated.py is for the simulated ones: it does what
ServoWatch wants, and says what came back. Every message first asks ServoWatch.may_send(), and only the control loop
may call round(), never a helper thread: the power board takes the servos' power away when the messages stop.

**Nobody has tried this on a real servo yet.** The tests talk to pretend ones, in pretend_servos.py.
"""

import json
import math
import struct
import time
import tomllib
from collections.abc import Callable
from pathlib import Path

from robot import Reading, Said
from servo_bus import Bus, NoAnswer, TooLate
from servo_watch import EASY, LONGEST, RULES, Do, Heard, ServoWatch

HERE = Path(__file__).parent
MAP = tomllib.loads((HERE / "joints.toml").read_text(encoding="utf-8"))
SETTINGS = tomllib.loads((HERE / "servo_settings.toml").read_text(encoding="utf-8"))
STORED = SETTINGS.pop("stored")
HORNS = json.loads((HERE.parent / "shared" / "servos.json").read_text(encoding="utf-8"))["directions"]

JOINTS = list(MAP["joints"])
NUMBER = {joint: about["number"] for joint, about in MAP["joints"].items()}
LIMITS = {joint: (about["least"], about["most"]) for joint, about in MAP["joints"].items()}  # rad
STAND = {joint: about["stand"] for joint, about in MAP["joints"].items()}  # rad
UP = {joint: 1 if HORNS[joint] == MAP["counts_up"] else -1 for joint in JOINTS}  # whether its count grows with the angle
ZERO = {joint: math.radians(about["zero"]) for joint, about in MAP["joints"].items()}
WALKING, GETTING_UP = SETTINGS["torque_limit"]["value"]["walking"], SETTINGS["torque_limit"]["value"]["getting_up"]

PORT = RULES["switch_on"]["port"]
BAUD = 1_000_000
STEP, MIDDLE = 2 * math.pi / 4096, 2048  # rad
PING_EVERY = 0.05  # s
HAS_POWER = 0.2  # s since the last answer of any servo
SECOND_CHANCE = 0.1  # s without a good answer, after which a servo only gets asked together with the others
AT_ONCE = 20.0  # rad/s. No joint turns faster than this, so a jump beyond it is a wrong answer

# Registers of the STS3215
MODEL, ITS_NUMBER = 3, 5
SWITCH, GOAL, LIMIT = 40, 42, 48
ANGLE, SPEED, LOAD, VOLTS, CELSIUS, STATUS, CURRENT, END = 56, 58, 60, 62, 63, 65, 69, 71
ANSWER = struct.Struct("<HHHBBxB3xH")  # what stands from ANGLE to END: those seven
AMPS = 0.0065  # A for each step of CURRENT
STS3215, SCS0009 = (9, 3), (5, 4)  # what registers 3 and 4 say, by LeRobot's list: 777 and 1284
TROUBLE = {0: "volts", 1: "angle sensor", 2: "too hot", 3: "too much current", 5: "let go"}  # the error bits


def signed(value: int) -> int:
    """The highest bit says that it is below 0."""
    return 32768 - value if value & 32768 else value


def to_steps(joint: str, angle: float) -> int:
    return round(MIDDLE + UP[joint] * (angle + ZERO[joint]) / STEP)


def to_angle(joint: str, steps: int) -> float:
    return UP[joint] * (steps - MIDDLE) * STEP - ZERO[joint]


def chunks() -> list[tuple[int, bytes]]:
    """servo_settings.toml as messages, in its order. Neighbors go together."""
    done = []
    for setting in sorted(SETTINGS.values(), key=lambda setting: setting["order"]):
        value = setting["value"]
        if isinstance(value, dict):  # legs and head have the same p so far, and the force limit starts at nothing
            value = value["legs"] if "legs" in value else 0
        registers = setting["register"] if isinstance(setting["register"], list) else [setting["register"]]
        for register in registers:
            values = value.to_bytes(setting.get("bytes", 1), "little")
            if done and done[-1][0] + len(done[-1][1]) == register:
                done[-1] = done[-1][0], done[-1][1] + values
            else:
                done.append((register, values))
    return done


CHUNKS = chunks()
CHECKED = min(register for register, _ in CHUNKS), 50  # these are read back in one go, and the others one by one


class Servos:
    def __init__(self, port, clock=time.monotonic):
        """port: see Bus."""
        self.watch = ServoWatch(LIMITS)
        self.clock = clock
        self.bus = Bus(port, lambda: self.watch.may_send(clock()), clock=clock)
        self.readings: dict[str, Reading | None] = dict.fromkeys(JOINTS)
        self.last: dict[str, tuple[float, float]] = {}  # when each one last gave an angle, and which
        self.answered = -math.inf  # when any of them did
        self.pinged, self.turn = -math.inf, 0
        self.goals: dict[str, float] = {}  # rad, what each one was told last
        self.told = clock()  # when
        self.on = set()  # which ones have their force on
        self.limit = dict.fromkeys(JOINTS, 0)  # what each one was told last, in thousandths
        self.forgot = dict.fromkeys(JOINTS, 0)  # how often one had lost its settings while he was up
        self.jumps = dict.fromkeys(JOINTS, 0)  # answers that can't be true

    def round(self, do: Do, goals: dict | Callable | None = None, push: float = 1.0, **more) -> Heard:
        """goals: rad for each joint, if it says "goals". push: share of the usual force, 0.75 for getting up and
        0 in a fall, which only brakes. Or a function that says both, or None to let go of everything: it is asked
        after the servos have answered, so it can use what is in self.readings. more: for Heard."""
        settled, self.unsettled = False, ()
        self.readings = dict.fromkeys(JOINTS)
        try:
            if do.switch and do.send:
                settled = self.obey(do, goals or {}, push)
        except TooLate:
            pass  # ServoWatch knows, and lets them all start anew
        now = self.clock()
        return Heard(
            powered=now - self.answered <= HAS_POWER,
            angles={joint: reading and reading.angle for joint, reading in self.readings.items()},
            volts={joint: reading and reading.volts for joint, reading in self.readings.items()},
            settled=settled,
            unsettled=self.unsettled,
            **more,
        )

    def obey(self, do: Do, goals: dict | Callable, push: float) -> bool:
        apart, settled = do.apart, False
        others = [joint for joint in JOINTS if not apart or joint != apart.joint]
        if "ping" in do.send:
            self.ping()
            return False
        if "limp" in do.send:
            self.let_go(JOINTS)
        if apart and not apart.force:
            self.let_go([apart.joint])
        if "settings" in do.send or apart and apart.settings:
            settled = self.settle(others if "settings" in do.send else [apart.joint])
        if "read" in do.send:
            self.listen()
        if callable(goals):
            if not (thought := goals()):
                self.let_go(JOINTS)
                return settled
            goals, push = thought

        now = self.clock()
        far = EASY[0] * min(now - self.told, LONGEST)
        self.told = now
        force = {}
        if "hold" in do.send:
            goals, force = do.hold, dict.fromkeys(others, do.force)
        elif "goals" in do.send:
            force = dict.fromkeys(others, do.force)
            for joint in {*do.still, *do.easy} & set(self.goals):
                step = far if joint in do.easy else 0.0
                goals = goals | {joint: self.goals[joint] + min(max(goals[joint] - self.goals[joint], -step), step)}
        if apart and apart.force:
            goals, force = goals | {apart.joint: apart.hold}, force | {apart.joint: apart.force}
        if force:
            self.move({joint: goals[joint] for joint in force}, force, push)
        if do.ready:
            self.check_one(others)
        return settled

    # --- What it says

    def ping(self):
        """Asks one after the other for its number, until one has power."""
        if self.clock() - self.pinged < PING_EVERY:
            return
        self.pinged = self.clock()
        number = NUMBER[JOINTS[self.turn % len(JOINTS)]]
        self.turn += 1
        try:
            self.bus.read(number, ITS_NUMBER, 1)
            self.answered = self.clock()
        except NoAnswer:
            pass

    def let_go(self, joints: list[str]):
        """Never with a goal in the same message: a servo that hears one turns its force on by itself."""
        self.bus.write_many(SWITCH, {NUMBER[joint]: b"\0" for joint in joints})
        self.on -= set(joints)
        self.limit |= dict.fromkeys(joints, 0)

    def settle(self, joints: list[str]) -> bool:
        """Writes the settings, with no force allowed yet, and reads them back. Whether all of them have them."""
        self.limit |= dict.fromkeys(joints, 0)
        for register, values in CHUNKS:
            self.bus.write_many(register, {NUMBER[joint]: values for joint in joints})
        self.unsettled = tuple(joint for joint, good in self.has(joints).items() if not good)
        return not self.unsettled

    def has(self, joints: list[str]) -> dict[str, bool]:
        """Which ones answer, and have what they should."""
        good = dict.fromkeys(joints, True)
        first, end = CHECKED
        parts = [(first, end - first), *((register, len(v)) for register, v in CHUNKS if not first <= register < end)]
        for start, size in parts:
            heard = self.bus.read_many([NUMBER[joint] for joint in joints], start, size)
            for number in [NUMBER[joint] for joint in joints if NUMBER[joint] not in heard] * 2:
                if number not in heard:
                    heard |= self.once_more(number, start, size)
            for joint in joints:
                good[joint] &= NUMBER[joint] in heard and self.right(joint, start, heard[NUMBER[joint]][1])
        return good

    def should_have(self, joint: str) -> list[tuple[int, bytes]]:
        """CHUNKS, with the force limit this servo was told last."""
        limit = self.bus.pack(self.limit[joint], 2)
        return [(at, values[:-2] + limit if at + len(values) == LIMIT + 2 else values) for at, values in CHUNKS]

    def right(self, joint: str, start: int, values: bytes) -> bool:
        """Whether these registers of a servo are what they should be, from start on."""
        end = start + len(values)
        return all(values[at - start :][: len(one)] == one for at, one in self.should_have(joint) if start <= at < end)

    def move(self, goals: dict[str, float], force: dict[str, float], push: float):
        """The force limits first, then the goals, and only then their force on."""
        limits = {joint: round(WALKING * push * force[joint]) for joint in goals}
        new = [joint for joint in goals if limits[joint] != self.limit[joint] or joint not in self.on]
        self.bus.write_many(LIMIT, {NUMBER[joint]: self.bus.pack(limits[joint], 2) for joint in new})
        self.limit |= limits
        self.goals |= {joint: min(max(goal, LIMITS[joint][0]), LIMITS[joint][1]) for joint, goal in goals.items()}
        self.bus.write_many(GOAL, {NUMBER[joint]: self.bus.pack(to_steps(joint, self.goals[joint]), 2) for joint in goals})
        self.bus.write_many(SWITCH, {NUMBER[joint]: b"\1" for joint in goals if joint not in self.on})
        self.on |= set(goals)

    # --- What it hears

    def listen(self):
        """Asks all 14 at once. Those that have only just gone silent get a second question of their own."""
        start = self.clock()
        heard = self.bus.read_many(list(NUMBER.values()), ANGLE, END - ANGLE)
        for joint in JOINTS:
            if NUMBER[joint] not in heard and start - self.last.get(joint, (0.0, 0.0))[0] < SECOND_CHANCE:
                heard |= self.once_more(NUMBER[joint], ANGLE, END - ANGLE)
        self.turn += 1
        now = self.clock()
        if heard:
            self.answered = now
        for joint in JOINTS:
            if NUMBER[joint] in heard:
                self.readings[joint] = self.believe(joint, self.understand(joint, heard[NUMBER[joint]][1]), now)

    def once_more(self, number: int, start: int, size: int) -> dict[int, tuple[int, bytes]]:
        try:
            return {number: (0, self.bus.read(number, start, size))}
        except NoAnswer:
            return {}

    def understand(self, joint: str, values: bytes) -> Reading:
        angle, speed, load, volts, celsius, status, current = ANSWER.unpack(values)
        return Reading(
            angle=to_angle(joint, signed(angle)),
            speed=UP[joint] * signed(speed) * STEP,
            load=(load & 1023) / 1000,
            volts=volts / 10,
            celsius=celsius,
            amps=(current & 32767) * AMPS,
            trouble=tuple(what for bit, what in TROUBLE.items() if status >> bit & 1) if status else (),
        )

    def believe(self, joint: str, reading: Reading, now: float) -> Reading | None:
        """One garbled answer in 256 still has the right checksum. Nobody turns that fast, so it shows."""
        when, angle = self.last.get(joint, (-math.inf, 0.0))
        if abs(reading.angle - angle) > AT_ONCE * (now - when):
            self.jumps[joint] += 1
            return None
        self.last[joint] = now, reading.angle
        return reading

    def check_one(self, joints: list[str]):
        """While he is up: whether a servo still has its settings. One whose volts dipped starts again without them."""
        joint = joints[self.turn % len(joints)]
        if not self.readings[joint]:
            return
        first, end = CHECKED
        try:
            values = self.bus.read(NUMBER[joint], first, end - first)
        except NoAnswer:
            return
        if joint in self.on and not (self.right(joint, first, values) and values[SWITCH - first] == 1):
            self.forgot[joint] += 1
            for register, one in self.should_have(joint):
                self.bus.write_many(register, {NUMBER[joint]: one})
            self.on.discard(joint)  # so its force gets switched on again, with the next goal

    def said(self) -> Said:
        bus, numbers = self.bus, NUMBER.items()
        return Said(
            readings=self.readings,
            asked={joint: bus.asked[number] for joint, number in numbers},
            bad={joint: bus.silent[number] + bus.garbled[number] + self.jumps[joint] for joint, number in numbers},
            forgot=dict(self.forgot),
        )

    def stop(self):
        """All force off, and not a word more. The board takes their power away then. He falls down."""
        try:
            for _ in range(2):
                self.let_go(JOINTS)
        except TooLate:
            pass


def open_port(name: str = PORT, wait: float = 0.002):
    """The serial port with the servos on it."""
    import serial

    return serial.Serial(name, BAUD, timeout=wait, write_timeout=0.1)
