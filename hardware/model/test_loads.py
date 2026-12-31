"""Are the loads in loads.json complete, balanced and the same for both legs?"""
import numpy as np
import pytest
import loads
from frame_parts import ALL, NEW
import judge_frame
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


def test_no_free_horn_holds_against_turning():
    """A servo's second horn turns freely. Where one part sits on both horns, whatever it has besides the driving horn's four screws may only
    push along the axis, or straight toward it and away. A flat face, a round seat on the axis and a screw that pushes one way (`along`) can do that."""
    seen = 0
    for name, part in NEW.items():
        for joint, on in part.loads.items():
            if not isinstance(on, On) or on.end != "both" or joint not in loads.JOINT_ENDS: continue
            p, q = map(np.array, loads.JOINT_ENDS[joint]); axis = (q - p) / np.linalg.norm(q - p); far = lambda at: np.cross(axis, np.array(at, float) - p)
            horn, rest = part.holds[joint][:4], part.holds[joint][4:]
            if not all(np.linalg.norm(far(h.at)) == pytest.approx(7, abs=.2) for h in horn): continue   # the servo's case, which does hold
            for h in rest:
                twist = 0 if type(h).__name__ == "Contact" and abs(axis @ h.out) > .99 else np.linalg.norm(far(h.at)) if getattr(h, "along", None) is None else abs(np.cross(np.array(h.at, float) - p, h.along) @ axis)
                assert type(h).__name__ in ("Contact", "Seat") and twist < .3, f"{name}: {h} could hold {joint} against turning"
            seen += 1
    assert seen >= 3   # both joints of the nod link, and the tilt joint of the turn link


def test_left_and_right_mirror():
    left, right = loads.on_part({"horn": On("left_knee", "child", "both")}, "fall"), loads.on_part({"horn": On("right_knee", "child", "both")}, "fall")
    assert left[0]["horn"] == pytest.approx(loads.mirror(right[0]["horn"]))


def test_steps_carry_the_robots_weight():
    """2.4 kg: no hard step may put less than that on a knee, or absurdly more."""
    assert 24 < max(np.linalg.norm(r["left_knee"][:3]) for r in loads.sections("left_shin", "steps")) < 400


def test_the_one_command_judges_every_part_of_ours():
    assert set(PARTS) == set(NEW)
    assert set(WORDS) == set(loads.CASES)


def test_a_part_with_less_reserve_than_the_loads_grew_is_named(monkeypatch):
    monkeypatch.setattr(judge_frame, "saved", lambda part: {"getup": {"margin": {"left_hip_bracket": 2.15}.get(part, 2.9), "needs": 2.0}})
    said = judge_frame.too_little_reserve(["left_hip_bracket", "nod_link"], {"also": [{"harder": {"getting up, middle": 1.1}}]})
    assert len(said) == 1 and "`left_hip_bracket` holds 2.15 and would then have only 1.95 of 2.0" in said[0]
    assert not judge_frame.too_little_reserve(["left_hip_bracket"], {"also": [{"harder": {"getting up, middle": 0.97}}]}) and not judge_frame.too_little_reserve(["left_hip_bracket"], {})


def test_a_mirrored_fall_twice_is_the_fall_itself():
    pytest.importorskip("ngsolve")  # worst_falls.py needs the solver
    from worst_falls import mirrored
    row = [float(n) for n in range(24)]
    once = mirrored({"sections": {"trunk": {"fall 0": [row]}, **{k: {} for k in ("neck_lower", "neck_upper", "neck_yaw", "head")}}})
    assert once["sections"]["trunk"]["fall 0"][0][:6] == [6, -7, 8, -9, 10, -11]  # the right hip's load on the left one
    assert mirrored(once)["sections"]["trunk"]["fall 0"] == [row]
