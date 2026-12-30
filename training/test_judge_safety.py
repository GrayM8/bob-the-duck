"""judge_safety.py only helps if it judges by the limits the robot really uses."""

import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

import judge_safety
from falling import SOON, TOO_FAR, Falling
from judge import Setup
from sim import GETUP, JOINTS, WALK

SETUP = Setup(str(WALK), str(GETUP), servo="measured", volts=11.1)


def test_gives_up_when_the_robot_does():
    rng = np.random.default_rng(0)
    for _ in range(50):
        leans = np.clip(np.cumsum(rng.uniform(-0.02, 0.09, 40)), 0.01, 1.4)
        faster = rng.uniform(-1, 5, 40)
        falling, first = Falling(), None
        for tick, (lean, speed) in enumerate(zip(leans, faster, strict=True)):
            down = [math.sin(lean), 0.0, -math.cos(lean)]  # he leans forward, and that grows with a turn about y
            if falling.step(down, [0.0, speed, 0.0]) and first is None:
                first = tick
        felt = np.stack([leans, faster], 1)
        assert judge_safety.notices(felt) == (judge_safety.NEVER if first is None else first)
    assert judge_safety.notices(np.array([[TOO_FAR - SOON, 1.01]] * 3)) == 1


def test_a_servo_without_power():
    """He stays up without the turn of a hip, falls without a knee, and is whole again for the next try."""
    fine = judge_safety.loses_power((SETUP, ["left_hip_yaw"], None, 0))
    falls = judge_safety.loses_power((SETUP, ["left_knee", "left_ankle"], None, 0))
    assert fine["lies"] is None and falls["lies"] is not None
    again = judge_safety.loses_power((SETUP, ["left_hip_yaw"], None, 0))
    assert again == fine


def test_letting_go_is_only_switched_off_for_one_try():
    bob = judge_safety.robot_for(SETUP)
    usual = bob.LET_GO, bob.ROOM
    assert judge_safety.keeps_walking((SETUP, False, False, 0.0, 0.2, 0))
    assert not judge_safety.keeps_walking((SETUP, True, True, 0.0, 2.5, 0))
    assert judge_safety.fall_down((SETUP, False, False, 0))
    assert (bob.LET_GO, bob.ROOM) == usual


@pytest.mark.parametrize("name", judge_safety.CHECKS)
def test_every_check_knows_what_is_in_use(name, monkeypatch, capsys):
    """Without simulating anything: the limit the robot uses is among those compared, and gets a mark."""
    pretend = {
        judge_safety.lean_over: (np.array([[0.1, 0.0], [0.9, 4.0], [1.0, 4.0], [1.1, 4.0]]), True),
        judge_safety.fall_down: [9, 2], judge_safety.keeps_walking: True, judge_safety.gets_up: (True, 3.0),
        judge_safety.loses_power: {"lies": 1.0, "hits": [3, 1]}, judge_safety.shaken: 0.2, judge_safety.survives: (True, 0.0),
        judge_safety.walk: {"forward": 0.25, "sideways": 0.15, "hits": 40},
    }

    class Pool(ThreadPoolExecutor):
        def map(self, job, tasks, chunksize=1):
            return [pretend[job] for _ in tasks]

    rows = judge_safety.CHECKS[name](SETUP, 0.1, Pool())
    assert any(row.get("in use") for row in rows)
    judge_safety.show(rows)
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(rows) + 1 and any(line[0] in ">!" for line in lines[1:])


def test_all_joints_are_there():
    assert len(judge_safety.GEARS) == 10 and max(judge_safety.GEARS) < len(JOINTS)
