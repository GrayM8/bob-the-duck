"""The driver for the motion sensor, with a pretend one that comes off, freezes, holds the wire down and lies."""

import math

import numpy as np
import pytest

from motion_sensor import FREEZE, LOST, MotionSensor, Trouble, axes, try_it
from pretend_sensor import PretendSensor
from pretend_servos import PretendTime

TICK = 0.02


@pytest.fixture
def pair():
    time = PretendTime()
    pretend = PretendSensor(time)
    sensor = MotionSensor(pretend, time, time.sleep)
    sensor.start()
    run(sensor, pretend, 0.1)
    return sensor, pretend


def run(sensor, pretend, seconds, turning=(0, 0, 0)):
    """The body turns like this, and he looks 50 times a second."""
    turning = np.array(turning, float)
    for _ in range(round(seconds / TICK)):
        sensor.clock.sleep(TICK)
        down = pretend.down - np.cross(turning, pretend.down) * TICK
        pretend.feel(turning, down / np.linalg.norm(down))
        motion = sensor.read()
    return motion


def test_hangs_upside_down():
    assert np.linalg.det(axes()) == 1  # a real way to screw it on, no mirror
    assert (axes() @ [0, 0, 1]).tolist() == [0, 0, -1]


@pytest.mark.parametrize("points", [1, -1])
def test_says_what_the_body_does(points):
    time = PretendTime()
    pretend = PretendSensor(time)
    pretend.gravity_is = points
    sensor = MotionSensor(pretend, time, time.sleep)
    sensor.start()
    assert run(sensor, pretend, 0.1).age == 0
    for turning in ([0, 0.5, 0], [0.7, 0, 0], [0.3, -0.4, 1.5]):
        motion = run(sensor, pretend, 0.8, turning)
        assert motion.age == 0 and motion.turning == pytest.approx(turning, abs=0.01)
        assert motion.down == pytest.approx(pretend.down, abs=0.001)
        assert np.linalg.norm(motion.down) == pytest.approx(1)


def test_forward_is_forward(pair):
    motion = run(*pair, 1, turning=[0, 0.5, 0])  # beak down
    assert motion.down[0] == pytest.approx(math.sin(0.5), abs=0.01)


def test_the_same_as_in_the_simulator():
    """What Bob's own sense() says goes through the pretend sensor and comes out the same."""
    import simulated  # noqa: F401  it knows where training/ is
    from sim import Bob

    bob, time = Bob(), PretendTime()
    pretend = PretendSensor(time)
    sensor = MotionSensor(pretend, time, time.sleep)
    sensor.start()
    bob.drive(0.25)
    off = []
    for tick in range(200):
        if tick == 100:
            bob.shove(sideways=1.0)
        bob.tick()
        time.sleep(TICK)
        turning, down, *_ = bob.sense()
        pretend.feel(turning, down)
        motion = sensor.read()
        if tick > 5:
            assert motion.age == 0
            off.append((np.abs(motion.turning - turning).max(), np.abs(motion.down - down).max()))
    assert np.max(off, axis=0) == pytest.approx([0, 0], abs=0.01)


def test_waits_until_he_is_still_before_it_believes_anything():
    time = PretendTime()
    pretend = PretendSensor(time)
    sensor = MotionSensor(pretend, time, time.sleep)
    sensor.start()
    assert run(sensor, pretend, 0.5, turning=[0, 1, 0]).age > LOST
    pretend.shake = np.array([0.4, 0.0, 0.0])
    assert run(sensor, pretend, 0.5).age > LOST
    pretend.shake = np.zeros(3)
    assert run(sensor, pretend, 0.1).age == 0


def test_a_plug_that_comes_off_and_back(pair):
    sensor, pretend = pair
    pretend.gone = True
    motion = run(sensor, pretend, 0.04)
    assert motion.age == pytest.approx(0.04, abs=0.002) and motion.down[2] < -0.99  # the last one, for a moment
    assert run(sensor, pretend, 1).age > 1
    pretend.gone = False
    pretend.power_on()
    assert run(sensor, pretend, 0.1).age == 0
    assert sensor.count["no answer"] > 40 and sensor.count["started again"] >= 1


def test_a_sensor_that_holds_the_wire_down(pair):
    sensor, pretend = pair
    pretend.holds = 7
    assert run(sensor, pretend, 0.06).age > 0
    assert run(sensor, pretend, 0.2).age == 0


def test_a_frozen_sensor(pair):
    sensor, pretend = pair
    pretend.stuck = True
    motion = run(sensor, pretend, FREEZE * TICK + 0.04)
    assert motion.age > LOST
    pretend.stuck = False
    assert run(sensor, pretend, 0.2).age == 0


def test_a_sensor_that_lost_its_power_for_a_moment(pair):
    sensor, pretend = pair
    pretend.power_on()  # it answers, but does nothing any more
    assert run(sensor, pretend, 0.08).age > LOST
    assert run(sensor, pretend, 0.2).age == 0


def test_down_that_jumps(pair):
    sensor, pretend = pair
    pretend.feel([0, 0, 0], [1, 0, 0])
    sensor.clock.sleep(TICK)
    assert sensor.read().down[2] < -0.99 and sensor.count["strange"] == 1
    pretend.feel([0, 0, 0], [0, 0, -1])
    sensor.clock.sleep(TICK)
    assert sensor.read().age == 0


def test_wrong_bits_never_get_far(pair):
    sensor, pretend = pair
    pretend.garbage = 0.02
    worst, late = 0.0, 0
    for _ in range(3000):
        motion = run(sensor, pretend, TICK)
        worst, late = max(worst, np.arccos(np.clip(-motion.down[2], -1, 1))), late + (motion.age > LOST)
    print(f"most wrong {math.degrees(worst):.0f} degrees, lost {late} of 3000 rounds, {dict(sensor.count)}")
    assert worst < 0.5 and late < 30


def test_a_wrong_or_missing_sensor():
    time = PretendTime()
    pretend = PretendSensor(time)
    pretend.now[0x0F] = 0x6C
    with pytest.raises(Trouble, match="calls itself 0x6c"):
        MotionSensor(pretend, time, time.sleep).start()
    pretend.gone = True
    with pytest.raises(OSError):
        MotionSensor(pretend, time, time.sleep).start()


# --- Tilting him by hand


def person(pretend, wrong=False):
    """Does what the program asks, and the sensor may be screwed on the wrong way."""
    if wrong:
        pretend.axes = np.diag([1.0, 1.0, 1.0])

    def ask(please):
        lean = math.sin(0.7), math.cos(0.7)
        if "beak" in please:
            pretend.feel([0, 0, 0], [lean[0], 0, -lean[1]])
        elif "to his own left" in please:
            pretend.feel([0, 0, 0], [0, lean[0], -lean[1]])
        elif "quarter turn" in please:
            pretend.feel([0, 0, math.pi / 8], [0, 0, -1])
        else:
            pretend.feel([0, 0, 0], [0.02, 0, -0.9998])
        return ""

    return ask


def test_the_check_by_hand():
    time, said = PretendTime(), []
    pretend = PretendSensor(time)
    assert try_it(MotionSensor(pretend, time, time.sleep), person(pretend), said.append)
    assert "leans 1.1 degrees forward" in " ".join(said) and "Right: he turned" in said[-1]


def test_the_check_finds_a_sensor_that_sits_wrong():
    time, said = PretendTime(), []
    pretend = PretendSensor(time)
    assert not try_it(MotionSensor(pretend, time, time.sleep), person(pretend, wrong=True), said.append)
    assert sum("WRONG" in line for line in said) >= 3 and "Don't let him walk" in said[-1]
