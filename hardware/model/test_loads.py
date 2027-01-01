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


def test_a_number_that_does_not_settle_counts_less(tmp_path, monkeypatch):
    """Where the finest mesh still changed a part's numbers by 3% or more, they count less that change, and the table says so."""
    monkeypatch.setattr(judge_frame, "OUT", tmp_path); monkeypatch.setattr(judge_frame, "stamp", lambda part: "same")
    for change, holds, says in ((0.08, "1.84", True), (0.02, "2.00", False)):
        row = {"stamp": "same", "worst": "fall", "singles": True, "change": change, **{c: {"margin": 9.0, "needs": k.needs} for c, k in loads.CASES.items()}, "fall": {"margin": 2.0, "hardest": 1.9, "needs": 1.5, "event": "fall 7, mirrored"}}
        (tmp_path / "turn_link.json").write_text(json.dumps(row), encoding="utf-8")
        line = judge_frame.table(["turn_link"]).splitlines()[2]
        assert f"{holds}" in line and ("less 8%" in line) == says, line


def test_the_table_says_which_version_was_judged():
    """The names in LOADS.md were typed by hand once, and two versions in them were wrong."""
    assert set(judge_frame.NAMES) == set(judge_frame.PARTS)
    found = {part: judge_frame.called(part) for part in judge_frame.PARTS}
    assert all(re.fullmatch(rf"[A-Z][a-z ]+, `{part}`, [a-z ]+ v\d+(\.\d+)?", words) for part, words in found.items()), found
    links = versions.in_use(versions.load()["neck links"])["version"]
    assert found["turn_link"] == f"Turn link, `turn_link`, neck links {links}"


# Runs of cover_break.py with the soft strip on the belly. The floor's push on tail and belly, all on the robot's right or in the middle, and
# what the frame gets of it, in N: the rear hooks right and left, both roof edges, both of the belly's feet, and the belly's screw forward and sideways
BACK_HITS = {
    "A, tail and belly on their edges": ((534, 239, 90), (706, 286, 45), 225, 55, 436, 458, 105, 279),
    "B, the belly's edge": (None, (706, 286, 45), 40, 0, 206, 415, 57, 209),
    "C, both straight": ((600, 0, 40), (759, 0, 39), 118, 118, 414, 700, 9, 0),
    "D, the tail straight": ((986, 0, 60), None, 118, 118, 429, 319, 0, 0),
    "E, the belly straight": (None, (987, 0, 60), 38, 38, 243, 668, 0, 0),
    "F, the belly from below": (None, (720, 0, 231), 109, 109, 197, 317, 0, 0),
    "G, its edge from below": (None, (680, 280, 220), 163, 27, 236, 244, 40, 170),
    "the tail's edge": ((534, 239, 90), None, 94, 13, 352, 85, 23, 60),
    "the tail's corner": ((775, 610, 0), None, 36, 144, 408, 225, 61, 182),
    "H, its edge from far below": (None, (902, 270, 545), 432, 102, 282, 278, -147, 104),
}


@pytest.mark.parametrize("run", BACK_HITS)
def test_a_hit_on_the_back_reaches_the_frame_as_worked_out(run):
    tail, belly, *known = BACK_HITS[run]
    y = 0 if (tail or belly)[1] == 0 else -46
    hits = {cover: np.r_[f, np.cross((-150, y, z), f)] for cover, f, z in (("tail", tail, 47), ("rear_belly", belly, 5)) if f}
    everything = sum(np.array(w[:3]) for w in hits.values())
    for feet in ("near", "far", "loose"):
        there = [loads.leaning(w, cover, hits.get("rear_belly") if cover == "tail" else None, feet) for cover, w in hits.items()]
        got = lambda place, k=0: sum(pushes[place][k] for pushes in there)
        assert np.linalg.norm(sum(push[:3] for pushes in there for push in pushes.values()) - everything) < 0.08 * np.linalg.norm(everything)
        both = got("carrier left") + got("carrier right")
        if feet != "loose":
            found = got("rear hook right"), got("rear hook left"), got("roof edge right") + got("roof edge left"), both, got("belly screw"), got("belly screw", 1)
            assert found == pytest.approx(known, abs=max(30, 0.05 * np.linalg.norm(everything)))
            harder = {"near": "right", "far": "left"}[feet] if y else "left"
            assert got(f"carrier {harder}") == pytest.approx(both * (loads.FEET if y else 0.5), rel=0.05)
    assert both == pytest.approx(loads.LOOSE["carrier"] * known[3], abs=30)  # with air, the last of the three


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
