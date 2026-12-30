"""Does the bench recipe find a servo's numbers? Tried on simulated ones that differ from ours."""

from dataclasses import replace

import numpy as np
import pytest

from bench import ANGLE, BENDS, GOAL, LOCK, MIDDLE, P, Bench, PretendServo, RealServo, bend, sacrifice
from servo import Servo

OTHERS = [
    {"kt": 2.4, "ohms": 3.8, "friction": 0.17, "loss": 0.26, "inertia": 0.026},
    {"kt": 2.0, "ohms": 4.4, "friction": 0.10, "loss": 0.12, "loss_square": 0.2, "drag": 0.04},
    {"kt": 1.6, "ohms": 2.4, "friction": 0.20, "loss": 0.4, "inertia": 0.019},
]


@pytest.mark.parametrize("numbers", OTHERS)
def test_finds_the_numbers(numbers):
    real = replace(Servo(), start_friction=0.0, **numbers)
    bus = PretendServo(real)
    bench = Bench(bus, idle_amps=real.idle_amps)
    bus.hang(0.03, 0.0002, stop=0.05)
    bench.held_still()
    bus.hang()
    bench.spinning()
    bench.starting()
    hangs_off = 0.05  # rad, the gears hold the arm there

    def swap(load):
        bus.hang(load, 0.02)
        bus.angle = bus.aim = hangs_off

    bench.slow_lifts([1.5, 0.8], swap)
    found = bench.found
    assert found.ohms == pytest.approx(real.ohms, rel=0.06)
    assert found.kt == pytest.approx(real.kt, rel=0.04)
    assert found.inertia == pytest.approx(real.inertia, rel=0.15)
    assert found.friction == pytest.approx(real.friction, abs=0.04)
    for load in (0.5, 1.4):  # what counts is what the gears lose, not how it is split up
        lost = real.held_back(load, 0.35)
        assert found.servo().held_back(load, 0.35) == pytest.approx(lost, rel=0.12)


def test_notices_a_servo_that_takes_more_current():
    arm = (1.5, 0.0225)
    for ohms, same in ((Servo().ohms, True), (Servo().ohms / 2, False)):
        real = replace(Servo(), kt=Servo().kt * (ohms / Servo().ohms), ohms=ohms)  # as strong for each volt
        bus = PretendServo(real)
        bus.hang(*arm)
        measured, expected = Bench(bus, idle_amps=real.idle_amps).moving(*arm, seconds=10)
        assert (abs(measured / expected - 1) < 0.15) == same


def test_settings_and_stall_protection():
    bus = PretendServo(Servo())
    bus.stored[P] = 32
    bench = Bench(bus)
    assert bench.settings_survive(bus.cut_power)
    assert bus.read(P) == [32] and bus.read(LOCK) == [0]
    bus.hang(0.03, 0.0002, stop=0.05)
    assert not bench.lets_go(80)
    assert bench.lets_go(50)


def test_knows_whether_it_brakes():
    braking, coasting = Bench(PretendServo(Servo())).brakes()
    assert 0 < braking < 0.6 * coasting


def test_finds_what_the_gears_take():
    def please(text, *arm):
        bus.hang(*arm)

    bus = PretendServo(Servo())
    assert sacrifice(Bench(bus), please, times=2) is None  # these never break
    for weakest in (2.5, 3.0):
        bus = PretendServo(Servo())
        bus.weakest = weakest
        assert weakest < sacrifice(Bench(bus), please, times=2) < weakest + 1.0
    bus = PretendServo(Servo())
    bus.weakest = 1.0  # gives way at the first, gentle swing
    assert sacrifice(Bench(bus), please, times=2) == 0.0


class Wire:
    """A serial port with a servo's registers at the other end, to check the protocol."""

    def __init__(self):
        self.memory, self.sent, self.back = bytearray(90), [], b""

    def reset_input_buffer(self):
        self.back = b""

    def write(self, packet):
        assert packet[:2] == b"\xff\xff" and packet[3] == len(packet) - 4
        assert ~sum(packet[2:-1]) & 255 == packet[-1]
        order, start, rest = packet[4], packet[5], packet[6:-1]
        answer = b""
        if order == 2:
            answer = bytes(self.memory[start : start + rest[0]])
        else:
            self.memory[start : start + len(rest)] = rest
        body = [packet[2], len(answer) + 2, 0, *answer]
        self.back = bytes([255, 255, *body, ~sum(body) & 255])

    def read(self, count):
        return self.back[:count]


def test_counts_the_bends_until_the_cable_breaks():
    bus = PretendServo(Servo())
    bus.hang(0.03, 0.0002)
    bench = Bench(bus)
    assert bend(bench, times=3) is None
    read, left = bus.read, [9]
    bench.set_up = lambda: None  # so that only its own questions count

    def breaks(*registers):
        left[0] -= 1
        if left[0] < 0:
            raise ConnectionError
        return read(*registers)

    bus.read = breaks
    assert bend(bench, times=30) == 4  # it asks twice for each bend


def test_speaks_the_servos_language():
    servo = object.__new__(RealServo)
    servo.port, servo.number = Wire(), 1
    servo.write(GOAL, -100)
    assert int.from_bytes(servo.port.memory[42:44], "little") == MIDDLE - 100
    servo.port.memory[ANGLE : ANGLE + 2] = (MIDDLE + 7).to_bytes(2, "little")
    servo.port.memory[60:62] = (250 | 1 << 10).to_bytes(2, "little")
    assert servo.read(ANGLE, 60) == [7, -250]
    assert np.isclose(servo.read(62)[0], 0)
