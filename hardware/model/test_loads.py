"""Are the loads in loads.json complete, balanced and the same for both legs?"""
import json
import re
import numpy as np
import pytest
import loads
from frame_parts import ALL, NEW
import judge_frame
from judge_frame import PARTS, WORDS, versions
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


def test_a_mirrored_moment_twice_is_the_moment_itself():
    row = [float(n) for n in range(24)]
    as_it_was, mirrored = loads.moments("trunk", [row])[0], loads.moments("trunk", [row], other_way=True)[0]
    assert set(as_it_was) == set(mirrored) and mirrored["left_hip_yaw"] == pytest.approx(loads.mirror(as_it_was["right_hip_yaw"]))
    assert mirrored["neck_pitch"] == pytest.approx(loads.mirror(as_it_was["neck_pitch"]))


def test_every_single_event_counts_both_ways(monkeypatch):
    """A part of the trunk gets each fall and its mirror image, a leg what either leg got."""
    trunk, left, right = [float(n) for n in range(24)], [1.0] * 12, [2.0] * 12
    monkeypatch.setattr(loads, "single_events", lambda: {"trunk": {"fall 3": [trunk], "walk 0": [trunk]}, "left_shin": {"fall 3": [left]}, "right_shin": {"fall 3": [right]}})
    neck = loads.events_on({"horn": On("neck_pitch", "parent"), "rest": REST}, "fall")
    assert set(neck) == {("fall 3", "as it was"), ("fall 3", "mirrored")}
    assert neck["fall 3", "mirrored"][0]["horn"] == pytest.approx(loads.mirror(neck["fall 3", "as it was"][0]["horn"]))
    one, other = (loads.events_on({"horn": On(f"{side}_knee", "child")}, "fall") for side in ("left", "right"))
    assert one["fall 3", "as it was"][0]["horn"][0] == 1 and one["fall 3", "mirrored"][0]["horn"][0] == 2
    assert other["fall 3", "as it was"][0]["horn"] == pytest.approx(loads.mirror(one["fall 3", "mirrored"][0]["horn"]))


def test_earlier_recordings_count_too(tmp_path, monkeypatch):
    monkeypatch.setattr(loads, "HERE", tmp_path); monkeypatch.setattr(loads, "recording", lambda: "today")
    (tmp_path / "_out" / "earlier").mkdir(parents=True); write = lambda name, recording, row: (tmp_path / "_out" / name).write_text(json.dumps({"recording": recording, "sections": {"trunk": {"fall 3": [row]}}}))
    write("single_events.json", "today", [1.0] * 6); write("earlier/the night.json", "older", [2.0] * 6); loads.single_events.cache_clear()
    assert loads.single_events() == {"trunk": {"fall 3": [[1.0] * 6], "fall 3 of the night": [[2.0] * 6]}}
    write("single_events.json", "someone else's", [1.0] * 6); loads.single_events.cache_clear()
    assert loads.single_events() is None
    loads.single_events.cache_clear()


def test_the_selection_alone_is_no_verdict(monkeypatch, capsys):
    """Where the single falls are missing, judge_frame.py says so instead of "passes"."""
    fine = {"stamp": "same", "worst": "fall", "singles": False, **{c: {"margin": 9.0, "hardest": 9.0, "needs": k.needs} for c, k in loads.CASES.items()}}
    monkeypatch.setattr(judge_frame, "saved", lambda part: fine); monkeypatch.setattr(judge_frame, "stamp", lambda part: "same"); monkeypatch.setattr("sys.argv", ["judge_frame.py", "--table"])
    assert judge_frame.main() == 3 and "ONLY A SELECTION" in capsys.readouterr().out
    fine["singles"] = True
    assert judge_frame.main() == 0


def test_the_table_names_the_fall_that_decides(monkeypatch):
    row = {"stamp": "same", "worst": "fall", "singles": True, **{c: {"margin": 9.0, "hardest": 9.0, "needs": k.needs} for c, k in loads.CASES.items()}}
    row["fall"] = {"margin": 1.62, "hardest": 1.16, "needs": 1.5, "event": "fall 150, mirrored", "short": 4, "of": 882}
    monkeypatch.setattr(judge_frame, "saved", lambda part: row); monkeypatch.setattr(judge_frame, "stamp", lambda part: "same")
    line = judge_frame.table(["turn_link"]).splitlines()[2]
    assert "| 1.62 | **1.16, short** |" in line and line.endswith("| fall 150, mirrored. 4 of 882 are below 1.5 |")
    row["fall"]["hardest"] = 1.25
    assert "| 1.62 | **1.25** |" in judge_frame.table(["turn_link"])


def test_the_table_says_which_version_was_judged():
    """The names in LOADS.md were typed by hand once, and two versions in them were wrong."""
    assert set(judge_frame.NAMES) == set(judge_frame.PARTS)
    found = {part: judge_frame.called(part) for part in judge_frame.PARTS}
    assert all(re.fullmatch(rf"[A-Z][a-z ]+, `{part}`, [a-z ]+ v\d+(\.\d+)?", words) for part, words in found.items()), found
    links = versions.in_use(versions.load()["neck links"])["version"]
    assert found["turn_link"] == f"Turn link, `turn_link`, neck links {links}"


def test_tail_and_belly_hit_together_reach_the_frame():
    """The same for both at once, with more or less on the belly. The two pushes that were worked out have to come back as they were."""
    push = lambda size, z: np.r_[f := size * np.array([0.92, 0.385, 0.05]), np.cross((-150, -45, z), f)]
    for on_tail, on_belly in ((900, 0), (900, 200), (986, 341), (700, 500), (592, 763), (300, 900), (0, 760)):
        tail, belly = push(on_tail, 47), push(on_belly, 5)
        moment = {"tail": tail, "rear_belly": belly}
        there = [loads.split(w, cover, moment) for cover, w in moment.items() if w.any()]
        total = sum(push[:3] for ends in there for name, push in ends.items() if name != "both")
        assert np.linalg.norm(total - tail[:3] - belly[:3]) < 0.08 * (on_tail + on_belly), (on_tail, on_belly, total)
        carrier = sum(ends.get("carrier left", np.zeros(6))[0] for ends in there)
        for case, known in {(986, 341): 314, (592, 763): 350, (0, 760): 249}.items():
            assert (on_tail, on_belly) != case or carrier == pytest.approx(known, rel=0.05)


def test_tail_and_belly_straight_from_behind_add_up():
    """Worked out together, the hip carrier got 345 and 336 N, and the roof's edges with the rear hooks 679 N."""
    push = lambda size, z: np.r_[f := np.array([size, 0, 0.06 * size]), np.cross((-150, 0, z), f)]
    moment = {"tail": push(601, 47), "rear_belly": push(761, 5)}
    there = [loads.split(w, cover, moment) for cover, w in moment.items()]
    forward = lambda *places: sum(ends.get(f"{place} {side}", np.zeros(6))[0] for ends in there for place in places for side in ("left", "right"))
    assert forward("carrier") == pytest.approx(681, rel=0.05) and forward("roof edge", "rear hook") == pytest.approx(679, rel=0.05)


def test_a_hit_on_the_belly_from_below_and_with_air_at_its_feet():
    """Four more runs of cover_break.py, in N: forward at both sides of the hip carrier's back, at the rear hooks, and at the belly's screw."""
    runs = [((720, 0, 230), 0, False, 311, 205, 0), ((680, -280, 220), 48, False, 229, 176, 54), ((986, 0, 60), 0, True, 140, 60, 510), ((706, -286, 45), 48, True, 51, 56, 396)]
    for force, y, loose, carrier, hooks, screw in runs:
        w = np.r_[force, np.cross((-150, y, 5), force)]
        there = loads.leaning(w, "rear_belly", loose=loose)
        both = lambda place: there[f"{place} left"][0] + there[f"{place} right"][0]
        assert np.linalg.norm(sum(push[:3] for push in there.values()) - force) < 0.08 * np.linalg.norm(force), force
        assert (both("carrier"), both("rear hook"), there["belly screw"][0]) == pytest.approx((carrier, hooks, screw), abs=25), force


def test_a_steep_hit_on_the_belly_pulls_at_one_hook():
    """The steepest hard hit there is, 0.6 N upward for each N forward: worked out with cover_break.py at 0.7 times its force."""
    w = np.r_[force := np.array([902, -269, 545]), np.cross((-150, 45, 3), force)]
    there = loads.leaning(w, "rear_belly")
    assert there["rear hook left"][:3] == pytest.approx((370, 0, 370), rel=0.1) and there["rear hook right"][0] == pytest.approx(60, abs=25)


def test_what_hits_a_cover_reaches_the_frame():
    """The covers' shares are copied by hand from a calculation. Together they have to push as hard as the floor, and the same way. The front
    belly isn't here: it hangs on one screw and a foot, is hit softly, and only these two are counted."""
    at = {"tail": (-150, 20, 60), "rear_belly": (-150, 20, 10)}
    for cover, force in (("tail", (900, 0, 0)), ("tail", (800, -330, 0)), ("tail", (800, -600, 0)), ("rear_belly", (1000, 0, 300)), ("rear_belly", (900, -200, 100)), ("rear_belly", (900, -370, 60)), ("rear_belly", (900, -500, 100))):
        w = np.r_[force, np.cross(at[cover], force)]
        there, over = loads.leaning(w, cover), loads.leaning(loads.mirror(w), cover)
        softer = np.array(force) * [1, loads.SIDE.get(cover, 1), 1]
        assert np.linalg.norm(sum(push[:3] for push in there.values()) - softer) < 0.15 * np.linalg.norm(force), (cover, force)
        for place, push in there.items():
            if place.endswith(("left", "right")):  # a screw has only one place
                assert over[loads.other_side(place)] == pytest.approx(loads.mirror(push)), (cover, place)
