"""Does the training's servo do the same as the simulator's? Run from this folder, needs no
graphics card: uv run --with pytest pytest"""

import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest
import torch
from mjlab.entity import EntityArticulationInfoCfg, EntityCfg
from mjlab.scene import Scene, SceneCfg
from mjlab.sim import MujocoCfg, Simulation, SimulationCfg
from servo_actuator import ServoActuatorCfg
from walk import training_robot

sys.path.insert(0, str(Path(__file__).parent.parent))
from servo import Servos
from sim import JOINTS, STAND, next_robot

STEP = 0.005


@pytest.fixture(scope="module")
def robot():
    robot = next_robot()
    robot["servo"]["model"] = "measured"
    return robot


def targets(tick: int, stand: np.ndarray) -> np.ndarray:
    """Slow and fast moves of every joint, and steps."""
    t = tick * 0.02
    waves = 0.15 * np.sin(2 * np.pi * (0.5 + 0.1 * np.arange(len(JOINTS))) * t)
    return stand + waves + 0.1 * (tick // 25 % 2)


def test_same_as_the_simulator(robot):
    xml = training_robot(robot)
    same = {"wires": (0.2, 0.2), "stiffness": (1, 1), "friction": (1, 1), "joint_friction": (1, 1)}
    volts = [9.9, 12.6]

    def hung_up():
        spec = mujoco.MjSpec.from_string(xml)
        for joint in list(spec.joints):
            if joint.type == mujoco.mjtJoint.mjJNT_FREE:
                spec.delete(joint)
        return spec

    actuator = ServoActuatorCfg(target_names_expr=(".*",), robot=robot, **same)
    entity = EntityCfg(
        spec_fn=hung_up, articulation=EntityArticulationInfoCfg(actuators=(actuator,))
    )
    scene = Scene(SceneCfg(num_envs=2, entities={"robot": entity}), device="cpu")
    model = scene.compile()
    settings = SimulationCfg(mujoco=MujocoCfg(timestep=STEP, iterations=20, ls_iterations=30))
    settings.mujoco.apply(model)
    sim = Simulation(num_envs=2, cfg=settings, model=model, device="cpu")
    sim.expand_model_fields(("dof_frictionloss",))
    scene.initialize(sim.mj_model, sim.model, sim.data)
    trained = scene["robot"]
    trained.actuators[0].battery[:] = torch.tensor(volts)[:, None]
    ids = trained.find_joints(JOINTS, preserve_order=True)[0]
    stand = np.array([STAND.get(joint, 0.0) for joint in JOINTS])

    plain = [mujoco.MjModel.from_xml_string(hung_up().to_xml()) for _ in volts]
    ours = []
    for one, charge in zip(plain, volts, strict=True):
        one.opt.timestep = STEP
        one.opt.integrator, one.opt.cone = model.opt.integrator, model.opt.cone
        ours.append(Servos(one, mujoco.MjData(one), robot | {"servo": robot["servo"] | {"volts": charge}}))
        ours[-1].servo = ours[-1].servo.__class__(delay=0.0)
    where = [plain[0].joint(joint).qposadr[0] for joint in JOINTS]
    motors = [plain[0].actuator(joint).id for joint in JOINTS]

    off = []
    for tick in range(200):
        want = targets(tick, stand)
        trained.set_joint_position_target(
            torch.tensor(want, dtype=torch.float32).repeat(2, 1), joint_ids=torch.tensor(ids)
        )
        for _ in range(4):
            scene.write_data_to_sim()
            sim.step()
            for servos in ours:
                servos.data.ctrl[motors] = want
                servos.step()
        for i, servos in enumerate(ours):
            off.append(trained.data.joint_pos[i, ids].numpy() - servos.data.qpos[where])
    assert np.degrees(np.abs(off).mean()) < 0.05
    assert np.degrees(np.abs(off).max()) < 0.5
    weak, strong = (servos.data.qpos[where] for servos in ours)
    assert np.degrees(np.abs(weak - strong).max()) > 0.1  # the battery matters
