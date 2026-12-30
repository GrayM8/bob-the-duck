"""Watches the 14 servos: lets go when one is missing, and wakes them up without a jerk.

Two rules, both from power_board.toml:

- A servo that hasn't answered for 0.2 s counts as missing. Without a knee or a whole plug Bob
  falls within a second or two. So all servos let go while he is still upright, he sinks down,
  and he says which one is missing and which plug feeds it.
- Servos forget their settings when their power goes, and one that hears a goal may switch its
  motor on by itself, with full force. So after every switch-on they are first told to stay
  limp, then get their settings, then are asked where they are, and only then hold that place, with
  a force that grows from very little.

This is only the thinking. Every 20 ms the driver tells step() what it heard and does what comes
back. There is no driver for real servos yet, only the simulated robot in simulated.py.
"""

import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

RULES = tomllib.loads((Path(__file__).parent / "power_board.toml").read_text(encoding="utf-8"))
SILENT_FOR = RULES["silent_servos"]["silent_for"]  # s
SWITCH_ON_WITHIN = RULES["switch_on"]["within"]  # s
START_FORCE = RULES["power_came_back"]["start_force"] / 1000
RAISE_OVER = RULES["power_came_back"]["raise_over"]  # s
SLOWLY = RULES["power_came_back"]["slowly"]  # rad/s, how fast goals may move until he stands again
REST = 1.0  # s without a word, so that the board's switch cools down
STILL = math.radians(1), 0.3  # moving less than this for so many s is lying still
SLOW = 1.5  # s until it says why it is still limp
BEYOND = math.radians(5)  # a joint may seem this far past its end, from how its horn sits. A guess

NO_POWER = "The servos get no power. Check the battery's plug and the fuse, then press Stop and Carry on."

# What each of the board's servo plugs feeds, in the order of the cable
PLUGS = {
    f"{side} {plug}": [f"{side}_{joint}" for joint in joints]
    for side in ("left", "right")
    for plug, joints in {"hip": ("hip_yaw", "hip_roll", "hip_pitch"), "knee": ("knee", "ankle")}.items()
} | {"neck": ["neck_pitch", "head_pitch", "head_yaw", "head_roll"]}


@dataclass(frozen=True)
class Heard:
    """What the driver found out in the last round."""

    powered: bool  # the board says that the servos have power
    angles: dict[str, float | None]  # rad, of each joint. None: no answer, or a garbled one
    settled: bool = False  # every servo took its settings from this round and read back the same


@dataclass(frozen=True)
class Do:
    """What the driver has to do now. It sends in this order, and nothing else."""

    switch: bool = True  # the servos' power, as this program wants it
    send: tuple = ()  # of "ping", "limp", "settings", "read", "hold", "goals"
    force: float = 0.0  # share of the force it may use otherwise. 0 is limp
    hold: dict = field(default_factory=dict)  # rad, for "hold"
    ready: bool = False  # it may stand, walk and get up
    problem: str = ""  # for whoever drives


class ServoWatch:
    def __init__(self, limits: dict[str, tuple[float, float]]):
        """limits: how far each joint can turn, in rad."""
        self.limits = limits
        self.angles: dict[str, float] = {}
        self.missing: list[str] = []
        self.go("switching on", 0.0)

    def go(self, doing: str, now: float):
        self.doing, self.since = doing, now
        self.heard = dict.fromkeys(self.limits, now)
        self.settled = False
        self.lay, self.lain = None, now  # where the joints were when they last moved, and when that was

    def already_awake(self, now: float):
        """For the simulator, which starts with the robot on its feet."""
        self.go("ready", now)

    def try_again(self, now: float):
        """Somebody had a look and wants to go on."""
        if self.doing == "gave up":
            self.go("switching on", now)

    def step(self, now: float, heard: Heard) -> Do:
        for joint, angle in heard.angles.items():
            if angle is not None:
                self.angles[joint], self.heard[joint] = angle, now
        passed = now - self.since

        if self.doing == "gave up":
            return Do(switch=False, problem=NO_POWER)
        if self.doing == "resting":
            if passed >= REST:
                self.go("switching on", now)
            return Do(switch=False, problem="The servos lost their power.")
        if self.doing == "switching on":
            if not heard.powered:
                if passed > SWITCH_ON_WITHIN:
                    self.go("gave up", now)
                    return self.step(now, heard)
                return Do(send=("ping",))
            self.go("waking up", now)
            return Do(send=("limp", "settings", "read"))
        if not heard.powered:
            self.go("resting", now)
            return Do(switch=False, problem="The servos lost their power.")

        silent = [joint for joint in self.limits if now - self.heard[joint] >= SILENT_FOR]
        if silent:
            if self.doing != "waking up":
                self.go("waking up", now)
                self.heard |= dict.fromkeys(silent, now - SILENT_FOR)
            self.missing = silent
        if self.doing == "waking up":
            return self.wake(now, heard, silent)

        # Holding its place with a force that grows, then everything as usual
        force = START_FORCE + (1 - START_FORCE) * passed / RAISE_OVER
        if self.doing == "holding" and force < 1:
            return Do(send=("hold", "read"), force=force, hold=self.place)
        self.doing = "ready"
        return Do(send=("goals", "read"), force=1.0, ready=True)

    def wake(self, now: float, heard: Heard, silent: list[str]) -> Do:
        """Limp, until all 14 answer, have their settings and lie still."""
        self.settled |= heard.settled
        reading = heard.angles if None not in heard.angles.values() else None
        beyond = []
        if self.settled and reading:
            beyond = [j for j, (low, high) in self.limits.items() if not low - BEYOND < reading[j] < high + BEYOND]
            if not self.lay or any(abs(reading[j] - self.lay[j]) > STILL[0] for j in self.limits):
                self.lay, self.lain = reading, now
            if now - self.lain >= STILL[1] and not beyond and not silent:
                self.place = {j: min(max(reading[j], low), high) for j, (low, high) in self.limits.items()}
                self.go("holding", now)
                return Do(send=("hold", "read"), force=START_FORCE, hold=self.place)

        problem = ""
        if silent:
            problem = explain(silent)
        elif beyond:
            joint = beyond[0].replace("_", " ")
            problem = f"The {joint} reads {math.degrees(reading[beyond[0]]):.0f} degrees, more than it can turn. Check its horn and its zero."
        elif now - self.since > SLOW:
            problem = "Waiting until nobody moves its joints." if self.settled else "A servo doesn't keep its settings."
        send = ("limp", "read") if self.settled else ("limp", "settings", "read")
        return Do(send=send, problem=problem)


def explain(silent: list[str]) -> str:
    """Which servos are missing, and where to look first."""
    if len(silent) == sum(map(len, PLUGS.values())):
        return "No servo answers. Check the cable between the computer and the power board."
    found = []
    for plug, joints in PLUGS.items():
        gone = [joint for joint in joints if joint in silent]
        if not gone:
            continue
        names = " and ".join(joint.replace("_", " ") for joint in gone)
        first = joints.index(gone[0])
        if gone == joints:
            look = f"the {plug} plug on the power board"
        elif gone == joints[first:]:
            look = f"the cable from the {joints[first - 1].replace('_', ' ')} servo"
        else:
            look = "the servo itself, because the ones behind it answer"
        found.append(f"No answer from {names}. Check {look}.")
    return " ".join(found)
