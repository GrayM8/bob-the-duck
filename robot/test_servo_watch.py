"""Does it let go when a servo is missing, and wake them up gently? With pretend servos that do
what real ones do wrong: forget everything without power, and push hard at the first goal."""

import math

import pytest

from servo_watch import (
    PLUGS, RAISE_OVER, REST, SILENT_FOR, START_FORCE, SWITCH_ON_WITHIN, Do, Heard, ServoWatch, explain,
)  # fmt: skip

TICK = 0.02
JOINTS = [joint for joints in PLUGS.values() for joint in joints]
LIMITS = {joint: (-1.0, 1.0) for joint in JOINTS}


class Servos:
    """14 servos and the board's switch, as strict as the real ones."""

    RISE = 0.2  # s from the first ping until they have power

    def __init__(self, angle=0.3):
        self.angle = dict.fromkeys(JOINTS, angle)
        self.battery, self.on_for = True, 0.0
        self.unplugged = set()
        self.now, self.did = 0.0, []
        self.forget(JOINTS)
        self.watch = ServoWatch(LIMITS)
        self.do = Do()

    def forget(self, joints):
        for joint in joints:
            self.settings = getattr(self, "settings", {}) | {joint: False}
            self.force = getattr(self, "force", {}) | {joint: 0.0}

    @property
    def powered(self):
        return self.battery and self.on_for >= self.RISE

    def round(self) -> Do:
        """One time around: obey what came back last time, then answer."""
        do, settled = self.do, False
        self.on_for = self.on_for + TICK if do.switch and self.battery else 0.0
        if not self.powered:
            self.forget(JOINTS)
            assert not set(do.send) - {"ping"} or self.just_lost, "talks to servos without power"
        self.forget(self.unplugged)
        there = [j for j in JOINTS if j not in self.unplugged] if self.powered else []
        for order in do.send:
            for joint in there:
                if order == "limp":
                    self.force[joint] = 0.0
                elif order == "settings":
                    self.settings[joint] = True
                elif order in ("hold", "goals"):
                    # Without its settings a goal switches the motor on with full force
                    self.force[joint] = do.force if self.settings[joint] else 99.0
                    if order == "hold":
                        assert abs(do.hold[joint] - self.angle[joint]) < math.radians(1.1)
            settled |= order == "settings" and len(there) == len(JOINTS)
        self.just_lost = self.powered
        heard = {j: self.angle[j] if j in there and "read" in do.send else None for j in JOINTS}
        self.now += TICK
        self.do = self.watch.step(self.now, Heard(self.powered, heard, settled))
        self.did.append((self.now, self.do, max(self.force.values()), len({*self.force.values()})))
        return self.do

    just_lost = False

    def run(self, seconds):
        start = len(self.did)
        for _ in range(round(seconds / TICK)):
            self.round()
        return self.did[start:]


@pytest.fixture
def servos():
    """Up and ready."""
    servos = Servos()
    servos.run(4)
    assert servos.do.ready
    return servos


def test_every_joint_is_watched_once():
    from simulated import JOINTS as robots

    assert sorted(JOINTS) == sorted(robots)


def test_first_switch_on_is_gentle():
    servos = Servos()
    did = servos.run(4)
    assert max(force for *_, force, _ in did) <= 1
    first = next(i for i, (_, do, *_) in enumerate(did) if do.force)
    assert did[first][1].force == START_FORCE and did[first][1].hold == servos.angle
    forces = [do.force for _, do, *_ in did[first:]]
    steps = [b - a for a, b in zip(forces, forces[1:])]
    assert min(steps) >= 0 and max(steps) < 1.5 * TICK / RAISE_OVER  # evenly, never a jump
    ready = next(i for i, (_, do, *_) in enumerate(did) if do.ready)
    assert did[ready][0] - did[first][0] == pytest.approx(RAISE_OVER, abs=0.1)
    assert not any(do.ready for _, do, *_ in did[:ready]) and all(do.ready for _, do, *_ in did[ready:])


def test_a_few_lost_answers_are_no_reason(servos):
    servos.unplugged = set()
    for lost in range(1, round(SILENT_FOR / TICK)):
        heard = {j: None if j == "left_knee" else 0.3 for j in JOINTS}
        servos.now += TICK
        assert servos.watch.step(servos.now, Heard(True, heard)).ready, lost
    servos.round()
    assert servos.run(1)[-1][1].ready


@pytest.mark.parametrize("missing", ["left_knee", "right_hip_pitch", "left_ankle"])
def test_lets_go_of_everything_when_one_is_missing(servos, missing):
    servos.unplugged = {missing}
    pulled = servos.now
    did = servos.run(3)
    let_go = next(now for now, do, *_ in did if not do.force)
    assert let_go - pulled <= SILENT_FOR + 2 * TICK
    after = [(do, force) for now, do, force, _ in did if now > let_go]
    assert all(do.force == 0 and not do.ready and force == 0 for do, force in after)
    assert all(missing.replace("_", " ") in do.problem for do, _ in after)


def test_wakes_up_gently_once_it_is_plugged_in_again(servos):
    servos.unplugged = {"left_knee", "left_ankle"}
    servos.run(2)
    servos.angle["left_knee"] = -0.8  # somebody bent it meanwhile
    servos.unplugged = set()
    did = servos.run(4)
    assert max(force for *_, force, _ in did) <= 1
    forces = [do.force for _, do, *_ in did]
    assert max(b - a for a, b in zip(forces, forces[1:])) <= START_FORCE + 1e-9
    assert servos.do.ready and not servos.do.problem


def test_power_that_goes_and_comes_back(servos):
    servos.battery = False
    lost = servos.now
    did = servos.run(0.5)
    assert not did[2][1].switch and did[2][1].send == () and did[2][1].problem
    servos.battery = True
    did += servos.run(6)
    on = next(now for now, do, *_ in did if now > lost + 0.1 and do.switch)
    assert on - lost >= REST
    assert max(force for *_, force, _ in did) <= 1
    first = next(do for now, do, *_ in did if now > on and set(do.send) - {"ping"})
    assert first.send[0] == "limp"  # before anything else
    assert servos.do.ready


def test_gives_up_without_power_until_somebody_looked():
    servos = Servos()
    servos.battery = False
    did = servos.run(5)
    assert [now for now, do, *_ in did if do.switch][-1] <= SWITCH_ON_WITHIN + 2 * TICK
    assert "battery" in servos.do.problem
    servos.battery = True
    assert not servos.run(3)[-1][1].switch
    servos.watch.try_again(servos.now)
    assert servos.run(4)[-1][1].ready


def test_waits_while_somebody_moves_a_joint(servos):
    servos.battery = False
    servos.run(0.3)
    servos.battery = True
    for i in range(200):
        servos.angle["right_knee"] = 0.5 * math.sin(i * 0.2)
        assert servos.round().force == 0
    assert "moves" in servos.do.problem
    servos.angle["right_knee"] = 0.2
    assert servos.run(4)[-1][1].ready


def test_a_joint_that_reads_nonsense():
    servos = Servos()
    servos.angle["neck_pitch"] = 2.5
    servos.run(4)
    assert not servos.do.ready and servos.do.force == 0
    assert "neck pitch reads 143 degrees" in servos.do.problem


def test_says_where_to_look():
    assert explain(["left_knee", "left_ankle"]).endswith("Check the left knee plug on the power board.")
    assert explain(["right_hip_pitch"]).endswith("Check the cable from the right hip roll servo.")
    assert explain(["right_hip_roll"]).endswith("the ones behind it answer.")
    assert "computer" in explain(JOINTS)
    both = explain(["left_ankle", "neck_pitch", "head_pitch", "head_yaw", "head_roll"])
    assert "left knee servo" in both and "neck plug" in both
