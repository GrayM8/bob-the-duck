"""The measured servo of ../servo.py for mjlab, thousands of robots at a time.

It does the same as Servos in ../servo.py, step for step. Every robot gets its own battery,
wires, stiffness and friction, and keeps them.
"""

import sys
from dataclasses import dataclass, field
from pathlib import Path

import mujoco
import numpy as np
import torch
import warp as wp
from mjlab.actuator import XmlActuator, XmlActuatorCfg
from mjlab.managers.event_manager import requires_model_fields

sys.path.insert(0, str(Path(__file__).parent.parent))
import servo as measured


@requires_model_fields("dof_frictionloss")
def own_friction(env, env_ids=None):
    """A startup event that does nothing, but makes mjlab keep friction for each robot."""


@dataclass(kw_only=True)
class ServoActuatorCfg(XmlActuatorCfg):
    robot: dict = field(repr=False)
    # From the least to the most, drawn evenly. Where they come from is in ../README.md.
    volts: tuple = (9.9, 12.6)  # of the battery without load
    wires: tuple = (0.15, 0.30)  # ohm, battery and wires
    stiffness: tuple = (0.92, 1.08)  # times the usual, one for each servo
    friction: tuple = (0.7, 1.4)  # times the usual, one for each robot
    joint_friction: tuple = (0.85, 1.15)  # and once more for each servo

    def build(self, entity, target_ids, target_names):
        return ServoActuator(self, entity, target_ids, target_names)


def tensor(values) -> torch.Tensor:
    return wp.to_torch(values) if isinstance(values, wp.array) else values[...]


class ServoActuator(XmlActuator):
    def edit_spec(self, spec: mujoco.MjSpec, target_names: list[str]):
        super().edit_spec(spec, target_names)
        for motor in self._mjs_actuators:  # compute() gives a torque, not an angle
            motor.set_to_motor()
            motor.forcelimited = motor.ctrllimited = False

    def initialize(self, mj_model, model, data, device):
        super().initialize(mj_model, model, data, device)
        self.model, self.data = model, data
        servo = self.servo = measured.Servo(**self.cfg.robot["servo"].get("measured", {}))
        robots, joints = data.nworld, len(self._target_ids_list)
        ids = [mj_model.actuator_trnid[motor.id, 0] for motor in self._mjs_actuators]
        self.dofs = torch.tensor(mj_model.jnt_dofadr[ids], dtype=torch.long, device=device)
        # Friction always comes first in MuJoCo's list of constraints, one row for each joint
        # that has some, as long as nothing is tied together with equality constraints.
        assert mj_model.neq == 0 and not np.any(mj_model.tendon_frictionloss)
        self.rows = int((mj_model.dof_frictionloss > 0).sum())

        def draw(low_high, *shape):
            low, high = low_high
            return low + (high - low) * torch.rand(*shape, device=device)

        chosen = measured.settings()
        p = [measured.p_of(name, chosen) for name in self._target_names]
        self.p = torch.tensor(p, dtype=torch.float32, device=device) * draw(
            self.cfg.stiffness, robots, joints
        )
        self.battery = draw(self.cfg.volts, robots, 1)
        self.wires = draw(self.cfg.wires, robots, 1)
        self.rough = draw(self.cfg.friction, robots, 1) * draw(
            self.cfg.joint_friction, robots, joints
        )
        self.most_aim = servo.top_speed * float(mj_model.opt.timestep)
        self.top = servo.most(self.cfg.robot["servo"]["force_limit"], 1.0)  # N·m for each volt
        self.idle = servo.idle_amps * joints
        self.volts = self.battery.clone()
        self.aim = torch.zeros(robots, joints, device=device)
        self.fresh = torch.ones(robots, 1, dtype=torch.bool, device=device)
        self.none = torch.zeros(robots, mj_model.nv, device=device)
        self.load = torch.zeros(robots, joints, device=device)

    def reset(self, env_ids=None):
        super().reset(env_ids)
        self.fresh[slice(None) if env_ids is None else env_ids] = True

    def compute(self, cmd):
        servo, data, dofs = self.servo, self.data, self.dofs
        angle, speed = cmd.pos, cmd.vel

        # The angle it aims for moves no faster than its top speed.
        aim = torch.where(self.fresh, angle, self.aim)
        self.aim = aim + (cmd.position_target - aim).clamp(-self.most_aim, self.most_aim)
        self.fresh = torch.zeros_like(self.fresh)

        # The battery gives less voltage the more current it gives.
        motor = tensor(data.qfrc_actuator)[:, dofs] - servo.braking * speed
        amps = servo.watts(motor, speed).sum(dim=1, keepdim=True) / self.volts + self.idle
        self.volts = (self.battery - self.wires * amps).clamp(min=5.0)
        stiffness = servo.stiffness(self.p, self.volts)
        aim, extra = servo.nudge(self.aim, angle, self.volts, stiffness)
        top = self.top * self.volts
        force = (stiffness * (aim - angle) + extra).clamp(-top, top)

        # What the gears carried in the last step decides how much they rub in the next.
        rows = tensor(data.efc.id)[:, : self.rows].long()
        rubbing = self.none.scatter(1, rows, tensor(data.efc.force)[:, : self.rows])[:, dofs]
        inertia = tensor(self.model.dof_armature)[:, dofs]
        spinning = inertia * tensor(data.qacc)[:, dofs]
        load = (spinning - motor + servo.drag * speed - rubbing).clamp(-6, 6)
        self.load = load  # N·m, for the training to keep it low
        friction = tensor(self.model.dof_frictionloss)
        friction[:, dofs] = self.rough * servo.held_back(load, speed)
        return force
