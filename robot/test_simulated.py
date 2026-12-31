import threading

import numpy as np
import pytest

from control import Control
from simulated import JOINTS, PICTURE, SimulatedRobot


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
    assert waited > 2 and fastest < 0.8  # rad/s: until it gets up, nothing jerks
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


def test_stands_without_a_hip_servo_and_walks_again_once_it_is_back(robot):
    robot.drive(0.25, 0, 0)
    run(robot, 1.5)
    robot.board.pulled.add("right_hip_yaw")
    for _ in range(100):
        robot.drive(0.25, 0, 0)  # nobody stops driving
        run(robot, 0.1)
    state, at = robot.read(), robot.duck.position
    assert state.doing == "standing" and state.stay and "right hip turn" in state.problem
    run(robot, 2)
    assert np.linalg.norm(robot.duck.position - at) < 0.05

    robot.board.pulled.clear()
    fastest, yaw = 0.0, JOINTS.index("right_hip_yaw")
    for _ in range(400):
        run(robot, 0.02)
        fastest = max(fastest, abs(robot.duck.data.qvel[robot.duck.qvel[yaw]]))
    assert fastest < 1.0 and robot.read().doing == "standing" and not robot.read().problem
    robot.drive(0.25, 0, 0)
    run(robot, 3)
    assert robot.read().doing == "walking" and robot.read().speed > 0.1


def test_lets_go_when_he_tips_over_without_a_hip_servo_and_waits_for_it(robot):
    run(robot, 1)
    robot.board.pulled.add("left_hip_roll")
    run(robot, 1)
    assert robot.read().doing == "standing" and not robot.duck.limp
    robot.duck.shove(0, 1.5)
    run(robot, 2)
    assert robot.read().doing == "fallen" and robot.duck.limp
    run(robot, 5)
    assert robot.read().doing == "fallen" and "left hip side" in robot.read().problem
    robot.board.pulled.clear()
    run(robot, 12)
    assert robot.read().doing == "standing" and not robot.read().problem


def test_leaves_its_head_alone_without_one_of_its_servos(robot):
    robot.look(0.3, 0.8)
    run(robot, 1.5)
    robot.board.pulled.add("head_roll")
    run(robot, 0.5)
    assert not robot.read().stay and "head tilt" in robot.read().problem
    turned = robot.duck.targets[robot.duck.head].copy()
    robot.look(-0.3, -0.8)
    robot.drive(0.25, 0, 0)  # what Carry on allows
    run(robot, 4)
    assert robot.read().doing == "walking" and robot.read().speed > 0.1
    held = [0, 1, 2]  # neck, nod and turn. The fourth is limp
    assert robot.duck.targets[robot.duck.head][held] == pytest.approx(turned[held])
    robot.board.pulled.clear()
    last = robot.duck.targets[robot.duck.head][held]
    for _ in range(400):
        run(robot, 0.02)
        now = robot.duck.targets[robot.duck.head][held]
        assert robot.read().doing == "walking"
        if robot.read().problem:
            assert np.abs(now - last).max() < 0.5 * 0.02 + 1e-6  # it comes back slowly
        last = now
    assert not robot.read().problem and robot.duck.targets[robot.duck.head[2]] < -0.5


def pushes_untold(duck) -> bool:
    """A servo that lost its settings with its power, and pushes before it got them again."""
    return bool((duck.data.actuator_force[duck.ctrl] != 0)[~duck.board.settled].any())


def test_a_servo_fed_by_its_data_wire_counts_as_missing(robot):
    robot.board.through_data = True
    run(robot, 0.5)
    robot.board.pulled.add("left knee")
    run(robot, 0.3)
    assert "fuse F4" in robot.read().problem and robot.duck.limp
    robot.board.through_data = False
    robot.board.pulled.clear()
    run(robot, 14)
    assert robot.read().doing == "standing" and not robot.read().problem


def test_warns_of_a_bad_plug_and_walks_on(robot):
    robot.board.lost = {"left_ankle": 0.8}
    run(robot, 20.2)  # it compares over 10 s, and may have begun before
    assert "left ankle" in robot.read().warning and not robot.read().problem
    robot.drive(0.25, 0, 0)
    run(robot, 1.5)
    assert robot.read().doing == "walking" and robot.read().warning
    robot.board.lost = {}
    robot.drive(0, 0, 0)
    run(robot, 20.2)
    assert not robot.read().warning


def test_a_short_pause_of_the_program_changes_nothing(robot):
    robot.drive(0.25, 0, 0)
    run(robot, 1.5)
    robot.duck.hangs = 0.1
    for _ in range(150):
        run(robot, 0.02)
        assert robot.duck.doing == "walking" and not robot.read().problem


@pytest.mark.parametrize("pause", [0.3, 1.0])
def test_a_program_that_hung_starts_his_servos_anew(robot, pause):
    robot.drive(0.25, 0, 0)
    run(robot, 1.5)
    robot.duck.hangs = pause
    run(robot, pause + 0.04)
    assert "hung" in robot.read().problem
    run(robot, 0.6)
    assert not robot.board.live.any()  # the board has taken their power away
    waited = fastest = 0.0
    while robot.duck.doing != "getting up":
        run(robot, 0.02)
        waited += 0.02
        assert waited < 8 and not pushes_untold(robot.duck)
        if robot.duck.do.force:
            fastest = max(fastest, np.abs(robot.duck.data.qvel[robot.duck.qvel]).max())
    assert fastest < 0.8  # rad/s: until he gets up, nothing jerks
    run(robot, 12)
    assert robot.read().doing == "walking" and not robot.read().problem


@pytest.mark.parametrize("plug, says", [("neck", "neck plug"), ("neck servo", "neck servo"), ("power", "power"), ("program", "hung")])
def test_main_can_pull_a_plug(monkeypatch, plug, says):
    monkeypatch.setattr(SimulatedRobot, "HANGS", 0.3)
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


def test_sits_down_calmly_and_gets_up_again(robot):
    robot.drive(0.25, 0, 0)
    run(robot, 2)
    height, spins, amps = robot.duck.position[2], [], []
    for _ in range(300):
        robot.sit()
        run(robot, 0.02)
        spins.append(np.linalg.norm(robot.duck.sense()[0]))
        amps.append(sum(reading.from_battery for reading in robot.said().readings.values()))
    state = robot.read()
    assert state.doing == "sitting" and state.down and state.tilt < 0.15 and not state.problem
    assert 0.015 < height - robot.duck.position[2] < 0.05
    assert np.mean(amps[-50:]) < 0.4  # what the motors take, without the 0.4 A of 14 idle servos
    assert max(spins[-150:]) < 0.5
    robot.drive(0.25, 0, 0)
    run(robot, 0.5)
    assert robot.read().doing == "sitting"  # not in a hurry
    run(robot, 4)
    assert robot.read().doing == "walking" and robot.read().tilt < 0.3


def test_falls_like_always_when_somebody_pushes_him_over_while_he_sits(robot):
    robot.sit()
    run(robot, 4)
    robot.duck.shove(sideways=2.5)
    for _ in range(300):
        robot.sit()
        run(robot, 0.02)
    assert robot.read().doing == "fallen"
    robot.drive(0, 0, 0)
    run(robot, 8)
    assert robot.read().doing == "standing"


def test_lets_go_when_told_and_wakes_up_gently(robot):
    for _ in range(100):
        robot.let_go()
        run(robot, 0.02)
    assert robot.read().doing == "fallen" and not robot.read().problem
    assert not robot.board.live.any() and set(robot.said().readings.values()) == {None}
    robot.drive(0, 0, 0)
    run(robot, 0.5)
    for _ in range(150):
        run(robot, 0.1)
        if robot.read().doing == "standing":
            break
    assert robot.read().doing == "standing"


def test_an_almost_empty_battery():
    robot = SimulatedRobot(percent=3)
    control = Control()
    rests = []
    for tick in range(20 * 50):
        orders = control.step(robot.read(), tick * 0.02, robot.said())
        rests.append(orders.rest if orders else "stopped")
        if rests[-1] == "sit":
            robot.sit()
        else:
            robot.drive(0, 0, 0)
        run(robot, 0.02)
    assert rests.index("sit") in range(500, 700)
    assert robot.read().doing == "sitting" and "almost empty" in control.care.problem
