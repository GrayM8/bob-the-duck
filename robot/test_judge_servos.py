"""The tools that judge a new walk are needed only now and then. They must still start by then."""

import importlib
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.append(str(HERE.parent / "training"))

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
