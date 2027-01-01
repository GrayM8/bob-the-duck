"""The motion sensor, an ST LSM6DSV16X under the back cage. It feels how fast the body turns and which way is down.

It works out the direction of down itself, 240 times a second, from both of its senses. Every round takes what is new
over two wires (I2C) that run up through the neck. The walk gets the same three things as in the simulator:

- turning: rad/s around the axes that point ahead, left and up
- down: which way is down, 1 long, along the same axes. Upright that is (0, 0, -1)
- age: s since the last good reading. The loop takes the force out of all servos when it gets above LOST

Try it, and see whether it sits the right way round, by tilting him by hand:

    uv run motion_sensor.py

**Nobody has tried this on a real sensor yet.** The registers come from ST's own driver
(https://github.com/STMicroelectronics/lsm6dsv16x-pid), and the tests use a pretend one.
"""

import math
import subprocess
import time
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from level import MOST, correct

PINS = tomllib.loads((Path(__file__).parent / "pins.toml").read_text(encoding="utf-8"))["motion_sensor"]
LOST = PINS["lost"]  # s
PORT, ADDRESS = 1, 0x6B
RATE = 240  # readings a second

# Registers
FUNCTIONS, FIFO_BATCH, FIFO_MODE, WHO_AM_I = 0x01, 0x09, 0x0A, 0x0F
CTRL_ACCEL, CTRL_GYRO, CTRL_COMMON, RANGE_GYRO, RANGE_ACCEL = 0x10, 0x11, 0x12, 0x15, 0x17
FIFO_COUNT, GYRO, ACCEL, FIFO_TAG = 0x1B, 0x22, 0x28, 0x78
# and those behind FUNCTIONS, which work out which way is down
FUSION_ON, FUSION_TO_FIFO, FUSION_RATE, FUSION_START = 0x04, 0x44, 0x5E, 0x66
ITS_NAME = 0x70
GRAVITY = 0x17  # the tag of a reading of down in its list

DPS = math.radians(0.035)  # rad/s for each step, up to 1000 degrees a second
G = 0.000244  # for each step, up to 8 g
GRAVITY_G = 0.000061

SETUP = [
    (CTRL_COMMON, 0x44),  # no half-new numbers, and the register counts up by itself
    (RANGE_GYRO, 0x03),
    (RANGE_ACCEL, 0x02),
    (CTRL_ACCEL, 0x07),  # 240 a second, the precise way
    (CTRL_GYRO, 0x07),
    (FIFO_BATCH, 0x00),  # only down goes into the list
    (FIFO_MODE, 0x06),  # the oldest falls out when it is full
]
FREEZE = 5  # the very same numbers so often in a row: a real one always trembles a bit
JUMP = 0.35  # rad that down may differ from what the turning says, in one round
AGREE = math.radians(10)  # at the start, held still, its two ideas of down may differ by this


class Trouble(Exception):
    """The sensor doesn't do what it should."""


@dataclass(frozen=True)
class Motion:
    turning: np.ndarray
    down: np.ndarray
    age: float


def axes() -> np.ndarray:
    """Turns the sensor's axes into the body's."""
    names = {"x": 0, "y": 1, "z": 2}
    matrix = np.zeros((3, 3))
    for row, name in enumerate(PINS["axes"]):
        matrix[row, names[name[1]]] = 1.0 if name[0] == "+" else -1.0
    return matrix


class I2C:
    """The two wires, on the Raspberry Pi."""

    SCL = 3  # GPIO

    def __init__(self, port: int = PORT, address: int = ADDRESS):
        from smbus2 import SMBus, i2c_msg

        self.message, self.bus, self.address = i2c_msg, SMBus(port), address
        self.pulses = 0

    def read(self, register: int, count: int) -> bytes:
        ask, answer = self.message.write(self.address, [register]), self.message.read(self.address, count)
        self.bus.i2c_rdwr(ask, answer)
        return bytes(answer)

    def write(self, register: int, value: int):
        self.bus.i2c_rdwr(self.message.write(self.address, [register, value]))

    def free(self) -> bool:
        """A sensor that was cut off in the middle of an answer holds the wire down until it hears the rest of its
        clock. One pulse for each call, so that nobody has to wait. True after the ninth."""
        if not self.pulses:
            self.normal = subprocess.run(["pinctrl", "get", str(self.SCL)], capture_output=True, text=True).stdout.split()[1]
        self.pulses += 1
        for level in ("dl", "dh"):
            subprocess.run(["pinctrl", "set", str(self.SCL), "op", level])
        if self.pulses < 9:
            return False
        subprocess.run(["pinctrl", "set", str(self.SCL), self.normal, "pu"])
        self.pulses = 0
        return True


class MotionSensor:
    def __init__(self, wire, clock=time.monotonic, sleep=time.sleep):
        """wire: I2C(), or something else with read(), write() and free()."""
        self.wire, self.clock, self.sleep = wire, clock, sleep
        self.sits = self.axes = axes()  # as it is screwed on, and with what level.py found
        self.turning, self.down = np.zeros(3), np.array([0.0, 0.0, -1.0])
        self.when = self.asked = -math.inf  # the last good reading, and the last try
        self.sign = 0.0  # its "gravity" may point up or down. Compared with what it weighs
        self.same, self.raw = 0, b""
        self.strange = 0  # readings in a row that can't be true
        self.broken = "never started"
        self.count = Counter()  # what went wrong, for the diary

    def correct(self, askew):
        """askew: rad that it leans ahead and left, by level.py."""
        self.axes = correct(askew) @ self.sits

    # --- Starting it

    def start(self):
        """Raises Trouble or OSError if it doesn't work. Takes about 0.03 s."""
        if (name := self.wire.read(WHO_AM_I, 1)[0]) != ITS_NAME:
            raise Trouble(f"The motion sensor calls itself {name:#x} instead of {ITS_NAME:#x}.")
        self.wire.write(CTRL_COMMON, 0x01)  # forget everything
        self.sleep(0.01)
        for register, value in SETUP:
            self.wire.write(register, value)
        self.wire.write(FUNCTIONS, 0x80)
        try:
            self.change(FUSION_RATE, 0x38, 4 << 3)
            self.change(FUSION_TO_FIFO, 0x10, 0x10)
            self.change(FUSION_ON, 0x02, 0x02)
            self.change(FUSION_START, 0x02, 0x02)
        finally:
            self.wire.write(FUNCTIONS, 0x00)
        for register, value in SETUP:
            if self.wire.read(register, 1)[0] != value:
                raise Trouble("The motion sensor doesn't keep its settings.")
        self.sign, self.same, self.strange, self.broken = 0.0, 0, 0, ""

    def change(self, register: int, bits: int, value: int):
        self.wire.write(register, self.wire.read(register, 1)[0] & ~bits | value)

    # --- Every round

    def read(self) -> Motion:
        """What it says now, or what it said last. Never waits, and never raises."""
        now = self.clock()
        try:
            if self.broken:
                self.mend()
            else:
                self.look(now)
        except (OSError, Trouble) as error:
            self.count["no answer" if isinstance(error, OSError) else "strange"] += 1
            if now - self.when > LOST:
                self.broken = str(error)
        self.asked = now
        return Motion(self.turning, self.down, now - self.when)

    def mend(self):
        """One small step at a time. He lies there limp meanwhile."""
        if self.wire.free():
            self.count["started again"] += 1
            self.start()

    def look(self, now: float):
        raw = self.wire.read(FIFO_COUNT, ACCEL + 6 - FIFO_COUNT)
        waiting = raw[0] | (raw[1] & 1) << 8
        turning = self.axes @ np.frombuffer(raw[GYRO - FIFO_COUNT :][:6], "<i2") * DPS
        pull = self.axes @ np.frombuffer(raw[ACCEL - FIFO_COUNT :][:6], "<i2") * G
        self.same = self.same + 1 if raw[2:] == self.raw else 0
        self.raw = raw[2:]
        if self.same >= FREEZE:
            raise Trouble("The motion sensor says the same all the time.")
        if not waiting:
            if now - self.when > LOST:
                raise Trouble("The motion sensor has nothing new.")
            return
        words = self.wire.read(FIFO_TAG, 7 * min(waiting, 16))  # after a pause the rest comes in the next rounds
        newest = [words[k + 1 : k + 7] for k in range(0, len(words), 7) if words[k] >> 3 == GRAVITY]
        if not newest:
            return
        gravity = self.axes @ np.frombuffer(newest[-1], "<i2") * GRAVITY_G
        long = np.linalg.norm(gravity)
        if not 0.9 < long < 1.1:
            raise Trouble(f"Down is {long:.2f} long.")
        if not self.sign:
            self.compare(gravity / long, pull, turning)
        down = self.sign * gravity / long
        passed = min(now - self.when, 0.1)
        turned = self.down - np.cross(turning, self.down) * passed  # where the turning says it should be by now
        if self.sign and self.when > now - LOST and np.linalg.norm(down - turned) > JUMP:
            self.strange += 1
            if self.strange < 3:  # said three times, it's true
                raise Trouble("Down jumped.")
        self.strange = 0
        self.turning = turning
        if self.sign:
            self.down, self.when = down, now

    def compare(self, gravity: np.ndarray, pull: np.ndarray, turning: np.ndarray):
        """Held still, he only feels the floor push up. Then it shows which way its "gravity" points."""
        if np.linalg.norm(turning) > 0.2 or abs(np.linalg.norm(pull) - 1) > 0.1:
            return
        together = float(gravity @ pull) / np.linalg.norm(pull)
        if abs(together) > math.cos(AGREE):
            self.sign = -1.0 if together > 0 else 1.0


# --- Does it sit the right way round?

SHOWS = [
    ("Put him upright on a flat table and let go of him.", lambda down: -down[2] > 0.95, "He is upright"),
    ("Tip him forward, beak toward the table, about half way, and hold him there.", lambda down: down[0] > 0.4 and abs(down[1]) < 0.35, "He is tipped forward"),
    ("Now tip him to his own left, about half way, and hold him there.", lambda down: down[1] > 0.4 and abs(down[0]) < 0.35, "He is tipped to the left"),
]


def settle(sensor: MotionSensor, seconds: float) -> tuple[Motion, np.ndarray]:
    """Reads for a while. The last reading, and how far he turned meanwhile, in rad."""
    turned, motion = np.zeros(3), sensor.read()
    for _ in range(round(seconds * 50)):
        sensor.sleep(0.02)
        motion = sensor.read()
        turned += motion.turning * 0.02
    return motion, turned


def try_it(sensor: MotionSensor, ask=input, say=print) -> bool:
    """Whether it feels what a person does with him."""
    sensor.start()
    good = True
    for please, right, name in SHOWS:
        ask(f"{please} Then press Enter. ")
        motion, _ = settle(sensor, 1.5)
        if motion.age > LOST:
            say(f"No good reading. Hold him still. {sensor.broken}")
            return False
        fits = right(motion.down)
        good &= fits
        say(f"{'Right' if fits else 'WRONG'}: down is {motion.down.round(2).tolist()} ahead, left and up. {name if fits else 'I expected something else'}.")
        if name == "He is upright" and fits:
            ahead, left = np.degrees(np.arcsin(np.clip(motion.down[:2], -1, 1)))
            say(f"He leans {ahead:.1f} degrees forward and {left:.1f} to the left. Up to {math.degrees(MOST):.0f} is fine, he puts that right himself.")
    ask("Put him upright again. Press Enter, and then turn him a quarter turn to his left within 4 seconds. ")
    _, turned = settle(sensor, 4)
    fits = math.radians(45) < turned[2] < math.radians(135)
    say(f"{'Right' if fits else 'WRONG'}: he turned {math.degrees(turned[2]):.0f} degrees to the left.")
    if not good or not fits:
        say("Don't let him walk like this. Either it is screwed on another way, or axes in pins.toml is wrong.")
    return good and fits


def main():
    sensor = MotionSensor(I2C())
    try:
        raise SystemExit(0 if try_it(sensor) else 1)
    except (OSError, Trouble) as error:
        raise SystemExit(f"The motion sensor doesn't work: {error}. Is its cable plugged in, and I2C switched on?") from None


if __name__ == "__main__":
    main()
