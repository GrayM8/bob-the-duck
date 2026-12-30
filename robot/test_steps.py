"""Does the robot count its steps right? Compared with the simulator, which knows."""

import mujoco
import numpy as np
import pytest

import senses  # noqa: F401  finds the training folder
from blocked import Blocked
from sim import JOINTS, LIMITS, TICK, Bob
from steps import LEGS, Steps, sole

IDS = [JOINTS.index(joint) for joint in LEGS]


@pytest.fixture(scope="module")
def bob():
    return Bob()


def test_the_leg_is_the_one_in_the_3d_model(bob):
    model, data = bob.model, mujoco.MjData(bob.model)
    shape = next(g for g in range(model.ngeom) if mujoco.mj_id2name(
        model, mujoco.mjtObj.mjOBJ_MESH, model.geom_dataid[g]) == "foot_bottom_tpu")
    assert shape
    rng = np.random.default_rng(0)
    for turn in range(20):
        angles = np.array([rng.uniform(*LIMITS[joint]) for joint in JOINTS]) * (turn > 0)
        data.qpos[:7] = 0, 0, 0, 1, 0, 0, 0
        data.qpos[bob.qpos] = angles
        mujoco.mj_kinematics(model, data)
        for foot, side in zip(bob.feet, (1, -1)):
            ours = sole(angles[IDS][:5] if side > 0 else angles[IDS][5:], side)
            turned = data.xmat[foot].reshape(3, 3)
            seen = (ours - data.xpos[foot]) @ turned  # the same spots on the foot, in every pose
            if turn == 0:
                zero = zero | {side: seen} if side < 0 else {side: seen}
            assert seen == pytest.approx(zero[side], abs=0.0005)


@pytest.mark.parametrize("walk", [(0.25, 0, 0), (0.1, 0, 0), (-0.1, 0, 0), (0, 0.15, 0), (0, -0.1, 0), (0.2, 0, 0.7), (0, 0, 0.8)])
@pytest.mark.parametrize("crooked", [0, 1, -1])
def test_counts_what_it_walks(bob, walk, crooked):
    """Also when a sensor sits a degree crooked, and one horn half a degree. And with nothing in his way, he
    never thinks that there is something."""
    bob.reset()
    steps, rule, counted, real = Steps(), Blocked(), [], []
    bob.drive(*walk)
    for i in range(300):
        bob.tick()
        turning, down, angles, _ = bob.sense()
        down = down + crooked * np.array([0.017, 0.017, 0])
        angles = angles + crooked * 0.008 * (np.arange(len(angles)) == IDS[3])
        going = steps.step(angles[IDS], bob.targets[IDS], down / np.linalg.norm(down), turning)
        rule.limit(bob.command, bob.command, going, bob.heading)
        assert rule.way is None
        if i >= 50:
            c, s = np.cos(bob.heading), np.sin(bob.heading)
            x, y = bob.data.qvel[:2]
            counted.append(going)
            real.append([c * x + s * y, -s * x + c * y])
    counted, real = np.mean(counted, 0), np.mean(real, 0)
    assert counted == pytest.approx(real, abs=0.025 + 0.15 * abs(real[1]))
