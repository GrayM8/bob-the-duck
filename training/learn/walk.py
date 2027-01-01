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
import mujoco_warp
import numpy as np
import torch
import warp as wp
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
from mjlab.utils.lab_api.math import wrap_to_pi
from mjlab.utils.noise import UniformNoiseCfg as Noise
from mjlab.viewer import ViewerConfig

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.append(str(Path(__file__).parent.parent.parent / "robot"))
from servo import Servo, measured
from servo_actuator import ServoActuatorCfg, own_friction, tensor
from sole import HARD, IN_USE, SOLES, Springs
from sole import SOLE as SOLE_MIDDLE
from steady import Settings, Steady
from sim import HEAD, JOINTS, LEGS, LIMITS, STAND, STAND_HEIGHT, STEP_PERIOD, Bob
from sim import keep_head, our_robot, robot_spec

FEET = {"left": "foot_assembly", "right": "foot_assembly_2"}
STANCE = 0.55  # share of a step cycle that each foot is on the ground
FOOT_LIFT = 0.042  # m
GRIP = (0.3, 1.0)  # of the floor, from slippery to rubbery
MORE_IN_HEAD = (-100, 150)  # g the head may weigh less or more than in our_robot.toml
# On springs, the calculated sole differs from robot to robot: times its stiffness and its damping.
SOLE_STIFFNESS, SOLE_DAMPING = (0.5, 4.0), (0.2, 1.8)
WORN, LEFT = 0.3, (0.5, 1.0)  # share of the robots with worn soles, and how much of the height those still have
WEIGHTS = 0.08  # and every part weighs up to this share more or less than drawn
# This share of the robots walks on MuJoCo's own soft floor instead, so that no walk depends on one model of the sole.
PLAIN = 0.45
# s, how fast that floor stops a foot. From about twice to half as stiff as our soft sole.
FLOOR_HARD = (0.010, 0.022)
RUGS = 12  # around every robot, somewhere else for each
RUG_THICK = (0.004, 0.0088)  # m. Thicker ones are no-go zones.
SILLS, SILL_THICK, SILL_WIDE, SILL_LONG = 5, (0.005, 0.0112), (0.03, 0.10), (0.8, 1.8)  # so many of them are door sills
STRIPS, NO_RUGS, FAST_ON_RUGS = 0.45, 0.25, 0.35  # share of the robots without any, and m/s for the others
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
    # From here on it saves its gears, at the speeds that robot/control.py allows and a little more.
    (1600, {"lin_vel_x": (-0.15, 0.36), "lin_vel_y": (-0.18, 0.18), "ang_vel_z": (-1.0, 1.0)}),
]
SHOVES = [(0, 0.3), (500, 0.4), (900, 0.5), (1600, 0.6), (2200, 0.75)]  # m/s forward and sideways, at most
WATT_COSTS = float(os.environ.get("WATT", 0))  # for every W the servos take from the battery
HEAT_COUNTS = [(0, 0.05), (400, 0.15)]  # learn to walk first, then to save the servos
# Too much of this too early, and it would rather stand still than walk.
GEARS_COUNT = [(0, 0.1), (600, 0.3), (1200, 0.5), (1500, 1.0), (1650, 1.5), (2800, 2.5), (3100, 3.0)]
STEPS_PER_ITERATION = 24


HIDDEN = 0.009  # m up, inside the shell, where a part of the foot touches nothing


def drawn_foot(model: mujoco.MjModel) -> tuple[np.ndarray, np.ndarray]:
    """The outermost corners of the drawn sole and of the shell over it, in the foot's own axes. Only as many as their
    shapes need, seen from below."""
    data = mujoco.MjData(model)
    mujoco.mj_kinematics(model, data)
    foot, sole, shell = model.body(FEET["left"]).id, [], []
    for geom in range(model.ngeom):
        mesh = model.mesh(model.geom_dataid[geom]) if model.geom_dataid[geom] >= 0 else None
        if mesh is None or model.body_weldid[model.geom_bodyid[geom]] != model.body_weldid[foot] or "arm" in mesh.name:
            continue
        corners = model.mesh_vert[mesh.vertadr[0] : mesh.vertadr[0] + mesh.vertnum[0]]
        world = corners @ data.geom_xmat[geom].reshape(3, 3).T + data.geom_xpos[geom]
        (sole if mesh.name == "foot_bottom_tpu" else shell).append((world - data.xpos[foot]) @ data.xmat[foot].reshape(3, 3))
    around, down = np.meshgrid(np.radians(np.arange(0, 360, 30)), np.radians([-60, 5, 25, 50, 70, 82, 87]))
    ways = np.stack([np.cos(around) * np.cos(down), -np.sin(down), np.sin(around) * np.cos(down)], -1).reshape(-1, 3)
    return tuple(points[np.unique((ways @ points.T).argmax(1))] for points in map(np.concatenate, (sole, shell)))


def bare_robot(robot: dict, springs=False) -> mujoco.MjSpec:
    """Our robot as bare moving parts of the right weight, with the drawn feet. On
    springs the sole hides in the shell, and only a block touches the floor when the springs are squeezed flat.

    It moves exactly like the full model but simulates much faster.
    """
    spec = robot_spec(robot)
    whole = spec.compile()
    weights, (boat, shell) = combined_weights(whole), drawn_foot(whole)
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
    spec.add_mesh(name="boat", uservert=boat.flatten())
    spec.add_mesh(name="shell", uservert=shell.flatten())
    box, mesh = mujoco.mjtGeom.mjGEOM_BOX, mujoco.mjtGeom.mjGEOM_MESH
    for side, name in FEET.items():
        foot = spec.body(name)
        # In the foot's own axes: x forward, y up, z across.
        block = SOLE_MIDDLE + [forward, HARD / 1000 + 0.004, 0]
        for part, shape in {
            "sole": {"type": box, "size": [0.0435, 0.004, 0.008], "pos": block + [0, 0 if springs else HIDDEN, 0]},
            "boat": {"type": mesh, "meshname": "boat", "pos": [0, HIDDEN if springs else 0, 0]},
            "shell": {"type": mesh, "meshname": "shell"},
        }.items():
            foot.add_geom(
                name=f"{side}_{part}",
                **shape,
                mass=0,
                contype=1,
                conaffinity=1,
                solref=[0.004, 1] if springs and part == "sole" else [0.02, 1],
                priority=1,  # so its own grip counts. Otherwise the floor's wins if it's higher.
            )
        foot.add_site(name=f"{side}_sole", pos=[0.015 + forward, -0.0388, 0.0195])
    spec.compile()
    return spec


def training_robot(robot: dict, springs=False) -> str:
    return bare_robot(robot, springs).to_xml()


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
            priority=2,  # so their own grip counts, not that of the foot
        )


def resize(env, ids, size):
    """Gives boxes another size. MuJoCo Warp only looks for contacts within two sizes of their own, so those must
    follow. Without that, feet sank through most of every sill, and the walk learned nothing about them."""
    model = env.sim.model
    model.geom_size[:, ids] = size
    model.geom_rbound[:, ids] = size.norm(dim=-1)
    model.geom_aabb[:, ids, 1] = size


@requires_model_fields("geom_size", "geom_rbound", "geom_aabb")
def lay_sills(env, env_ids, asset_cfg):
    """Turns the last SILLS rugs of every robot into door sills: narrow, long, and lying either way."""
    ids = env.scene[asset_cfg.name].indexing.geom_ids[asset_cfg.geom_ids][-SILLS:]

    def draw(low, high):
        return low + (high - low) * torch.rand(env.num_envs, SILLS, device=env.device)

    wide, long, across = draw(*SILL_WIDE) / 2, draw(*SILL_LONG) / 2, draw(0, 1) < 0.5
    size = torch.stack([torch.where(across, wide, long), torch.where(across, long, wide), draw(*SILL_THICK)], -1)
    resize(env, ids, size)


@requires_model_fields("geom_pos", "geom_size", "geom_rbound", "geom_aabb")
def lay_strips(env, env_ids, asset_cfg, share):
    """Some robots get all their rugs as strips right across, one behind the other, so that they meet an edge head-on
    every second or two. With rugs lying anywhere they hang at one too seldom to learn how to get over it."""
    ids = env.scene[asset_cfg.name].indexing.geom_ids[asset_cfg.geom_ids]
    env.strips = torch.rand(env.num_envs, device=env.device) < share

    def draw(low, high):
        return low + (high - low) * torch.rand(env.num_envs, RUGS, device=env.device)

    along = torch.linspace(-1.75, 1.75, RUGS, device=env.device) + draw(-0.04, 0.04)
    place = torch.stack([along, 0 * along, 0 * along], -1)
    size = torch.stack([draw(0.03, 0.10), 0 * along + 1.8, draw(0.006, SILL_THICK[1])], -1)
    here, model = env.strips[:, None, None], env.sim.model
    model.geom_pos[:, ids] = torch.where(here, place, tensor(model.geom_pos)[:, ids])
    resize(env, ids, torch.where(here, size, tensor(model.geom_size)[:, ids]))


@requires_model_fields("geom_pos")
def take_rugs_away(env, env_ids, asset_cfg, share):
    """Some robots get a flat floor. Only these practice fast walking: nobody sees a rug
    coming, so with rugs everywhere it would never dare to walk fast."""
    ids = env.scene[asset_cfg.name].indexing.geom_ids[asset_cfg.geom_ids]
    env.has_rugs = torch.rand(env.num_envs, device=env.device) >= share
    env.sim.model.geom_pos[:, ids, 2] = torch.where(env.has_rugs, 0.0, -0.1).unsqueeze(1)


def bring_them_there(env, env_ids, asset_cfg):
    """MuJoCo Warp works out where a shape that never moves stands only once, before anything above moves it. Without
    this, robots without springs met all rugs in one row, 1 to 12 m ahead, whatever their places said."""
    ids = env.scene[asset_cfg.name].indexing.geom_ids[asset_cfg.geom_ids]
    tensor(env.sim.data.geom_xpos)[:, ids] = tensor(env.sim.model.geom_pos)[:, ids]


# --- Commands


class Drive(UniformVelocityCommand):
    """Where to walk. People mostly drive in one direction at a time, and often slowly, so
    these come up more often than chance would have it.

    With rugs around it also often keeps to one direction, straight at their edges, like somebody who steers it with a
    camera. That's the hardest way onto a rug, both feet meet the edge at once, and by chance it's rare. And often it
    just walks about over them, at any angle and in slight curves, as ../../robot/judge_blocked.py tests it."""

    STRAIGHT, KEEPS = 0.25, (4.0, 10.0)  # share of the commands, and s that one lasts
    ABOUT, BACK = 0.35, 0.15

    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        self.straight = torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)
        self.toward = torch.zeros(self.num_envs, device=self.device)  # rad

    def _update_command(self, env_ids=None):
        super()._update_command(env_ids)
        off = wrap_to_pi(self.toward - self.robot.data.heading_w)
        steer = (2 * off).clamp(-0.6, 0.6)
        self.vel_command_b[:, 2] = torch.where(self.straight, steer, self.vel_command_b[:, 2])

    def _resample_command(self, env_ids):
        super()._resample_command(env_ids)
        n, device = len(env_ids), self.device
        kind = torch.rand(n, device=device)
        only = torch.ones(n, 3, device=device)
        only[kind < 0.75] = torch.tensor([0.0, 0.0, 1.0], device=device)  # only turn
        only[kind < 0.67] = torch.tensor([0.0, 1.0, 0.0], device=device)  # only sideways
        only[kind < 0.40] = torch.tensor([1.0, 0.0, 0.0], device=device)  # only ahead or back
        slow = torch.where(torch.rand(n, 1, device=device) < 0.4, 0.25 + 0.25 * torch.rand(n, 1, device=device), 1.0)
        self.vel_command_b[env_ids] *= only * slow
        fast = env_ids[kind < 0.12]  # straight ahead near top speed, which it learns last
        top = self.cfg.ranges.lin_vel_x[1]
        self.vel_command_b[fast, 0] = top * (0.6 + 0.4 * torch.rand(len(fast), device=device))
        careful = env_ids[self._env.has_rugs[env_ids]]
        self.vel_command_b[careful, 0] = self.vel_command_b[careful, 0].clamp(max=FAST_ON_RUGS)

        self.straight[env_ids] = False
        kind = torch.rand(len(careful), device=device)
        about, chosen = careful[kind > 1 - self.ABOUT], careful[kind < self.STRAIGHT]
        n = len(about)
        self.vel_command_b[about, 0], self.vel_command_b[about, 1] = 0.08 + 0.17 * torch.rand(n, device=device), 0.0
        self.vel_command_b[about, 2] = (0.6 * torch.rand(n, device=device) - 0.3) * (torch.rand(n, device=device) < 0.5)
        self.is_standing_env[about] = False
        back = env_ids[torch.rand(len(env_ids), device=device) < self.BACK]
        self.vel_command_b[back] = 0.0
        self.vel_command_b[back, 0] = -0.05 - 0.10 * torch.rand(len(back), device=device)
        self.is_standing_env[back] = False

        n = len(chosen)
        speed = 0.08 + 0.17 * torch.rand(n, device=device)
        self.vel_command_b[chosen] = 0.0
        self.vel_command_b[chosen, 0] = torch.where(torch.rand(n, device=device) < 0.2, -0.6 * speed, speed)
        quarter = torch.where(self._env.strips[chosen], math.pi, math.pi / 2)  # the strips lie across x, rugs either way
        nearest = (self.robot.data.heading_w[chosen] / quarter).round() * quarter
        self.toward[chosen] = nearest + 0.2 * (torch.rand(n, device=device) - 0.5)
        self.straight[chosen], self.is_standing_env[chosen] = True, False
        self.time_left[chosen] = self.KEEPS[0] + (self.KEEPS[1] - self.KEEPS[0]) * torch.rand(n, device=device)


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
        self.steady = Steady(Settings(share, share, share, draw(*EARLY), (share > 0).float()), torch)
        self.steady.swung = torch.zeros(self.num_envs, device=self.device)
        self.steady.leans = torch.zeros(self.num_envs, device=self.device)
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
        self.steady.swung[env_ids] = self.steady.leans[env_ids] = 0.0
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


# --- The soft sole


@requires_model_fields("geom_pos", "geom_solref")
def plain_soles(env, env_ids, blocks, boats, share, seconds):
    """Some robots get MuJoCo's contact back: the drawn sole comes down to the floor, and the block hides in the shell."""
    env.plain = torch.rand(env.num_envs, device=env.device) < share
    model, here, (low, high) = env.sim.model, env.plain.unsqueeze(1), seconds
    stop = low + (high - low) * torch.rand(env.num_envs, 1, device=env.device)
    for part, up in ((blocks, HIDDEN), (boats, -HIDDEN)):
        ids = env.scene[part.name].indexing.geom_ids[part.geom_ids]
        model.geom_solref[:, ids, 0] = torch.where(here, stop, tensor(model.geom_solref)[:, ids, 0])
        model.geom_pos[:, ids, 1] += here * up


class SoftSoles:
    """Puts every robot on the springs of ../sole.py. It looks at each step of the simulation and
    sets the soles' push for the next one."""

    def __init__(self, cfg, env):
        robot = env.scene["robot"]
        self.feet = robot.indexing.body_ids[robot.find_bodies(tuple(FEET.values()), preserve_order=True)[0]]
        self.soles = robot.indexing.geom_ids[robot.find_geoms(("left_sole", "right_sole"), preserve_order=True)[0]]
        floor = env.scene["terrain"]
        rugs = [i for i, name in enumerate(floor.geom_names) if name.startswith("rug_")]
        self.rugs = floor.indexing.geom_ids[rugs]
        self.data, self.model, self.springs = env.sim.data, env.sim.model, None
        self.hardest = torch.zeros(env.num_envs, device=env.device)  # N, both feet together
        self.down = torch.zeros(env.num_envs, 2, device=env.device)  # N on each foot
        self.deepest = torch.zeros(env.num_envs, 2, device=env.device)  # mm at one edge
        env.soles = self

    def start(self, env):
        """Once every robot has got its own grip and feet."""

        def draw(low, high):
            return low + (high - low) * torch.rand(env.num_envs, 1, 1, device=env.device)

        def array(values):
            return torch.tensor(np.array(values), dtype=torch.float32, device=env.device)

        grip = tensor(self.model.geom_friction)[:, self.soles[0], 0].view(-1, 1, 1)
        forward = tensor(self.model.geom_pos)[:, self.soles[0], 0].view(-1, 1, 1) - SOLE_MIDDLE[0]
        low, high = SOLE_STIFFNESS
        stiffness = low * (high / low) ** draw(0, 1)  # half as stiff as often as twice as stiff
        self.left = torch.where(draw(0, 1) < WORN, draw(*LEFT), 1.0)
        self.springs = Springs(
            SOLES[IN_USE], 0.0, env.num_envs, grip, stiffness, draw(*SOLE_DAMPING), torch, array, self.left
        )
        lower = HARD / 1000 * (1 - self.left[:, 0]) * ~env.plain.unsqueeze(1)
        tensor(self.model.geom_pos)[:, self.soles, 1] -= lower
        self.springs.places = self.springs.places + torch.stack([forward, 0 * forward, 0 * forward], -1)
        self.springs.soften(480)  # so that they don't ring. The block does the rest.
        for way in ("along", "across"):
            each = getattr(self.springs, way)
            setattr(self.springs, way, each.clamp(max=2 * (each * self.left / stiffness).max()))
        with wp.ScopedDevice(env.sim.wp_device), wp.ScopedCapture() as capture:
            mujoco_warp.kinematics(env.sim.wp_model, env.sim.wp_data)
        self.look = capture.graph

    def floor(self, x, y):
        """mm, the highest rug at each place."""
        middle, half = (tensor(field)[:, self.rugs] for field in (self.model.geom_pos, self.model.geom_size))
        inside = (x[..., None] - middle[:, None, None, :, 0]).abs() < half[:, None, None, :, 0]
        inside &= (y[..., None] - middle[:, None, None, :, 1]).abs() < half[:, None, None, :, 1]
        top = 1000 * (middle[..., 2] + half[..., 2]).clamp(min=0)
        return (inside * top[:, None, None]).amax(-1)

    def on_an_edge(self):
        """Whether the floor is higher under one end of a foot than under the other."""
        place, turn = tensor(self.data.xpos)[:, self.feet], tensor(self.data.xmat)[:, self.feet].view(-1, 2, 3, 3)
        ends = place[:, :, None] + turn[..., 0][:, :, None] * (SOLE_MIDDLE[0] + torch.tensor([0.045, -0.045], device=place.device))[:, None]
        height = self.floor(ends[..., 0], ends[..., 1])
        return ((height[..., 0] - height[..., 1]).abs() > 2).any(1)

    def __call__(self, env):
        if self.springs is None:
            self.start(env)
        with wp.ScopedDevice(env.sim.wp_device):
            wp.capture_launch(self.look)  # a step leaves the parts where they were before it
        place, turn, center = (tensor(field)[:, self.feet] for field in (self.data.xpos, self.data.xmat, self.data.xipos))
        push = self.springs.push(place, turn.view(-1, 2, 3, 3), center, env.physics_dt, self.floor if len(self.rugs) else None)
        on_springs = (~env.plain).float().unsqueeze(1)
        tensor(self.data.xfrc_applied)[:, self.feet] = push * on_springs.unsqueeze(2)
        # N on each foot. The block above the springs, or the plain sole, adds what it carries.
        self.down = self.springs.down * on_springs + env.scene["feet"].data.force[..., 2].abs()
        self.hardest = self.hardest.maximum(self.down.sum(1))
        self.deepest = self.deepest.maximum(self.springs.deepest / self.left[:, 0] * on_springs)
        return self.springs.deepest.amax(1) * on_springs[:, 0]

    def reset(self, env_ids):
        if self.springs:
            self.springs.fresh[env_ids] = True
            for foot in self.feet:
                tensor(self.data.xfrc_applied)[env_ids, foot] = 0.0


def feet_down(env):
    """Which feet stand on the floor."""
    if hasattr(env, "soles") and env.soles.springs:
        return env.soles.down > 1
    return env.scene["feet"].data.found > 0


def feet_down_or_not(env):
    return feet_down(env).float()


def squeezed_soles(env, most):
    """How far an edge of a sole is squeezed beyond so many mm. Then its ribs lie on each other."""
    deepest, env.soles.deepest = env.soles.deepest, torch.zeros_like(env.soles.deepest)
    env.extras["log"]["Metrics/squeezed_mm"] = deepest.amax(1).mean()
    return (deepest - most).clamp(0, 3).sum(1) * calm(env)


def slipping(env, asset_cfg):
    """How fast the feet slide while they are down."""
    speed = env.scene["robot"].data.site_lin_vel_w[:, asset_cfg.site_ids, :2]
    return (speed.square().sum(-1) * feet_down(env)).sum(1)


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


class Walls:
    """Now and then something is in the way: the robot walks against it for a moment, mostly stands there for another, and
    is then told to go somewhere else. Without that it leaned on real walls and couldn't get away from them, or only
    stepped in place. The wall only pushes on its head, which is what sticks out in front."""

    OFTEN = 6.0  # s of walking ahead until it meets one, on average
    LASTS, STAYS = (0.8, 2.5), 3.0  # s it walks against it, and s the wall is still there after that
    PAUSE = 1.5  # s it stands there at most
    HARD, MOST = 800.0, 40.0  # N/m and N

    def __init__(self, cfg, env):
        n, device = env.num_envs, env.device
        robot = env.scene["robot"]
        self.head = robot.indexing.body_ids[robot.find_bodies("head_assembly")[0]][0]
        self.there, self.against = torch.zeros(n, device=device), torch.zeros(n, device=device)  # s left
        self.pause = torch.zeros(n, device=device)  # s of that it only stands there
        self.at, self.way = torch.zeros(n, 2, device=device), torch.zeros(n, 2, device=device)
        env.held = torch.zeros(n, dtype=torch.bool, device=device)

    def __call__(self, env):
        n, device, drive = env.num_envs, env.device, env.command_manager.get_term("twist")
        head = tensor(env.sim.data.xpos)[:, self.head, :2]
        meets = (self.there <= 0) & (drive.vel_command_b[:, 0] > 0.08)
        meets &= torch.rand(n, device=device) < env.step_dt / self.OFTEN
        lasts = self.LASTS[0] + (self.LASTS[1] - self.LASTS[0]) * torch.rand(n, device=device)
        yaw = env.scene["robot"].data.heading_w
        self.at = torch.where(meets[:, None], head, self.at)
        self.way = torch.where(meets[:, None], torch.stack([yaw.cos(), yaw.sin()], 1), self.way)
        self.against = torch.where(meets, lasts, self.against - env.step_dt)
        self.pause = torch.where(meets, self.PAUSE * torch.rand(n, device=device) * (torch.rand(n, device=device) < 0.7), self.pause)
        self.against += self.pause * meets
        self.there = torch.where(meets, self.against + self.STAYS, self.there - env.step_dt)
        drive.time_left[env.held] = drive.time_left[env.held].clamp(min=0.1)

        away = (env.held & (self.against <= 0)).nonzero().flatten()
        env.held = self.against > 0
        waits = env.held & (self.against < self.pause)
        drive.vel_command_b[waits], drive.is_standing_env[waits] = 0.0, True
        if len(away):  # backward, to one side, or turning
            kind, how = torch.rand(len(away), device=device), torch.rand(len(away), device=device)
            side = torch.where(torch.rand(len(away), device=device) < 0.5, -1.0, 1.0)
            back, turn = kind < 0.6, kind > 0.75
            zero = torch.zeros_like(how)
            drive.vel_command_b[away] = torch.stack([
                torch.where(back, -0.05 - 0.10 * how, zero),
                torch.where(back | turn, zero, side * (0.08 + 0.07 * how)),
                torch.where(turn, side * (0.3 + 0.5 * how), zero),
            ], 1)
            drive.is_standing_env[away], drive.straight[away], drive.time_left[away] = False, False, self.STAYS

        deep = ((head - self.at) * self.way).sum(1).clamp(min=0)
        push = (self.HARD * deep).clamp(max=self.MOST) * (self.there > 0)
        tensor(env.sim.data.xfrc_applied)[:, self.head, :2] = -push[:, None] * self.way
        return env.held.float()

    def reset(self, env_ids):
        self.there[env_ids] = self.against[env_ids] = 0.0


class Hands:
    """Somebody touches him now and then: a hand pushes steadily for about half a second, at the trunk or at the head,
    from any side, while he stands or walks. It turns with him, as in ../../robot/judge_push.py. The shoves are sudden
    instead. Comes after Walls, which sets what pushes on the head."""

    OFTEN = float(os.environ.get("HANDS", 6.0))  # s until the next one, on average
    LASTS, PUSHES = (0.2, 0.8), (2.0, float(os.environ.get("HARDEST", 9.0)))  # s and N
    HEAD = float(os.environ.get("HEAD", 0.5))  # share of them at the head
    # Share of them that push him ahead, give or take 50 degrees. While he walks, that's what topples walk v3.2 with only
    # 3 N at the head, every time. From behind left and right it never does.
    AHEAD = float(os.environ.get("AHEAD", 0.3))

    def __init__(self, cfg, env):
        n, device, robot = env.num_envs, env.device, env.scene["robot"]
        self.head, self.trunk = (robot.indexing.body_ids[robot.find_bodies(name)[0]][0] for name in ("head_assembly", "trunk_assembly"))
        self.left = torch.zeros(n, device=device)  # s
        self.push, self.side = torch.zeros(n, device=device), torch.zeros(n, device=device)  # N and rad
        self.at_head = torch.zeros(n, dtype=torch.bool, device=device)
        # How often it topples him, for the log: of pushes up to 4 N and harder ones, ahead while he walks and all others.
        self.env, self.since, self.kind = env, torch.full((n,), 9.0, device=device), torch.zeros(n, dtype=torch.long, device=device)
        self.tries, self.fell = torch.ones(4, device=device), torch.zeros(4, device=device)
        if not hasattr(env, "shoved_at"):
            env.shoved_at = torch.full((n,), 10**6, device=device)

    def __call__(self, env):
        n, device = env.num_envs, env.device
        draw = lambda low, high: low + (high - low) * torch.rand(n, device=device)
        starts = (self.left <= 0) & ~env.held & (torch.rand(n, device=device) < env.step_dt / self.OFTEN)
        self.left = torch.where(starts, draw(*self.LASTS), self.left - env.step_dt)
        self.push = torch.where(starts, draw(*self.PUSHES), self.push)
        side = torch.where(torch.rand(n, device=device) < self.AHEAD, draw(-0.9, 0.9), draw(-math.pi, math.pi))
        self.side = torch.where(starts, side, self.side)
        self.at_head = torch.where(starts, torch.rand(n, device=device) < self.HEAD, self.at_head)
        ahead = (self.side.abs() < 0.9) & (env.command_manager.get_command("twist")[:, 0] > 0.08)
        self.kind = torch.where(starts, 2 * (self.push > 4).long() + (~ahead).long(), self.kind)
        self.since = torch.where(starts, 0.0, self.since + env.step_dt)
        over = (self.since >= 1.5) & (self.since < 1.5 + env.step_dt)
        self.tries, self.fell = 0.9995 * self.tries + torch.bincount(self.kind[over], minlength=4), 0.9995 * self.fell
        for name, share in zip(("ahead_to_4n", "others_to_4n", "ahead_harder", "others_harder"), self.fell / self.tries):
            env.extras["log"][f"Metrics/topples_{name}"] = share
        touched = self.left > 0
        way = env.scene["robot"].data.heading_w + self.side
        push = (self.push * touched)[:, None] * torch.stack([way.cos(), way.sin()], 1)
        outside = tensor(env.sim.data.xfrc_applied)
        outside[:, self.head, :2] += push * self.at_head[:, None]
        outside[:, self.trunk, :2] = push * ~self.at_head[:, None]
        # He may catch himself as roughly as he has to until a second after it. See calm().
        env.shoved_at[touched] = env.episode_length_buf[touched]
        return touched.float()

    def reset(self, env_ids):
        down = torch.zeros_like(self.at_head)
        down[env_ids] = True
        down &= self.env.termination_manager.terminated & (self.since < 1.5)
        now = torch.bincount(self.kind[down], minlength=4)
        self.tries, self.fell = self.tries + now, self.fell + now
        self.left[env_ids], self.since[env_ids] = 0.0, 9.0


class Stalling:
    """How little of the way it was told to go it made lately, 0 to 1: not setting off, stepping on the spot, or
    hanging at the edge of a rug. The longer it hangs, the more that counts, up to three times as much after 2 s."""

    def __init__(self, cfg, env):
        self.went = torch.zeros(env.num_envs, device=env.device)  # share of the asked speed
        self.edge = torch.zeros(env.num_envs, device=env.device)  # s since a foot was on an edge
        self.hung = torch.zeros(env.num_envs, device=env.device)  # s it has been stuck

    def __call__(self, env, enough, seconds):
        command = env.command_manager.get_command("twist")[:, :2]
        asked = command.norm(dim=1)
        speed = (env.scene["robot"].data.root_link_lin_vel_b[:, :2] * command).sum(1) / asked.clamp(min=0.01)
        share = (speed / asked.clamp(min=0.05)).clamp(-1, 2)
        told = asked > 0.03
        self.went = torch.where(told, self.went + (share - self.went) * env.step_dt / seconds, 0.0)
        env.stuck = told & (self.went < 0.5) & ~env.held
        self.hung = torch.where(env.stuck, self.hung + env.step_dt, 0.0)
        self.edge = torch.where(env.soles.on_an_edge(), 0.0, self.edge + env.step_dt)
        env.climbing = env.stuck | (self.edge < 0.3)
        return ((enough - self.went) / enough).clamp(0, 1) * told * calm(env) * ~env.held * (1 + self.hung.clamp(max=2.0))

    def reset(self, env_ids):
        self.went[env_ids] = self.hung[env_ids] = 0.0


class FollowTurn(StepAverage):
    def __call__(self, env, std):
        command = env.command_manager.get_command("twist")
        actual = env.scene["robot"].data.root_link_ang_vel_b
        miss = self.average(env, command[:, 2] - actual[:, 2])
        followed = torch.exp(-miss.abs() / std)
        return torch.where(env.stuck, 1.0, followed) if hasattr(env, "stuck") else followed


def step_in_time(env):
    """Each foot is down when the clock says down, and up when it says up."""
    down = feet_down(env)
    _, up = swing(env)
    return torch.where(calm(env) > 0, (down != up).float().mean(dim=1), 1.0)


def lift_feet(env, asset_cfg):
    """Up and down again smoothly: a sudden start costs the ankles more than walking does."""
    height = env.scene["robot"].data.site_pos_w[:, asset_cfg.site_ids, 2]
    through, up = swing(env)
    miss = (height - FOOT_LIFT * torch.sin(math.pi * through).square()) * up
    return torch.where(calm(env) > 0, torch.exp(-(miss / 0.02).square().sum(dim=1)), 1.0)


def low_feet(env, least):
    """In the middle of its step, how much lower than so many m a foot's lowest edge is, 0 to 1. Also when it
    stands still although it should walk."""
    through, up = swing(env)
    lowest = env.soles.springs.lowest.amin(-1)
    middle = up & (through > 0.3) & (through < 0.7)
    return ((least - lowest) / least).clamp(0, 1).mul(middle).sum(dim=1) * backward(env) * calm(env)


def narrow_feet(env, least, asset_cfg):
    """How much closer together than so many m the feet are, sideways, 0 to 1. Close together they spare the gears,
    but a shove from the side topples the robot sooner."""
    data = env.scene["robot"].data
    left, right = data.site_pos_w[:, asset_cfg.site_ids].unbind(1)
    w, x, y, z = data.root_link_quat_w.unbind(1)
    aside = torch.stack([2 * (x * y - w * z), 1 - 2 * (x * x + z * z)], 1)
    apart = ((left - right)[:, :2] * aside).sum(1) / aside.norm(dim=1)
    env.extras["log"]["Metrics/feet_apart_mm"] = 1000 * apart.mean()
    return ((least - apart) / 0.05).clamp(0, 1)


def flat_feet(env, asset_cfg):
    """How far the soles are tipped. The foot's own y axis points up."""
    quat = env.scene["robot"].data.site_quat_w[:, asset_cfg.site_ids]
    w, x, y, z = quat.unbind(-1)
    up_z = 2 * (y * z + w * x)
    return (1 - up_z.clamp(-1, 1)).sum(dim=1)


def tips_over_foot(env, free):
    """How far a foot he stands on is tipped onto its left or right edge, as the sine. When he comes off a rug like that,
    he tips over this foot within a second. A foot tipped forward or back is fine, that's how he gets over an edge."""
    aside = tensor(env.sim.data.xmat)[:, env.soles.feet].view(-1, 2, 3, 3)[..., 2, 2]
    return ((aside.abs() - free).clamp(min=0) * (env.soles.down > 3.0)).sum(1)


def swings_too_far(env, inside):
    """How near the edge his swing to the side would carry him, in cm beyond so many m inside of the only foot he stands
    on. With a foot that lands 10 mm lower, off a sill, he swings on a moment longer and gets faster, and past the outer
    edge nothing holds him any more. Walk v2 kept 40 mm and never fell that way, a faster walk with 30 mm did."""
    robot, soles, data = env.scene["robot"], env.soles, env.sim.data
    if soles.springs is None:
        return torch.zeros(env.num_envs, device=env.device)
    place, turn = tensor(data.xpos)[:, soles.feet], tensor(data.xmat)[:, soles.feet].view(-1, 2, 3, 3)
    middle = torch.tensor(SOLE_MIDDLE, dtype=torch.float32, device=env.device)
    feet = place + turn @ middle
    heading = robot.data.heading_w
    left = torch.stack([-heading.sin(), heading.cos()], -1)
    # Tipping, a body this high would come 7 times as far as it is off in a second.
    body = tensor(data.subtree_com)[:, robot.indexing.root_body_id, :2] + robot.data.root_link_lin_vel_w[:, :2] / 7
    out = ((body[:, None] - feet[..., :2]) * left[:, None]).sum(-1) * torch.tensor([1.0, -1.0], device=env.device)
    down = soles.down > 3.0
    ahead = env.command_manager.get_command("twist")[:, 1].abs() < 0.05
    return (((out + inside) / 0.01).clamp(0, 5) * (down & ~down.flip(1))).sum(1) * ahead * calm(env)


def feet_force(env):
    """How hard each foot presses on the floor."""
    if hasattr(env, "soles") and env.soles.springs:
        return env.soles.down.log1p()
    return env.scene["feet"].data.force[..., 2].abs().log1p()


def wobble(env, turns):
    """How fast the body sways and nods, and swings left and right around its course. The last
    one counts some times more: the neck can do less about it."""
    turning = env.scene["robot"].data.root_link_ang_vel_b
    swings = turning[:, 2] - env.command_manager.get_command("twist")[:, 2]
    return turning[:, :2].square().sum(dim=1) + turns * swings.square()


def sway(env, free):
    """How far the body leans to one side beyond so many rad, as a share of that, 0 to 2."""
    lean = env.scene["robot"].data.projected_gravity_b[:, 1].abs()
    return ((lean - free) / free).clamp(0, 2) * calm(env)


def leaning_back(env, free):
    """How far the body leans back beyond so many rad, as a share of that, 0 to 2. With its weight that far back it
    steps onto a sill and falls back off it. So at an edge it counts three times as much."""
    back = -env.scene["robot"].data.projected_gravity_b[:, 0]
    at_edge = 1 + 2 * env.climbing if hasattr(env, "climbing") else 1
    return ((back - free) / free).clamp(0, 2) * at_edge * calm(env)


def leaning_ahead(env, free):
    """How far the body leans ahead beyond so many rad, as a share of that, 0 to 3. The hips have to hold it all the time,
    and a push from behind topples him sooner."""
    ahead = env.scene["robot"].data.projected_gravity_b[:, 0]
    return ((ahead - free) / free).clamp(0, 3) * calm(env)


def calm(env):
    """Which robots weren't shoved within the last second. While it catches itself, it may be as rough as it has to."""
    if not hasattr(env, "shoved_at"):
        return torch.ones(env.num_envs, device=env.device)
    ticks = env.episode_length_buf - env.shoved_at
    return ((ticks < 0) | (ticks * env.step_dt > 1.0)).float()


def shove(env, env_ids, velocity_range):
    if not hasattr(env, "shoved_at"):
        env.shoved_at = torch.full((env.num_envs,), 10**6, device=env.device)
    env.shoved_at[env_ids] = env.episode_length_buf[env_ids]
    mdp.push_by_setting_velocity(env, env_ids, velocity_range)


def backward(env):
    """2 for robots told to walk back, 1 for the others. Costs count twice there: it's the way he gets rough first."""
    return 1.0 + (env.command_manager.get_command("twist")[:, 0] < -0.02).float()


def hard_steps(env, weight, gentle, hard=2.3):
    """How far the push of the floor goes above some times the robot's weight, within a tick. Beyond hard it counts
    six times. Hard steps are loud, and wear out the gears."""
    if hasattr(env, "soles"):
        push, env.soles.hardest = env.soles.hardest, torch.zeros_like(env.soles.hardest)
        env.extras["log"]["Metrics/landing_n"] = push.mean()
    else:
        push = env.scene["feet"].data.force_history[..., 2].abs().sum(dim=1).amax(dim=1)
    times = push / weight
    over = (times - gentle).clamp(0, 5) + 5 * (times - hard).clamp(0, 3)
    return over * backward(env) * calm(env)


def strained_gears(env, fine, hard=None):
    """How far the gears are loaded beyond what they can take again and again, in N·m. Beyond hard it counts four times.
    On the even floor it counts half again as much as at the edge of a rug, where he has to push hard to get over."""
    strain = env.heat_meter.read_strain()
    env.extras["log"]["Metrics/strained_above_3"] = (strain > 3).float().sum(dim=1).mean()
    over = (strain - fine).clamp(min=0)
    if hard:
        over = over + 3 * (strain - hard).clamp(min=0)
    even = torch.where(env.climbing, 1.0, 1.5) if hasattr(env, "climbing") else 1.0
    return over.sum(dim=1) * even * backward(env) * calm(env)


@requires_model_fields("geom_solref")
def hard_floor(env, env_ids, asset_cfg, seconds):
    """Floors and soles are softer for some robots than for others."""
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
            self.damping, self.rated, self.real = real.braking, real.kt * real.rated_amps, real
        else:
            self.damping = servo["stall_torque"] / servo["no_load_speed"]
            self.rated = servo["rated_torque"]
        self.total, self.count = torch.zeros(env.num_envs, len(ids), device=env.device), 0
        self.servos = self.robot.actuators[0]
        names = getattr(self.servos, "_target_names", [])
        self.legs = [i for i, name in enumerate(names) if name in LEGS]
        self.strain = torch.zeros(env.num_envs, len(LEGS), device=env.device)
        self.watts, self.steps = torch.zeros(env.num_envs, device=env.device), 0
        env.heat_meter = self

    def __call__(self, env, servo):
        data = self.robot.data
        torque = data.qfrc_actuator[:, self.ids] - self.damping * data.joint_vel[:, self.ids]
        heat = (torque / self.rated).square()
        self.total += heat
        self.count += 1
        if hasattr(self, "real"):
            self.watts += self.real.watts(torque, data.joint_vel[:, self.ids]).sum(1)
            self.steps += 1
        if hasattr(self.servos, "load"):  # only the measured servo knows
            self.strain = self.strain.maximum(self.servos.load[:, self.legs].abs())
        return heat.sum(dim=1)

    def read_watts(self):
        """W from the battery for all servos together, without what they take for only being switched on. The average
        since it was last read."""
        watts = self.watts / max(self.steps, 1)
        self.watts, self.steps = torch.zeros_like(self.watts), 0
        return watts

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


def battery(env):
    """W the servos take from the battery beyond being switched on. Not while he catches himself after a push, and not at
    the edge of a rug or a sill: he has to push and lift there, whatever it takes."""
    watts = env.heat_meter.read_watts()
    env.extras["log"]["Metrics/watts"] = watts.mean()
    even = ~env.climbing if hasattr(env, "climbing") else 1.0
    return watts.clamp(-10, 40) * even * calm(env)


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
    # From this iteration to that one, the noise itself shrinks to so much. None: it finds its own.
    QUIET = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        update = self.alg.update

        def polish():
            if self.current_learning_iteration >= self.POLISH:
                self.alg.entropy_coef = 0.001
            result = update()
            if self.QUIET and self.current_learning_iteration >= self.QUIET[0]:
                start, end, least = self.QUIET
                share = min(max((self.current_learning_iteration - start) / (end - start), 0), 1)
                noise = self.alg.actor.distribution.std_param
                noise.data.clamp_(max=0.5 + share * (least - 0.5))
            return result

        self.alg.update = polish


class MirrorRunner(CalmRunner):
    QUIET = (2300, 2600, 0.17)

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


def task(robot: dict, play=False, springs=True) -> ManagerBasedRlEnvCfg:
    """springs: on the drawn sole. Without them on MuJoCo's soft floor, which is faster and enough to get up."""
    xml = training_robot(robot, springs)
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
    sole_geoms = SceneEntityCfg("robot", geom_names=(".*_sole", ".*_boat", ".*_shell"))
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
            weight=-1.0,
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
        "rug_grip": EventTermCfg(
            func=dr.geom_friction,
            mode="startup",
            params={"asset_cfg": rugs, "operation": "abs", "ranges": GRIP, "shared_random": True},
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
        "sill_sizes": EventTermCfg(func=lay_sills, mode="startup", params={"asset_cfg": rugs}),
        "rug_places": EventTermCfg(
            func=dr.geom_pos,
            mode="startup",
            params={
                "asset_cfg": rugs,
                "operation": "abs",
                "ranges": {0: (-1.8, 1.8), 1: (-1.8, 1.8)},
            },
        ),
        "strips": EventTermCfg(func=lay_strips, mode="startup", params={"asset_cfg": rugs, "share": STRIPS}),
        "no_rugs": EventTermCfg(
            func=take_rugs_away, mode="startup", params={"asset_cfg": rugs, "share": NO_RUGS}
        ),
        "rugs_there": EventTermCfg(func=bring_them_there, mode="startup", params={"asset_cfg": rugs}),
        "floor_hardness": EventTermCfg(
            func=hard_floor, mode="startup", params={"asset_cfg": sole_geoms, "seconds": FLOOR_HARD}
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
                        mode="body", pattern=(FEET["left"], FEET["right"]), entity="robot"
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
                resampling_time_range=(2.5, 7.0),
                rel_standing_envs=0.25,  # so that it often has to set off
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
    if springs:  # they are stiff, so the simulation takes shorter steps
        cfg.sim.mujoco.timestep, cfg.decimation = 0.002, 10
        actuator.delay_max_lag = 10
        soles_first = {"squeezed": MetricsTermCfg(func=SoftSoles, per_substep=True)}
        cfg.metrics = soles_first | cfg.metrics | {"at_a_wall": MetricsTermCfg(func=Walls), "touched": MetricsTermCfg(func=Hands)}
        cfg.rewards["strained_gears"].params["hard"] = 2.7
        cfg.rewards["squeezed_soles"] = RewardTermCfg(func=squeezed_soles, weight=-2.0, params={"most": 3.6})
        # Otherwise it hardly lifts its feet while turning, because that is the easiest way to spare the gears.
        cfg.rewards["low_feet"] = RewardTermCfg(func=low_feet, weight=-4.0, params={"least": 0.024})
        cfg.rewards["narrow_feet"] = RewardTermCfg(func=narrow_feet, weight=-3.0, params={"least": 0.165, "asset_cfg": soles})
        cfg.rewards["lift_feet"].weight = 2.5
        cfg.rewards["leaning_back"] = RewardTermCfg(func=leaning_back, weight=-4.0, params={"free": 0.04})
        cfg.rewards["stalling"] = RewardTermCfg(func=Stalling, weight=-10.0, params={"enough": 0.95, "seconds": 0.5})
        # Without this it slowly turns while it should walk straight ahead.
        cfg.rewards["follow_turn"].weight, cfg.rewards["follow_turn"].params["std"] = 4.0, 0.2
        cfg.rewards["follow_speed"].weight, cfg.rewards["follow_speed"].params["least"] = 5.0, 0.07
        cfg.rewards["slipping"] = RewardTermCfg(func=slipping, weight=-1.0, params={"asset_cfg": soles})
        cfg.observations["critic"].terms["feet_down"] = ObservationTermCfg(func=feet_down_or_not)
        cfg.events["shove"].func, cfg.events["shove"].interval_range_s = shove, (1.5, 4.5)
        cfg.rewards["fall"].weight, cfg.rewards["wobble"].weight = -400.0, -0.4
        cfg.rewards["tips_over_foot"] = RewardTermCfg(func=tips_over_foot, weight=-4.0, params={"free": 0.2})
        cfg.rewards["swings_too_far"] = RewardTermCfg(func=swings_too_far, weight=-6.0, params={"inside": 0.036})
        # Feet this far apart make it sway more. 0.035 rad to each side are 4 degrees from end to end.
        if WATT_COSTS:
            cfg.rewards["battery"] = RewardTermCfg(func=battery, weight=-WATT_COSTS)
        cfg.rewards["leaning_ahead"] = RewardTermCfg(func=leaning_ahead, weight=-1.5, params={"free": 0.035})
        cfg.rewards["sway"] = RewardTermCfg(func=sway, weight=-3.0, params={"free": 0.035})
        cfg.events["floor_hardness"] = EventTermCfg(
            func=plain_soles,
            mode="startup",
            params={
                "blocks": SceneEntityCfg("robot", geom_names=(".*_sole",)),
                "boats": SceneEntityCfg("robot", geom_names=(".*_boat",)),
                "share": PLAIN,
                "seconds": FLOOR_HARD,
            },
        )
        for name in ("weights", "head_weight"):
            cfg.events[name].params["alpha_range"] = (math.log(1 - WEIGHTS) / 2, math.log(1 + WEIGHTS) / 2)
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
        max_iterations=4000,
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
