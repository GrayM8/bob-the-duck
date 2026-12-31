"""When it gets too much for his battery, fuse or servos: does he sit down or let go, and say why?"""

import dataclasses

import pytest

from care import ALMOST_EMPTY, BATTERY, EMPTY, JAMMED, RESTED, SWITCHED_OFF, Care, percent_at, volts_at
from conftest import PretendRobot, wait_for
from control import Control
from robot import Reading, Said, State
from servo_watch import PLUGS
from servos import JOINTS

TICK = 0.02
STANDING = State("standing", 0.0, 0.0, 90.0, "left knee", 30.0)


def said(amps=1.0, volts=12.0, bad=None, asked=0, forgot=None, **one) -> Said:
    """amps: from the battery, for all of them together."""
    each = Reading(angle=0.0, speed=0.0, load=0.5, volts=volts, celsius=30.0, amps=2 * amps / 14)
    readings = dict.fromkeys(JOINTS, each)
    if one:
        readings["left_knee"] = dataclasses.replace(each, **one)
    return Said(readings, dict.fromkeys(JOINTS, asked), dict.fromkeys(JOINTS, 0) | (bad or {}), forgot or {})


def run(care: Care, seconds: float, what: Said | None = None) -> Care:
    for _ in range(round(seconds / TICK)):
        care.step(what or said(), TICK)
    return care


def test_nothing_happens_in_normal_use():
    care = Care()
    for _ in range(20):  # getting up takes about this much for about this long
        run(care, 4, said(amps=1.6, volts=11.0))
        run(care, 1, said(amps=6.5, volts=10.4))
    assert not care.wants and not care.warning and not care.problem


def test_lets_go_when_something_is_jammed():
    care = run(Care(), 1.9, said(amps=6.5))
    assert not care.wants
    run(care, 0.1)  # a moment below it, and it counts from the start
    assert not run(care, 1.9, said(amps=6.5)).wants
    run(care, 0.2, said(amps=6.5))
    assert care.wants == "let go" and care.problem == JAMMED
    run(care, 5, Said())  # without power they say nothing
    assert care.wants == "let go"
    assert care.carry_on() and not care.wants and not care.problem
    assert not run(care, 60).wants


def test_rests_after_a_minute_of_hard_work():
    care = run(Care(), 59, said(amps=4.0))
    assert not care.wants
    run(care, 2, said(amps=4.0))
    assert care.wants == "sit" and "worked hard" in care.problem and "in 2 minutes" in care.problem
    run(care, 70)
    assert "in 1 minute." in care.problem and not care.carry_on()
    run(care, 60)
    assert care.problem == RESTED and care.wants == "sit"  # nobody told him to get up yet
    assert care.carry_on() and not care.wants


def test_rests_with_a_hot_servo():
    care = run(Care(), 2, said(celsius=66.0))
    assert care.wants == "sit" and "left knee servo is 66 °C hot" in care.problem and "in 5 minutes" in care.problem


def test_sits_down_before_the_battery_is_empty():
    care = run(Care(), 9, said(volts=9.5))
    assert not care.wants  # a moment isn't enough
    run(care, 2, said(volts=9.5))
    assert care.wants == "sit" and care.problem == ALMOST_EMPTY
    run(care, 60, said(volts=9.8))  # it recovers a bit when he rests, and he is still not fooled
    assert care.wants == "sit" and not care.carry_on()
    run(care, 11, said(volts=9.1))
    assert care.wants == "let go" and care.problem == EMPTY and not care.carry_on()


def test_switches_his_computer_off_when_the_battery_is_empty():
    care = run(Care(), 11, said(volts=9.0))
    assert care.wants == "let go" and care.ending and not care.off
    run(care, 50, Said())  # the servos have no power any more, so nobody says anything
    assert not care.off and care.problem == EMPTY and not care.carry_on()
    run(care, 11, Said())
    assert care.off and care.problem == SWITCHED_OFF


def test_switches_his_computer_off_without_news_from_the_servos():
    """Only they know how full the battery is."""
    care = run(Care(), 24 * 60, Said())
    assert not care.problem and not care.ending
    run(care, 2 * 60, Said())
    assert "for 25 minutes" in care.problem and "In 5 minutes" in care.problem and not care.off
    assert care.carry_on() and not care.problem
    run(care, 29 * 60, Said())
    assert not care.off
    run(care, 2 * 60, Said())
    assert care.off
    assert not run(Care(), 60 * 60).ending  # but not while they answer


def test_a_sag_while_getting_up_is_no_empty_battery():
    care = Care()
    for _ in range(6):
        run(care, 1.5, said(volts=8.6))
        run(care, 3, said(volts=11.0))
    assert not care.wants


def test_a_plug_with_many_bad_answers():
    care, asked, bad = Care(), 0, 0
    for second in range(12):
        asked, bad = asked + 50, bad + 2
        run(care, 1, said(asked=asked, bad={"right_ankle": bad}))
    assert care.warning == "1 of 50 answers from the right knee plug is garbled or missing. Check that plug and its cable soon."
    assert not care.wants
    for second in range(11):
        asked += 50
        run(care, 1, said(asked=asked, bad={"right_ankle": bad}))
    assert not care.warning


def test_a_few_bad_answers_are_normal():
    care, asked = Care(), 0
    for second in range(12):
        asked += 50
        run(care, 1, said(asked=asked, bad={"right_ankle": second // 4}))
    assert not care.warning


def test_warns_of_servos_that_started_again_or_gave_way():
    care = run(Care(), 1.1, said(forgot={"head_yaw": 1}, trouble=("let go",)))
    assert "The head turn servo started again" in care.warning and "The left knee servo pushed against something" in care.warning
    assert not care.wants


def test_volts_and_percent():
    assert volts_at(100) == pytest.approx(12.3) and volts_at(0) == pytest.approx(9.6) and volts_at(10) == pytest.approx(10.32)
    levels = [volts_at(percent) for percent in range(101)]
    assert levels == sorted(levels)
    assert all(percent_at(volts_at(percent)) == pytest.approx(percent, abs=0.2) for percent in range(1, 100, 7))
    assert percent_at(5.0) == 0 and percent_at(14) == 100
    walking, sitting = percent_at(BATTERY["sit_below"], 1.8), percent_at(BATTERY["let_go_below"], 0.7)
    assert 8 < walking < 20 and 0 < sitting < 5  # what the page says when he sits down, and when he lets go


# --- Together with the driver and the page


def test_the_driver_cannot_carry_on_too_early():
    control, page, now = Control(), object(), 0.0
    control.take(page, False, now)

    def step(seconds, what):
        nonlocal now
        for _ in range(round(seconds / TICK)):
            now += TICK
            orders = control.step(STANDING, now, what)
        return orders

    assert step(1, said()).rest == ""
    orders = step(61, said(amps=4.0))
    assert orders.rest == "sit" and control.stopped and not orders.walk.any()
    control.carry_on(page)
    assert step(1, said()).rest == "sit" and control.stopped
    step(120, said())
    control.carry_on(page)  # the page that drove has been gone for minutes
    assert control.stopped
    control.take(page, False, now)
    control.carry_on(page)
    assert not control.stopped and step(1, said()).rest == ""


def test_the_robot_is_told_and_the_page_too(running):
    class Tired(PretendRobot):
        answer = said()

        def said(self):
            return self.answer

    robot = Tired()
    server = running(robot).server
    robot.answer = said(volts=9.0)
    server.control.care.volts.extend([9.5] * 9)
    wait_for(lambda: robot.state.doing == "sitting")
    report = server.report(None)
    assert report["problem"] == ALMOST_EMPTY and report["stopped"]
    server.control.care.volts.extend([9.0] * 10)
    wait_for(lambda: robot.state.doing == "fallen")
    wait_for(lambda: server.report(None)["problem"] == EMPTY)
    robot.answer = Said()
    server.control.care.off_in = 0.1
    wait_for(lambda: server.empty)
    assert server.report(None)["problem"] == SWITCHED_OFF and robot.closed  # the servos are limp before the computer goes


def test_the_program_ends_so_that_systemd_can_switch_off(monkeypatch):
    import main

    monkeypatch.setenv("INVOCATION_ID", "1")
    with pytest.raises(SystemExit) as end:
        main.switch_off()
    service = (main.HERE / "bob.service").read_text(encoding="utf-8")
    assert end.value.code == main.BATTERY_EMPTY and f'"$EXIT_STATUS" = {main.BATTERY_EMPTY} ]; then systemctl poweroff' in service
    assert f"RestartPreventExitStatus={main.BATTERY_EMPTY}" in service


def test_every_plug_can_be_named():
    assert sorted(joint for joints in PLUGS.values() for joint in joints) == sorted(JOINTS)
