"""The servo in every joint, a Feetech STS3215-C018, as other people measured it.

One place for how it behaves: the simulator, the judge and the training all use this. Where the
numbers come from, and how well they match recordings of real servos, is in servo_data.py.

A servo like this doesn't make a torque. Its small computer compares the angle it was sent with
the angle it has, and puts a share of the battery's voltage on the motor: the more it is off,
the more voltage. The motor turns that into current, and current into torque. Then 1:345 gears
lose a part of it, more under load, and most when they hardly move. All angles, speeds and
torques here are at the output shaft, before the gears lose anything if it says "motor".
"""

import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

import mujoco
import numpy as np

SETTINGS = Path(__file__).parent.parent / "robot" / "servo_settings.toml"


@dataclass(frozen=True)
class Servo:
    """How one servo behaves. The formulas work on numbers, numpy arrays and torch tensors."""

    kt: float = 2.21  # N·m per A of motor current, and V per rad/s
    ohms: float = 4.11  # motor, driver and plugs together
    inertia: float = 0.0227  # kg·m², its own motor and gears
    top_speed: float = 4.92  # rad/s, it moves the angle it aims for no faster
    delay: float = 0.002  # s from hearing a new angle to acting on it
    # What the gears hold back, N·m:
    friction: float = 0.135  # always
    start_friction: float = 0.03  # more near standstill
    drag: float = 0.024  # for each rad/s
    loss: float = 0.2  # for each N·m they carry, whichever way it goes
    loss_square: float = 0.149  # for each (N·m)²: heavy loads lose more
    creep: float = 0.05  # rad/s, "near standstill" is slower than this
    # Its own computer. This is exact: every recording follows it to a thousandth.
    duty_per_rad: float = 1024 / np.pi / 2000  # share of the voltage for each rad off, and each P
    least_duty: float = 0.016  # added as soon as it is off at all, register 24
    near_enough: float = 2 * np.pi / 4096  # rad it may be off before it does anything
    full_duty: float = 0.97
    idle_amps: float = 0.03  # from the battery, even when it does nothing. Datasheet
    rated_amps: float = 0.9  # motor current it can take for long. Datasheet, at 1 N·m

    @property
    def braking(self) -> float:
        """N·m the motor loses for each rad/s, because turning makes a voltage of its own."""
        return self.kt**2 / self.ohms

    def stiffness(self, p, volts):
        """N·m of motor torque for each rad it is off, before it runs out of voltage."""
        return p * self.duty_per_rad * volts * self.kt / self.ohms

    def nudge(self, aim, angle, volts, stiffness):
        """The angle to aim for and the extra N·m, with its dead zone and its least force."""
        off = aim - angle
        moves = abs(off) > self.near_enough
        way = (off > 0) * 2.0 - 1.0
        extra = self.least_duty * volts * self.kt / self.ohms - stiffness * self.near_enough
        return angle + off * moves, way * moves * extra

    def most(self, limit, volts):
        """N·m of motor torque at standstill, with the torque limit (register 48) at this share."""
        return min(limit, self.full_duty) * volts * self.kt / self.ohms

    def held_back(self, load, speed):
        """N·m of friction at most, for what the gears carry to or from the leg."""
        slow = 1 / (1 + (speed / self.creep) ** 4)
        load = abs(load)
        return self.friction + self.start_friction * slow + load * (self.loss + self.loss_square * load)

    def amps(self, motor):
        """A through the motor. This is what heats it."""
        return motor / self.kt

    def heat(self, motor):
        """The motor's heat against what the maker lets it take for long. Above 1 is too hot."""
        return (motor / self.kt / self.rated_amps) ** 2

    def watts(self, motor, speed):
        """W the motor takes from the supply. Less than 0 when the leg drives it: it gives back."""
        amps = motor / self.kt
        return amps * (amps * self.ohms + self.kt * speed)


@dataclass(frozen=True)
class Battery:
    """Three lithium cells in a row, with everything up to the servos' plugs."""

    volts: float = 11.1  # without load: 12.6 full, about 9.6 empty
    ohms: float = 0.2  # guess: pack 0.12, protection board, fuse, switch, wires and plugs


@dataclass(frozen=True)
class Settings:
    """What the robot writes into its servos after every power-up: robot/servo_settings.toml."""

    legs_p: int
    head_p: int
    limit: float  # share of full force
    getup_limit: float
    register: dict = field(repr=False)


def settings(path: Path = SETTINGS) -> Settings:
    found = tomllib.loads(path.read_text(encoding="utf-8"))
    p, limit = found["p"]["value"], found["torque_limit"]["value"]
    return Settings(
        p["legs"], p["head"], limit["walking"] / 1000, limit["getting_up"] / 1000, found
    )


def measured(robot: dict) -> bool:
    """Which of the two servo models [servo] in our_robot.toml asks for."""
    return robot["servo"].get("model", "datasheet") == "measured"


def p_of(joint: str, chosen: Settings) -> int:
    return chosen.head_p if joint.startswith(("neck", "head")) else chosen.legs_p


def fit(spec: mujoco.MjSpec, robot: dict):
    """Give every joint this servo, for an average battery. Servos below does the rest."""
    servo, chosen = Servo(**robot["servo"].get("measured", {})), settings()
    volts = robot["servo"].get("volts", Battery.volts)
    most = servo.most(robot["servo"]["force_limit"], volts)
    for motor in spec.actuators:
        joint = spec.joint(motor.target)
        joint.armature = servo.inertia
        joint.damping = [servo.braking + servo.drag, 0, 0]
        joint.frictionloss = servo.friction + servo.start_friction
        # Without this, MuJoCo's friction gives way a little and a loaded joint creeps. Values
        # from BAM, https://github.com/Rhoban/bam (bam/mjlab.py)
        joint.solref_friction = [-5e4, -200]
        joint.solimp_friction = [0.99, 0.9999, 0.001, 0.5, 2]
        motor.set_to_position(kp=servo.stiffness(p_of(joint.name, chosen), volts))
        motor.forcelimited = True
        motor.forcerange = [-most, most]


class Servos:
    """Steps a simulated robot whose joints have this servo.

    MuJoCo's own settings already do the voltage, the braking and the drag. What changes from
    step to step is added here: friction that grows with the load, the speed limit and delay of
    the angle it aims for, and a battery that sags. The angles still go into data.ctrl."""

    def __init__(self, model: mujoco.MjModel, data: mujoco.MjData, robot: dict):
        self.model, self.data = model, data
        self.servo = Servo(**robot["servo"].get("measured", {}))
        self.battery = Battery(robot["servo"].get("volts", Battery.volts))
        self.joints = model.actuator_trnid[:, 0]
        self.angle, self.dof = model.jnt_qposadr[self.joints], model.jnt_dofadr[self.joints]
        self.limit = robot["servo"]["force_limit"]
        self.share = 1.0  # of that limit, for now. One number, or one for each servo
        self.live = np.ones(model.nu)  # 0 for a servo without power. Its motor doesn't even brake
        # The antennas' two small ones hang on the head's 5 V, not on the battery's own line.
        self.on_battery = np.array(["antenna" not in model.actuator(i).name for i in range(model.nu)])
        chosen = settings()
        self.p = np.array([p_of(model.joint(j).name, chosen) for j in self.joints], dtype=float)
        self.stiff = np.ones(model.nu)  # to make every servo a little different
        self.rough = np.ones(model.nu)
        self.loose = None  # where the play of each servo's gears stands in qpos, or -1. robot/unlike.py puts some in
        self.reset()

    def reset(self):
        self.aim = None
        self.late = []
        self.volts = self.battery.volts
        self.supply_amps = 0.0
        self.load = np.zeros(self.model.nu)

    def motor(self) -> np.ndarray:
        """N·m each motor makes, before the gears."""
        return self.live * (self.data.actuator_force - self.servo.braking * self.data.qvel[self.dof])

    def rubbing(self) -> np.ndarray:
        """N·m of friction MuJoCo used in the last step."""
        data, found = self.data, np.zeros(self.model.nv)
        rows = data.efc_type[: data.nefc] == mujoco.mjtConstraint.mjCNSTR_FRICTION_DOF
        found[data.efc_id[: data.nefc][rows]] = data.efc_force[: data.nefc][rows]
        return found[self.dof]

    def step(self):
        model, data, servo = self.model, self.data, self.servo
        dt, speed = model.opt.timestep, data.qvel[self.dof]
        play = 0 if self.loose is None else np.where(self.loose < 0, 0, data.qpos[self.loose])

        # The angle it aims for: what it was sent a moment ago, no faster than its top speed.
        if self.aim is None:
            self.aim = data.qpos[self.angle].copy()
            self.late = [data.ctrl.copy()] * (round(servo.delay / dt) + 1)
        self.late = [*self.late[1:], data.ctrl.copy()]
        most = servo.top_speed * dt
        self.aim += np.clip(self.late[0] - self.aim, -most, most)

        # The battery gives less voltage the more current it gives.
        motor = self.motor()
        watts = servo.watts(motor, speed)[self.on_battery].sum()
        self.supply_amps = watts / self.volts + servo.idle_amps * self.live[self.on_battery].sum()
        self.volts = max(self.battery.volts - self.battery.ohms * self.supply_amps, 5.0)
        stiffness = servo.stiffness(self.p, self.volts) * self.stiff
        aim, extra = servo.nudge(self.aim, data.qpos[self.angle] + play, self.volts, stiffness)
        model.actuator_gainprm[:, 0] = stiffness
        model.actuator_biasprm[:, 0] = stiffness * (aim - play - data.ctrl) + extra
        model.actuator_biasprm[:, 1] = -stiffness
        duty = np.minimum(self.limit * self.share, servo.full_duty) * self.live
        top = servo.most(1.0, self.volts) * duty / servo.full_duty
        model.actuator_forcerange[:, 0], model.actuator_forcerange[:, 1] = -top, top
        model.dof_damping[self.dof] = servo.drag + servo.braking * self.live

        # What the gears carried in the last step decides how much they rub in the next.
        spinning = servo.inertia * data.qacc[self.dof]
        self.load = spinning - (motor - servo.drag * speed) - self.rubbing()
        model.dof_frictionloss[self.dof] = self.rough * servo.held_back(
            np.clip(self.load, -6, 6), speed
        )
        mujoco.mj_step(model, data)
