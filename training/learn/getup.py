"""Teach our robot to get back on its feet. Needs Linux or WSL with an NVIDIA graphics card.

    uv run getup.py
    uv run getup.py --agent.max-iterations 50  # options go to mjlab
    uv run getup.py --like model_1499.pt       # moves like that older one

It builds on the walking task in walk.py and changes what is different here.
"""

import math
import os
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import mujoco
import numpy as np
import torch
import walk
from mjlab.envs import mdp
from mjlab.envs.mdp import dr
from mjlab.envs.mdp.actions import JointPositionAction, JointPositionActionCfg
from mjlab.managers.curriculum_manager import CurriculumTermCfg
from mjlab.managers.event_manager import EventTermCfg
from mjlab.managers.observation_manager import ObservationGroupCfg, ObservationTermCfg
from mjlab.managers.reward_manager import RewardTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg
from mjlab.managers.termination_manager import TerminationTermCfg
from mjlab.sensor import ContactMatch, ContactSensorCfg
from mjlab.tasks.registry import register_mjlab_task
from mjlab.utils.lab_api.math import quat_from_euler_xyz, quat_mul
from mjlab.utils.noise import UniformNoiseCfg as Noise
from mujoco import rollout
from export import Policy
from walk import LATE, STEPS_PER_ITERATION, CalmRunner, ServoHeat
from walk import bare_robot, feet_down, learner, off_the_end_stops, strained_gears

sys.path.insert(0, str(Path(__file__).parent.parent))
from sim import (
    GETUP_SCALE,
    JOINTS,
    KNEE_AND_ANKLE,
    LIMITS,
    SOLID,
    STAND,
    STAND_HEIGHT,
    TURN_AND_LEAN,
    TURN_AND_SWING,
    Bob,
    keep_head,
    our_robot,
    robot_spec,
)

# Simple boxes that match the shells, fitted to how far those reach in every direction. In mm
# from the base point with the robot standing straight-legged: middle, full size, degrees
# tipped forward. The right leg mirrors the left. The feet keep the boxes they walk on.
BOXES = {
    "trunk": [
        ([-34, 0, 84], [202, 112, 16], -1.5),
        ([-13, 0, 39], [91, 99, 133], 2.5),
        ([-50, 0, 38], [198, 91, 77], 0.7),
        ([-47, 0, 50], [197, 72, 90], -12.8),
    ],
    "head": [
        ([83, 0, 208], [69, 162, 54], 11.2),
        ([12, 0, 211], [202, 137, 30], -8.7),
        ([96, 0, 202], [23, 193, 29], -4.6),
        ([-77, 0, 197], [37, 104, 40], -44.5),
    ],
    "left_thigh": [
        ([-34, 115, -33], [34, 15, 142], -0.7),
        ([-31, 97, -1], [87, 42, 41], 0.9),
        ([-34, 98, -23], [43, 40, 134], 5.8),
    ],
    "left_shin": [
        ([-35, 89, -117], [21, 39, 99], 0.4),
        ([-35, 91, -112], [50, 52, 40], 83.2),
    ],
    "left_foot": [([-35, 95, -163], [40, 56, 49], 0.0)],  # the ankle over the box it walks on
}


def solid_robot(robot: dict, springs=False) -> str:
    """The robot from the walking task, with a trunk, head and legs that can touch things. On springs
    its soles don't touch the floor, see bare_robot() in walk.py."""
    full = robot_spec(robot).compile()
    data = mujoco.MjData(full)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(full, data)
    base = data.body("base").xpos

    spec = bare_robot(robot, springs)
    boxes = dict(BOXES)
    for part, fitted in BOXES.items():
        if part.startswith("left"):
            mirrored = [([x, -y, z], size, tip) for (x, y, z), size, tip in fitted]
            boxes[part.replace("left", "right")] = mirrored
    for part, fitted in boxes.items():
        link = data.body(SOLID[part])
        back = link.xquat * [1, -1, -1, -1]
        for i, (at, size, tip) in enumerate(fitted):
            quat = np.zeros(4)
            half = math.radians(tip) / 2
            mujoco.mju_mulQuat(quat, back, np.array([math.cos(half), 0, math.sin(half), 0]))
            spec.body(link.name).add_geom(
                name=f"{part}_{i}",
                type=mujoco.mjtGeom.mjGEOM_BOX,
                size=np.array(size) / 2000,
                pos=link.xmat.reshape(3, 3).T @ (base + np.array(at) / 1000 - link.xpos),
                quat=quat,
                mass=0,
            )
    for geom in spec.geoms:
        geom.contype = geom.conaffinity = 1
        geom.priority = 1  # so its own grip counts, not the floor's
    spec.compile()
    return spec.to_xml()


# --- What it may do

FREE_HEAD = 600  # iterations


def rein_in(targets: torch.Tensor, angles: torch.Tensor) -> torch.Tensor:
    """keep_head() and rein_in() from sim.py, for all robots at once: rows of JOINTS, in rad."""
    kept = targets.clone()
    neck, nod, tilt = (JOINTS.index(j) for j in ("neck_pitch", "head_pitch", "head_roll"))
    kept[:, nod] = keep_head(kept[:, neck], kept[:, nod], kept[:, tilt])
    for side, sign in (("left", 1), ("right", -1)):
        turn, lean, swing, knee, ankle = (
            JOINTS.index(f"{side}_{joint}")
            for joint in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")
        )
        lean_out, back = -sign * kept[:, lean], -sign * kept[:, swing]
        most = math.radians(TURN_AND_LEAN) - lean_out.clamp(min=0)
        most = most.clamp(0, LIMITS["left_hip_yaw"][1])
        out = (math.radians(TURN_AND_SWING) - back.clamp(min=0)).clamp(min=0).minimum(most)
        kept[:, turn] = sign * (sign * kept[:, turn]).clamp(-most, out)
        bent = kept[:, knee].maximum(angles[:, knee]).clamp(max=LIMITS[f"{side}_knee"][1])
        kept[:, ankle] = kept[:, ankle].minimum(math.radians(KNEE_AND_ANKLE) - bent)
    return kept


class CarefulAction(JointPositionAction):
    """Keeps to the rules for the joints. The one for the head comes in slowly over the first
    FREE_HEAD iterations: it takes away the easiest way up, propped far forward on a tilted
    forehead, and with it from the start hardly any robot found another one."""

    def process_actions(self, actions):
        super().process_actions(actions)
        angles = self._entity.data.joint_pos[:, self._target_ids]
        nod = JOINTS.index("head_pitch")
        wished = self._processed_actions[:, nod]
        kept = rein_in(self._processed_actions, angles)
        free = max(0.0, 1 - self._env.common_step_counter / (FREE_HEAD * STEPS_PER_ITERATION))
        kept[:, nod] += free * (wished - kept[:, nod])
        self._processed_actions = kept


@dataclass(kw_only=True)
class CarefulActionCfg(JointPositionActionCfg):
    def build(self, env):
        return CarefulAction(self, env)


# --- Where it starts

SIDES = ["feet", "back", "belly", "left", "right", "between", "propped"]

# Propped up on its feet and forehead: halfway up, and a pose it can get stuck in.
PROPPED = {
    "left_hip_pitch": 0.2,
    "left_knee": 1.5,
    "left_ankle": -0.6,
    "neck_pitch": -0.3,
    "head_pitch": -0.7,
    "right_hip_pitch": -0.2,
    "right_knee": 1.5,
    "right_ankle": -0.6,
}


def which_side_down(down: np.ndarray, height: np.ndarray) -> np.ndarray:
    """What it lies on, from which way is down as the body sees it: index into SIDES."""
    x, y, z = down.T
    propped = (x > 0.5) & (height > 0.1)
    sides = [propped, z < -0.7, x < -0.7, x > 0.7, y > 0.7, y < -0.7]
    return np.select(sides, [6, 0, 1, 2, 3, 4], default=5)


def drop(xml: str, count: int, seed=0) -> np.ndarray:
    """Lets the robot fall in all sorts of poses and returns how it comes to rest, as qpos."""
    spec = mujoco.MjSpec.from_string(xml)
    spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0, 0, 1])
    spec.option.timestep = 0.005
    model, limp_model = spec.compile(), spec.compile()
    limp_model.actuator_gainprm[:] = limp_model.actuator_biasprm[:] = 0  # only brakes
    rng = np.random.default_rng(seed)
    joints = [model.joint(j).qposadr[0] for j in JOINTS]
    servos = [model.actuator(j).id for j in JOINTS]
    low, high = np.array([LIMITS[j] for j in JOINTS]).T
    stand = np.array([STAND.get(j, 0.0) for j in JOINTS])
    prop = np.array([PROPPED.get(j, 0.0) for j in JOINTS])

    # A quarter fall any way they like, a quarter land on their feet, and a quarter on their feet
    # and forehead, more or less. The last quarter get shoved over while standing and let go, as
    # Bob does in sim.py.
    feet, forehead, limp = (np.arange(count) % 4 == i for i in range(3))
    qpos = np.tile(model.qpos0, (count, 1))
    qpos[:, 2] = np.where(feet | forehead, 0.2, 0.35)
    qpos[:, 3:7] = rng.normal(size=(count, 4))
    wobble = rng.normal(size=(count, 4)) * [0, 0.12, 0.12, 0]
    qpos[feet, 3:7] = [1, 0, 0, 0] + wobble[feet]
    qpos[forehead, 3:7] = [0.8, 0, 0.6, 0] + wobble[forehead]
    qpos[:, 3:7] /= np.linalg.norm(qpos[:, 3:7], axis=1, keepdims=True)
    how_far = np.where(feet, 0.8, np.where(forehead, 0.6, 1.0)) * rng.uniform(0, 1, count)
    how_far = np.where(feet | forehead, how_far, 1.0)[:, None]
    pose = np.where(forehead[:, None], prop, stand)
    targets = pose + how_far * (rng.uniform(low, high, (count, len(JOINTS))) - pose)
    qpos[:, joints] = pose
    qpos[limp, 2] = STAND_HEIGHT + 0.01
    qpos[limp, 3:7] = [1, 0, 0, 0]
    qpos[np.ix_(limp, joints)] = np.clip(stand + rng.normal(0, 0.2, (limp.sum(), len(JOINTS))), low, high)
    qvel = np.zeros((count, model.nv))
    way, hard = rng.uniform(0, 2 * np.pi, count), rng.uniform(0.5, 1.8, count)
    ahead, left = np.cos(way), np.sin(way)
    push = np.stack([ahead, left, 0 * way, -3 * left, 3 * ahead, 0 * way], axis=1) * hard[:, None]
    qvel[limp, :6] = push[limp]

    size = mujoco.mj_stateSize(model, mujoco.mjtState.mjSTATE_FULLPHYSICS)
    start = np.zeros((count, size))
    start[:, 1 : 1 + model.nq] = qpos
    start[:, 1 + model.nq : 1 + model.nq + model.nv] = qvel
    models = [limp_model if falls else model for falls in limp]
    ctrl = np.zeros((count, 1, model.nu))
    ctrl[:, 0, servos] = targets
    threads = [mujoco.MjData(model) for _ in range(8)]
    for _ in range(10):  # 2.5 s, in pieces to save memory
        states, _ = rollout.rollout(models, threads, start, np.repeat(ctrl, 50, axis=1))
        start = states[:, -1]
    _, qpos, qvel = np.split(start, [1, 1 + model.nq], axis=1)
    return qpos[np.abs(qvel[:, : model.nv]).max(axis=1) < 0.3]


class Fallen:
    """Starts each try from one of the poses above, equally often on every side."""

    def __init__(self, cfg, env):
        poses = drop(cfg.params["xml"], cfg.params["count"])
        turn = np.zeros((len(poses), 9))
        for pose, matrix in zip(poses, turn, strict=True):
            mujoco.mju_quat2Mat(matrix, pose[3:7])
        side = which_side_down(-turn[:, 6:], poses[:, 2])
        counts = np.bincount(side, minlength=len(SIDES))
        print("Starting poses:", dict(zip(SIDES, counts, strict=True)))
        self.poses = torch.tensor(poses, device=env.device, dtype=torch.float32)
        self.side = torch.tensor(side, device=env.device)
        self.chance = torch.tensor(1 / counts[side], device=env.device, dtype=torch.float32)
        self.robot = env.scene["robot"]
        self.started = torch.zeros(env.num_envs, dtype=torch.long, device=env.device)

    def __call__(self, env, env_ids, xml, count):
        if env_ids is None:
            env_ids = torch.arange(env.num_envs, device=env.device)
        pick = torch.multinomial(self.chance, len(env_ids), replacement=True)
        self.started[env_ids] = self.side[pick]
        pose = self.poses[pick]
        root = torch.zeros(len(env_ids), 13, device=env.device)
        root[:, :3] = env.scene.env_origins[env_ids]
        root[:, 2] += pose[:, 2] + 0.002
        yaw = torch.rand(len(env_ids), device=env.device) * 2 * math.pi
        zero = torch.zeros_like(yaw)
        root[:, 3:7] = quat_mul(quat_from_euler_xyz(zero, zero, yaw), pose[:, 3:7])
        self.robot.write_root_state_to_sim(root, env_ids=env_ids)
        joints = pose[:, 7:]
        self.robot.write_joint_state_to_sim(joints, torch.zeros_like(joints), env_ids=env_ids)


# --- Rewards


def up(env):
    """1 when level, 0 on its side, -1 upside down."""
    return -env.scene["robot"].data.projected_gravity_b[:, 2]


def raised(env):
    """How far the body has come up from lying on the floor to standing, 0 to 1."""
    height = env.scene["robot"].data.root_link_pos_w[:, 2]
    return ((height - 0.05) / (STAND_HEIGHT - 0.05)).clamp(0, 1)


def off_stand(env):
    """How far the joints are from the walk's stance, rad, root mean square."""
    data = env.scene["robot"].data
    return (data.joint_pos - data.default_joint_pos).square().mean(dim=1).sqrt()


def level(env):
    return 0.5 + 0.5 * up(env)


def tall(env):
    return raised(env) * up(env).clamp(min=0)


def feet_under(env, asset_cfg):
    """Soles flat on the floor, whatever the body is doing."""
    data = env.scene["robot"].data
    w, x, y, z = data.site_quat_w[:, asset_cfg.site_ids].unbind(-1)
    flat = 0.5 + (y * z + w * x)  # the foot's own y axis points up
    height = data.site_pos_w[:, asset_cfg.site_ids, 2]
    return (flat * torch.exp(-(height / 0.04).square())).mean(dim=1)


def balanced(env, asset_cfg):
    """The body's weight over the feet, sideways and front to back, with the feet down."""
    data = env.scene["robot"].data
    weight = data.data.subtree_com[:, data.indexing.root_body_id, :2]
    middle = data.site_pos_w[:, asset_cfg.site_ids, :2].mean(dim=1)
    off = (weight - middle).square().sum(dim=1)
    return feet_under(env, asset_cfg) * torch.exp(-off / 0.06**2)


def only_feet_touch(env):
    """Nothing but the feet on the floor."""
    shells = env.scene["armor"].data.found.sum(dim=1) > 0
    feet = feet_down(env).any(1)
    return (feet & ~shells).float() * level(env)


def stance(env, std):
    return tall(env).square() * torch.exp(-(off_stand(env) / std).square())


def standing(env):
    """Upright, at the right height and in the walk's stance."""
    height = env.scene["robot"].data.root_link_pos_w[:, 2]
    return (up(env) > 0.98) & ((height - STAND_HEIGHT).abs() < 0.015) & (off_stand(env) < 0.12)


def still(env):
    """Not moving, once it stands."""
    data = env.scene["robot"].data
    turning = data.root_link_ang_vel_b.square().sum(dim=1)
    joints = data.joint_vel.square().mean(dim=1)
    return stance(env, 0.12) * torch.exp(-turning / 1.0**2 - joints / 1.0**2)


def joint_speed(env, asset_cfg):
    return env.scene["robot"].data.joint_vel[:, asset_cfg.joint_ids].square().sum(dim=1)


def tumbling(env):
    return env.scene["robot"].data.root_link_ang_vel_b.square().sum(dim=1)


def slam(env, gentle):
    """How hard any part hits the floor, in multiples of a force that is fine."""
    force = env.scene["floor"].data.force_history.norm(dim=-1).amax(dim=-1)
    # The sensor doesn't feel the springs under the soles.
    feet, env.soles.hardest = env.soles.hardest * ~env.plain, torch.zeros_like(env.soles.hardest)
    return (force / gentle - 1).clamp(0, 4).sum(dim=1) + (feet / gentle - 1).clamp(0, 4)


class LikeBefore:
    """How far it moves from what an older get-up would do right now, so that a new one still looks the same."""

    def __init__(self, cfg, env):
        self.old = Policy(torch.load(cfg.params["saved"], map_location=env.device, weights_only=False)["actor_state_dict"])

    def __call__(self, env, saved):
        with torch.no_grad():  # what the policy saw when it chose this action
            before = self.old(env.obs_buf["actor"])
        return (env.action_manager.action - before).square().mean(dim=1).clamp(max=4)


def touching(env):
    """Which parts lie or stand on the floor."""
    found = env.scene["floor"].data.found > 0
    feet = [i for i, name in enumerate(env.scene["floor"].primary_names) if "foot" in name]
    found[:, feet] |= feet_down(env)
    return found.float().flatten(1)


def self_touch(env):
    return (env.scene["self_touch"].data.found > 0).float().sum(dim=1)


class HowMany:
    """Logs how many are standing at the end of a try, by how they started."""

    def __init__(self, cfg, env):
        self.last = {}

    def __call__(self, env, env_ids):
        started = env.event_manager.get_term_cfg("place").func.started[env_ids]
        done = standing(env)[env_ids].float()
        for i, side in enumerate(SIDES):
            if (started == i).any():
                self.last[side] = done[started == i].mean()
        return self.last


class GetupRunner(CalmRunner):
    POLISH = 1600


# --- The whole task


# What costs points: how much at first and in the end.
GENTLER = {
    "servo_heat": (-0.015, -0.12),
    "jerky": (-0.01, -0.05),
    "buzzing": (0.0, -0.02),
    "joint_speed": (-0.001, -0.02),
    "tumbling": (-0.005, -0.15),
    "slam": (-0.05, -3.0),
    "strained_gears": (-0.02, -0.5),
    "self_touch": (-0.1, -0.5),
}


def task(robot: dict, play=False, like=None):
    """like: a saved state of an older get-up, if the new one has to look the same."""
    cfg = walk.task(robot, play)
    xml, on_springs = solid_robot(robot), solid_robot(robot, springs=True)
    cfg.scene.entities["robot"].spec_fn = lambda: mujoco.MjSpec.from_string(on_springs)

    servos = SceneEntityCfg("robot", joint_names=tuple(JOINTS), preserve_order=True)
    soles = SceneEntityCfg(
        "robot", site_names=("left_sole", "right_sole"), preserve_order=True
    )
    shells = SceneEntityCfg("robot", geom_names=(".*",))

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
        "angles": ObservationTermCfg(
            func=mdp.joint_pos_rel,
            params={"asset_cfg": servos, "biased": True},
            noise=Noise(n_min=-0.015, n_max=0.015),
            **LATE,
        ),
        "speeds": ObservationTermCfg(
            func=mdp.joint_vel_rel,
            params={"asset_cfg": servos},
            noise=Noise(n_min=-0.6, n_max=0.6),
            **LATE,
        ),
        "last_action": ObservationTermCfg(func=mdp.last_action),
    }
    # The critic only exists during training, so it may see what the robot can't, at once.
    prompt = {name: replace(term, delay_max_lag=0) for name, term in seen.items()}
    unseen = {
        "true_speed": ObservationTermCfg(func=mdp.base_lin_vel),
        "raised": ObservationTermCfg(func=lambda env: raised(env).unsqueeze(1)),
        "true_angles": ObservationTermCfg(
            func=mdp.joint_pos_rel, params={"asset_cfg": servos}
        ),
        "touching": ObservationTermCfg(
            func=touching
        ),
        "time": ObservationTermCfg(
            func=lambda env: (env.episode_length_buf / env.max_episode_length).unsqueeze(1)
        ),
    }
    cfg.observations = {
        "actor": ObservationGroupCfg(terms=seen, enable_corruption=not play, history_length=4),
        "critic": ObservationGroupCfg(terms={**prompt, **unseen}, enable_corruption=False),
    }
    cfg.actions = {
        "joint_pos": CarefulActionCfg(
            entity_name="robot",
            actuator_names=tuple(JOINTS),
            scale=GETUP_SCALE,
            use_default_offset=True,
            clip=off_the_end_stops(JOINTS),
        )
    }
    cfg.commands = {}
    cfg.metrics.pop("at_a_wall")

    parts = tuple(f"^{SOLID[part]}$" for part in SOLID)
    feet = tuple(f"^{SOLID[part]}$" for part in SOLID if "foot" in part)
    armor = tuple(f"^{SOLID[part]}$" for part in SOLID if "foot" not in part)
    cfg.scene.sensors = (
        ContactSensorCfg(
            name="floor",
            primary=ContactMatch(mode="body", pattern=parts, entity="robot"),
            secondary=ContactMatch(mode="body", pattern="terrain"),
            fields=("found", "force"),
            reduce="netforce",
            history_length=cfg.decimation,
        ),
        ContactSensorCfg(
            name="armor",
            primary=ContactMatch(mode="body", pattern=armor, entity="robot"),
            secondary=ContactMatch(mode="body", pattern="terrain"),
            fields=("found",),
        ),
        ContactSensorCfg(
            name="feet",
            primary=ContactMatch(mode="body", pattern=feet, entity="robot"),
            secondary=ContactMatch(mode="body", pattern="terrain"),
            fields=("found", "force"),
            reduce="netforce",
        ),
        ContactSensorCfg(
            name="self_touch",
            primary=ContactMatch(mode="subtree", pattern="base", entity="robot"),
            secondary=ContactMatch(mode="subtree", pattern="base", entity="robot"),
            fields=("found",),
        ),
    )

    cfg.rewards = {
        "level": RewardTermCfg(func=level, weight=1.0),
        "tall": RewardTermCfg(func=tall, weight=2.0),
        "feet_under": RewardTermCfg(func=feet_under, weight=0.5, params={"asset_cfg": soles}),
        "balanced": RewardTermCfg(func=balanced, weight=1.5, params={"asset_cfg": soles}),
        "only_feet_touch": RewardTermCfg(func=only_feet_touch, weight=1.5),
        "stance": RewardTermCfg(func=stance, weight=2.0, params={"std": 0.4}),
        "still": RewardTermCfg(func=still, weight=4.0),
        "servo_heat": RewardTermCfg(
            func=ServoHeat, weight=-0.015, params={"joints": JOINTS}
        ),
        "jerky": RewardTermCfg(func=mdp.action_rate_l2, weight=-0.01),
        "buzzing": RewardTermCfg(func=mdp.action_acc_l2, weight=0.0),
        "joint_speed": RewardTermCfg(
            func=joint_speed, weight=-0.001, params={"asset_cfg": servos}
        ),
        "tumbling": RewardTermCfg(func=tumbling, weight=-0.005),
        "slam": RewardTermCfg(func=slam, weight=-0.05, params={"gentle": 40.0}),
        "strained_gears": RewardTermCfg(func=strained_gears, weight=-0.02, params={"fine": 2.5}),
        "self_touch": RewardTermCfg(func=self_touch, weight=-0.1),
    }

    if like:
        cfg.rewards["like_before"] = RewardTermCfg(func=LikeBefore, weight=-2.0, params={"saved": like})

    # The rest of what varies between robots is the same as for the walk. No rugs: the poses it
    # starts from come from robots that fell on a flat floor.
    cfg.scene.spec_fn = None
    for name in ("pose", "rug_sizes", "sill_sizes", "rug_places", "strips", "no_rugs"):
        cfg.events.pop(name)
    if not play:
        cfg.events["shove"].interval_range_s = (3.0, 6.0)
    cfg.events["place"] = EventTermCfg(
        func=Fallen, mode="reset", params={"xml": xml, "count": 64 if play else 12000}
    )
    cfg.events["floor_grip"] = EventTermCfg(
        func=dr.geom_friction,
        mode="startup",
        params={
            "asset_cfg": shells,
            "operation": "abs",
            "ranges": (0.35, 1.1),
            "shared_random": True,
        },
    )

    cfg.terminations = {
        "time_out": TerminationTermCfg(func=mdp.time_out, time_out=True),
        "broken": TerminationTermCfg(func=mdp.nan_detection),
    }
    # Learn to get up first, then to do it gently.
    cfg.curriculum = {
        name: CurriculumTermCfg(
            func=mdp.reward_curriculum,
            params={
                "reward_name": name,
                "stages": [
                    {
                        "step": step * STEPS_PER_ITERATION,
                        "weight": first + part * (last - first),
                    }
                    for step, part in ((0, 0), (400, 0.2), (800, 0.4), (1200, 0.7), (1600, 1))
                ],
            },
        )
        for name, (first, last) in GENTLER.items()
    }
    cfg.curriculum["standing"] = CurriculumTermCfg(func=HowMany)
    cfg.scene.num_envs = 4096
    cfg.sim.njmax = 300
    cfg.sim.nconmax = 60
    cfg.episode_length_s = 1e9 if play else 6.0
    if play:
        cfg.curriculum = {}
    return cfg


if __name__ == "__main__":
    from mjlab.scripts import train

    os.environ["WANDB_MODE"] = "disabled"
    name = "getup"
    robot = our_robot()
    robot["servo"]["force_limit"] *= Bob.GETUP_FORCE
    settings = learner(name)
    settings.max_iterations = 2300
    settings.algorithm.entropy_coef = 0.01  # keeps it trying things a little longer
    like = sys.argv.pop(sys.argv.index("--like") + 1) if "--like" in sys.argv else None
    sys.argv = [word for word in sys.argv if word != "--like"]
    register_mjlab_task(
        task_id=name,
        env_cfg=task(robot, like=like),
        play_env_cfg=task(robot, play=True),
        rl_cfg=settings,
        runner_cls=GetupRunner,
    )
    sys.argv = [sys.argv[0], name, *sys.argv[1:]]
    train.main()
