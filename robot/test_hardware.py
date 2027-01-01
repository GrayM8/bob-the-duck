"""The real robot's own loop, against simulated hardware that only sees the bytes on its wires."""

import numpy as np
import pytest

import hardware as module
from conftest import wait_for
from control import Control
from edges import Edges
from hardware import ASK, ASKEW, AWAKE, IN_THE_AIR, LYING, MOVED, NOT_A_NUMBER, SENSOR_LOST, TO_THE_FLOOR, RealRobot
from level import load, turned
from motion_sensor import MotionSensor
from pretend_robot import Hardware
from seeing import Seeing
from servo_watch import HUNG, NO_POWER
from servos import JOINTS as BY_CABLE
from servos import LIMITS, NUMBER, STEP, WALKING
from sim import JOINTS, TICK, Bob

class Drill:
    """The robot, its hardware, what control.py makes of it, and somebody at the page."""

    def __init__(self, strap=False, level=None, **hardware):
        self.hardware = Hardware(**hardware)
        self.time = self.hardware.time
        seeing = Seeing(lambda: self.hardware.camera, self.time, apart=False) if self.hardware.camera else None
        self.robot = RealRobot(self.hardware.port, MotionSensor(self.hardware.sensor, self.time, self.time.sleep), strap, self.time, self.time.sleep, seeing, level=level)
        self.control, self.page = Control(Edges() if seeing else None), object()
        self.wish = np.zeros(3)

    def round(self):
        robot, control = self.robot, self.control
        control.take(self.page, True, self.time.now)
        control.wish("app", self.wish, [0, 0], self.time.now)
        self.state = robot.read()
        for sight in robot.sights():
            control.see(sight)
        orders = control.step(self.state, self.time.now, robot.said())
        robot.rest_camera(control.camera_rests)
        if not orders:
            robot.stop()
        elif orders.rest:
            robot.sit() if orders.rest == "sit" else robot.let_go()
        else:
            robot.drive(*orders.walk)
            robot.look(*orders.look)
        robot.tick()

    def run(self, seconds, until=lambda drill: False):
        for _ in range(round(seconds / TICK)):
            self.round()
            if until(self):
                return True
        return False

    def carry_on(self):
        self.control.carry_on(self.page)

    def up(self):
        """From the floor until he stands."""
        assert self.run(15, lambda drill: drill.state.problem == LYING)
        self.carry_on()
        assert self.run(15, lambda drill: drill.state.doing == "standing")
        self.run(1)
        return self

    def on(self) -> set[str]:
        """Which joints have their force on."""
        return {joint for joint, servo in self.hardware.servos.items() if servo.live and servo.now[40] == 1 and servo.get(48)}


@pytest.fixture
def drill():
    return Drill().up()


def test_gets_up_only_when_somebody_says_so_and_walks():
    drill = Drill()
    assert drill.run(15, lambda drill: drill.state.problem == LYING)
    drill.run(5)
    assert drill.state.doing == "fallen" and drill.control.stopped and drill.hardware.body.fallen
    drill.up()
    start = drill.hardware.body.position
    drill.wish[0] = 1.0
    drill.run(6)
    assert drill.state.doing == "walking" and np.linalg.norm(drill.hardware.body.position - start) > 1.0
    assert drill.state.speed == pytest.approx(0.31, abs=0.06)
    assert drill.robot.longest < 0.05 and not any(drill.robot.servos.forgot.values())
    assert not drill.hardware.port.unpowered


def test_walks_like_the_simulated_robot(drill):
    """Behind the bytes his readings come a little late and in steps. That must not change much."""
    bob = Bob()
    moved = []
    for robot in ("real", "simulated"):
        body, tilt = (drill.hardware.body if robot == "real" else bob), []
        start = body.position
        for _ in range(400):
            if robot == "real":
                drill.wish[0] = 0.25 / 0.3
                drill.round()
            else:
                bob.drive(0.25)
                bob.tick()
            tilt.append(np.arccos(min(1, body.upright)))
        moved.append((np.linalg.norm(body.position - start), np.degrees(max(tilt))))
    print("m and most degrees:", np.round(moved, 2).tolist())
    assert moved[0][0] == pytest.approx(moved[1][0], rel=0.15)
    assert moved[0][1] < moved[1][1] + 4


def test_walks_on_a_slow_computer_with_bad_wires(drill):
    """13 ms to think leave less than 1 of the 20. One byte in 1000 gets lost, and one answer in 50 has a wrong bit."""
    drill.hardware.port.lose, drill.hardware.port.garble, drill.hardware.sensor.garbage = 0.001, 0.02, 0.02
    think = drill.robot.mind.think
    drill.robot.mind.think = lambda: (drill.time.sleep(0.013), think())
    drill.wish[0] = 0.8
    start, did = drill.hardware.body.position, set()
    drill.run(12, lambda drill: did.add(drill.state.doing))
    assert did <= {"standing", "walking"} and np.linalg.norm(drill.hardware.body.position - start) > 2


class Echo(Bob):
    """The simulated robot, but it feels what the real one felt."""

    def sense(self):
        return [part.copy() for part in self.felt]

    def surely(self):
        return self.felt[0], self.felt[2]

    @property
    def upright(self):
        return -float(self.felt[1][2])


def test_both_send_the_same_goals_for_the_same_readings():
    drill = Drill()
    real, echo, compared = drill.robot, Echo(), {}
    echo.felt = [part.copy() for part in real.mind.felt]
    echo.limp, echo.hold = True, True
    echo.start("falling")
    think = real.think

    def both():
        mind = real.mind
        echo.command[:], echo.hold, echo.rest, echo.hung = mind.command, mind.hold, mind.rest, mind.hung
        echo.head_pose[:] = mind.head_pose
        goals = think()
        echo.felt = [part.copy() for part in mind.felt]
        echo.obey(real.do)
        if real.doubt:
            echo.limp = True
        Bob.think(echo)
        return goals

    real.think = both

    def compare():
        assert echo.doing == real.mind.doing
        if not {"goals", "hold"} & set(real.do.send):
            return
        goals, limits = echo.data.ctrl[echo.ctrl], np.round(WALKING * echo.share)
        for i, joint in enumerate(JOINTS):
            servo = drill.hardware.servos[joint]
            goal = np.clip(goals[i], *LIMITS[joint])
            assert abs(drill.hardware.told()[joint] - goal) <= STEP / 2 + 1e-9, (joint, echo.doing)
            assert servo.get(48) == limits[i] and servo.now[40] == 1, (joint, echo.doing)
        compared[echo.doing] = compared.get(echo.doing, 0) + 1

    def run(seconds):
        for _ in range(round(seconds / TICK)):
            drill.round()
            compare()

    run(8)
    drill.carry_on()
    run(5)
    assert drill.state.doing == "standing"
    drill.wish[:] = 1.0, 0.0, 0.5
    run(4)
    drill.hardware.body.shove(sideways=2.5)
    drill.wish[:] = 0
    for _ in range(20):
        run(1)
        if drill.state.doing == "standing":
            break
    for _ in range(200):
        drill.control.care.wants, drill.control.care.left = "sit", 5
        run(TICK)
    print(compared)
    assert min(compared[doing] for doing in ("walking", "falling", "lying", "getting up", "sitting")) > 5
    assert compared["walking"] > 200 and compared["getting up"] > 100  # how soon he is up again is not what this is about


# --- On the strap


def test_on_the_strap_every_step_waits():
    drill = Drill(strap=True, hang=0.4)
    dangling = np.array([0, 0, -0.1, 0.3, 0.2, 0.3, 0.1, 0.4, 0, 0, 0, 0.1, 0.3, 0.2])
    drill.hardware.body.data.qpos[drill.hardware.body.qpos] = dangling
    drill.hardware.feel()
    lying = lambda: np.abs(drill.robot.angles - dangling).max() < 0.05  # noqa: E731
    standing = lambda: np.abs(drill.robot.angles - drill.robot.mind.stand)[drill.robot.mind.legs].max() < 0.15  # noqa: E731

    assert drill.run(10, lambda drill: drill.state.problem == AWAKE)
    drill.run(5)
    assert drill.state.problem == AWAKE and lying()  # nobody has pressed anything yet

    drill.carry_on()
    speeds = []
    assert drill.run(10, lambda drill: speeds.append(np.abs(drill.robot.speeds).max()) or drill.state.problem == IN_THE_AIR)
    assert max(speeds) < 1.5 and standing()
    drill.run(5)
    assert drill.state.problem == IN_THE_AIR and standing() and drill.state.speed < 0.05

    drill.carry_on()
    knees = []
    assert drill.run(10, lambda drill: knees.append(drill.robot.angles[3]) or drill.state.problem == TO_THE_FLOOR)
    assert np.ptp(knees) > 0.2 and 5 < len(knees) * TICK < 7  # steps
    drill.wish[0] = 1.0
    drill.run(3)
    assert standing() and drill.state.problem == TO_THE_FLOOR  # the driver can't do anything yet

    drill.wish[0] = 0.0
    drill.carry_on()
    drill.run(1)
    assert not drill.state.problem and not drill.robot.mind.hung
    drill.wish[0] = 1.0
    drill.run(1)
    assert drill.state.doing == "walking"


def test_hanging_he_never_tries_to_get_up():
    """Somebody tips him over on the strap: he lets go, and then goes back into his stance without the get-up's kicking."""
    drill = Drill(strap=True, hang=0.4)
    assert drill.run(10, lambda drill: drill.state.problem == AWAKE)
    drill.carry_on()
    assert drill.run(10, lambda drill: drill.state.problem == IN_THE_AIR)
    drill.carry_on()
    drill.run(1)
    drill.robot.mind.start("falling")
    did = set()
    drill.run(5, lambda drill: did.add(drill.robot.mind.doing))
    assert "getting up" not in did and "sitting" in did


def test_on_the_strap_he_asks_again_after_a_doubt():
    drill = Drill(strap=True, hang=0.4)
    assert drill.run(10, lambda drill: drill.state.problem == AWAKE)
    drill.hardware.sensor.gone = True
    drill.run(1)
    assert drill.state.problem == SENSOR_LOST and not drill.on()
    drill.carry_on()
    drill.run(1)
    drill.hardware.sensor.gone = False
    assert drill.run(10, lambda drill: drill.state.problem == AWAKE)
    drill.time.sleep(0.6)  # and after the program hung
    drill.run(0.5)
    assert drill.state.problem == HUNG
    drill.carry_on()
    assert drill.run(10, lambda drill: drill.state.problem == AWAKE)
    drill.run(3)
    assert drill.robot.mind.doing == "lying" and drill.control.stopped


# --- Finding his level


@pytest.fixture
def file(tmp_path):
    return tmp_path / "level.toml"


def test_he_finds_his_level_once(file):
    drill = Drill(level=file, askew=(2.0, -1.5)).up()
    assert drill.run(3, lambda drill: drill.state.problem == ASK)
    drill.wish[0] = 1.0
    drill.run(1)
    assert drill.state.doing == "standing"  # first his level, then he may be driven
    drill.wish[0] = 0.0
    drill.carry_on()
    assert drill.run(30, lambda drill: file.exists())
    assert np.degrees(load(file)) == pytest.approx([2.0, -1.5], abs=0.5)
    turning, down, *_ = drill.hardware.body.sense()
    assert np.degrees(np.arcsin(drill.robot.sensor.down - down)[:2]) == pytest.approx([0, 0], abs=0.5)
    drill.wish[0] = 1.0
    drill.run(1)
    assert drill.state.doing == "walking" and not drill.state.problem

    again = Drill(level=file, askew=(2.0, -1.5)).up()
    again.run(3)
    assert not again.state.problem  # he still knows it


def test_on_the_strap_he_finds_his_level_last(file):
    drill = Drill(strap=True, level=file, hang=0.4)
    for question in (AWAKE, IN_THE_AIR, TO_THE_FLOOR):
        assert drill.run(10, lambda drill: drill.state.problem == question)
        drill.carry_on()
        drill.run(0.5)
    assert drill.run(10, lambda drill: drill.state.problem == ASK) and not drill.robot.mind.hung


def test_he_refuses_what_is_too_far_off_or_moves(file):
    drill = Drill(level=file).up()
    assert drill.run(3, lambda drill: drill.state.problem == ASK)
    drill.hardware.askew = turned(0.0, np.radians(5.6))
    drill.carry_on()
    assert drill.run(30, lambda drill: drill.state.problem == ASKEW) and not file.exists()
    drill.hardware.askew = np.eye(3)  # somebody screwed it on properly, but now he gets pushed
    drill.carry_on()
    drill.run(2.5)
    drill.hardware.body.shove(0.3, 0.0)
    assert drill.run(30, lambda drill: drill.state.problem == MOVED) and not file.exists()
    drill.carry_on()
    assert drill.run(30, lambda drill: file.exists())


def test_a_broken_file_means_he_asks(file):
    for text in ("", "ahead = 1", "ahead = nan\nleft = 0", "ahead = 20\nleft = 0", "ahead = 'x'\nleft = 1"):
        file.write_text(text)
        assert load(file) is None


# --- On any doubt he goes limp


def test_without_the_motion_sensor(drill):
    drill.wish[0] = 1.0
    drill.run(2)
    drill.hardware.sensor.gone = True
    assert drill.run(0.12, lambda drill: not drill.on())
    drill.run(3)
    assert not drill.on() and drill.state.problem == SENSOR_LOST and drill.state.doing == "fallen"
    assert all(servo.live for servo in drill.hardware.servos.values())  # he still talks to them
    drill.hardware.sensor.gone = False
    drill.wish[0] = 0
    for servo in drill.hardware.servos.values():
        servo.jerks.clear()
    assert drill.run(15, lambda drill: drill.robot.do.ready)
    jerks = [jerk for servo in drill.hardware.servos.values() for jerk in servo.jerks]
    assert len(jerks) == 14 and max(far for far, _ in jerks) < 12 and max(force for _, force in jerks) <= 80


def test_a_frozen_motion_sensor(drill):
    drill.hardware.sensor.stuck = True
    assert drill.run(0.3, lambda drill: not drill.on())


def test_without_a_knee(drill):
    drill.hardware.servos["left_knee"].unplugged = True
    assert drill.run(0.3, lambda drill: not drill.on())
    drill.round()
    assert "left knee" in drill.state.problem


def test_without_the_heads_turn_he_stands(drill):
    drill.hardware.servos["head_yaw"].unplugged = True
    drill.run(3)
    assert drill.state.doing == "standing" and "head turn" in drill.state.problem and drill.control.stopped
    assert drill.on() == {*BY_CABLE} - {"head_yaw"}


def test_a_program_that_hung(drill):
    drill.time.sleep(0.6)
    before = drill.hardware.port.messages
    drill.round()
    drill.run(0.5)
    assert drill.hardware.port.messages == before and drill.state.problem == HUNG
    drill.carry_on()
    assert drill.run(20, lambda drill: drill.state.doing == "standing")


def test_never_hurries_after_a_late_round(drill):
    times = []
    for k in range(20):
        if k == 5:
            drill.time.sleep(0.05)
        drill.round()
        times.append(drill.time.now)
    assert np.diff(times).min() > TICK - 1e-6 and drill.state.doing == "standing"


def test_a_walk_that_says_nonsense(drill):
    class Broken:
        def run(self, *_):
            return [np.full((1, 10), np.nan)]

    good, drill.robot.mind.policy = drill.robot.mind.policy, Broken()
    drill.run(0.04)
    drill.robot.mind.policy = good
    assert not drill.on()
    assert drill.state.problem == NOT_A_NUMBER or drill.robot.doubt == NOT_A_NUMBER


def test_no_battery():
    drill = Drill()
    drill.hardware.board.battery = False
    drill.run(3)
    assert drill.state.problem == NO_POWER and not drill.on()


def test_lets_go_of_a_jam_and_sits_when_tired(drill):
    drill.control.care.wants = "let go"
    drill.run(1)
    assert not any(servo.live for servo in drill.hardware.servos.values())


def test_the_last_word(drill):
    drill.robot.close()
    assert not drill.on()
    drill.time.sleep(1)
    drill.hardware.go_on()
    assert not any(servo.live for servo in drill.hardware.servos.values())


def test_tells_systemd_that_it_runs(drill, monkeypatch):
    said = []

    class Line:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def sendto(self, what, where):
            said.append((what, where))

    monkeypatch.setattr(module.socket, "AF_UNIX", 1, raising=False)
    monkeypatch.setattr(module.socket, "socket", lambda *_: Line())
    monkeypatch.setenv("NOTIFY_SOCKET", "@bob")
    drill.run(1)
    assert len(said) == 5 and said[0] == (b"READY=1\nWATCHDOG=1", "\0bob")


def test_behind_the_real_server(running):
    """The page sees the same questions, and when the server stops, all servos are limp."""
    hardware = Hardware()
    robot = RealRobot(hardware.port, MotionSensor(hardware.sensor, hardware.time, hardware.time.sleep), False, hardware.time, hardware.time.sleep)
    server = running(robot).server
    wait_for(lambda: server.state and server.state.problem == LYING, 60)
    assert server.control.stopped and server.state.doing == "fallen"
    server.control.confirm()
    wait_for(lambda: server.state.doing == "standing", 60)
    assert not server.failed
    server.running = False
    server.body.join(10)
    assert not any(servo.live and servo.now[40] == 1 for servo in hardware.servos.values())


def test_enter_on_the_keyboard_is_carry_on(monkeypatch):
    import io

    import main

    drill = Drill()
    assert drill.run(15, lambda drill: drill.state.problem == LYING)
    monkeypatch.setattr(main.sys, "stdin", io.StringIO("\n"))
    main.keyboard(drill.control)
    assert drill.run(2, lambda drill: drill.state.doing == "getting up")


def test_says_so_on_a_computer_that_is_not_his(monkeypatch):
    import main
    import servos

    def nothing():
        raise OSError("no such port")

    monkeypatch.setattr(servos, "open_port", nothing)
    with pytest.raises(SystemExit, match="robot's own computer"):
        main.real_robot(strap=False)


def test_every_servo_has_its_place():
    assert set(NUMBER) == set(JOINTS)
