"""The driver for real servos, against pretend ones that lose bytes, garble answers, go silent and forget."""

import tomllib
from pathlib import Path

import pytest

import antennas
import servos as driver
from antennas import Antennas
from pretend_servos import PretendBoard, PretendPort, PretendServo, PretendTime
from servo_bus import Bus, NoAnswer, TooLate, message, pick
from servo_watch import HUNG, PLUGS, RAISE_OVER, START_FORCE
from servos import CHUNKS, JOINTS, LIMITS, NUMBER, STAND, STEP, STORED, SWITCH, Servos, to_angle, to_steps
from switch_on import SwitchOn

TICK = 0.02
LAY = 0.1  # rad, how every joint lies before he wakes up


class Robot:
    """All 14 behind the power board, and the control loop."""

    def __init__(self, **board):
        self.time, self.board = PretendTime(), PretendBoard(**board)
        self.at = {joint: PretendServo(NUMBER[joint], steps=to_steps(joint, LAY)) for joint in JOINTS}
        self.port = PretendPort(list(self.at.values()), self.time, self.board)
        self.servos = Servos(self.port, self.time)
        self.heard, self.goals, self.push = driver.Heard(False, dict.fromkeys(JOINTS)), dict.fromkeys(JOINTS, LAY), 1.0
        self.did, self.took = [], []

    def round(self):
        start = self.time.now
        self.do = self.servos.watch.step(start, self.heard)
        self.heard = self.servos.round(self.do, self.goals, self.push, on_feet=True)
        self.did.append(self.do)
        self.took.append(self.time.now - start)
        self.time.now = max(self.time.now, start + TICK)

    def run(self, seconds):
        first, end = len(self.did), self.time.now + seconds
        while self.time.now < end - TICK / 2:
            self.round()
        return self.did[first:]

    def angle(self, joint):
        return to_angle(joint, self.at[joint].at)


@pytest.fixture
def robot():
    """Up and ready."""
    robot = Robot()
    robot.run(4)
    assert robot.do.ready, robot.do
    return robot


# --- One message


def test_messages_look_like_the_maker_says():
    assert message(1, 1, b"") == bytes([255, 255, 1, 2, 1, 251])  # his example, a ping
    assert message(1, 2, bytes([0x38, 2])) == bytes([255, 255, 1, 4, 2, 0x38, 2, 0xBE])  # and where servo 1 is


def test_finds_answers_between_rubbish():
    good = message(14, 0, bytes([1, 2, 3]))
    broken = good[:-2] + bytes([good[-2] ^ 8, good[-1]])
    assert pick(b"\xff\x00\xff\xff" + good + b"\xff", {14: 3}) == ({14: (0, b"\1\2\3")}, set(), 1)
    assert pick(b"\xff" + broken + good, {14: 3}) == ({14: (0, b"\1\2\3")}, set(), 0)
    assert pick(broken, {14: 3}) == ({}, {14}, 9)
    assert pick(good[:-1], {14: 3}) == ({}, {14}, 8)
    assert pick(good, {14: 2})[:2] == ({}, set())  # an answer to something else
    assert pick(good, {15: 3})[:2] == ({}, set())


def test_does_not_take_its_own_words_for_an_answer():
    time, servo = PretendTime(), PretendServo(1)
    port = PretendPort([servo], time)
    port.echo = True
    bus = Bus(port, clock=time)
    assert bus.unpack(bus.read(1, 56, 2)) == 2048
    servo.mute = True
    with pytest.raises(NoAnswer):
        bus.read(1, 56, 2)
    assert bus.silent == {1: 1}


def test_numbers_of_both_kinds():
    low, high = Bus(None), Bus(None, high_first=True)
    assert low.pack(800, 2) == b"\x20\x03" and high.pack(800, 2) == b"\x03\x20"
    assert low.unpack(low.pack(-5, 2, sign=15), sign=15) == -5
    assert low.unpack(low.pack(300, 2, sign=10), sign=10) == 300


# --- The list of joints


def test_the_list_says_the_same_as_the_simulator():
    import simulated  # noqa: F401  it knows where training/ is
    import sim

    assert JOINTS != sim.JOINTS and set(JOINTS) == set(sim.JOINTS)  # the simulator has the neck in the middle
    assert LIMITS == sim.LIMITS
    assert STAND == {joint: sim.STAND.get(joint, 0.0) for joint in JOINTS}
    assert JOINTS == [joint for joints in PLUGS.values() for joint in joints]  # along the cables


def test_no_two_servos_share_a_number_and_none_keeps_the_one_it_came_with():
    numbers = [*NUMBER.values(), *(about["number"] for about in driver.MAP["antennas"].values() if isinstance(about, dict))]
    assert len({*numbers}) == 16 and 1 not in numbers and max(numbers) < 0xFD


def test_steps_and_angles():
    for joint in JOINTS:
        assert to_steps(joint, 0.0) == 2048
        assert to_angle(joint, to_steps(joint, 0.3)) == pytest.approx(0.3, abs=STEP)
    # Looking at its horn, the right knee's turns clockwise when the knee bends, and so does the count
    assert to_steps("right_knee", 1.0) > 2048 > to_steps("left_knee", 1.0)


def test_every_setting_is_sent_in_its_order():
    file = tomllib.loads((Path(driver.__file__).parent / "servo_settings.toml").read_text(encoding="utf-8"))
    del file["stored"]
    sent = [register + k for register, values in CHUNKS for k in range(len(values))]
    first = {name: sent.index(setting["register"] if isinstance(setting["register"], int) else 26) for name, setting in file.items()}
    assert sorted(first, key=first.get) == sorted(file, key=lambda name: file[name]["order"])
    values = {register + k: value for register, values in CHUNKS for k, value in enumerate(values)}
    assert values[55] == 1 and values[21] == 20 and values[36] == 50 and values[48] == values[49] == 0


# --- All 14


def test_wakes_up_without_a_jerk(robot):
    assert not robot.port.unpowered  # nothing but questions until they have power
    for joint, servo in robot.at.items():
        far, force = servo.jerks[0]
        assert far <= 1 and force == round(800 * START_FORCE)
        assert len(servo.jerks) == 1
        assert servo.get(48) == 800 and servo.now[21] == 20 and servo.now[36] == 50 and servo.now[55] == 1
        assert servo.stored[21] == 32 and servo.stored[36] == 80  # nothing was stored
        assert robot.angle(joint) == pytest.approx(LAY, abs=STEP)


def test_the_force_grows_evenly():
    robot, force = Robot(), []
    while not (force and robot.do.ready):
        robot.round()
        if robot.do.hold:
            force.append(robot.at["left_knee"].get(48))
    assert force == sorted(force) and max(b - a for a, b in zip(force, force[1:])) < 10
    assert len(force) * TICK == pytest.approx(RAISE_OVER, abs=0.1)


def test_goals_reach_the_joints_and_never_leave_their_range(robot):
    robot.goals = dict(STAND) | {"head_yaw": 9.0, "left_knee": -9.0}
    robot.run(0.1)
    assert robot.servos.readings["right_hip_pitch"].speed > 1 and robot.servos.readings["left_knee"].speed < -1
    robot.run(1.4)
    assert robot.angle("right_hip_pitch") == pytest.approx(STAND["right_hip_pitch"], abs=2 * STEP)
    assert robot.angle("head_yaw") == pytest.approx(LIMITS["head_yaw"][1], abs=2 * STEP)
    assert robot.angle("left_knee") == pytest.approx(LIMITS["left_knee"][0], abs=2 * STEP)


def test_less_force_for_getting_up_and_none_in_a_fall(robot):
    robot.push = 0.75
    robot.round()
    assert {servo.get(48) for servo in robot.at.values()} == {600}
    robot.push = 0.0
    robot.run(1)
    assert {(servo.get(48), servo.now[40]) for servo in robot.at.values()} == {(0, 1)}  # on, so the motors brake
    assert not any(robot.servos.forgot.values())


def test_says_everything_it_knows(robot):
    knee = robot.at["left_knee"]
    knee.celsius, knee.volts, knee.trouble = 51, 11.4, 0b100100
    robot.round()
    said = robot.servos.readings["left_knee"]
    assert (said.celsius, said.volts, said.trouble) == (51, 11.4, ("too hot", "let go"))
    assert said.load == 0.2 and said.amps == pytest.approx(50 * 0.0065) and said.from_battery == pytest.approx(0.065)
    assert robot.heard.volts["left_knee"] == 11.4


def test_a_round_leaves_time_to_think(robot):
    robot.took.clear()
    robot.run(1)
    print(f"a round takes {1000 * max(robot.took):.1f} ms")
    assert max(robot.took) < 0.006
    for joint in PLUGS["left hip"]:
        robot.at[joint].unplugged = True
    robot.run(0.15)
    print(f"{1000 * max(robot.took):.1f} ms when a hip goes silent, and {1000 * robot.took[-1]:.1f} from then on")
    assert max(robot.took) < 0.015 and robot.took[-1] < 0.009


# --- What goes wrong


def test_the_other_kinds_of_trouble_on_the_wire():
    """A lost byte in a thousand and a wrong bit in every hundredth answer: he stays up, and it gets counted."""
    robot = Robot()
    robot.port.lose, robot.port.garble, robot.port.echo = 0.001, 0.01, True
    robot.run(6)
    assert robot.do.ready
    assert all(do.ready and not do.problem for do in robot.run(60))
    bus = robot.servos.bus
    share = (sum(bus.silent.values()) + sum(bus.garbled.values())) / sum(bus.asked.values())
    assert 0.01 < share < 0.06
    assert sum(bus.garbled.values()) > 100
    assert not any(len(servo.jerks) > 1 for servo in robot.at.values())


def test_a_wrong_answer_with_the_right_checksum(robot):
    knee, before = robot.at["left_knee"], robot.at["left_knee"].at
    knee.at = before + 1500
    robot.round()
    assert robot.heard.angles["left_knee"] is None and robot.servos.jumps["left_knee"] == 1
    knee.at = before
    robot.round()
    assert robot.heard.angles["left_knee"] == pytest.approx(LAY, abs=2 * STEP)


def test_a_silent_knee_lets_him_down(robot):
    robot.at["left_knee"].mute = True
    did = robot.run(0.3)
    assert "left knee" in did[-1].problem and not did[-1].ready
    assert all(servo.now[40] == 0 for servo in robot.at.values() if not servo.mute)


def test_a_silent_head_servo_is_woken_alone(robot):
    turn = robot.at["head_yaw"]
    turn.unplugged = True
    robot.run(1)
    assert robot.do.ready and robot.do.apart and "head yaw" in robot.do.problem
    others = {joint: list(servo.jerks) for joint, servo in robot.at.items() if joint != "head_yaw"}
    turn.unplugged, turn.at = False, to_steps("head_yaw", -0.4)
    robot.goals = robot.goals | {"head_yaw": 0.5}
    robot.run(1.5)
    assert turn.jerks[-1] == (pytest.approx(0, abs=1), 80)  # it holds its own place first, with little force
    way = [turn.at]
    while robot.do.problem:
        robot.round()
        way.append(turn.at)
    assert max(abs(b - a) for a, b in zip(way, way[1:])) * STEP < 0.6 * TICK  # and then goes slowly
    assert robot.angle("head_yaw") == pytest.approx(0.5, abs=2 * STEP)
    assert others == {joint: servo.jerks for joint, servo in robot.at.items() if joint != "head_yaw"}


def test_a_servo_that_started_again_gets_its_settings_back(robot):
    ankle = robot.at["right_ankle"]
    ankle.start()  # its volts dipped for a moment
    robot.run(0.4)
    assert robot.servos.forgot["right_ankle"] == 1 and sum(robot.servos.forgot.values()) == 1
    assert ankle.now[21] == 20 and ankle.now[40] == 1 and ankle.get(48) == 800
    assert robot.do.ready


def test_two_with_the_same_number():
    robot = Robot()
    robot.at["left_ankle"].store(5, NUMBER["left_knee"])
    robot.at["left_ankle"].at += 300
    robot.run(4)
    assert not robot.do.ready and "left ankle" in robot.do.problem
    assert robot.servos.bus.garbled[NUMBER["left_knee"]] > 50


@pytest.mark.parametrize("pause", [0.3, 0.6, 3.0])
def test_a_program_that_hung_does_not_go_on(robot, pause):
    before = robot.port.messages
    robot.time.sleep(pause)
    robot.round()
    assert robot.port.messages == before and robot.do.problem == HUNG
    for servo in robot.at.values():
        servo.jerks.clear()
    robot.run(6)
    assert robot.do.ready and not robot.port.unpowered
    assert all(far <= 1 and force == 80 for servo in robot.at.values() for far, force in servo.jerks)


def test_a_pause_in_the_middle_of_a_round(robot):
    """The program looked at the clock, but this message is late: nothing of the rest goes out."""
    write, left = robot.port.write, [2]

    def slow(said):
        write(said)
        left[0] -= 1
        if not left[0]:
            robot.time.sleep(0.5)

    robot.port.write = slow
    before = robot.port.messages
    robot.round()
    assert robot.port.messages == before + 2
    robot.port.write = write
    robot.round()
    assert not robot.do.switch and robot.do.problem == HUNG


def test_stop_is_the_last_word(robot):
    robot.servos.stop()
    assert all(servo.now[40] == 0 for servo in robot.at.values())
    robot.time.sleep(1)
    robot.port.go_on()
    assert not any(servo.live for servo in robot.at.values())


def test_the_bus_says_nothing_when_it_may_not():
    port = PretendPort([PretendServo(1)], PretendTime())
    with pytest.raises(TooLate):
        Bus(port, may_send=lambda: False).write_many(SWITCH, {1: b"\1"})
    assert not port.messages


# --- The antennas


@pytest.fixture
def ears():
    time, both = PretendTime(), []
    for about in antennas.SERVOS.values():
        both.append(PretendServo(about["number"], "SCS0009", steps=500, volts=5.0))
        for name, one in STORED["antennas"].items():
            if name != "middle":
                both[-1].store(one["register"], one["value"], one.get("bytes", 1))
        both[-1].start()
    port = PretendPort(both, time, timeout=0.01)
    return Antennas(port, time), both, time, port


def test_antennas_wake_up_and_turn(ears):
    ears, (left, right), time, port = ears
    ears.wake()
    assert not ears.problems and all(servo.jerks[0][0] == 0 for servo in (left, right))
    ears.turn(left_antenna=0.5, right_antenna=0.5)
    time.sleep(2)
    port.go_on()
    assert right.at - 511 == 511 - left.at == pytest.approx(0.5 / antennas.STEP, abs=1)  # both forward
    ears.turn(left_antenna=9, right_antenna=-9)
    time.sleep(3)
    port.go_on()
    assert left.at == right.at == 307


@pytest.mark.parametrize("wrong", ["missing", "12 V", "no limits", "a big one"])
def test_a_wrong_antenna_stays_limp(ears, wrong):
    ears, (left, right), time, port = ears
    if wrong == "missing":
        left.mute = True
    elif wrong == "12 V":
        left.volts = 12.1
    elif wrong == "no limits":
        left.store(11, 1003, 2)
        left.start()
    else:
        port.servos[0] = left = PretendServo(left.number)
    ears.wake()
    ears.turn(left_antenna=0.5, right_antenna=0.5)
    assert list(ears.problems) == ["left_antenna"] and not left.now[40] and right.now[40] == 1


# --- The program for the first switch-on


def test_the_first_switch_on(capsys):
    robot = Robot()
    program = SwitchOn(robot.servos, stand=True)
    end = 0.0
    while robot.time.now < 10:
        end += TICK
        program.round()
        robot.time.now = max(robot.time.now, end)
        if program.said == "All 14 are up.":
            assert max(abs(program.goals[joint] - robot.angle(joint)) for joint in JOINTS) < 0.05
    assert robot.angle("left_knee") == pytest.approx(STAND["left_knee"], abs=2 * STEP)
    assert capsys.readouterr().out.splitlines() == ["Waking them up.", "All 14 are up."]
    assert program.show().startswith("14 of 14 answer, 12.0 V")

    robot.board.battery = False
    with pytest.raises(SystemExit, match="no power"):
        for _ in range(500):
            program.round()
            robot.time.sleep(TICK)
