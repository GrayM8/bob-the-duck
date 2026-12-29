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
