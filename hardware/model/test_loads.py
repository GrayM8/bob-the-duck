"""Are the loads in loads.json complete, balanced and the same for both legs?"""
import numpy as np
import pytest
import loads
from frame_parts import ALL, NEW
from judge_frame import PARTS, WORDS
from loads import REST, On


def test_loads_balance():
    """Splitting a joint's load between its two ends loses nothing, the drive horn takes the twist, and a ball bearing no push along the axis."""
    w = np.array([50, -80, 120, 9000, -4000, 2500.])
    for joint in loads.JOINT_ENDS:
        r = loads.split(w, joint); assert r["drive"] + r["second"] == pytest.approx(w); p, q = map(np.array, loads.JOINT_ENDS[joint]); a = (q - p) / np.linalg.norm(q - p)
        assert (r["second"][3:] - np.cross(q, r["second"][:3])) == pytest.approx(np.zeros(3), abs=1e-6)
        assert r["second"][:3] @ a == pytest.approx(0 if joint in loads.BEARING else w[:3] @ a / 2, abs=1e-6)


def test_every_part_has_loads():
    for name, part in ALL.items():
        assert set(part.holds) == set(part.loads), name
        for case in loads.CASES:
            rows = loads.on_part(part.loads, case); assert rows and set(rows[0]) == {k for k, v in part.loads.items() if v != REST}, (name, case)


def test_left_and_right_mirror():
    left, right = loads.on_part({"horn": On("left_knee", "child", "both")}, "fall"), loads.on_part({"horn": On("right_knee", "child", "both")}, "fall")
    assert left[0]["horn"] == pytest.approx(loads.mirror(right[0]["horn"]))


def test_steps_carry_the_robots_weight():
    """2.4 kg: no hard step may put less than that on a knee, or absurdly more."""
    assert 24 < max(np.linalg.norm(r["left_knee"][:3]) for r in loads.sections("left_shin", "steps")) < 400


def test_the_one_command_judges_every_part_of_ours():
    assert set(PARTS) == set(NEW)
    assert set(WORDS) == set(loads.CASES)
