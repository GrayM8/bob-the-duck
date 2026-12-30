"""The tools that judge a new walk are needed only now and then. They must still start by then."""

import importlib
import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

HERE = Path(__file__).parent
sys.path.append(str(HERE.parent / "training"))

import judge_blocked
import judge_servos
from sim import GETUP, WALK

HIS_OWN = (str(WALK), str(GETUP), "measured", None)


@pytest.mark.parametrize("name", sorted(path.stem for path in HERE.glob("judge_*.py")))
def test_every_judge_starts(name):
    assert callable(importlib.import_module(name).main)


def test_stands_and_walks_on_without_a_head_servo():
    found = judge_servos.one((HIS_OWN, "head_pitch", "walking", 0))
    assert found["up"] and found["walks on"] and found["well again"] and not found["limp"]


def test_only_stands_without_the_necks_lowest_servo():
    found = judge_servos.one((HIS_OWN, "neck_pitch", "walking", 0))
    assert found["up"] and "walks on" not in found and found["well again"] and not found["limp"]


def test_lets_go_without_a_knee():
    found = judge_servos.one((HIS_OWN, "left_knee", "walking", 0))
    assert found["limp"] and found["well again"]


def test_stands_on_a_soft_sole():
    bob = judge_servos.bob_with(*HIS_OWN[:3], list(judge_servos.SOLES)[-1])
    bob.reset()
    for _ in range(50):
        bob.tick()
    assert bob.doing == "walking" and bob.soles.springs.down.sum() > 20


def test_the_soft_soles_find_the_rugs_and_sills_where_they_lie():
    bob = judge_blocked.bob_with(str(WALK), str(GETUP), "v2.1")
    mujoco.mj_forward(bob.model, bob.data)
    for x in np.arange(judge_blocked.RUGS - 6, judge_blocked.SILLS + 5, 0.013):
        far = mujoco.mj_ray(bob.model, bob.data, np.array([x, 0.5, 1.0]), np.array([0, 0, -1.0]), None, 1, -1, np.zeros(1, np.int32))
        assert judge_blocked.height(x, 0.5) == pytest.approx(1000 * (1 - far), abs=0.01), x
