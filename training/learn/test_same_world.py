"""Does the training's robot stand on the same feet and the same floor as the simulator's? Run from this folder, needs
no graphics card: uv run --with pytest pytest

While he walks, over edges too, only the parts of his feet touch anything."""

import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest
import torch
import walk
from mjlab.envs import ManagerBasedRlEnv
from servo_actuator import tensor

sys.path.insert(0, str(Path(__file__).parent.parent))
from sim import SIM_DT, Bob, build_model, our_robot

ROBOTS = 24
SILL = 0.010  # m high
OFF = 1.0  # m to the side of a sill's middle


def far(points: np.ndarray, ways: np.ndarray) -> np.ndarray:
    """mm from the foot's origin to the outermost point each way."""
    return 1000 * (points @ ways.T).max(0)


def parts_of_foot(model, foot: str) -> dict[str, np.ndarray]:
    """The corners of everything on a foot that can touch something, in the foot's own axes."""
    data = mujoco.MjData(model)
    mujoco.mj_kinematics(model, data)
    foot, found = model.body(foot).id, {}
    for g in range(model.ngeom):
        if model.body_weldid[model.geom_bodyid[g]] != model.body_weldid[foot] or not model.geom_conaffinity[g]:
            continue
        if model.geom_type[g] == mujoco.mjtGeom.mjGEOM_BOX:
            name = model.geom(g).name
            points = model.geom_size[g] * [[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        else:
            mesh = model.mesh(model.geom_dataid[g])
            name, first = model.geom(g).name or mesh.name, mesh.vertadr[0]
            points = model.mesh_vert[first : first + mesh.vertnum[0]]
        world = points @ data.geom_xmat[g].reshape(3, 3).T + data.geom_xpos[g]
        found[name] = (world - data.xpos[foot]) @ data.xmat[foot].reshape(3, 3)
    return found


@pytest.mark.parametrize("side", ["left", "right"])
def test_the_same_foot(side):
    real, bare = build_model(our_robot()), mujoco.MjModel.from_xml_string(walk.training_robot(our_robot()))
    # Always the left foot: MuJoCo 3.11, which the training still has, builds the drawn right one 6 mm too far back. The
    # judged robot runs on a newer one, and there both feet are the same.
    drawn, trained = parts_of_foot(real, walk.FEET["left"]), parts_of_foot(bare, walk.FEET[side])
    sole = drawn.pop("foot_bottom_tpu")
    shell = np.concatenate([points for name, points in drawn.items() if "arm" not in name])
    around, down = np.meshgrid(np.radians(np.arange(0, 360, 15)), np.radians(np.arange(5, 91, 5)))
    ways = np.stack([np.cos(around) * np.cos(down), -np.sin(down), np.sin(around) * np.cos(down)], -1).reshape(-1, 3)
    off = far(sole, ways) - far(trained[f"{side}_boat"], ways)
    assert np.abs(off).max() < 1.0, off
    low = ways[:, 1] < -0.5  # only what looks down can touch the floor
    off = far(shell, ways[low]) - far(trained[f"{side}_shell"], ways[low])
    assert np.abs(off).max() < 2.0, off


def with_measured_servos() -> dict:
    robot = our_robot()
    robot["servo"]["model"] = "measured"
    return robot


@pytest.fixture(scope="module")
def env():
    walk.PLAIN = 0.5
    cfg = walk.task(with_measured_servos())
    cfg.scene.num_envs = ROBOTS
    cfg.terminations = {}
    env = ManagerBasedRlEnv(cfg, device="cpu")
    env.reset()
    return env


def rugs_of(env) -> list[int]:
    model = env.sim.mj_model
    return [geom for geom in range(model.ngeom) if "rug_" in model.geom(geom).name]


def test_contacts_are_looked_for_all_over_a_shape(env):
    """MuJoCo Warp looks for them within geom_rbound and geom_aabb. Whoever changes geom_size must change both. And
    it works out only once where a shape that never moves stands: whoever changes geom_pos must change geom_xpos."""
    model, rugs = env.sim.model, rugs_of(env)
    assert torch.allclose(tensor(env.sim.data.geom_xpos)[:, rugs], tensor(model.geom_pos)[:, rugs], atol=1e-5)
    size, ball, box = (tensor(field) for field in (model.geom_size, model.geom_rbound, model.geom_aabb))
    boxes = np.flatnonzero(env.sim.mj_model.geom_type == mujoco.mjtGeom.mjGEOM_BOX)
    assert torch.allclose(ball[:, boxes], size[:, boxes].norm(dim=-1), atol=1e-5)
    assert torch.allclose(box[:, boxes, 1], size[:, boxes], atol=1e-5)


def test_the_simulators_floor_is_one_of_the_trainings(env):
    real = build_model(our_robot()).geom("floor")
    assert walk.GRIP[0] < real.friction[0] < walk.GRIP[1]
    assert walk.FLOOR_HARD[0] <= real.solref[0] <= walk.FLOOR_HARD[1]


def test_stands_on_a_sill_as_in_the_simulator(env):
    """One foot on a sill, far from its middle: after 0.1 s both robots must be at the same height, and not one of them
    10 mm lower."""

    def lay_sill(spec):
        spec.worldbody.add_geom(
            type=mujoco.mjtGeom.mjGEOM_BOX, size=[1.8, 0.1, SILL / 2], pos=[0, 0.1, SILL / 2], contype=1, conaffinity=0
        )

    robot = with_measured_servos()
    bob = Bob(build_model(robot, lay_sill), robot=robot)
    bob.data.qpos[:3] = OFF, 0, bob.data.qpos[2] + SILL
    start = bob.data.qpos.copy()
    for _ in range(50):
        bob.step()

    model, data = env.sim.mj_model, env.sim.data
    rugs = rugs_of(env)
    place, size = torch.zeros(ROBOTS, len(rugs), 3), torch.full((ROBOTS, len(rugs), 3), 0.01)
    place[..., 2] = -0.1
    place[:, 0], size[:, 0] = torch.tensor([0, 0.1, 0.0]), torch.tensor([1.8, 0.1, SILL])
    tensor(env.sim.model.geom_pos)[:, rugs] = place
    tensor(data.geom_xpos)[:, rugs] = place
    walk.resize(env, rugs, size)
    joints = [model.joint(f"robot/{bob.model.joint(i).name}") for i in range(1, bob.model.njnt)]
    tensor(data.qpos)[:, :7] = torch.tensor(start[:7], dtype=torch.float32)
    tensor(data.qpos)[:, [joint.qposadr[0] for joint in joints]] = torch.tensor(start[7:], dtype=torch.float32)
    tensor(data.qvel)[:] = 0
    robot = env.scene["robot"]
    ids = robot.find_joints(walk.JOINTS, preserve_order=True)[0]
    goals = torch.tensor(bob.targets, dtype=torch.float32)
    for _ in range(round(50 * SIM_DT / env.physics_dt)):
        robot.set_joint_position_target(goals.expand(ROBOTS, -1), joint_ids=ids)
        env.scene.write_data_to_sim()
        env.sim.step()
        env.scene.update(dt=env.physics_dt)
    high = 1000 * tensor(data.qpos)[env.plain, 2]
    assert env.plain.any() and (high - 1000 * bob.data.qpos[2]).abs().max() < 3, (high, 1000 * bob.data.qpos[2])
