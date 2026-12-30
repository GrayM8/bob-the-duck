"""Do the wires last long enough while he walks? And the counting itself, on numbers whose answer is plain."""

import hashlib
import re
from pathlib import Path

import numpy as np
import pytest

import wire_life
from core import Item, Part, Port, Robot, Shape, Wire
from robot import robot

WALKING, LOOKS = 300, 100_000  # hours, and looks to both sides, that every cable has to last by the stricter curve, with the thin strands we chose

# Cables that don't yet, and how long they have to last at least, so that they only get better. This list may only get
# shorter. While a cable is in it, the main README has to say when to look at it.
KNOWN: dict[tuple[str, str], int] = {  # in the tray that lets the head turn. A flat cable there is being looked at
    ("look", "head_yaw_servo_cable"): 27_000,
    ("look", "regulator_plus"): 40_000,
    ("look", "regulator_minus"): 46_000,
    ("look", "neck_ground"): 64_000,
}


@pytest.fixture(scope="module")
def lasts():
    plan = robot()
    return wire_life.lasts(plan, plan.wires, wire_life.FINE)


@pytest.mark.parametrize("movement, goal", [("straight", WALKING), ("curves", WALKING), ("look", LOOKS)])
def test_every_cable_lasts_long_enough(lasts, movement, goal):
    short = {id: one for id, one in lasts[movement].items() if one[0] < KNOWN.get((movement, id), goal)}
    told = [f"{id}: {low:,.0f} to {high:,.0f} at {np.round(at).astype(int).tolist()}" for id, (low, high, _, at) in short.items()]
    assert not told, f"The copper breaks before {goal:,}:\\n" + "\\n".join(told)
    better = [id for id, one in lasts[movement].items() if one[0] >= goal and (movement, id) in KNOWN]
    assert not better, f"Well done. Take them out of KNOWN: {better}"


def test_the_steps_are_those_of_the_walk_we_use():
    walk = Path(__file__).parents[2] / "training" / "walk.onnx"
    assert str(np.load(wire_life.STEPS)["walk"]) == hashlib.md5(walk.read_bytes()).hexdigest(), "new walk: run `uv run record_joints.py` in training/ and commit steps.npz"


def test_the_curves_go_through_the_published_points():
    strict, mild = wire_life.swings(np.array([0.00435, 0.0040, 0.0079]))
    assert strict[0] == pytest.approx(5749)
    assert mild[1:] == pytest.approx([82064, 13968])
    assert (strict <= mild).all()


def test_swings_are_counted_by_their_size():
    size, count = wire_life.rainflow(np.array([0, 5, 1, 4, 0, 5, 0], float))
    assert sorted(zip(size, count)) == [(3, 1.0), (5, 0.5), (5, 0.5), (5, 0.5), (5, 0.5)]


def test_the_bench_waits_for_the_bends_we_calculate_with():
    """training/bench.py has the two numbers copied, because the computer at the bench has no 3D model."""
    text = (Path(__file__).parents[2] / "training" / "bench.py").read_text(encoding="utf-8")
    copied = [int(number) for number in re.search(r"^BENDS = (\d+), (\d+)", text, re.MULTILINE).groups()]
    stretch = wire_life.FINE / 2 / (3 + 0.7)  # half a strand, over the radius of the rod and half a wire
    assert copied == pytest.approx([one[0] for one in wire_life.swings(np.array([stretch]))], rel=0.02)


def test_stops_dont_hide_a_swing():
    """Four looks to both sides are four times as much as one, whether he stops in between or not."""
    for look in ([5, 0, -5, 0], [5, 5, 5, 0, 0, -5, -5, 0]):
        size, count = map(np.array, wire_life.rainflow(np.array([0, *look * 4], float)))
        assert count[size == 10].sum() == 3.5
        assert count[size == 5].sum() == 1.0  # the first and the last way


def bent(start_on: str, via, poses) -> np.ndarray:
    """How the bend of a wire along x changes, between a block on this body at x -40 and one on the left hip at x 40."""
    def block(id, on, s):
        return Item(id, Part(id, id, "printed", "frame", "", list, Shape("estimated"), 1, ports=(Port("p", (5 * s, 0, 0), (s, 0, 0)),)), on, "body", (-45 * s, 0, 0))

    items = {"a": block("a", start_on, 1), "b": block("b", "left_hip", -1)}
    import joints

    wire = Wire("w", "w", "a.p", "b.p", via, d=1.0)
    change, _ = wire_life.bends(wire, items, poses, [joints.pose(pose) for pose in poses])
    return np.ptp(change, axis=0).max()


def test_a_wire_on_one_part_never_gets_tired():
    """It turns with the part, but its bends stay as they are."""
    poses = [{"left_hip_yaw": angle} for angle in (-15.0, 0.0, 15.0)]
    way = tuple(("left_hip", (x, 5 * np.sin(x / 8), 0)) for x in range(-30, 31, 3))
    assert bent("left_hip", way, poses) == pytest.approx(0, abs=1e-9)
    assert bent("trunk", way, poses) > 0.01  # held on the trunk at one end, it bends there
