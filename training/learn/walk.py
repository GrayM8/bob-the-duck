"""Teach our robot to walk. Needs Linux or WSL with an NVIDIA graphics card.

    uv run walk.py
    uv run walk.py --agent.max-iterations 50  # options go to mjlab
"""

import math
import os
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import mujoco
import numpy as np
import torch
from mjlab.actuator import XmlActuatorCfg
from mjlab.entity import EntityArticulationInfoCfg, EntityCfg
from mjlab.envs import ManagerBasedRlEnvCfg, mdp
from mjlab.envs.mdp import dr
from mjlab.envs.mdp.actions import JointPositionActionCfg
from mjlab.managers.command_manager import CommandTerm, CommandTermCfg
from mjlab.managers.curriculum_manager import CurriculumTermCfg
from mjlab.managers.event_manager import EventTermCfg, requires_model_fields
from mjlab.managers.metrics_manager import MetricsTermCfg
from mjlab.managers.observation_manager import ObservationGroupCfg, ObservationTermCfg
from mjlab.managers.reward_manager import RewardTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg
from mjlab.managers.termination_manager import TerminationTermCfg
from mjlab.rl import RslRlModelCfg, RslRlOnPolicyRunnerCfg, RslRlPpoAlgorithmCfg
from mjlab.scene import SceneCfg
from mjlab.sensor import ContactMatch, ContactSensorCfg
from mjlab.sim import MujocoCfg, SimulationCfg
from mjlab.tasks.registry import register_mjlab_task
from mjlab.tasks.velocity import mdp as walking
from mjlab.tasks.velocity.mdp import UniformVelocityCommand, UniformVelocityCommandCfg
from mjlab.tasks.velocity.rl import VelocityOnPolicyRunner
from mjlab.terrains import TerrainEntityCfg
from mjlab.utils.noise import UniformNoiseCfg as Noise
from mjlab.viewer import ViewerConfig

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.append(str(Path(__file__).parent.parent.parent / "robot"))
from servo import Servo, measured
from servo_actuator import ServoActuatorCfg, own_friction
from steady import Settings, Steady
from sim import HEAD, JOINTS, LEGS, LIMITS, STAND, STAND_HEIGHT, STEP_PERIOD, Bob
from sim import keep_head, our_robot, robot_spec

FEET = {"left": "foot_assembly", "right": "foot_assembly_2"}
STANCE = 0.55  # share of a step cycle that each foot is on the ground
FOOT_LIFT = 0.042  # m
MORE_IN_HEAD = (-100, 150)  # g the head may weigh less or more than in our_robot.toml
GRIP = (0.3, 1.0)  # of the floor, from slippery to rubbery
# s, how fast the floor stops a foot: from about twice to half as stiff as our soft sole.
HARD = (0.010, 0.022)
RUGS = 12  # around every robot, somewhere else for each
RUG_THICK = (0.002, 0.018)  # m
# From a thin mat to a fluffy rug that gives way by about 1 cm and holds on to the toes.
RUG_SOFT, RUG_GRIP = (0.010, 0.034), (0.4, 1.3)
NO_RUGS, FAST_ON_RUGS = 0.3, 0.35  # share of the robots without any, and m/s for the others
RUG_SIZE = (0.05, 1.2)  # m long and wide, so some are more like a door sill
LATE = {"delay_max_lag": 1, "delay_update_period": 100}  # sensors: 0 or 20 ms, for 2 s at a time
# How much of the body's sway the neck counters and how many s ahead, see robot/steady.py, and
# how many robots don't do it, so that the walk copes with any setting.
STEADY, EARLY, NOT_STEADY = (0.2, 0.8), (0.05, 0.16), 0.2
HEAD_RANGE = {
    "neck_pitch": (-0.3, 0.55),
    "head_pitch": (-0.7, 0.7),
    "head_yaw": (-1.5, 1.5),
    "head_roll": (-0.45, 0.45),
}

# Forward and sideways m/s, turn rad/s. It gets harder as training goes on.
SPEEDS = [
    (0, {"lin_vel_x": (-0.10, 0.20), "lin_vel_y": (-0.10, 0.10), "ang_vel_z": (-0.5, 0.5)}),
    (250, {"lin_vel_x": (-0.20, 0.35), "lin_vel_y": (-0.15, 0.15), "ang_vel_z": (-1.0, 1.0)}),
    (600, {"lin_vel_x": (-0.25, 0.50), "lin_vel_y": (-0.20, 0.20), "ang_vel_z": (-1.5, 1.5)}),
]
SHOVES = [(0, 0.3), (500, 0.4), (900, 0.5)]  # m/s forward and sideways, at most
HEAT_COUNTS = [(0, 0.05), (400, 0.15)]  # learn to walk first, then to save the servos
# Too much of this too early, and it would rather stand still than walk.
GEARS_COUNT = [(0, 0.1), (600, 0.3), (1200, 0.5), (1500, 1.0)]
STEPS_PER_ITERATION = 24


def bare_robot(robot: dict) -> mujoco.MjSpec:
    """Our robot as bare moving parts of the right weight, with simple boxes for feet.

    It moves exactly like the full model but simulates much faster.
    """
    spec = robot_spec(robot)
    weights = combined_weights(spec.compile())
    left, right = (weights[foot][0] for foot in FEET.values())
    assert math.isclose(left, right, rel_tol=0.01), "the feet should weigh the same"
    for geom in list(spec.geoms):
        spec.delete(geom)
    for mesh in list(spec.meshes):
        spec.delete(mesh)
    # Leaves first, so whole branches without joints go away.
    for body in reversed(spec.bodies[1:]):
        if not body.joints and not body.bodies:
            spec.delete(body)
    for body in spec.bodies[1:]:
        body.explicitinertial = True
        body.mass, body.ipos, body.inertia, body.iquat = weights.get(
            body.name, (0.0, np.zeros(3), np.zeros(3), [1.0, 0.0, 0.0, 0.0])
        )
    forward = robot["feet_forward"] / 1000
    for side, name in FEET.items():
        foot = spec.body(name)
        # In the foot's own axes: x forward, y up, z across. The sole, then the shell over it.
        for part, size, pos in (
            ("sole", [0.045, 0.004, 0.010], [0.015, -0.0348, 0.0195]),
            ("shell", [0.057, 0.008, 0.024], [0.013, -0.022, 0.0190]),
        ):
            foot.add_geom(
                name=f"{side}_{part}",
                type=mujoco.mjtGeom.mjGEOM_BOX,
                size=size,
                pos=np.array(pos) + [forward, 0, 0],
                mass=0,
                contype=1,
                conaffinity=1,
                priority=1,  # so its own grip counts. Otherwise the floor's wins if it's higher.
            )
        foot.add_site(name=f"{side}_sole", pos=[0.015 + forward, -0.0388, 0.0195])
    spec.compile()
    return spec


def training_robot(robot: dict) -> str:
    return bare_robot(robot).to_xml()


def combined_weights(model: mujoco.MjModel) -> dict:
    """For each part that moves: its weight with everything fixed to it, as one lump."""
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    lumps = {}
    for moving_part in set(model.body_weldid) - {0}:
        fixed = np.flatnonzero(model.body_weldid == moving_part)
        mass = model.body_mass[fixed]
        center = mass @ data.xipos[fixed] / mass.sum()
        inertia = np.zeros((3, 3))
        for body, m in zip(fixed, mass, strict=True):
            turn, off = data.ximat[body].reshape(3, 3), data.xipos[body] - center
            inertia += turn @ np.diag(model.body_inertia[body]) @ turn.T
            inertia += m * (off @ off * np.eye(3) - np.outer(off, off))
        turn = data.xmat[moving_part].reshape(3, 3)
        amounts, axes = np.linalg.eigh(turn.T @ inertia @ turn)
        axes[:, 2] *= np.linalg.det(axes)  # keep it a rotation, not a mirror image
        quat = np.zeros(4)
        mujoco.mju_mat2Quat(quat, axes.flatten())
        place = turn.T @ (center - data.xpos[moving_part])
        lumps[model.body(moving_part).name] = (mass.sum(), place, amounts, quat)
    return lumps


def lay_rugs(spec: mujoco.MjSpec):
    """Boxes in the floor of every robot's own world. The events below move and size them."""
    for i in range(RUGS):
        spec.body("terrain").add_geom(
            name=f"rug_{i}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=[0.3, 0.3, RUG_THICK[1]],
            pos=[i + 1, 0, 0],
            priority=2,  # so its own grip and softness count, and not the sole's
        )


@requires_model_fields("geom_pos")
def take_rugs_away(env, env_ids, asset_cfg, share):
    """Some robots get a flat floor. Only these practice fast walking: nobody sees a rug
    coming, so with rugs everywhere it would never dare to walk fast."""
    ids = env.scene[asset_cfg.name].indexing.geom_ids[asset_cfg.geom_ids]
    env.has_rugs = torch.rand(env.num_envs, device=env.device) >= share
    env.sim.model.geom_pos[:, ids, 2] = torch.where(env.has_rugs, 0.0, -0.1).unsqueeze(1)


# --- Commands


class Drive(UniformVelocityCommand):
    """Where to walk. People mostly drive in one direction at a time, and often slowly, so
    these come up more often than chance would have it."""

    def _resample_command(self, env_ids):
        super()._resample_command(env_ids)
        n, device = len(env_ids), self.device
        kind = torch.rand(n, device=device)
        only = torch.ones(n, 3, device=device)
        only[kind < 0.55] = torch.tensor([0.0, 0.0, 1.0], device=device)  # only turn
        only[kind < 0.47] = torch.tensor([0.0, 1.0, 0.0], device=device)  # only sideways
        only[kind < 0.40] = torch.tensor([1.0, 0.0, 0.0], device=device)  # only ahead or back
        slow = torch.where(torch.rand(n, 1, device=device) < 0.2, 0.3, 1.0)
        self.vel_command_b[env_ids] *= only * slow
        fast = env_ids[kind < 0.12]  # straight ahead near top speed, which it learns last
        top = self.cfg.ranges.lin_vel_x[1]
        self.vel_command_b[fast, 0] = top * (0.6 + 0.4 * torch.rand(len(fast), device=device))
        careful = env_ids[self._env.has_rugs[env_ids]]
        self.vel_command_b[careful, 0] = self.vel_command_b[careful, 0].clamp(max=FAST_ON_RUGS)


@dataclass(kw_only=True)
class DriveCfg(UniformVelocityCommandCfg):
    def build(self, env):
        return Drive(self, env)


class HeadPose(CommandTerm):
    """Moves the head around at random, so the walk learns to cope with any head pose.

    For most robots the neck also counters the body's sway around that pose, as on the real one,
    some more and some less. The walk only gets to see the pose that was asked for."""

    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        self.robot = env.scene["robot"]
        self.joints = torch.tensor(
            self.robot.find_joints(HEAD, preserve_order=True)[0], device=self.device
        )
        self.low, self.high = torch.tensor(
            [HEAD_RANGE[j] for j in HEAD], device=self.device
        ).T
        self.goal = torch.zeros(self.num_envs, len(HEAD), device=self.device)
        self.now = torch.zeros_like(self.goal)
        self.speed = torch.ones(self.num_envs, 1, device=self.device)

        def draw(low, high):
            return low + (high - low) * torch.rand(self.num_envs, device=self.device)

        share = draw(*STEADY) * (draw(0, 1) >= NOT_STEADY)
        self.steady = Steady(Settings(share, share, share, draw(*EARLY)), torch)
        self.steady.swung = torch.zeros(self.num_envs, device=self.device)
        self.sent = torch.zeros_like(self.goal)
        self.late = draw(0, 1).unsqueeze(1) < 0.5  # by one tick
        self.felt = self.feel()

    @property
    def command(self):
        return self.now

    def feel(self):
        data = self.robot.data
        return data.projected_gravity_b.clone(), data.root_link_ang_vel_b.clone()

    def reset(self, env_ids):
        self.steady.swung[env_ids] = 0.0
        return super().reset(env_ids)

    def _update_metrics(self):
        pass

    def _resample_command(self, env_ids):
        fresh = torch.rand(len(env_ids), len(HEAD), device=self.device)
        ahead = torch.rand(len(env_ids), 1, device=self.device) < 0.4
        goal = torch.where(ahead, 0.0, self.low + fresh * (self.high - self.low))
        goal[:, 1] = keep_head(goal[:, 0], goal[:, 1], goal[:, 3])
        self.goal[env_ids] = goal
        self.speed[env_ids] = 0.5 + 2.0 * torch.rand(len(env_ids), 1, device=self.device)

    def _update_command(self, env_ids):
        if env_ids is not None:
            self.now[env_ids] = 0.0
        else:
            step = self.speed * self._env.step_dt
            self.now += torch.clamp(self.goal - self.now, -step, step)
        before, self.felt = self.felt, self.feel()
        down, turning = (
            torch.where(self.late, old, new) for old, new in zip(before, self.felt, strict=True)
        )
        down = down + 0.02 * torch.randn_like(down)
        turning = turning + 0.05 * torch.randn_like(turning)
        asked = self._env.command_manager.get_command("twist")[:, 2]
        self.sent = self.steady.step(self.now, down, turning, asked)
        self.robot.set_joint_position_target(self.sent, joint_ids=self.joints)


@dataclass(kw_only=True)
class HeadPoseCfg(CommandTermCfg):
    def build(self, env):
        return HeadPose(self, env)


# --- What it is asked to do right now


def moving(env):
    command = env.command_manager.get_command("twist")
    return (command[:, :2].norm(dim=1) > 0.03) | (command[:, 2].abs() > 0.1)


def step_clock(env):
    """Where each foot is in its step, from 0 to 1. The feet take turns."""
    cycle = env.episode_length_buf * env.step_dt / STEP_PERIOD
    return torch.stack([cycle % 1.0, (cycle + 0.5) % 1.0], dim=1)


def clock_signal(env):
    """What the robot sees of the clock. It stops while standing."""
    angle = 2 * math.pi * step_clock(env)[:, :1]
    return torch.cat([angle.sin(), angle.cos()], dim=1) * moving(env).unsqueeze(1)


def swing(env):
    """How far each foot is through its swing, 0 to 1, and whether it should be in the air."""
    through = (step_clock(env) - STANCE) / (1 - STANCE)
    return through.clamp(0, 1), (through > 0) & moving(env).unsqueeze(1)


# --- Rewards


class StepAverage:
    """The average over the last full step cycle, since a walking body always sways.

    The rewards below are pointed at the top, so small misses count, and fall off slowly, so
    getting closer to a speed it can't reach pays too.
    """

    def __init__(self, cfg, env):
        self.last = None
        self.ticks = round(STEP_PERIOD / env.step_dt)

    def reset(self, env_ids):
        if self.last is not None:
            self.last[:, env_ids] = 0.0

    def average(self, env, now):
        if self.last is None:
            self.last = now.new_zeros(self.ticks, *now.shape)
        self.last[env.common_step_counter % self.ticks] = now
        return self.last.mean(dim=0)


class FollowSpeed(StepAverage):
    """A miss counts against half the speed it was asked for, so that standing still doesn't pay
    when it should walk slowly or backward."""

    def __call__(self, env, least, most):
        command = env.command_manager.get_command("twist")
        std = (0.5 * command[:, :2].norm(dim=1)).clamp(least, most)
        actual = env.scene["robot"].data.root_link_lin_vel_b
        miss = self.average(env, command[:, :2] - actual[:, :2])
        return torch.exp(-miss.norm(dim=1) / std)


class FollowTurn(StepAverage):
    def __call__(self, env, std):
        command = env.command_manager.get_command("twist")
        actual = env.scene["robot"].data.root_link_ang_vel_b
        miss = self.average(env, command[:, 2] - actual[:, 2])
        return torch.exp(-miss.abs() / std)


def step_in_time(env):
    """Each foot is down when the clock says down, and up when it says up."""
    down = env.scene["feet"].data.found > 0
    _, up = swing(env)
    return (down != up).float().mean(dim=1)


def lift_feet(env, asset_cfg):
    """Up and down again smoothly: a sudden start costs the ankles more than walking does."""
    height = env.scene["robot"].data.site_pos_w[:, asset_cfg.site_ids, 2]
    through, up = swing(env)
    miss = (height - FOOT_LIFT * torch.sin(math.pi * through).square()) * up
    return torch.exp(-(miss / 0.02).square().sum(dim=1))


def flat_feet(env, asset_cfg):
    """How far the soles are tipped. The foot's own y axis points up."""
    quat = env.scene["robot"].data.site_quat_w[:, asset_cfg.site_ids]
    w, x, y, z = quat.unbind(-1)
    up_z = 2 * (y * z + w * x)
    return (1 - up_z.clamp(-1, 1)).sum(dim=1)


def feet_force(env):
    """How hard each foot presses on the floor."""
    return env.scene["feet"].data.force[..., 2].abs().log1p()


def wobble(env, turns):
    """How fast the body sways and nods, and swings left and right around its course. The last
    one counts some times more: the neck can do less about it."""
    turning = env.scene["robot"].data.root_link_ang_vel_b
    swings = turning[:, 2] - env.command_manager.get_command("twist")[:, 2]
    return turning[:, :2].square().sum(dim=1) + turns * swings.square()


def hard_steps(env, weight, gentle):
    """How far the push of the floor goes above some times the robot's weight, within a tick.
    Hard steps are loud, and wear out the gears."""
    push = env.scene["feet"].data.force_history[..., 2].abs().sum(dim=1).amax(dim=1)
    return (push / weight - gentle).clamp(0, 5)


def strained_gears(env, fine):
    """How far the gears are loaded beyond what they can take again and again, in N·m."""
    strain = env.heat_meter.read_strain()
    env.extras["log"]["Metrics/strained_above_3"] = (strain > 3).float().sum(dim=1).mean()
    return (strain - fine).clamp(min=0).sum(dim=1)


@requires_model_fields("geom_solref")
def hard_floor(env, env_ids, asset_cfg, seconds):
    """Floors, soles and rugs are softer for some robots than for others."""
    ids = env.scene[asset_cfg.name].indexing.geom_ids[asset_cfg.geom_ids]
    low, high = seconds
    stop = low + (high - low) * torch.rand(env.num_envs, 1, device=env.device)
    env.sim.model.geom_solref[:, ids, 0] = stop.expand(-1, len(ids))


def feet_touch(env):
    return (env.scene["feet_touch"].data.found > 0).float().sum(dim=1)


class HeatMeter:
    """Torque each servo delivers against what it can hold for long, squared.

    A servo's heat goes with its torque squared, so an average above 1 overheats it. This
    looks at every step of the simulation. If it only looked once per tick, the robot would
    learn to push hard in between.
    """

    def __init__(self, cfg, env):
        self.robot = env.scene["robot"]
        ids = self.robot.find_joints(JOINTS, preserve_order=True)[0]
        self.ids = torch.tensor(ids, device=env.device)
        servo = cfg.params["servo"]
        if servo.get("model") == "measured":  # what its motor makes, which goes with the current
            real = Servo(**servo.get("measured", {}))
            self.damping, self.rated = real.braking, real.kt * real.rated_amps
        else:
            self.damping = servo["stall_torque"] / servo["no_load_speed"]
            self.rated = servo["rated_torque"]
        self.total, self.count = torch.zeros(env.num_envs, len(ids), device=env.device), 0
        self.servos = self.robot.actuators[0]
        names = getattr(self.servos, "_target_names", [])
        self.legs = [i for i, name in enumerate(names) if name in LEGS]
        self.strain = torch.zeros(env.num_envs, len(LEGS), device=env.device)
        env.heat_meter = self

    def __call__(self, env, servo):
        data = self.robot.data
        torque = data.qfrc_actuator[:, self.ids] - self.damping * data.joint_vel[:, self.ids]
        heat = (torque / self.rated).square()
        self.total += heat
        self.count += 1
        if hasattr(self.servos, "load"):  # only the measured servo knows
            self.strain = self.strain.maximum(self.servos.load[:, self.legs].abs())
        return heat.sum(dim=1)

    def read(self):
        """The average since it was last read."""
        heat = self.total / max(self.count, 1)
        self.total, self.count = torch.zeros_like(self.total), 0
        return heat

    def read_strain(self):
        """The most N·m the gears of each leg servo carried since this was last read."""
        strain, self.strain = self.strain, torch.zeros_like(self.strain)
        return strain


class ServoHeat:
    """The heat of all servos together. Some joints can count more than others.

    Walking faster than easy_speed may cost more heat, as the square of the speed. Otherwise
    the robot would rather stay slow.
    """

    def __init__(self, cfg, env):
        self.pairs = {}  # left and right together
        for joint in cfg.params.get("joints", LEGS):
            name = joint.removeprefix("left_").removeprefix("right_")
            self.pairs.setdefault(name, []).append(JOINTS.index(joint))

    def __call__(self, env, joints=LEGS, counts=None, easy_speed=None):
        heat = env.heat_meter.read()
        total = 0.0
        for joint, pair in self.pairs.items():
            env.extras["log"][f"Heat/{joint}"] = heat[:, pair].mean()
            total = total + (counts or {}).get(joint, 1.0) * heat[:, pair].sum(dim=1)
        if easy_speed:
            speed = env.command_manager.get_command("twist")[:, :2].norm(dim=1)
            total = total / (speed / easy_speed).square().clamp(min=1.0)
        return total


# --- Practicing left and right at once

# Seen in a mirror, left and right swap, and these joints turn the other way.
TURNS_OVER = {"hip_yaw", "hip_roll", "hip_pitch", "head_yaw", "head_roll"}


def mirror_joints(joints):
    """For each joint: which joint it copies in the mirror, and whether that turns over."""
    swap = {"left": "right", "right": "left"}
    copies, signs = [], []
    for joint in joints:
        side, _, rest = joint.partition("_")
        twin = f"{swap[side]}_{rest}" if side in swap else joint
        copies.append(joints.index(twin))
        signs.append(-1.0 if (rest if side in swap else joint) in TURNS_OVER else 1.0)
    return copies, signs


MIRROR = {  # the same for everything the policy or the critic sees
    "gyro": ([0, 1, 2], [-1, 1, -1]),
    "down": ([0, 1, 2], [1, -1, 1]),
    "leg_angles": mirror_joints(LEGS),
    "leg_speeds": mirror_joints(LEGS),
    "last_action": mirror_joints(LEGS),
    "speed": ([0, 1, 2], [1, -1, -1]),
    "head": mirror_joints(HEAD),
    "clock": ([0, 1], [-1, -1]),  # half a step cycle later
    "true_speed": ([0, 1, 2], [1, -1, 1]),
    "true_leg_angles": mirror_joints(LEGS),
    "true_head": mirror_joints(HEAD),
    "feet_down": ([1, 0], [1, 1]),
    "feet_force": ([1, 0], [1, 1]),
}


def mirror(values, names):
    """Values are the parts called names in a row, each repeated for every remembered tick."""
    size = sum(len(MIRROR[name][0]) for name in names)
    ticks = values.shape[1] // size
    copies, signs = [], []
    for name in names:
        part, sign = MIRROR[name]
        for _ in range(ticks):
            start = len(copies)
            copies += [start + i for i in part]
            signs += sign
    return values[:, copies] * torch.tensor(signs, device=values.device)


def with_mirror_image(env, obs, actions):
    """Everything practiced, and once more as seen in a mirror. So it learns twice as much,
    and walks straight, because neither side can become special."""
    if obs is not None:
        terms = env.unwrapped.observation_manager.active_terms
        flipped = obs.clone()
        for group in obs.keys():
            flipped[group] = mirror(obs[group], terms[group])
        obs = torch.cat([obs, flipped], dim=0)
    if actions is not None:
        actions = torch.cat([actions, mirror(actions, ["last_action"])], dim=0)
    return obs, actions


class CalmRunner(VelocityOnPolicyRunner):
    """From POLISH iterations on, trying random things earns next to nothing. Before that, the
    noise of trying hides a robot that trembles."""

    POLISH = 1100

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        update = self.alg.update

        def polish():
            if self.current_learning_iteration >= self.POLISH:
                self.alg.entropy_coef = 0.001
            return update()

        self.alg.update = polish


class MirrorRunner(CalmRunner):
    def __init__(self, env, settings, *args, **kwargs):
        settings["algorithm"]["symmetry_cfg"] = {
            "data_augmentation_func": with_mirror_image,
            "use_data_augmentation": True,
        }
        super().__init__(env, settings, *args, **kwargs)


def shove_harder(env, env_ids, stages):
    """Shoves grow while it learns."""
    most = [speed for step, speed in stages if env.common_step_counter >= step][-1]
    ranges = env.event_manager.get_term_cfg("shove").params["velocity_range"]
    ranges["x"] = ranges["y"] = (-most, most)
    return torch.tensor(most)


# --- The whole task


def off_the_end_stops(joints) -> dict:
    """The lowest and highest angle to aim each joint at."""
    room = float(Bob.ROOM)
    return {f"{j}$": (LIMITS[j][0] + room, LIMITS[j][1] - room) for j in joints}


def task(robot: dict, play=False) -> ManagerBasedRlEnvCfg:
    xml = training_robot(robot)
    model = mujoco.MjModel.from_xml_string(xml)
    heavy_parts = tuple(
        model.body(i).name for i in range(model.nbody) if model.body_mass[i] > 0.001
    )
    rest = tuple(name for name in heavy_parts if name != "head_assembly")
    head_weight = model.body("head_assembly").mass[0] * 1000
    lighter, heavier = MORE_IN_HEAD
    legs = SceneEntityCfg("robot", joint_names=tuple(LEGS), preserve_order=True)
    head = SceneEntityCfg("robot", joint_names=tuple(HEAD), preserve_order=True)
    soles = SceneEntityCfg(
        "robot", site_names=("left_sole", "right_sole"), preserve_order=True
    )
    sole_geoms = SceneEntityCfg("robot", geom_names=(".*_sole", ".*_shell"))
    rugs = SceneEntityCfg("terrain", geom_names=("rug_.*",))

    seen = {
        "gyro": ObservationTermCfg(
            func=mdp.builtin_sensor,
            params={"sensor_name": "robot/gyro"},
            noise=Noise(n_min=-0.15, n_max=0.15),
            **LATE,
        ),
        "down": ObservationTermCfg(
            func=mdp.projected_gravity, noise=Noise(n_min=-0.05, n_max=0.05), **LATE
        ),
        "leg_angles": ObservationTermCfg(
            func=mdp.joint_pos_rel,
            params={"asset_cfg": legs, "biased": True},
            noise=Noise(n_min=-0.015, n_max=0.015),
            **LATE,
        ),
        "leg_speeds": ObservationTermCfg(
            func=mdp.joint_vel_rel,
            params={"asset_cfg": legs},
            noise=Noise(n_min=-0.6, n_max=0.6),
            **LATE,
        ),
        "last_action": ObservationTermCfg(func=mdp.last_action),
        "speed": ObservationTermCfg(
            func=mdp.generated_commands, params={"command_name": "twist"}
        ),
        "head": ObservationTermCfg(
            func=mdp.generated_commands, params={"command_name": "head"}
        ),
        "clock": ObservationTermCfg(func=clock_signal),
    }
    # The critic only exists during training, so it may see what the robot can't, at once.
    prompt = {name: replace(term, delay_max_lag=0) for name, term in seen.items()}
    unseen = {
        "true_speed": ObservationTermCfg(func=mdp.base_lin_vel),
        "true_leg_angles": ObservationTermCfg(
            func=mdp.joint_pos_rel, params={"asset_cfg": legs}
        ),
        "true_head": ObservationTermCfg(func=mdp.joint_pos_rel, params={"asset_cfg": head}),
        "feet_down": ObservationTermCfg(
            func=walking.foot_contact, params={"sensor_name": "feet"}
        ),
        "feet_force": ObservationTermCfg(func=feet_force),
    }

    loose = {".*_hip_yaw": 0.2, ".*_hip_roll": 0.2, ".*(_hip_pitch|_knee|_ankle)": 0.5}
    tight = {".*_hip_yaw": 0.1, ".*_hip_roll": 0.1, ".*(_hip_pitch|_knee|_ankle)": 0.25}
    rewards = {
        "follow_speed": RewardTermCfg(func=FollowSpeed, weight=4.0, params={"least": 0.1, "most": 0.25}),
        "follow_turn": RewardTermCfg(func=FollowTurn, weight=1.25, params={"std": 0.5}),
        "step_in_time": RewardTermCfg(func=step_in_time, weight=1.0),
        "lift_feet": RewardTermCfg(
            func=lift_feet, weight=1.5, params={"asset_cfg": soles}
        ),
        "upright": RewardTermCfg(
            func=walking.upright,
            weight=0.75,
            params={"std": 0.25, "asset_cfg": SceneEntityCfg("robot", body_names=("base",))},
        ),
        "pose": RewardTermCfg(
            func=walking.variable_posture,
            weight=0.75,
            params={
                "asset_cfg": legs,
                "command_name": "twist",
                "std_standing": tight,
                "std_walking": loose,
                "std_running": loose,
                "walking_threshold": 0.03,
                "running_threshold": 10.0,
            },
        ),
        "servo_heat": RewardTermCfg(
            func=ServoHeat, weight=-HEAT_COUNTS[0][1], params={"counts": {"knee": 2.0}, "easy_speed": 0.25}
        ),
        "jerky": RewardTermCfg(func=mdp.action_rate_l2, weight=-0.05),
        "wobble": RewardTermCfg(func=wobble, weight=-0.15, params={"turns": 4.0}),
        "flat_feet": RewardTermCfg(func=flat_feet, weight=-2.0, params={"asset_cfg": soles}),
        "slipping": RewardTermCfg(
            func=walking.feet_slip,
            weight=-1.0,
            params={
                "sensor_name": "feet",
                "command_name": "twist",
                "command_threshold": -1.0,
                "asset_cfg": soles,
            },
        ),
        "hard_steps": RewardTermCfg(
            func=hard_steps,
            weight=-0.5,
            params={"weight": model.body_subtreemass[0] * 9.81, "gentle": 1.5},
        ),
        "strained_gears": RewardTermCfg(
            func=strained_gears, weight=-GEARS_COUNT[0][1], params={"fine": 2.0}
        ),
        "feet_touch": RewardTermCfg(func=feet_touch, weight=-2.0),
        "joint_limits": RewardTermCfg(
            func=mdp.joint_pos_limits, weight=-5.0, params={"asset_cfg": legs}
        ),
        "fall": RewardTermCfg(func=mdp.is_terminated, weight=-150.0),
    }

    # Every robot in training is a little different, so the walk also works on the real one.
    everything = SceneEntityCfg("robot", joint_names=(".*",))
    events = {
        "place": EventTermCfg(
            func=mdp.reset_root_state_uniform,
            mode="reset",
            params={"pose_range": {"z": (0.0, 0.02), "yaw": (-3.14, 3.14)}, "velocity_range": {}},
        ),
        "pose": EventTermCfg(
            func=mdp.reset_joints_by_offset,
            mode="reset",
            params={
                "position_range": (-0.1, 0.1),
                "velocity_range": (0.0, 0.0),
                "asset_cfg": legs,
            },
        ),
        "shove": EventTermCfg(
            func=mdp.push_by_setting_velocity,
            mode="interval",
            interval_range_s=(3.0, 6.0),
            params={
                "velocity_range": {
                    "x": (-SHOVES[0][1], SHOVES[0][1]),
                    "y": (-SHOVES[0][1], SHOVES[0][1]),
                    "roll": (-0.4, 0.4),
                    "pitch": (-0.4, 0.4),
                    "yaw": (-0.6, 0.6),
                }
            },
        ),
        "floor_grip": EventTermCfg(
            func=dr.geom_friction,
            mode="startup",
            params={
                "asset_cfg": sole_geoms,
                "operation": "abs",
                "ranges": GRIP,
                "shared_random": True,
            },
        ),
        "rug_sizes": EventTermCfg(
            func=dr.geom_size,
            mode="startup",
            params={
                "asset_cfg": rugs,
                "operation": "abs",
                "ranges": {
                    0: (RUG_SIZE[0] / 2, RUG_SIZE[1] / 2),
                    1: (RUG_SIZE[0] / 2, RUG_SIZE[1] / 2),
                    2: RUG_THICK,  # half of it is below the floor
                },
            },
        ),
        "rug_places": EventTermCfg(
            func=dr.geom_pos,
            mode="startup",
            params={
                "asset_cfg": rugs,
                "operation": "abs",
                "ranges": {0: (-1.8, 1.8), 1: (-1.8, 1.8)},
            },
        ),
        "rug_grip": EventTermCfg(
            func=dr.geom_friction,
            mode="startup",
            params={
                "asset_cfg": rugs, "operation": "abs", "ranges": RUG_GRIP, "shared_random": True
            },
        ),
        "rug_softness": EventTermCfg(
            func=hard_floor, mode="startup", params={"asset_cfg": rugs, "seconds": RUG_SOFT}
        ),
        "no_rugs": EventTermCfg(
            func=take_rugs_away, mode="startup", params={"asset_cfg": rugs, "share": NO_RUGS}
        ),
        "floor_hardness": EventTermCfg(
            func=hard_floor, mode="startup", params={"asset_cfg": sole_geoms, "seconds": HARD}
        ),
        "weights": EventTermCfg(
            func=dr.pseudo_inertia,
            mode="startup",
            params={
                "asset_cfg": SceneEntityCfg("robot", body_names=rest),
                "alpha_range": (-0.05, 0.1),  # 10 % lighter to 22 % heavier
            },
        ),
        "head_weight": EventTermCfg(
            func=dr.pseudo_inertia,
            mode="startup",
            params={
                "asset_cfg": SceneEntityCfg("robot", body_names=("head_assembly",)),
                "alpha_range": (  # the weight goes with e^(2 alpha)
                    math.log(1 + lighter / head_weight) / 2,
                    math.log(1 + heavier / head_weight) / 2,
                ),
            },
        ),
        "feet": EventTermCfg(
            func=dr.geom_pos,
            mode="startup",
            params={
                "asset_cfg": sole_geoms,
                "operation": "add",
                "ranges": {0: (-0.003, 0.003)},
                "shared_random": True,
            },
        ),
        "balance": EventTermCfg(
            func=dr.body_com_offset,
            mode="startup",
            params={
                "asset_cfg": SceneEntityCfg("robot", body_names=("base",)),
                "operation": "add",
                "ranges": {0: (-0.012, 0.012), 1: (-0.008, 0.008), 2: (-0.01, 0.01)},
            },
        ),
        "servo_stiffness": EventTermCfg(
            func=dr.pd_gains,
            mode="startup",
            params={"kp_range": (0.85, 1.15), "kd_range": (1.0, 1.0)},
        ),
        "battery": EventTermCfg(
            func=dr.effort_limits,
            mode="startup",
            params={"effort_limit_range": (0.88, 1.12)},  # empty to full
        ),
        "servo_drag": EventTermCfg(
            func=dr.joint_damping,
            mode="startup",
            params={"asset_cfg": everything, "operation": "scale", "ranges": (0.9, 1.1)},
        ),
        "servo_friction": EventTermCfg(
            func=dr.joint_friction,
            mode="startup",
            params={"asset_cfg": everything, "operation": "scale", "ranges": (0.6, 1.4)},
        ),
        "servo_inertia": EventTermCfg(
            func=dr.joint_armature,
            mode="startup",
            params={"asset_cfg": everything, "operation": "scale", "ranges": (0.6, 1.4)},
        ),
        "horn_offsets": EventTermCfg(
            func=dr.encoder_bias, mode="startup", params={"bias_range": (-0.03, 0.03)}
        ),
    }

    # Up to 20 ms for a command to reach the servos.
    actuator = XmlActuatorCfg(target_names_expr=(".*",), delay_max_lag=4)
    if measured(robot):  # it makes every battery and servo a little different by itself
        actuator = ServoActuatorCfg(target_names_expr=(".*",), delay_max_lag=4, robot=robot, volts=(9.6, 12.6))
        for name in ("servo_stiffness", "battery", "servo_friction"):
            events.pop(name)
        events["servo_inertia"].params["ranges"] = (0.85, 1.2)
        events["own_friction"] = EventTermCfg(func=own_friction, mode="startup")

    cfg = ManagerBasedRlEnvCfg(
        scene=SceneCfg(
            terrain=TerrainEntityCfg(terrain_type="plane"),
            entities={
                "robot": EntityCfg(
                    spec_fn=lambda: mujoco.MjSpec.from_string(xml),
                    init_state=EntityCfg.InitialStateCfg(
                        pos=(0.0, 0.0, STAND_HEIGHT),
                        joint_pos=STAND | {"(neck|head)_.*|.*_antenna": 0.0},
                        joint_vel={".*": 0.0},
                    ),
                    articulation=EntityArticulationInfoCfg(
                        actuators=(actuator,),
                        soft_joint_pos_limit_factor=0.95,
                    ),
                )
            },
            sensors=(
                ContactSensorCfg(
                    name="feet",
                    primary=ContactMatch(
                        mode="geom", pattern=("left_sole", "right_sole"), entity="robot"
                    ),
                    secondary=ContactMatch(mode="body", pattern="terrain"),
                    fields=("found", "force"),
                    reduce="netforce",
                    track_air_time=True,
                    history_length=4,
                ),
                ContactSensorCfg(
                    name="feet_touch",
                    primary=ContactMatch(mode="body", pattern=FEET["left"], entity="robot"),
                    secondary=ContactMatch(mode="body", pattern=FEET["right"], entity="robot"),
                    fields=("found",),
                ),
            ),
            num_envs=8192,
            env_spacing=0.0,  # every robot has a world of its own, so all can start on the rugs
            spec_fn=lay_rugs,
            extent=2.0,
        ),
        observations={
            "actor": ObservationGroupCfg(terms=seen, enable_corruption=True, history_length=4),
            "critic": ObservationGroupCfg(terms={**prompt, **unseen}, enable_corruption=False),
        },
        actions={
            "joint_pos": JointPositionActionCfg(
                entity_name="robot",
                actuator_names=tuple(LEGS),
                scale=0.25,
                use_default_offset=True,
                clip=off_the_end_stops(LEGS),
            )
        },
        commands={
            "twist": DriveCfg(
                entity_name="robot",
                resampling_time_range=(3.0, 8.0),
                rel_standing_envs=0.15,
                rel_heading_envs=0.0,
                rel_forward_envs=0.0,
                ranges=UniformVelocityCommandCfg.Ranges(**SPEEDS[0][1]),
            ),
            "head": HeadPoseCfg(resampling_time_range=(1.0, 5.0)),
        },
        events=events,
        rewards=rewards,
        metrics={
            "heat": MetricsTermCfg(
                func=HeatMeter, per_substep=True, params={"servo": robot["servo"]}
            )
        },
        terminations={
            "time_out": TerminationTermCfg(func=mdp.time_out, time_out=True),
            "tipped_over": TerminationTermCfg(
                func=mdp.bad_orientation, params={"limit_angle": math.radians(50)}
            ),
            "sank_down": TerminationTermCfg(
                func=mdp.root_height_below_minimum, params={"minimum_height": 0.1}
            ),
        },
        curriculum={
            "speeds": CurriculumTermCfg(
                func=walking.commands_vel,
                params={
                    "command_name": "twist",
                    "velocity_stages": [
                        {"step": start * STEPS_PER_ITERATION, **speeds} for start, speeds in SPEEDS
                    ],
                },
            ),
            "shoves": CurriculumTermCfg(
                func=shove_harder,
                params={"stages": [(i * STEPS_PER_ITERATION, speed) for i, speed in SHOVES]},
            ),
        }
        | {
            name: CurriculumTermCfg(
                func=mdp.reward_curriculum,
                params={
                    "reward_name": name,
                    "stages": [
                        {"step": i * STEPS_PER_ITERATION, "weight": -weight} for i, weight in counts
                    ],
                },
            )
            for name, counts in (("servo_heat", HEAT_COUNTS), ("strained_gears", GEARS_COUNT))
        },
        viewer=ViewerConfig(
            origin_type=ViewerConfig.OriginType.ASSET_BODY,
            entity_name="robot",
            body_name="base",
            distance=1.0,
            elevation=-10.0,
        ),
        sim=SimulationCfg(
            njmax=300,
            mujoco=MujocoCfg(timestep=0.005, iterations=10, ls_iterations=20),
        ),
        decimation=4,
        episode_length_s=20.0,
    )
    if play:
        cfg.episode_length_s = 1e9
        cfg.observations["actor"].enable_corruption = False
        cfg.events.pop("shove")
        cfg.curriculum = {}
    return cfg


def learner(name: str) -> RslRlOnPolicyRunnerCfg:
    network = {
        "hidden_dims": (512, 256, 128),
        "activation": "elu",
        "obs_normalization": True,
    }
    return RslRlOnPolicyRunnerCfg(
        actor=RslRlModelCfg(
            **network,
            distribution_cfg={
                "class_name": "GaussianDistribution",
                "init_std": 1.0,
                "std_type": "scalar",
            },
        ),
        critic=RslRlModelCfg(**network),
        algorithm=RslRlPpoAlgorithmCfg(
            entropy_coef=0.005,
            learning_rate=1e-3,
            schedule="adaptive",
            desired_kl=0.01,
        ),
        experiment_name=name,
        logger="tensorboard",
        upload_model=False,
        save_interval=100,
        num_steps_per_env=STEPS_PER_ITERATION,
        max_iterations=1500,
    )


if __name__ == "__main__":
    from mjlab.scripts import train

    os.environ["WANDB_MODE"] = "disabled"
    name = "walk"
    robot = our_robot()
    register_mjlab_task(
        task_id=name,
        env_cfg=task(robot),
        play_env_cfg=task(robot, play=True),
        rl_cfg=learner(name),
        runner_cls=MirrorRunner,
    )
    sys.argv = [sys.argv[0], name, *sys.argv[1:]]
    train.main()
