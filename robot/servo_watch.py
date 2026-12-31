"""Watches the 14 servos: lets go when one is missing, and wakes them up without a jerk.

Four rules, all from power_board.toml:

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
- The board takes their power away when this program says nothing for 0.3 to 0.65 s, and gives it back
  with the next message. So a program that hung for a moment and simply carried on would send goals to
  servos without settings. That's why the driver asks may_send() before every single message. After a
  pause of more than 0.25 s nothing goes out any more, and all servos start anew.
- Every servo tells how many volts it gets. One that gets 3 V less than the best counts as missing,
  because it may only live on through its data wire. With 0.5 V less while he stands, a plug or a
  joint is going bad: that's a warning, and he carries on.

This is only the thinking. Every 20 ms the driver tells step() what it heard and does what comes
back. step() and may_send() want the time of a clock that never jumps, time.monotonic(). The driver
for real servos is in servos.py, the one for the simulated robot in simulated.py.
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
LATE = RULES["power_came_back"]["late"]  # s after the last message, then nothing goes out any more
GONE, WORN = RULES["low_volts"]["gone_below"], RULES["low_volts"]["worn_below"]  # V less than the best
COMPARE_OVER, EMPTY = RULES["low_volts"]["over"], RULES["low_volts"]["battery_empty"]  # s and V
FUSES = RULES["fuses"]
REST = 1.0  # s without a word: then the power is surely off, and the board's switch cools down
LONGEST = 0.06  # s, what a round counts at most. In a longer one nobody asked the servos anything
STILL = math.radians(1), 0.3  # moving less than this for so many s is lying still
SLOW = 1.5  # s until it says why it is still limp
EASY = 0.5, 3.0  # rad/s, and for how many s: how a single servo goes back to work while he stands
BEYOND = math.radians(5)  # a joint may seem this far past its end, from how its horn sits. A guess

HUNG = "His program hung for a moment, so all his servos start anew."
LOST = "The servos lost their power."
NO_POWER = "The servos get no power. Check the battery's plug and the fuse, then press Stop and Carry on."

# What each of the board's servo plugs feeds, in the order of the cable
PLUGS = {
    f"{side} {plug}": [f"{side}_{joint}" for joint in joints]
    for side in ("left", "right")
    for plug, joints in {"hip": ("hip_yaw", "hip_roll", "hip_pitch"), "knee": ("knee", "ankle")}.items()
} | {"neck": ["neck_pitch", "head_pitch", "head_yaw", "head_roll"]}


# What the page says, as on the labels: left_hip_yaw is the "left hip turn"
CALLED = {joint: about["called"] for joint, about in tomllib.loads((Path(__file__).parent / "joints.toml").read_text(encoding="utf-8"))["joints"].items()}
NECK = PLUGS["neck"]
WALKS_WITHOUT = [joint for joint in NECK if joint != "neck_pitch"]
STANDS_WITHOUT = [*NECK, *(f"{side}_{joint}" for side in ("left", "right") for joint in ("hip_yaw", "hip_roll"))]


@dataclass(frozen=True)
class Heard:
    """What the driver found out in the last round."""

    powered: bool  # at least one servo has answered in the last 0.2 s. The board itself can't tell
    angles: dict[str, float | None]  # rad, of each joint. None: no answer, or a garbled one
    settled: bool = False  # every servo it wrote settings to in this round read back the same
    on_feet: bool = True  # it stands or walks
    standing: bool = False  # on its feet, and nobody told it to walk
    volts: dict[str, float | None] = field(default_factory=dict)  # that each servo gets, if they were asked
    unsettled: tuple = ()  # joints whose servo read back something else than their settings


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

    switch: bool = True  # False: say nothing at all, then the board takes the servos' power away
    send: tuple = ()  # of "ping", "limp", "settings", "read", "hold", "goals"
    force: float = 0.0  # share of the force it may use otherwise. 0 is limp
    hold: dict = field(default_factory=dict)  # rad, for "hold"
    ready: bool = False  # it may stand, walk and get up
    problem: str = ""  # for whoever drives. He stops until somebody has read it
    warning: str = ""  # the same, but he carries on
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
        self.said = self.stepped = None  # when it last sent a message, and was last here
        self.clock = 0.0  # s, its own, which doesn't count a pause
        self.why = ""  # it had to switch them off
        self.warning = ""
        self.stood, self.less = 0.0, dict.fromkeys(limits, 0.0)  # s, and V x s less than the best servo
        self.go("switching on", 0.0)

    def go(self, doing: str, now: float):
        self.doing, self.since = doing, now
        self.heard = dict.fromkeys(self.limits, now)
        self.settled = False
        self.lay, self.lain = None, now  # where the joints were when they last moved, and when that was

    def rest(self, why: str):
        self.said, self.why = None, why
        self.go("resting", self.clock)

    def already_awake(self):
        """For the simulator, which starts with the robot on its feet."""
        self.go("ready", self.clock)

    def give_up(self, why: str = ""):
        """Says nothing more, so all servos lose their power, until somebody wants to go on."""
        if self.doing != "gave up":
            self.rest(why)
            self.go("gave up", self.clock)

    def start_over(self):
        """Somebody else has a doubt. Everything goes limp and, when nobody calls this any more, wakes up as usual."""
        if self.doing in ("waking up", "holding", "ready", "standing"):
            settled = self.settled or self.doing != "waking up"
            self.go("waking up", self.clock)
            self.settled = settled

    def try_again(self):
        """Somebody had a look and wants to go on."""
        if self.doing == "gave up":
            self.go("switching on", self.clock)

    def may_send(self, now: float) -> bool:
        """Ask this before every single message to the servos, right before it goes out. No means: this
        message and all others of this round stay here."""
        if self.said is not None and not 0 <= now - self.said <= LATE:
            self.rest(HUNG)
        if self.doing in ("resting", "gave up"):
            return False
        self.said = now
        return True

    def step(self, now: float, heard: Heard) -> Do:
        if self.said is not None and not 0 <= now - self.said <= LATE:
            self.rest(HUNG)
        passed = 0.0 if self.stepped is None else min(max(now - self.stepped, 0.0), LONGEST)
        self.stepped, self.clock = now, self.clock + passed
        volts = {joint: volts for joint, volts in heard.volts.items() if volts is not None}
        best = max([EMPTY, *volts.values()])
        if gone := [joint for joint in volts if volts[joint] < best - GONE]:
            powered = heard.powered and len(gone) < len(volts)
            heard = replace(heard, powered=powered, angles=heard.angles | dict.fromkeys(gone))
        elif self.doing == "ready" and heard.standing and len(volts) == len(self.limits):
            self.compare({joint: best - volts[joint] for joint in volts}, passed)
        return replace(self.think(self.clock, heard), warning=self.warning)

    def compare(self, less: dict[str, float], passed: float):
        """While he stands, all servos carry some current. Then a bad contact shows."""
        self.stood += passed
        for joint in less:
            self.less[joint] += less[joint] * passed
        if self.stood >= COMPARE_OVER:
            self.warning = worn({joint: self.less[joint] / self.stood for joint in less})
            self.stood, self.less = 0.0, dict.fromkeys(self.limits, 0.0)

    def think(self, now: float, heard: Heard) -> Do:
        for joint, angle in heard.angles.items():
            if angle is not None:
                self.angles[joint], self.heard[joint] = angle, now
        passed = now - self.since

        if self.doing == "gave up":
            return Do(switch=False, problem=self.why)
        if self.doing == "resting":
            if passed >= REST:
                self.go("switching on", now)
            return Do(switch=False, problem=self.why)
        if self.doing == "switching on":
            if not heard.powered:
                if passed > SWITCH_ON_WITHIN:
                    self.give_up(NO_POWER)
                    return self.think(now, heard)
                return Do(send=("ping",))
            self.go("waking up", now)
            return Do(send=("limp", "settings", "read"))
        if not heard.powered:
            self.rest(LOST)
            return Do(switch=False, problem=self.why)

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
            servo = named(beyond[:1]).capitalize()
            problem = f"{servo} reads {math.degrees(reading[beyond[0]]):.0f} degrees, more than it can turn. Check its horn and its zero."
        elif now - self.since > SLOW:
            problem = "Waiting until nobody moves his joints."
            if not self.settled:
                problem = f"No good answer about the settings from {named(heard.unsettled) if heard.unsettled else 'the servos'}. Is a plug loose?"
        send = ("limp", "read") if self.settled else ("limp", "settings", "read")
        return Do(send=send, problem=problem)


def where(plug: str, gone: list[str]) -> str:
    """Where to look first when these servos of a plug are in trouble."""
    joints = PLUGS[plug]
    first = joints.index(gone[0])
    if gone == joints:
        return f"the {plug} plug on the power board"
    if gone == joints[first:]:
        return f"the cable from {named([joints[first - 1]])}"
    return "the servo itself"


def named(joints: list[str]) -> str:
    """the left hip turn servo, or: the left knee and left ankle servos"""
    names = [CALLED[joint] for joint in joints]
    several = ", ".join(names[:-1]) + " and " if names[1:] else ""
    return f"the {several}{names[-1]} servo{'s' * bool(several)}"


def explain(silent: list[str]) -> str:
    """Which servos are missing, and where to look first."""
    if len(silent) == sum(map(len, PLUGS.values())):
        return "No servo answers. Check the cable between the computer and the power board."
    found = []
    for plug, joints in PLUGS.items():
        if gone := [joint for joint in joints if joint in silent]:
            look = where(plug, gone)
            if gone == joints:
                look += f". If it sits well, its fuse {FUSES[plug]} has blown"
            elif gone[-1] != joints[-1]:
                look += ", because the ones behind it answer"
            found.append(f"No answer from {named(gone)}. Check {look}.")
    return " ".join(found)


def worn(less: dict[str, float]) -> str:
    """Which servos get too few volts, and where to look. less: V less than the best one."""
    found = []
    for plug, joints in PLUGS.items():
        if low := [joint for joint in joints if less[joint] >= WORN]:
            most = max(less[joint] for joint in low)
            found.append(
                f"Low voltage at {named(low)}, {most:.1f} V less than the best servo. "
                f"A plug or a joint is going bad: check {where(plug, low)} soon."
            )
    return " ".join(found)
