"""A Bob who isn't quite like the simulated one, for judge_unlike.py: weaker servos, a slippery floor, a crooked sensor.

The real one will differ from ours, and nobody knows in what."""

import math
from dataclasses import dataclass

import mujoco
import numpy as np

import senses  # noqa: F401  finds the training folder
from judge import TestBob
from level import turned
from servo import Battery, Servo
from sim import JOINTS, LEGS, SIM_DT, Bob
from sole import SOLES, SoftSoles

CAMERA = "depth camera"


@dataclass(frozen=True)
class Unlike:
    grip: float = 0.6  # of the floor
    servos: float = 1.0  # times the force for the same voltage, as with colder or hotter motors
    delay: float = 0.0  # ms until he feels something
    play: float = 0.0  # degrees that every leg joint can move while its servo stands still
    weight: float = 0.0  # % more, everywhere
    middle: tuple[float, float] = (0.0, 0.0)  # mm that his whole weight sits further ahead and left
    leans: tuple[float, float] = (0.0, 0.0)  # degrees he thinks he leans ahead and left, when he stands straight
    camera: tuple[float, float] = (0.0, 0.0)  # degrees the depth camera looks further down and leans left, without him knowing
    volts: float = Battery.volts  # of the battery at rest
    sole: float = 1.0  # times as stiff
    zeros: float = 0.0  # degrees that each leg servo's zero is off, as a standard deviation: other ones in every home
    slope: tuple[float, float] = (0.0, 0.0)  # degrees that the floor leans, ahead and left. Only for judge_level.py
    nose_rule: bool = True  # whether he stops when his nose goes down

    def robot(self, robot: dict):
        """Before it is built."""
        robot["servo"]["volts"] = self.volts
        if self.servos != 1:
            usual = Servo(**robot["servo"].get("measured", {}))
            robot["servo"]["measured"] = {**robot["servo"].get("measured", {}), "ohms": usual.ohms / self.servos}

    def build(self, spec: mujoco.MjSpec):
        """While it is built."""
        if not self.play:
            return
        for name in LEGS:
            joint = spec.joint(name)
            joint.parent.add_joint(
                name=f"{name} play",
                type=mujoco.mjtJoint.mjJNT_HINGE,
                axis=joint.axis,
                pos=joint.pos,
                range=np.radians([-self.play / 2, self.play / 2]),
                limited=mujoco.mjtLimited.mjLIMITED_TRUE,
                solref_limit=[0.004, 1],  # its teeth are hard
                damping=[0.01, 0, 0],
            )

    def bob(self, model: mujoco.MjModel, robot: dict) -> TestBob:
        """Once it is built. It still has to be put on its feet."""
        model.geom("floor").friction[0] = self.grip
        model.body_mass[:] *= 1 + self.weight / 100
        model.body_inertia[:] *= 1 + self.weight / 100
        if any(self.middle):
            shift(model, np.array([*self.middle, 0]) / 1000)
        if any(self.camera):
            (nod, side), site, half = np.radians(self.camera) / 2, model.site(CAMERA), np.zeros(4)
            mujoco.mju_mulQuat(half, site.quat.copy(), np.array([math.cos(nod), 0, math.sin(nod), 0]))
            mujoco.mju_mulQuat(site.quat, half, np.array([math.cos(side), -math.sin(side), 0, 0]))
        bob = OtherBob(model, robot=robot)
        mujoco.mj_setConst(model, bob.data)
        bob.LATE = round(self.delay / 1000 / SIM_DT)
        bob.TILT = turned(*np.radians(self.leans))
        if any(self.slope):  # the floor stays, and what pulls him down leans the other way
            model.opt.gravity[:] = 9.81 * turned(*np.radians(self.slope)) @ [0, 0, -1]
            bob.sloping = model.opt.gravity / np.linalg.norm(model.opt.gravity)
        if self.play:
            bob.loose = np.array([[model.joint(f"{name} play").qposadr[0], model.joint(f"{name} play").dofadr[0]] for name in LEGS]).T
            bob.servos.loose = np.full(model.nu, -1)
            bob.servos.loose[bob.ctrl[bob.LOOSE]] = bob.loose[0]
        return bob

    def soles(self, bob: TestBob, version: str, forward: float, floor) -> SoftSoles:
        return SoftSoles(bob, SOLES[version], forward, floor, stiffness=self.sole)

    def fool(self, his, home: int = 0):
        """What he gets wrong about where his sensors look, and how his legs stand."""
        if self.zeros:
            his.bob.zeros[his.bob.LOOSE] = np.radians(np.random.default_rng([home, 21]).normal(0, self.zeros, len(LEGS)))
        for name, off in his.head_off.items():
            off += np.radians([self.leans[0], -self.leans[1]])
            if name == CAMERA:
                off += np.radians([-self.camera[0], self.camera[1]])


class OtherBob(TestBob):
    TILT = np.eye(3)  # of the motion sensor
    LOOSE = [JOINTS.index(joint) for joint in LEGS]
    loose = None  # where the play of each leg joint stands in qpos and qvel
    sloping = None  # which way is down for the whole world, if not straight

    def __init__(self, *args, **more):
        self.zeros = np.zeros(len(JOINTS))  # rad that every servo says too much
        super().__init__(*args, **more)

    def think(self):
        super().think()
        if self.zeros.any():
            self.data.ctrl[self.ctrl] = self.targets - self.zeros

    def now(self) -> list[np.ndarray]:
        turning, down, angles, speeds = Bob.sense(self)
        if self.loose is not None:  # the servo measures behind its gears, so it sees the play
            angles[self.LOOSE] += self.data.qpos[self.loose[0]]
            speeds[self.LOOSE] += self.data.qvel[self.loose[1]]
        if self.zeros.any():
            angles += self.zeros
        if self.sloping is not None:
            down = self.data.body("base").xmat.reshape(3, 3).T @ self.sloping
        return [self.TILT @ turning, self.TILT @ down, angles, speeds]

    def step(self):
        super().step()
        if self.LATE:
            self.felt[-1] = self.now()

    def sense(self) -> list[np.ndarray]:
        return [part.copy() for part in self.felt[0]] if self.felt else self.now()

    def surely(self) -> tuple[np.ndarray, np.ndarray]:
        turning, _, angles, _ = self.now()
        return turning, angles


def shift(model: mujoco.MjModel, by: np.ndarray):
    """Moves the middle of the whole robot's weight by so many m, by moving what sits in its trunk."""
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    trunk = np.flatnonzero(model.body_weldid == model.body_weldid[model.body("trunk_assembly").id])
    far = by * model.body_mass.sum() / model.body_mass[trunk].sum()
    for body in trunk:
        model.body_ipos[body] += data.xmat[body].reshape(3, 3).T @ data.body("base").xmat.reshape(3, 3) @ far
