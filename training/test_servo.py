"""Is the measured servo in servo.py put together right? Whether it moves like a real one is
checked against recordings, which are too big for here: uv run servo_data.py"""

import tomllib

import mujoco
import numpy as np
import pytest

from servo import SETTINGS, Battery, Servo, Servos, settings
from sim import JOINTS, Bob, build_model, our_robot

SERVO = Servo()


def lifts(volts: float, duty: float) -> tuple[float, float]:
    """The most N·m it can still push from standstill, and the A it takes from the supply."""
    motor = SERVO.most(duty, volts)
    loads = np.linspace(0, motor, 5000)
    push = loads[motor - loads > SERVO.held_back(loads, 0.0)].max()
    return push, SERVO.watts(motor, 0.0) / volts


def runs_free(volts: float) -> tuple[float, float]:
    """rad/s without a load, and A."""
    speeds = np.linspace(0.1, 8, 5000)
    motor = SERVO.most(1.0, volts) - SERVO.braking * speeds
    left = motor - SERVO.held_back(0.0, speeds) - SERVO.drag * speeds
    speed = speeds[left > 0].max()
    motor = SERVO.most(1.0, volts) - SERVO.braking * speed
    return speed, SERVO.watts(motor, speed) / volts + SERVO.idle_amps


def test_pushes_like_a_real_one_on_a_scale():
    # Robonine: 3.3 kgf at 2.8 A and, with half the torque limit, 2.2 kgf at 0.75 A, on 10 cm.
    # The maker promises 30 kg·cm at 2.7 A, give or take 10 %.
    push, amps = lifts(12, 1.0)
    assert push == pytest.approx(3.24, rel=0.12)
    assert amps == pytest.approx(2.75, rel=0.05)
    push, amps = lifts(12, 0.5)
    assert push == pytest.approx(2.16, rel=0.12)
    assert amps == pytest.approx(0.75, rel=0.05)


def test_runs_free_like_the_datasheet_says():
    speed, amps = runs_free(12)
    assert speed == pytest.approx(4.71, rel=0.12)  # 45 rpm, give or take 10 %
    assert 0.08 < amps < 0.2  # 0.18 A


def test_start_up_settings():
    found = tomllib.loads(SETTINGS.read_text(encoding="utf-8"))
    routine = {name: s for name, s in found.items() if name != "stored"}
    assert [s["order"] for s in routine.values()] == list(range(1, len(routine) + 1))
    assert all(s["why"] and s["sure"] for s in routine.values())
    assert found["lock"]["register"] == 55 and found["lock"]["value"] == 1  # first of all
    assert found["most_acceleration"]["register"] == 85
    assert found["most_acceleration"]["order"] < found["acceleration"]["order"]
    chosen = settings()
    assert 0.3 < chosen.getup_limit < chosen.limit <= 0.8
    assert found["stored"]["most_torque"]["value"] == found["torque_limit"]["value"]["walking"]
    # The simulator gets its limits from elsewhere. They must say the same.
    limit = our_robot()["servo"]["force_limit"]
    assert chosen.limit == pytest.approx(limit)
    assert chosen.getup_limit == pytest.approx(limit * Bob.GETUP_FORCE)


@pytest.fixture(scope="module")
def bob():
    robot = our_robot()
    robot["servo"]["model"] = "measured"
    return Bob(build_model(robot), robot=robot)


def test_walks_and_keeps_its_energy(bob):
    """What the battery gives must end up somewhere: heat in the motors, the gears, the floor."""
    servos, servo = bob.servos, bob.servos.servo
    bob.reset()
    bob.drive(forward=0.25)
    start = bob.position
    given = lost = 0.0
    for _ in range(300):
        bob.think()
        for _ in range(10):
            bob.step()
            speed, motor = bob.data.qvel[servos.dof], servos.motor()
            given += servo.watts(motor, speed).sum() * 0.002
            lost += servo.ohms * (servo.amps(motor) ** 2).sum() * 0.002
            lost += (servo.drag * speed**2 - servos.rubbing() * speed).sum() * 0.002
        assert not bob.fallen
    assert (bob.position - start)[0] > 0.8
    assert 0 < given - lost < 0.3 * given


def test_a_servo_without_power_coasts(bob):
    """Switched off, a motor doesn't even brake. The recordings of real ones show that."""
    servos, knee, swung = bob.servos, JOINTS.index("left_knee"), []
    for live in (1, 0):
        bob.reset()
        bob.live[knee], bob.limp = live, True
        bob.start("falling")
        for _ in range(5):
            bob.data.qvel[servos.dof[bob.ctrl[knee]]] = 3.0
            servos.step()
        assert (servos.motor()[bob.ctrl[knee]] == 0) == (not live)
        assert servos.model.actuator_forcerange[bob.ctrl[knee]].tolist() == [0, 0]
        for _ in range(20):
            servos.step()
        swung.append(bob.data.qpos[servos.angle[bob.ctrl[knee]]] - bob.stand[knee])
    assert swung[1] > 1.5 * swung[0]
    bob.reset()


def test_a_tired_battery_makes_it_slower_and_sags(bob):
    servos = bob.servos
    found = []
    for volts in (12.6, 9.9):
        servos.battery = Battery(volts)
        bob.reset()
        for joint in range(bob.model.nu):
            bob.data.ctrl[joint] += 0.4
        servos.step()
        servos.step()
        found.append(np.abs(servos.motor()).max())
        assert servos.volts < volts
    servos.battery = Battery()
    assert found[1] < 0.85 * found[0]


def test_the_antennas_servos_take_nothing_from_the_battery(bob):
    """They hang on the head's 5 V. With the other 14 without power nothing is left."""
    servos = bob.servos
    assert servos.on_battery.sum() == len(JOINTS) == 14
    bob.reset()
    servos.live = np.where(servos.on_battery, 0.0, 1.0)
    servos.step()
    assert servos.supply_amps == 0
    bob.reset()
    servos.live = np.ones(bob.model.nu)


def test_gears_hold_the_leg_up_without_power():
    """0.2 N·m stays up when the motor lets go, 0.6 N·m falls, as on the test benches."""
    for load, falls in ((0.2, False), (0.6, True)):
        spec = mujoco.MjSpec()
        arm = spec.worldbody.add_body(name="arm")
        arm.add_joint(name="left_knee", axis=[0, 1, 0])
        arm.add_geom(size=[0.01, 0, 0], pos=[0.1, 0, 0], mass=load / 9.81 / 0.1)
        motor = spec.add_actuator(name="left_knee", target="left_knee")
        motor.trntype = mujoco.mjtTrn.mjTRN_JOINT
        import servo as module

        robot = our_robot()
        robot["servo"]["model"] = "measured"
        module.fit(spec, robot)
        model = spec.compile()
        servos = Servos(model, mujoco.MjData(model), robot)
        servos.p[:] = 0
        servos.servo = Servo(least_duty=0.0)
        for _ in range(500):
            servos.step()
        assert (abs(servos.data.qpos[0]) > 0.2) == falls
