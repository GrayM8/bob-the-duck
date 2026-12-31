"""What his antennas do, and the headlamp."""

import math

import pytest

import antennas
from control import LIGHT_ALONE, Control
from extras import AGAIN, BREATH, EVERY, LEAN, TWITCH, Extras, Play
from pretend_servos import PretendPort, PretendServo, PretendTime
from robot import State
from servos import STORED


class Bench:
    def __init__(self):
        self.time, self.lamp = PretendTime(), []
        self.servos = []
        for about in antennas.SERVOS.values():
            self.servos.append(one := PretendServo(about["number"], "SCS0009", steps=500, volts=5.0))
            for setting in STORED["antennas"].values():
                if isinstance(setting, dict):
                    one.store(setting["register"], setting["value"], setting.get("bytes", 1))
            one.start()
        self.port, self.there = PretendPort(self.servos, self.time), True
        self.extras = Extras(lambda: self.port if self.there else None, self.lamp.append, self.time)

    def run(self, seconds, doing):
        """Where both were all the time, in degrees forward."""
        self.extras.doing, were = doing, []
        for _ in range(round(seconds / EVERY)):
            self.extras.step()
            self.time.sleep(EVERY)
            self.port.go_on()
            left, right = (servo.at for servo in self.servos)
            were.append((math.degrees((511 - left) * antennas.STEP), math.degrees((right - 511) * antennas.STEP)))
        return were

    def limp(self):
        return not any(servo.now[antennas.SWITCH] for servo in self.servos)


def test_calm_small_movements():
    play, before = Play(0), None
    most = 0.0
    for tick in range(3000):
        angles = play.step("standing", tick * EVERY)
        for name, angle in angles.items():
            most = max(most, abs(angle))
            if before:
                assert abs(angle - before[name]) < math.radians(7)  # 70 degrees a second at most, in a twitch
        before = angles
    assert math.degrees(TWITCH[0]) < math.degrees(most) <= math.degrees(TWITCH[0] + BREATH[0])


def test_what_they_do():
    bench = Bench()
    standing = bench.run(60, "standing")
    left, right = zip(*standing[20:])
    assert 6 < max(left) - min(left) < 24 and 6 < max(right) - min(right) < 24 and not bench.extras.warning
    walking = bench.run(5, "walking")[20:]
    assert all(abs(angle) < 0.5 for both in walking for angle in both)
    for doing in ("fallen", "getting up"):
        bench.run(1, doing)
        assert bench.limp()
    bench.run(3, "sitting")
    left, right = bench.run(1, "sitting")[-1]
    assert not bench.limp() and left == pytest.approx(math.degrees(LEAN["sitting"]), abs=6)


def test_carries_on_without_them():
    bench = Bench()
    bench.there = False
    bench.run(1, "standing")
    assert "adapter" in bench.extras.warning
    bench.there = True
    bench.run(AGAIN + 1, "standing")
    assert not bench.extras.warning and not bench.limp()

    def gone(*_):
        raise OSError("the cable came off")

    write, bench.port.write = bench.port.write, gone
    bench.run(1, "standing")
    assert "don't answer any more" in bench.extras.warning
    bench.port.write = write
    bench.run(AGAIN + 1, "standing")
    assert not bench.extras.warning


def test_one_missing_antenna():
    bench = Bench()
    bench.servos[0].mute = True
    bench.run(2, "standing")
    assert "left antenna" in bench.extras.warning and bench.servos[1].now[antennas.SWITCH] == 1


def test_the_lamp():
    bench = Bench()
    bench.extras.step()
    assert bench.lamp == [False]  # off at first, whatever it was
    bench.extras.light = True
    bench.extras.step()
    bench.extras.step()
    assert bench.lamp == [False, True] and bench.extras.lit

    def broken(_):
        raise OSError("no pinctrl")

    bench.extras.lamp, bench.extras.light = broken, False
    bench.extras.step()
    assert "headlamp" in bench.extras.warning


def test_all_off_at_the_end():
    bench = Bench()
    bench.extras.clock = __import__("time").monotonic
    bench.extras.doing, bench.extras.light = "standing", True
    bench.extras.start()
    bench.extras.close()
    assert bench.lamp[-1] is False and bench.limp()


def test_only_the_driver_switches_the_lamp_and_it_goes_out_alone():
    control, driver, other = Control(), object(), object()
    state = State("standing", 0, 0, 50, "", 20)
    control.take(driver, False, 0.0)
    control.switch_light(other, True)
    assert not control.light
    control.switch_light(driver, True)
    now = 0.0

    def run(seconds, driving):
        nonlocal now
        for _ in range(round(seconds / 0.05)):
            now += 0.05
            if driving:
                control.wish("app", [0, 0, 0], [0, 0], now)
            control.step(state, now)

    run(100, driving=True)
    assert control.light
    control.let_go(driver)
    run(LIGHT_ALONE - 1, driving=False)
    assert control.light
    run(2, driving=False)
    assert not control.light
