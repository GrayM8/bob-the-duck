"""Watches the 14 servos: lets go when one is missing, and wakes them up without a jerk.

Two rules, both from power_board.toml:

- A servo that hasn't answered for 0.2 s counts as missing. He says which one it is and where to
  look first.
  - Without a hip's swing, a knee, an ankle or more than one servo Bob falls within a second or
    two. So all servos let go while he is still upright, and he sinks down.
  - Without one servo of the neck, or a hip's turn or lean, he can stand. So he stops and stands,
    and that servo stays limp. Without one that moves his head he may walk on once somebody pressed
    Carry on, but his head stays as it is. Without a hip's, or the neck's lowest one, he may not: with
    the neck hanging down he falls when he walks. If he tips over, all of them let go.
- Servos forget their settings when their power goes, and one that hears a goal may switch its
  motor on by itself, with full force. So after every switch-on they are first told to stay
  limp, then get their settings, then are asked where they are, and only then hold that place, with
  a force that grows from very little.

This is only the thinking. Every 20 ms the driver tells step() what it heard and does what comes
back. There is no driver for real servos yet, only the simulated robot in simulated.py.
"""

import math
import tomllib
from dataclasses import dataclass, field, replace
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
EASY = 0.5, 3.0  # rad/s, and for how many s: how a single servo goes back to work while he stands
BEYOND = math.radians(5)  # a joint may seem this far past its end, from how its horn sits. A guess

NO_POWER = "The servos get no power. Check the battery's plug and the fuse, then press Stop and Carry on."

# What each of the board's servo plugs feeds, in the order of the cable
PLUGS = {
    f"{side} {plug}": [f"{side}_{joint}" for joint in joints]
    for side in ("left", "right")
    for plug, joints in {"hip": ("hip_yaw", "hip_roll", "hip_pitch"), "knee": ("knee", "ankle")}.items()
} | {"neck": ["neck_pitch", "head_pitch", "head_yaw", "head_roll"]}


SERVOS = [joint.replace("_", " ") for joints in PLUGS.values() for joint in joints]
NECK = PLUGS["neck"]
WALKS_WITHOUT = [joint for joint in NECK if joint != "neck_pitch"]
STANDS_WITHOUT = [*NECK, *(f"{side}_{joint}" for side in ("left", "right") for joint in ("hip_yaw", "hip_roll"))]


@dataclass(frozen=True)
class Heard:
    """What the driver found out in the last round."""

    powered: bool  # the board says that the servos have power
    angles: dict[str, float | None]  # rad, of each joint. None: no answer, or a garbled one
    settled: bool = False  # every servo it wrote settings to in this round read back the same
    on_feet: bool = True  # it stands or walks


@dataclass(frozen=True)
class Apart:
    """What one servo gets instead of what all the others get."""

    joint: str
    settings: bool = False  # write them first
    force: float = 0.0  # 0 is limp
    hold: float | None = None  # rad


@dataclass(frozen=True)
class Do:
    """What the driver has to do now. It sends in this order, and nothing else."""

    switch: bool = True  # the servos' power, as this program wants it
    send: tuple = ()  # of "ping", "limp", "settings", "read", "hold", "goals"
    force: float = 0.0  # share of the force it may use otherwise. 0 is limp
    hold: dict = field(default_factory=dict)  # rad, for "hold"
    ready: bool = False  # it may stand, walk and get up
    problem: str = ""  # for whoever drives
    apart: Apart | None = None
    stay: bool = False  # it may stand, but not walk
    still: tuple = ()  # joints that keep the goal they have
    easy: tuple = ()  # joints whose goals may only move as slowly as EASY says


class ServoWatch:
    def __init__(self, limits: dict[str, tuple[float, float]]):
        """limits: how far each joint can turn, in rad."""
        self.limits = limits
        self.angles: dict[str, float] = {}
        self.lame, self.part = "", ""  # the servo he stands without, and how far it is with waking up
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
        if self.doing == "ready" and heard.on_feet and len(silent) == 1 and silent[0] in STANDS_WITHOUT:
            self.doing, self.lame, self.part = "standing", silent[0], "gone"
        if self.doing == "standing" and heard.on_feet and set(silent) <= {self.lame}:
            return self.stand(now, heard, bool(silent))
        if (silent or self.doing == "standing") and self.doing != "waking up":
            self.go("waking up", now)
            self.heard |= dict.fromkeys(silent, now - SILENT_FOR)
        if self.doing == "waking up":
            return self.wake(now, heard, silent)

        # Holding its place with a force that grows, then everything as usual
        force = START_FORCE + (1 - START_FORCE) * passed / RAISE_OVER
        if self.doing == "holding" and force < 1:
            return Do(send=("hold", "read"), force=force, hold=self.place)
        self.doing = "ready"
        return Do(send=("goals", "read"), force=1.0, ready=True)

    def stand(self, now: float, heard: Heard, gone: bool) -> Do:
        """On without one servo. When it answers again it is woken alone, while he stands on the others."""
        joint, angle = self.lame, heard.angles[self.lame]
        hip, stay = joint not in NECK, joint not in WALKS_WITHOUT
        group = (joint,) if hip else tuple(NECK)
        do = Do(send=("goals", "read"), force=1.0, ready=True, stay=stay, still=() if hip else group)
        if gone:
            self.part, self.settled, self.lay = "gone", False, None
            then = "He can't walk like this." if stay else "Carry on to drive without moving his head."
            return replace(do, apart=Apart(joint), problem=f"{explain([joint])} {then}")

        if self.part == "gone":
            self.part = "waking"
        back = replace(do, problem=f"The {joint.replace('_', ' ')} servo answers again and goes back to work.")
        passed = now - self.lain
        if self.part == "waking":
            self.settled |= heard.settled
            low, high = self.limits[joint]
            if angle is None or not self.settled:
                return replace(back, apart=Apart(joint, settings=True))
            if self.lay is None or abs(angle - self.lay) > STILL[0]:
                self.lay, self.lain = angle, now
            elif passed >= STILL[1] and low - BEYOND < angle < high + BEYOND:
                self.part, self.place, self.lain = "holding", min(max(angle, low), high), now
                return replace(back, apart=Apart(joint, force=START_FORCE, hold=self.place))
            return replace(back, apart=Apart(joint))
        if self.part == "holding":
            force = START_FORCE + (1 - START_FORCE) * passed / RAISE_OVER
            if force < 1:
                return replace(back, apart=Apart(joint, force=force, hold=self.place))
            self.part, self.lain, passed = "easing", now, 0.0
        if passed < EASY[1]:
            return replace(back, still=(), easy=group)
        self.go("ready", now)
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
            problem = "Waiting until nobody moves his joints." if self.settled else "A servo doesn't keep its settings."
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
