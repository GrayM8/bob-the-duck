"""What he writes down while he is used."""

import dataclasses
import json
import time
from datetime import datetime, timedelta

import pytest

import diary as module
from conftest import PretendRobot, wait_for
from diary import Diary, days, main, summary
from robot import Reading, Said, State
from servo_watch import PLUGS
from servos import JOINTS

STANDING = State("standing", 0.0, 0.0, 90.0, "left knee", 30.0)
WALKING, FALLEN, GETTING_UP = (dataclasses.replace(STANDING, doing=doing) for doing in ("walking", "fallen", "getting up"))
QUIET = Reading(angle=0.0, speed=0.0, load=0.5, volts=12.0, celsius=30.0, amps=0.2)


@pytest.fixture
def diary(tmp_path):
    clock = [datetime(2027, 1, 30, 12)]
    diary = Diary(tmp_path / "diary", lambda: clock[0])
    diary.clock = clock

    def run(seconds, state=STANDING, said=None, passed=0.02):
        for _ in range(round(seconds / passed)):
            clock[0] += timedelta(seconds=passed)
            diary.step(state, said or Said(dict.fromkeys(JOINTS, QUIET)), passed)

    diary.run = run
    yield diary
    diary.close()


def lines(diary) -> list[dict]:
    """Everything it has written so far."""
    diary.lines.put(None)
    diary.writer.join(5)
    diary.writer = module.threading.Thread(target=diary.write, daemon=True)
    diary.writer.start()
    return [json.loads(line) for file in days(diary.folder) for line in file.read_text(encoding="utf-8").splitlines()]


def test_something_at_his_foot_gets_a_line(diary):
    for touches in (0, 1, 1, 2):
        diary.step(WALKING, Said(), 0.02, touches)
    assert [line["touched"] for line in lines(diary)] == 2 * ["something at his foot"]


def test_a_minute_becomes_one_line(diary):
    hot = dataclasses.replace(QUIET, amps=2.0, load=1.0, celsius=61.0, volts=11.1)
    diary.run(30, WALKING)
    diary.run(29, said=Said(dict.fromkeys(JOINTS, QUIET) | {"left_knee": hot}))
    diary.run(1.1, passed=0.05)
    (line,) = lines(diary)
    assert line["at"].startswith("2027-01-30T12:01") and line["on"] == pytest.approx(60, abs=0.1) and line["walked"] == 30
    assert line["late"] == pytest.approx(20, abs=2) and line["longest_ms"] == 50
    assert line["servos"]["left_knee"] == [pytest.approx(1.07, abs=0.02), 2.0, 61, 11.1]
    assert line["servos"]["head_yaw"] == [0.2, 0.2, 30, 12.0]
    assert line["amps"] == [pytest.approx(1.4 + 0.92, abs=0.02), pytest.approx(3.3)]
    assert "bad_answers" not in line and "started_again" not in line


def test_counts_bad_answers_by_plug(diary):
    asked = dict.fromkeys(JOINTS, 3000)
    diary.run(60.1, said=Said({}, asked, dict.fromkeys(JOINTS, 0) | {"left_hip_roll": 40}, dict.fromkeys(JOINTS, 0)))
    twice = {joint: 2 * count for joint, count in asked.items()}
    diary.run(60.1, said=Said({}, twice, dict.fromkeys(JOINTS, 0) | {"left_hip_roll": 41}, dict.fromkeys(JOINTS, 0) | {"neck_pitch": 2}))
    first, second = lines(diary)
    assert first["bad_answers"] == {"left hip": [40, 9000]}
    assert second["bad_answers"] == {"left hip": [1, 9000]} and second["started_again"] == {"neck_pitch": 2}


def test_falls_and_getting_up(diary):
    diary.run(1, WALKING)
    diary.run(1, FALLEN)
    diary.run(1, GETTING_UP)
    diary.run(0.5, FALLEN)
    diary.run(1.5, GETTING_UP)
    diary.run(1)
    knee = "No answer from left knee."
    diary.run(1, dataclasses.replace(FALLEN, problem=knee))  # he let go himself
    diary.run(1)
    said = [{key: value for key, value in line.items() if key != "at"} for line in lines(diary)]
    assert said == [{"fell": "while walking"}, {"got_up_after": 4.0, "tries": 2}, {"problem": knee}]
    assert diary.total["falls"] == diary.total["got_up"] == 1


def test_goes_on_counting_after_a_restart(diary, tmp_path):
    diary.run(61, WALKING)
    diary.close()
    again = Diary(diary.folder)
    assert again.total["walked"] == pytest.approx(61, abs=1)
    again.close()


def test_reminds_of_the_cables(diary, monkeypatch, capsys):
    diary.total["walked"] = 19.99 * 3600
    diary.run(60.1, WALKING)
    lines(diary)
    assert "walked 20 hours" in diary.warning
    monkeypatch.setattr("sys.argv", ["diary.py", "--folder", str(diary.folder), "--looked"])
    main()
    assert "0.0 hours of walking since" in capsys.readouterr().out
    diary.run(60.1, WALKING)
    lines(diary)
    assert not diary.warning


def test_throws_the_oldest_days_away(diary, monkeypatch):
    monkeypatch.setattr(module, "KEEP", 5000)
    for _ in range(12):
        diary.run(60.1)
        diary.clock[0] += timedelta(days=1)
    lines(diary)
    left = days(diary.folder)
    assert 1 < len(left) < 12 and left[-1].stem == "2027-02-10"
    assert sum(file.stat().st_size for file in left) <= 5000
    assert (diary.folder / "total.json").exists()


def test_a_hundred_hours_fit(diary):
    diary.run(60.1, WALKING)
    lines(diary)
    size = days(diary.folder)[0].stat().st_size
    print(f"{size} bytes a minute, so {module.KEEP / size / 60:.0f} hours")
    assert 100 < module.KEEP / size / 60 < 150


def test_tells_what_is_in_there(diary):
    assert summary(diary.folder).startswith("Nothing in")
    diary.run(1, WALKING)
    diary.run(1, FALLEN)
    diary.run(120, said=Said(dict.fromkeys(JOINTS, QUIET), dict.fromkeys(JOINTS, 900), {"left_knee": 7}))
    lines(diary)
    with open(days(diary.folder)[0], "a") as file:
        file.write('{"at": "2027-01-30T12:0')  # the power went
    said = summary(diary.folder)
    assert "Falls: 1." in said and "left knee 7" in said and "2027-01-30" in said and "30 °C" in said


def test_a_full_card_does_not_stop_him(diary, tmp_path):
    diary.folder = tmp_path / "file"
    diary.folder.write_text("in the way")
    diary.run(61)
    diary.close()
    assert not diary.writer.is_alive()


def test_the_server_keeps_it(running, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "EVERY", 0.2)
    robot = PretendRobot()
    server = running(robot).server
    server.diary = Diary(tmp_path)
    wait_for(lambda: days(tmp_path))
    robot.be("walking")
    robot.be("fallen")
    time.sleep(0.1)
    wait_for(lambda: server.diary.total["on"] > 0.2)
    server.diary.warning = "Look at the cables."
    assert server.report(None)["warning"] == "Look at the cables."


def test_every_plug_is_known():
    assert sorted(joint for joints in PLUGS.values() for joint in joints) == sorted(JOINTS)
