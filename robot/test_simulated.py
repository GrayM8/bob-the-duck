import threading

import numpy as np
import pytest

from simulated import PICTURE, SimulatedRobot


@pytest.fixture(scope="module")
def robot():
    return SimulatedRobot()


def run(robot, seconds):
    for _ in range(round(seconds * 50)):
        robot.due = 0  # no need to wait for the clock
        robot.tick()


@pytest.fixture(autouse=True)
def start_again(robot):
    robot.duck.reset()
    robot.drive(0, 0, 0)
    run(robot, 0.5)


def test_walks_stops_and_reports_it(robot):
    robot.drive(0.4, 0, 0)
    run(robot, 2)
    state = robot.read()
    assert state.doing == "walking" and 0.2 < state.speed < 0.6 and state.tilt < 0.4
    robot.stop()
    run(robot, 2)
    state = robot.read()
    assert state.doing == "standing" and state.speed < 0.1


def test_uses_its_battery_and_warms_up(robot):
    before = robot.read()
    robot.drive(0.4, 0, 0)
    run(robot, 10)
    after = robot.read()
    assert 89 < after.battery < before.battery
    assert before.celsius < after.celsius < 60


def test_gets_up_unless_stopped(robot):
    robot.duck.shove(sideways=2.0)
    run(robot, 0.6)  # it starts to get up after a second
    assert robot.read().doing == "fallen" and robot.read().tilt > 1
    robot.stop()
    run(robot, 6)
    assert robot.read().doing == "fallen"
    robot.drive(0.4, 0, 0)
    for _ in range(100):
        run(robot, 0.1)
        if not robot.read().down:
            break
    run(robot, 1)
    assert robot.read().doing == "walking"


def test_lets_go_when_a_knee_plug_comes_off_and_gets_up_when_it_is_back(robot):
    robot.drive(0.25, 0, 0)
    run(robot, 1.5)
    robot.board.pulled.add("left knee")
    run(robot, 0.16)
    assert not robot.read().problem  # a few lost answers happen
    run(robot, 0.1)
    assert "left knee plug" in robot.read().problem
    for _ in range(25):  # way past the time when somebody would put him back on his feet
        run(robot, 1)
        assert not robot.duck.data.actuator_force.any()
        assert robot.read().doing == "fallen"

    robot.board.pulled.clear()
    waited = fastest = 0.0
    while robot.duck.doing != "getting up":
        fastest = max(fastest, np.abs(robot.duck.data.qvel[robot.duck.qvel]).max())
        run(robot, 0.02)
        waited += 0.02
        assert waited < 5
    assert waited > 2 and fastest < 0.3  # rad/s: until it gets up, nothing jerks
    for _ in range(12):
        run(robot, 1)
    assert robot.read().doing == "walking" and not robot.read().problem


def test_power_that_goes_and_comes_back(robot):
    run(robot, 0.5)
    robot.board.battery = False
    run(robot, 0.1)
    assert "lost their power" in robot.read().problem and not robot.duck.data.actuator_force.any()
    run(robot, 0.4)
    robot.board.battery = True  # within the second it leaves the switch off
    run(robot, 14)
    assert robot.read().doing == "standing" and not robot.read().problem

    robot.board.battery = False
    run(robot, 5)
    assert "battery" in robot.read().problem  # now it waits until somebody had a look
    robot.board.battery = True
    run(robot, 3)
    assert "battery" in robot.read().problem
    robot.stop()
    run(robot, 0.1)
    robot.drive(0, 0, 0)  # what Stop and Carry on do
    run(robot, 14)
    assert robot.read().doing == "standing" and not robot.read().problem


@pytest.mark.parametrize("plug, says", [("neck", "neck plug"), ("power", "power")])
def test_main_can_pull_a_plug(monkeypatch, plug, says):
    monkeypatch.setattr(SimulatedRobot, "PULLED", (0.5, 1.2))
    robot = SimulatedRobot(pull=plug)
    run(robot, 0.4)
    assert not robot.read().problem
    run(robot, 0.5)
    assert says in robot.read().problem
    run(robot, 14)
    assert robot.read().doing == "standing" and not robot.read().problem


def test_the_camera_sees_where_the_head_looks(robot):
    def picture():
        """Taken in a thread of its own, like the real server does."""
        taken = []

        def take():
            taken.append(robot.picture().astype(int))
            robot.camera_off()

        thread = threading.Thread(target=take)
        thread.start()
        thread.join()
        assert taken[0].shape == (PICTURE[1], PICTURE[0], 3)
        return taken[0]

    def blue(picture):
        """How much of it is the rug, which lies ahead."""
        red, green, blue = np.moveaxis(picture, -1, 0)
        return ((blue > red + 40) & (blue < 160)).mean()

    ahead = picture()
    assert ahead.std() > 20  # not a blank wall, or the inside of its own head
    assert blue(ahead) > 0.1
    robot.look(0, 1.4)
    run(robot, 1)
    assert blue(picture()) < 0.02
    robot.look(-0.5, 0)
    run(robot, 1)
    assert blue(picture()) > 0.4
