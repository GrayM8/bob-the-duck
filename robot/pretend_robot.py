"""Simulated hardware for the real robot's program: it only sees bytes on the servos' wires and the motion sensor's.

    robot = RealRobot(hardware.port, MotionSensor(hardware.sensor, time, time.sleep), clock=time, sleep=time.sleep)

Behind them is the same simulated body as everywhere (training/sim.py), but nothing of its mind: its joints only go
where the servos' registers say, with the force they say, and only while they have power. Time goes on when somebody
waits, by as long as the bytes would take.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parent.parent / "training"))
from rooms import furnish, stand_at
from sensors import mount
from sim import JOINTS, SIM_DT, Bob, build_model, our_robot

from pretend_camera import PretendCamera
from pretend_sensor import PretendSensor
from pretend_servos import PretendBoard, PretendPort, PretendServo, PretendTime
from level import turned
from seeing import LOOKS_DOWN
from servos import NUMBER, STEP, UP, WALKING, to_angle, to_steps


class Body(Bob):
    """Only the body. What it wants is what the servos were told."""

    def start(self, doing: str):
        self.doing = doing

    def push(self, shares=None, live=None):
        if shares is not None:
            self.servos.share, self.servos.live = np.zeros(self.model.nu), np.ones(self.model.nu)
            self.servos.share[self.ctrl], self.servos.live[self.ctrl] = shares, live


class BodyServo(PretendServo):
    """One whose shaft turns a joint of the body."""

    turning = 0.0

    def go_on(self, seconds: float):
        self.moving = self.turning


class Hardware:
    def __init__(self, lying: bool = True, hang: float | None = None, home=None, start=(0.0, 0.0, 0.0), high: float = 0.0, askew=(0.0, 0.0)):
        """lying: on its back, like after a night on the floor. hang: m over the floor, on a strap. home: a room from
        training/rooms.py around it, with a pretend depth camera in its head. start: x, y and facing in there. high: m, on a table.
        askew: degrees that its motion sensor leans ahead and left."""
        self.askew = turned(*np.radians(askew))
        self.time = PretendTime()
        self.body = Body(build_model(our_robot(), lambda spec: self.furnish(spec, home)) if home else None)
        self.hang, self.done = hang, 0.0
        if hang:
            self.body.data.qpos[2] = hang
        elif lying:
            self.body.data.qpos[2:7] = 0.12, 0.7, 0.0, -0.714, 0.0
        elif home:
            stand_at(self.body, *start, high)
        self.servos = {joint: BodyServo(NUMBER[joint], steps=to_steps(joint, 0.0)) for joint in JOINTS}
        self.board = PretendBoard()
        self.port = PretendPort(list(self.servos.values()), self.time, self.board)
        self.sensor = PretendSensor(self.time)
        self.port_goes_on, self.port.go_on = self.port.go_on, self.go_on
        read = self.sensor.read
        self.sensor.read = lambda *what: (self.go_on(), read(*what))[1]
        self.feel()
        self.camera = PretendCamera(self, home) if home else None

    @staticmethod
    def furnish(spec, home):
        furnish(spec, home)
        mount(spec, "depth camera", LOOKS_DOWN)

    def go_on(self):
        """The body moves on to now."""
        body = self.body
        while self.done + SIM_DT <= self.time.now + 1e-9:
            self.done += SIM_DT
            on = np.array([servo.live and servo.now[40] == 1 for servo in self.ordered])
            limit = np.array([servo.get(48) for servo in self.ordered])
            body.push(np.where(on, limit / WALKING, 0.0), np.array([servo.live for servo in self.ordered], float))
            goals = [to_angle(joint, servo.get(42)) for joint, servo in self.servos.items()]
            body.data.ctrl[body.ctrl] = np.where(on, goals, body.data.qpos[body.qpos])
            body.step()
            if self.hang:
                body.data.qpos[:7], body.data.qvel[:6] = [0, 0, self.hang, 1, 0, 0, 0], 0
        self.feel()
        self.port_goes_on()

    @property
    def ordered(self) -> list[BodyServo]:
        return list(self.servos.values())

    def feel(self):
        """The body tells its servos and its sensor how it is."""
        turning, down, angles, speeds = self.body.sense()
        self.sensor.feel(self.askew @ turning, self.askew @ down)
        for joint, servo, angle, speed in zip(self.servos, self.ordered, angles, speeds, strict=True):
            servo.at, servo.turning = float(to_steps(joint, angle)), UP[joint] * float(speed) / STEP
            servo.volts = float(self.body.servos.volts)

    def told(self) -> dict[str, float]:
        """rad, the goal in every servo's register."""
        return {joint: to_angle(joint, servo.get(42)) for joint, servo in self.servos.items()}
