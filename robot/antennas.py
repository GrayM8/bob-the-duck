"""The two antenna servos, Feetech SCS0009. They hang on their own adapter in the head, with 5 V.

They have nothing to do with the power board: they stay on as long as the computer does. An antenna that is missing,
or has no limits yet, stays limp, and the robot carries on without it.

**Nobody has tried this on a real servo yet.** The tests use pretend ones.
"""

import math
import time

from servo_bus import Bus, NoAnswer
from servos import BAUD, MAP, MODEL, SCS0009, STORED

SERVOS = {name: about for name, about in MAP["antennas"].items() if isinstance(about, dict)}
LIMITS = STORED["antennas"]
STEP = math.radians(300 / 1024)
TURN = (LIMITS["most"]["value"] - LIMITS["least"]["value"]) // 2  # steps from upright to either end
SPEED = 300  # steps/s, 88 degrees. A guess at what looks alive and isn't loud
TOO_MANY_VOLTS = 7.4  # they die above it
ADAPTER = 0x1A86  # the maker's number of the chip on Waveshare's adapter

LEAST, SWITCH, GOAL, ANGLE, VOLTS = 9, 40, 42, 56, 62


class Antennas:
    def __init__(self, port, clock=time.monotonic):
        self.bus = Bus(port, high_first=True, clock=clock)
        self.middle: dict[str, int] = {}  # of those that work
        self.at: dict[str, bytes] = {}  # where they were when they woke up
        self.problems: dict[str, str] = {}

    def wake(self):
        """Looks at both, and holds the good ones where they are."""
        self.middle, self.problems, self.at = {}, {}, {}
        for name in SERVOS:
            try:
                if why := self.look_at(name):
                    self.problems[name] = why
            except NoAnswer:
                self.problems[name] = f"No answer from the {name.replace('_', ' ')}. Check its plug."
        self.move(self.at)
        self.bus.write_many(SWITCH, {SERVOS[name]["number"]: b"\1" for name in self.middle})

    def look_at(self, name: str) -> str:
        """What is wrong with it, or nothing."""
        number, called = SERVOS[name]["number"], name.replace("_", " ")
        if tuple(self.bus.read(number, MODEL, 2)) != SCS0009:
            return f"The {called}'s servo is another kind. Unplug it."
        if (volts := self.bus.read(number, VOLTS, 1)[0] / 10) > TOO_MANY_VOLTS:
            return f"The {called} gets {volts:.1f} V and stands {TOO_MANY_VOLTS}. Unplug it now."
        least = self.bus.unpack(self.bus.read(number, LEAST, 2))
        most = self.bus.unpack(self.bus.read(number, LEAST + 2, 2))
        gentle = [LIMITS[name] for name in ("most_torque", "let_go_above", "let_go_after", "let_go_to")]
        right = all(self.bus.unpack(self.bus.read(number, one["register"], one.get("bytes", 1))) == one["value"] for one in gentle)
        if not right or not 0 < most - least <= 2 * TURN:
            return f"The {called} has no limits yet, so it could hit the head. Run servo_numbers.py for it."
        self.at[name] = self.bus.read(number, ANGLE, 2)
        self.middle[name] = (least + most) // 2
        return ""

    def turn(self, **forward: float):
        """How far each one tips forward, in rad. Less than 0 is backward. turn(left_antenna=0.3)"""
        goals = {}
        for name in forward.keys() & self.middle.keys():
            steps = min(max(round(forward[name] / STEP), -TURN), TURN)
            up = 1 if SERVOS[name]["forward"] == "up" else -1
            goals[name] = self.bus.pack(self.middle[name] + up * steps, 2)
        self.move(goals)

    def move(self, goals: dict[str, bytes]):
        rest = self.bus.pack(0, 2) + self.bus.pack(SPEED, 2)
        self.bus.write_many(GOAL, {SERVOS[name]["number"]: goal + rest for name, goal in goals.items()})

    def let_go(self):
        self.bus.write_many(SWITCH, {SERVOS[name]["number"]: b"\0" for name in SERVOS})


def find_port(wait: float = 0.01):
    """The adapter's port, or None. There is only one on USB: the other is on the power board."""
    import serial
    from serial.tools import list_ports

    found = [port.device for port in list_ports.comports() if port.vid == ADAPTER]
    return serial.Serial(found[0], BAUD, timeout=wait, write_timeout=0.1) if len(found) == 1 else None
