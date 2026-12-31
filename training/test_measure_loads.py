"""Does the recorder give the head its real springs, and does it know when the loads still hold?"""

import copy
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import head_springs
import measure_loads


def test_the_head_gives_as_the_solved_one():
    springs = head_springs.Springs()
    corner = springs.at[0]
    alone = springs.stiffness(np.array(["hood"]), corner[None], np.array([3.0]))[0]
    assert alone == pytest.approx(1 / (springs.gives[0, 0] + 1 / head_springs.SKIN))
    # three points on one corner share its spring, and it is the same on the right
    three = springs.stiffness(np.array(["hood"] * 3), (corner + [[0, 0, 0], [1, 0, 0], [0, 1, 0]]) * [1, -1, 1], np.full(3, 3.0))
    assert three.sum() == pytest.approx(alone)
    # two corners at once: both hang on the same frame, so together they push less than the sum of each alone
    both = springs.stiffness(springs.part[[0, 3]], springs.at[[0, 3]], np.full(2, 3.0))
    single = [springs.stiffness(springs.part[[i]], springs.at[[i]], np.array([3.0]))[0] for i in (0, 3)]
    assert (both >= 0).all() and both.sum() < sum(single)


def test_a_rug_is_softer_until_it_is_flat():
    hard, rug = head_springs.Springs(), head_springs.Springs(rug=(0.05, 5.0))
    push = lambda s, deep: deep * s.stiffness(np.array(["hood"]), s.at[:1], np.array([deep]))[0]
    assert push(rug, 5) < 0.5 * push(hard, 5)
    assert push(rug, 40) == pytest.approx(push(hard, 35))


def test_loads_hold_for_small_changes_only():
    body = dict(sections=dict(trunk=[971.0, -50.0, 0.0, 45.0]), parts=dict(tail=[[-150.0, -60.0, 6.0, -62.0, 60.0, 110.0]]))
    new = copy.deepcopy(body)
    new["sections"]["trunk"][0] += 4
    new["parts"]["tail"][0][0] -= 2
    assert measure_loads.close(body, new)
    new["parts"]["tail"][0][0] -= 2
    assert not measure_loads.close(body, new)
    assert not measure_loads.close(body, dict(sections=body["sections"], parts=dict(tail=body["parts"]["tail"], nose=body["parts"]["tail"])))
    assert not measure_loads.close({}, body)


def test_loads_can_count_for_a_second_robot():
    """compare() writes the robot down that turned out to be loaded alike."""
    body = dict(sections=dict(trunk=[971.0, -50.0, 0.0, 45.0]), parts=dict(tail=[[-150.0, -60.0, 6.0, -62.0, 60.0, 110.0]]))
    kept = dict(robot="first", body=body)
    assert measure_loads.holds(kept, "first", body) and not measure_loads.holds(kept, "second", body)
    kept["also"] = [dict(robot="second", body=body)]
    assert measure_loads.holds(kept, "first", body) and measure_loads.holds(kept, "second", body)


def test_a_comparison_finds_harder_falls():
    before = json.loads((measure_loads.MODEL / "loads.json").read_text(encoding="utf-8"))["summary"]
    now = copy.deepcopy(before)
    now["fall"]["knee"]["Nm"][1] *= 1.5
    times = measure_loads.harder(now, before)
    assert len(times) == 9 and times["knee"] == pytest.approx([1, 1, 1, 1.5]) and times["ankle"] == [1, 1, 1, 1]


def test_the_mark_is_the_same_whoever_asks():
    """same_runs.py enters it in loads.json, and measure_loads.py reads it there."""
    asks = Path("_asks.py")
    asks.write_text("from multiprocessing import Pool\nimport measure_loads\nprint(measure_loads.fingerprint()[0])\n", encoding="utf-8")
    try:
        one = subprocess.run([sys.executable, "_asks.py"], capture_output=True, text=True, check=True).stdout
        two = subprocess.run([sys.executable, "-c", "import measure_loads; print(measure_loads.fingerprint()[0])"], capture_output=True, text=True, check=True).stdout
    finally:
        asks.unlink()
    assert one == two
