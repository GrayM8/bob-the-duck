"""The real robot: 50 times a second it asks its servos and its motion sensor, thinks, and tells its servos.

It does the same as the simulated one, with the same lines: mind.py decides where every joint goes, servo_watch.py
whether the servos may move at all, control.py what the driver may do. Here is the only place that holds the servos.
On any doubt they go limp: no word from the motion sensor, a servo that is missing, a program that hung, or a goal that
isn't a number. Then he wakes up again as after switching on, limp first.

    uv run main.py --real --strap    # the first times, hanging on a strap. He asks before every new step
    uv run main.py --real            # lies on the floor, and gets up when somebody presses Carry on

**Nobody has run this on a real robot yet.** The tests run it against simulated hardware, which only sees the bytes on
the wires (pretend_robot.py).
"""

import math
import os
import socket
import time
from collections import deque
from pathlib import Path

import numpy as np

import color_camera
from care import percent_at
from mind import JOINTS, LEGS, TICK, Commanded, Mind
from extras import Extras
from level import ASK, ASKEW, FEET, MOVED, Level, load, save, turned
from motion_sensor import LOST, MotionSensor, Trouble
from network import Network
from robot import Said, State
from seeing import Seeing
from servo_watch import CALLED, Heard
from servos import Servos
from steps import Steps

SENSOR_LOST = "He doesn't feel which way is up, so he let go. Check the motion sensor's cable, and hold him still for a moment."
GONE_BLIND = "His depth camera has gone silent, so he stopped. He doesn't notice edges and stairs any more. Carry on lets you drive him without it."
BLIND = "His depth camera is silent, so he doesn't notice edges and stairs. Take care."
NOT_A_NUMBER = "His walk said something that isn't a number, so he let go."

# On the strap. Each one waits for Carry on
AWAKE = "He is awake and holds still. Nothing jerked, nothing gets hot? Press Carry on, and he moves slowly into the pose he stands in."
IN_THE_AIR = "He stands in the air. Are both legs alike, and the feet flat? Press Carry on, and he takes steps in the air for 5 seconds."
TO_THE_FLOOR = "Now let his feet down to the floor, and keep the strap in your hand. When he stands, press Carry on. From then on you drive him."
LYING = "He is awake. Clear the floor around him and press Carry on, and he gets up."
STEPS_FOR = 5.0  # s
LEVELS = (ASK, MOVED, FEET, ASKEW)  # after the first steps, until he knows his level

# Under load a knee stays short of its goal. In simulation both together are at least 1.5 degrees short while he stands,
# walks, starts and stops, and 0.6 at most when somebody holds him up. Only while he tries to walk up there it doesn't show.
# Real knees may be stiffer, so check it
KNEES = [JOINTS.index("left_knee"), JOINTS.index("right_knee")]
CARRIED = math.radians(1.0), 0.6  # rad, on average over so many s
STEP_SPEED = 0.1  # m/s


class RealMind(Mind):
    """Knows only what the sensors say."""

    def __init__(self, *policies):
        super().__init__(*policies)
        self.felt = [np.zeros(3), np.array([0.0, 0.0, -1.0]), np.zeros(len(JOINTS)), np.zeros(len(JOINTS))]
        self.begin()
        self.limp, self.hold = True, True
        self.start("falling")

    def sense(self) -> list[np.ndarray]:
        return [part.copy() for part in self.felt]


class RealRobot(Commanded):
    SIMULATED = False
    VIEW = color_camera.VIEW
    DEPTH = True
    ENCODER = None  # its camera's own program does it

    def __init__(self, port, sensor: MotionSensor, strap: bool = False, clock=time.monotonic, sleep=time.sleep, seeing: Seeing | None = None, extras: Extras | None = None, network: Network | None = None, level: Path | None = None):
        """port: the servos' serial port. strap: he hangs on one, for the first times. seeing: None without a depth camera.
        extras: his antennas and headlamp. network: knows whether anybody could reach him. level: the file with how his motion
        sensor sits, see level.py. Without that file he asks to find it out. None: he takes the sensor as it is."""
        self.clock, self.sleep = clock, sleep
        self.servos, self.sensor = Servos(port, clock), sensor
        self.watch = self.servos.watch
        self.mind = RealMind()
        self.mind.hung = strap
        self.heard = Heard(False, dict.fromkeys(JOINTS))
        self.do = self.watch.step(clock(), self.heard)
        self.doubt = ""
        self.extras, self.network = extras, network
        self.seeing, self.saw, self.gone_blind = seeing, False, False
        self.angles, self.speeds = self.mind.stand.copy(), np.zeros(len(JOINTS))
        self.known = {}  # the last thing every servo said
        self.volts, self.amps = None, 0.0  # over 10 s
        self.steps, self.going, self.where = Steps(), np.zeros(2), np.zeros(3)
        self.speed = 0.0
        self.knees = deque(maxlen=round(CARRIED[1] / TICK))  # rad, how far both together are short of their goals
        self.level, self.leveling = level, None
        self.askew = load(level) if level else np.zeros(2)  # None: he doesn't know it yet
        self.sensor.correct(self.askew if self.askew is not None else np.zeros(2))
        self.question = AWAKE if strap else LYING
        self.asked = False  # it waits for the answer
        self.stage_for = 0.0  # s
        self.stopped = False  # by somebody, or by a rule
        self.rounds, self.longest = 0, 0.0
        self.due = clock()
        try:
            self.sensor.start()
        except (OSError, Trouble) as error:
            self.sensor.broken = str(error)  # it goes on trying

    # --- A round

    def tick(self):
        now = self.clock()
        if self.doubt:
            self.watch.start_over()
        self.do = self.watch.step(now, self.heard)
        mind, self.thought = self.mind, False
        on_feet = mind.doing in ("walking", "sitting") and not mind.limp
        standing = on_feet and np.abs(mind.command).max() < 0.03
        self.heard = self.servos.round(self.do, self.think, on_feet=on_feet, standing=standing)
        if not self.thought:  # nothing was said to them, but he still feels how he lies
            self.think()
        self.first_steps()
        self.longest = max(self.longest, self.clock() - now)
        self.alive()
        self.due += TICK
        if (wait := self.due - self.clock()) > 0:
            self.sleep(wait)
        else:
            self.due = self.clock()  # late. It doesn't catch up, because his joints can't either

    def think(self) -> tuple[dict, float] | None:
        """Where every joint should go now, and how hard it may push. None: let go of everything."""
        self.thought = True
        motion = self.sensor.read()
        for i, joint in enumerate(JOINTS):
            if reading := self.servos.readings[joint]:
                self.known[joint] = reading
                self.angles[i], self.speeds[i] = reading.angle, reading.speed
            else:
                self.speeds[i] = 0.0  # it is where it was, as far as he knows
        mind, legs = self.mind, self.mind.legs
        mind.felt = [motion.turning, motion.down, self.angles, self.speeds]
        if self.leveling:
            self.find_level(motion)
        self.doubt = SENSOR_LOST if motion.age > LOST else ""
        mind.obey(self.do)
        if self.doubt:
            mind.limp = True
        mind.think()
        if not np.isfinite(mind.targets).all():
            self.doubt, mind.limp = NOT_A_NUMBER, True
            mind.targets = self.angles.copy()
        if mind.doing == "walking":
            self.going = self.steps.step(self.angles[legs], mind.targets[legs], motion.down, motion.turning)
        else:
            self.steps.reset()
            self.going = np.zeros(2)
        if mind.doing == "walking" and not mind.limp:  # that is standing too
            self.knees.append(np.abs(mind.targets[KNEES] - self.angles[KNEES]).sum())
        else:
            self.knees.clear()
        self.follow(motion.turning)
        if self.seeing:
            self.seeing.remember(self.angles[mind.head], self.angles[legs], motion.down, self.where)
        if self.doubt:
            return None
        return dict(zip(JOINTS, mind.targets.tolist(), strict=True)), mind.effort

    def find_level(self, motion):
        """He stands still, and learns how his motion sensor sits. After a doubt or a fall he asks again."""
        level, askew = self.leveling, None
        if self.doubt or self.mind.doing != "walking":
            self.leveling, self.question, askew = None, ASK, np.zeros(2)
        else:
            by_itself = turned(*level.askew)  # takes the correction out again
            level.step(by_itself @ motion.turning, by_itself @ motion.down, self.angles[self.mind.legs])
            if level.done:
                self.leveling, self.question = None, level.trouble
                if not level.trouble:
                    self.askew = level.askew
                    save(level.askew, self.level)
            askew = np.zeros(2) if level.trouble else level.askew
        self.sensor.correct(askew)

    def follow(self, turning: np.ndarray):
        """Where he is by his own steps, and how fast."""
        self.where[2] += turning[2] * TICK
        c, s = np.cos(self.where[2]), np.sin(self.where[2])
        self.where[:2] += np.array([c * self.going[0] - s * self.going[1], s * self.going[0] + c * self.going[1]]) * TICK
        self.speed += (np.hypot(*self.going) - self.speed) * TICK / 0.5

    def alive(self):
        """Tells systemd that this loop still runs. If it stops, systemd starts the program anew: see bob.service."""
        self.rounds += 1
        if (name := os.environ.get("NOTIFY_SOCKET")) and self.rounds % 10 == 0:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as line:
                line.sendto(b"READY=1\nWATCHDOG=1", name.replace("@", "\0", 1))

    # --- The first steps, one after the other

    def first_steps(self):
        """When what he was told is done, he asks the next question. After any doubt he asks the same one again."""
        mind = self.mind
        if not self.question or self.leveling or not self.do.ready or self.doubt:
            self.stage_for, self.asked = 0.0, False
            return
        if self.asked:
            return
        self.stage_for += TICK
        if self.question in (IN_THE_AIR, *LEVELS) and (mind.doing != "walking" or self.stage_for < 1.0):
            return
        if self.question == TO_THE_FLOOR:
            stepping = self.stage_for < STEPS_FOR
            mind.drive(STEP_SPEED if stepping else 0.0)
            if self.stage_for < STEPS_FOR + 1.0:
                return
        self.asked = True

    def stop(self):
        super().stop()
        self.stopped = True

    def drive(self, forward, left, turn_left):
        if self.stopped:  # until now, so somebody had a look
            self.stopped = self.gone_blind = False
            self.watch.try_again()
        if self.asked:  # somebody pressed Carry on
            self.asked, self.stage_for = False, 0.0
            if self.question in LEVELS:
                self.leveling = Level()
                self.sensor.correct(np.zeros(2))
            else:
                self.question = {AWAKE: IN_THE_AIR, IN_THE_AIR: TO_THE_FLOOR}.get(self.question, "" if self.askew is not None else ASK)
                if self.question in ("", ASK):
                    self.mind.hung = False
        if self.question == TO_THE_FLOOR:
            self.mind.hold = False  # and first_steps() says where to
        elif self.question in (AWAKE, LYING):
            super().stop()  # not before he has asked
        else:
            super().drive(*(0, 0, 0) if self.question else (forward, left, turn_left))

    # --- What he says

    def read(self) -> State:
        said = [self.servos.readings[joint] for joint in JOINTS]
        volts = max((reading.volts for reading in said if reading), default=None)
        if volts is not None:
            amps = sum(reading.from_battery for reading in said if reading)
            share = 1.0 if self.volts is None else TICK / 10
            self.volts = volts if self.volts is None else self.volts + (volts - self.volts) * share
            self.amps += (amps - self.amps) * share
        sees = bool(self.seeing and self.seeing.fresh())
        self.gone_blind, self.saw = (self.gone_blind or self.saw) and not sees, sees
        doing = self.doing
        if self.extras:
            self.extras.doing = "fallen" if self.mind.limp else doing
        hottest = max(self.known, key=lambda joint: self.known[joint].celsius, default=LEGS[0])
        return State(
            doing=doing,
            speed=float(self.speed),
            tilt=float(np.arccos(np.clip(self.mind.upright, -1, 1))),
            nose=self.mind.nose,
            battery=percent_at(self.volts, self.amps) if self.volts else 0.0,
            hottest=CALLED[hottest],
            celsius=float(self.known[hottest].celsius) if self.known else 0.0,
            where=tuple(self.where),
            going=tuple(self.going),
            problem=self.problem(),
            warning=self.do.warning or ("" if sees else BLIND) or (self.extras.warning if self.extras else ""),
            lamp=bool(self.extras and self.extras.lit),
            online=not self.network or self.network.online,
            sees=sees,
            rests=bool(self.seeing and self.seeing.rests),
            lifted=len(self.knees) == self.knees.maxlen and sum(self.knees) < CARRIED[0] * len(self.knees),
            stay=self.do.stay,
            asks=self.asked,
        )

    def problem(self) -> str:
        limp = self.watch.doing in ("resting", "gave up", "switching on")  # then the servos are the first thing to look at
        first, second = (self.do.problem, self.doubt) if limp else (self.doubt, self.do.problem)
        return first or second or (GONE_BLIND if self.gone_blind else "") or (self.question if self.asked else "")

    def said(self) -> Said:
        return self.servos.said()

    def sights(self) -> list:
        return self.seeing.new() if self.seeing else []

    def rest_camera(self, on: bool):
        if self.seeing:
            self.seeing.rest(on)

    def encoded(self, bit_rate, watched):
        return color_camera.pictures(bit_rate, watched)

    def light(self, on: bool):
        if self.extras:
            self.extras.light = on

    def switch_off(self):
        return True

    def close(self):
        """The last thing: all servos limp, and not a word more."""
        self.servos.stop()
        if self.seeing:
            self.seeing.close()
        if self.extras:
            self.extras.close()
        if self.network:
            self.network.close()
