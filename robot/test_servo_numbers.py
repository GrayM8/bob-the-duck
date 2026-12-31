"""Giving servos their numbers, with pretend servos and a pretend person. Whatever is plugged in wrong: nothing may be
written to it."""

import random

import pytest

import antennas
import servo_numbers
from pretend_servos import PretendPort, PretendServo, PretendTime
from servo_bus import NoAnswer
from servo_numbers import CALLED, MARGIN, NEAR, Bench, Wrong, run
from servos import JOINTS, LIMITS, MAP, NUMBER, STEP, STORED, to_steps


class Person:
    """Reads what the program says, answers, and does what it asks."""

    def __init__(self, *servos, small=False):
        self.time, self.heard = PretendTime(), []
        self.port = PretendPort(list(servos), self.time, timeout=0.01)
        self.bench = Bench(self.port, small, self.ask, self.heard.append, self.time, self.time.sleep)
        self.says = {"Which way": "c"}
        self.does = {}

    def ask(self, what: str) -> str:
        self.heard.append(what)
        if "pull the charger's round plug" in what:
            for servo in self.port.servos:
                servo.live = False
        for begin, do in self.does.items():
            if begin in what:
                do()
        self.port.go_on()
        return next((answer for begin, answer in self.says.items() if begin in what), "")


def new(**more) -> PretendServo:
    return PretendServo(steps=700, volts=more.pop("volts", 12.4), **more)


def was_written(servo: PretendServo) -> bool:
    fresh = PretendServo(servo.stored[5], servo.kind)
    return servo.stored != fresh.stored or bool(servo.jerks)


@pytest.mark.parametrize("joint", JOINTS)
def test_a_new_servo_gets_everything(joint):
    servo = new()
    person = Person(servo)
    person.bench.one(joint, first=joint == JOINTS[0])
    assert servo.stored[5] == NUMBER[joint] and servo.stored[7] == 0 and servo.stored[33] == 0
    least, most = (int.from_bytes(servo.stored[at : at + 2], "little") for at in (9, 11))
    ends = sorted(to_steps(joint, angle) for angle in LIMITS[joint])
    assert least < ends[0] and most > ends[1]
    assert (ends[0] - least) * STEP == pytest.approx(MARGIN, abs=STEP) == pytest.approx((most - ends[1]) * STEP, abs=STEP)
    assert int.from_bytes(servo.stored[16:18], "little") == 800
    assert servo.stored[21] == 32 and servo.stored[36] == 80  # what he writes at every start isn't stored
    assert abs(servo.at - 2048) <= 2 and not servo.now[40]  # in the middle, and limp
    assert all(far <= 1 and force <= 300 for far, force in servo.jerks)
    assert f"number {NUMBER[joint]}, {MAP['joints'][joint]['called']}" in person.heard[-1]
    assert not any("NOTE" in line for line in person.heard)


def test_all_14_in_a_row():
    person, todo = Person(), [new() for _ in JOINTS]
    done = list(todo)

    def next_one():
        person.port.servos[:] = [todo.pop(0)]

    person.does["new servo"] = next_one
    jobs = {name: lambda name=name: person.bench.one(CALLED[name]) for name in CALLED}
    assert run(person.bench, jobs, "Plug in a new servo.") == 14
    assert [servo.stored[5] for servo in done] == list(NUMBER.values())
    assert not any("STOP" in line for line in person.heard)


@pytest.mark.parametrize(
    "words, small, numbers",
    [
        (["--from", "head turn"], False, [33, 34]),
        (["--only", "left knee"], False, [14]),
        (["--only", "right antenna"], True, [42]),
        (["--from", "left antenna"], True, [41, 42]),
        (["--antennas"], True, [41, 42]),
    ],
)
def test_the_options(monkeypatch, capsys, words, small, numbers):
    done, servos = [], [new(kind="SCS0009" if small else "STS3215", volts=5.0 if small else 12.4) for _ in numbers]
    person = Person()

    def next_one():
        done.append(servos.pop(0))
        person.port.servos[:] = done[-1:]

    person.does["nothing else"] = next_one
    monkeypatch.setattr(servo_numbers, "the_port", lambda name: person.port)
    monkeypatch.setattr(servo_numbers, "Bench", lambda port, small: Bench(port, small, person.ask, person.heard.append, person.time, person.time.sleep))
    monkeypatch.setattr("sys.argv", ["servo_numbers.py", "COM5", *words])
    servo_numbers.main()
    assert [servo.stored[5] for servo in done] == numbers
    assert f"{len(numbers)} of {len(numbers)} done." in capsys.readouterr().out


def test_two_new_ones_at_once():
    both = new(), new()
    both[1].at = 1200.0
    with pytest.raises(Wrong, match="Either two servos"):
        Person(*both).bench.one("left_knee")
    assert not any(map(was_written, both))


def test_two_with_different_numbers():
    both = new(), new(number=14)
    with pytest.raises(Wrong, match="number 1 and 14"):
        Person(*both).bench.one("left_ankle")
    assert not any(map(was_written, both))


def test_an_antenna_servo_at_12_volts():
    servo = new(kind="SCS0009")
    with pytest.raises(Wrong, match="PULL THE CHARGER NOW"):
        Person(servo).bench.one("left_knee")
    assert not was_written(servo)


def test_an_antenna_servo_at_5_volts_isn_t_a_big_one_and_the_other_way_round():
    small, big = new(kind="SCS0009", volts=5.0), new(volts=5.0)
    with pytest.raises(Wrong, match="isn't a big one"):
        Person(small).bench.one("left_knee")
    with pytest.raises(Wrong, match="isn't an antenna servo"):
        Person(big, small=True).bench.antenna("left_antenna")
    assert not was_written(small) and not was_written(big)


@pytest.mark.parametrize("volts", [5.0, 7.4, 13.5])
def test_the_wrong_volts(volts):
    servo = new(volts=volts)
    with pytest.raises(Wrong, match="should get 9 to 13"):
        Person(servo).bench.one("left_knee")
    assert not was_written(servo)


def test_nobody_there():
    with pytest.raises(Wrong, match="No servo answers"):
        Person().bench.one("left_knee")


def test_one_that_has_a_number_already():
    knee = new(number=14)
    with pytest.raises(Wrong, match="number 14, the left knee servo"):
        Person(knee).bench.one("left_ankle")
    assert not was_written(knee)
    Person(knee).bench.one("left_knee")  # once more is fine
    Person(knee).bench.one("left_ankle", again=True)
    assert knee.stored[5] == 15


def test_one_that_does_not_keep_it():
    servo = new()
    write = servo.write
    servo.write = lambda register, values: register == 11 or write(register, values)
    with pytest.raises(Wrong, match="didn't keep most"):
        Person(servo).bench.one("left_knee")


def test_one_that_is_stuck():
    servo = new()
    servo.stuck, servo.trouble = True, 32
    with pytest.raises(Wrong, match="steps are missing \\(let go\\)"):
        Person(servo).bench.one("left_knee")


def test_one_that_counts_its_speed_otherwise():
    servo = new()
    servo.speed_unit = 50
    person = Person(servo)
    person.bench.one("left_knee")
    assert any("NOTE: it moves at" in line for line in person.heard) and servo.stored[5] == 14


def test_one_that_turns_the_other_way():
    person = Person(new())
    person.says["Which way"] = "a"
    with pytest.raises(Wrong, match="counts_up"):
        person.bench.one("left_hip_yaw", first=True)


def test_one_that_did_not_lose_its_power():
    servo = new()
    person = Person(servo)
    servo.start = lambda: setattr(servo, "live", True)
    with pytest.raises(Wrong, match="really lose its power"):
        person.bench.one("left_hip_yaw", first=True)


def test_garbled_answers_never_get_a_servo_written_wrong():
    for seed in range(20):
        servo = new()
        person = Person(servo)
        person.port.garble, person.port.dice = 0.05, random.Random(seed)
        try:
            person.bench.one("left_knee")
        except (Wrong, NoAnswer):
            pass
        person.port.garble = 0.0
        person.bench.one("left_knee", again=True)
        assert servo.stored[5] == 14


def test_moving_one_to_try_it():
    neck = new(number=NUMBER["neck_pitch"])
    person = Person(neck)
    way = []
    person.bench.sleep = lambda seconds: (way.append(neck.at), person.time.sleep(seconds))
    neck.at = 2100.0
    person.bench.move("neck_pitch")
    assert min(way) < 2048 - 160 and max(way) > 2048 + 160 and abs(neck.at - 2048) <= 2 and not neck.now[40]
    with pytest.raises(Wrong, match="number 31, not the head nod"):
        person.bench.move("head_pitch")


@pytest.mark.parametrize("tooth", [-20, 0, 25])
def test_an_antenna(tooth):
    servo = new(kind="SCS0009", volts=5.0)
    person = Person(servo, small=True)
    person.does["exactly upright"] = lambda: setattr(servo, "at", 511.0 + tooth)
    person.bench.antenna("right_antenna")
    assert servo.stored[5] == antennas.SERVOS["right_antenna"]["number"]
    assert int.from_bytes(servo.stored[9:11], "big") == 307 + tooth and int.from_bytes(servo.stored[11:13], "big") == 715 + tooth
    assert int.from_bytes(servo.stored[16:18], "big") == 500 and servo.stored[39] == STORED["antennas"]["let_go_above"]["value"]
    servo.start()
    ears = antennas.Antennas(person.port, person.time)
    ears.wake()
    assert list(ears.problems) == ["left_antenna"] and ears.middle == {"right_antenna": 511 + tooth}


def test_an_antenna_on_the_wrong_tooth():
    servo = new(kind="SCS0009", volts=5.0)
    person = Person(servo, small=True)
    person.does["exactly upright"] = lambda: setattr(servo, "at", 560.0)
    with pytest.raises(Wrong, match="another tooth"):
        person.bench.antenna("left_antenna")
    assert NEAR == 12
