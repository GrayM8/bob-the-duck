"""Does it let go when a servo is missing, and wake them up gently? With pretend servos that do
what real ones do wrong: forget everything without power, and push hard at the first goal."""

import math
import random

import pytest

from servo_watch import (
    CALLED, COMPARE_OVER, EASY, FUSES, HUNG, LATE, LONGEST, NECK, PLUGS, RAISE_OVER, REST, SILENT_FOR, STANDS_WITHOUT, START_FORCE, SWITCH_ON_WITHIN,
    WALKS_WITHOUT, Do, Heard, ServoWatch, explain,
)  # fmt: skip

TICK = 0.02
JOINTS = [joint for joints in PLUGS.values() for joint in joints]
LIMITS = {joint: (-1.0, 1.0) for joint in JOINTS}


class Servos:
    """14 servos and the board's switch, as strict as the real ones, and a program that can hang."""

    def __init__(self, angle=0.3, rise=0.2, holds=0.5):
        """rise: s from the first message until they have power. holds: s without one until it is gone."""
        self.angle = dict.fromkeys(JOINTS, angle)
        self.battery, self.rise, self.holds = True, rise, holds
        self.unplugged = set()
        self.through_data = False  # without their 12 V they still answer, fed by the data wire
        self.lost = {}  # V that a servo gets less than the others
        self.standing = True
        self.now, self.did, self.on_feet = 0.0, [], True
        self.first = self.last = None  # when the board heard the first message since a silence, and the last
        self.sent = []  # when each message went out
        self.hang = None  # before which message from now on, for how many s, and whether after its look at the clock
        self.jumped = 0.0  # s, how wrong its clock is
        self.settings, self.force = {}, {}
        self.forget(JOINTS)
        self.watch = ServoWatch(LIMITS)
        self.do = Do()

    def forget(self, joints):
        self.settings |= dict.fromkeys(joints, False)
        self.force |= dict.fromkeys(joints, 0.0)

    @property
    def powered(self):
        there = self.battery and self.last is not None and self.now - self.last <= self.holds
        return there and self.now - self.first >= self.rise - 1e-9

    def later(self, seconds):
        self.now += seconds
        if not self.powered:
            self.forget(JOINTS)
        if not self.battery or self.last is not None and self.now - self.last > self.holds:
            self.first = self.last = None

    def message(self) -> bool:
        """The program wants to send one. Whether it did."""
        before, pause, after = self.hang or (-1, 0.0, False)
        self.hang = (before - 1, pause, after) if before > 0 else None
        if before == 0 and not after:
            self.later(pause)
        if not self.watch.may_send(self.now + self.jumped):
            return False
        if before == 0 and after:
            self.later(pause)
        self.sent.append(self.now)
        self.first, self.last = self.now if self.first is None else self.first, self.now
        return True

    def round(self) -> Do:
        """One time around: obey what came back last time, then answer."""
        do, settled, read = self.do, False, set()
        self.forget(self.unplugged)
        for order, joint in [(order, joint) for order in do.send for joint in (JOINTS if order != "ping" else [""])]:
            if do.apart and joint == do.apart.joint and order != "read":
                continue
            if not self.message():
                break
            if not self.powered:
                assert order == "ping" or self.just_lost, "talks to servos without power"
            elif not joint or joint in self.unplugged and not (self.through_data and order == "read"):
                continue
            elif order == "limp":
                self.force[joint] = 0.0
            elif order == "settings":
                self.settings[joint] = True
                settled = joint == JOINTS[-1] and not self.unplugged
            elif order == "read":
                read.add(joint)
            else:
                # Without its settings a goal switches the motor on with full force
                self.force[joint] = do.force if self.settings[joint] else 99.0
                if order == "hold":
                    assert abs(do.hold[joint] - self.angle[joint]) < math.radians(1.1)
        if (one := do.apart) and one.joint not in self.unplugged and self.message() and self.powered:
            self.settings[one.joint] |= one.settings
            settled |= one.settings
            self.force[one.joint] = one.force if self.settings[one.joint] or not one.force else 99.0
            if one.hold is not None:
                assert abs(one.hold - self.angle[one.joint]) < math.radians(1.1)
        self.just_lost = powered = self.powered
        heard = {j: self.angle[j] if j in read else None for j in JOINTS}
        volts = {j: 4.8 if j in self.unplugged else round(11.8 - self.lost.get(j, 0.0), 1) for j in read}
        self.later(TICK)
        heard = Heard(powered, heard, settled, self.on_feet, self.standing, volts)
        self.do = self.watch.step(self.now + self.jumped, heard)
        self.did.append((self.now, self.do, max(self.force.values()), len({*self.force.values()})))
        return self.do

    just_lost = False

    def run(self, seconds):
        start, end = len(self.did), self.now + seconds
        while self.now < end - TICK / 2:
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


LETS_GO = [
    {"left_knee"}, {"right_hip_pitch"}, {"left_ankle"},  # he can't stand without one of these
    {"left_hip_yaw", "right_hip_yaw"}, {"head_yaw", "left_hip_roll"}, {"head_yaw", "head_roll"},  # two
    set(PLUGS["neck"]), set(PLUGS["left hip"]), set(PLUGS["right knee"]),  # a whole cable
]  # fmt: skip


@pytest.mark.parametrize("through_data", [False, True], ids=["silent", "fed by the data wire"])
@pytest.mark.parametrize("gone", LETS_GO, ids=lambda gone: "+".join(sorted(gone)))
def test_lets_go_of_everything(servos, gone, through_data):
    servos.unplugged, servos.through_data = gone, through_data
    missing, pulled = min(gone), servos.now
    did = servos.run(3)
    let_go = next(now for now, do, *_ in did if not do.force)
    assert let_go - pulled <= SILENT_FOR + 2 * TICK
    after = [(do, force) for now, do, force, _ in did if now > let_go]
    assert all(do.force == 0 and not do.ready and force == 0 for do, force in after)
    assert all(CALLED[missing] in do.problem for do, _ in after)


@pytest.mark.parametrize("joint", STANDS_WITHOUT)
def test_stands_on_without_one_of_these(servos, joint):
    servos.unplugged = {joint}
    pulled = servos.now
    did = servos.run(3)
    told = next(now for now, do, *_ in did if do.problem)
    assert told - pulled <= SILENT_FOR + 2 * TICK
    for now, do, *_ in did:
        assert do.force == 1 and do.ready  # the others hold him up all the time
        if now >= told:
            assert CALLED[joint] in do.problem
            assert do.apart.joint == joint and do.apart.force == 0
            assert do.stay == (joint not in WALKS_WITHOUT) and do.still == (tuple(NECK) if joint in NECK else ())
    assert ("Carry on" in servos.do.problem) == (joint in WALKS_WITHOUT)


@pytest.mark.parametrize("joint", ["right_hip_roll", "neck_pitch"])
def test_wakes_that_one_up_alone(servos, joint):
    servos.unplugged = {joint}
    servos.run(2)
    servos.angle[joint] = -0.6
    servos.unplugged = set()
    back = servos.now
    did = servos.run(8)
    assert max(force for *_, force, _ in did) <= 1  # it never pushes before it has its settings
    assert all(do.force == 1 for _, do, *_ in did)
    own = [do.apart.force for _, do, *_ in did if do.apart]
    assert own[0] == 0 and max(b - a for a, b in zip(own, own[1:])) <= START_FORCE
    easy = [now for now, do, *_ in did if do.easy]
    assert joint in did[-1][1].easy or easy[-1] - easy[0] == pytest.approx(EASY[1], abs=0.05)
    assert servos.do == Do(send=("goals", "read"), force=1.0, ready=True)
    whole = next(now for now, do, *_ in did if not do.problem)
    assert whole - back > RAISE_OVER + EASY[1]


def test_lets_go_after_all_if_he_tips_or_loses_another(servos):
    servos.unplugged = {"head_yaw"}
    assert servos.run(1)[-1][1].force == 1
    servos.on_feet = False
    did = servos.run(1)
    assert did[1][1].force == 0 and "head turn" in servos.do.problem
    servos.unplugged = set()
    servos.run(4)
    servos.on_feet = True
    assert servos.run(1)[-1][1].ready

    servos.unplugged = {"left_hip_yaw"}
    assert servos.run(1)[-1][1].force == 1
    servos.unplugged = {"left_hip_yaw", "left_hip_roll"}
    servos.run(0.3)
    assert servos.do.force == 0 and "No answer from the left hip turn and left hip side servos." in servos.do.problem


def test_lying_down_he_lets_go_of_all_even_for_the_neck(servos):
    servos.on_feet = False
    servos.unplugged = {"head_pitch"}
    servos.run(0.5)
    assert servos.do.force == 0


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


@pytest.mark.parametrize("after", [False, True], ids=["before the look", "after it"])
@pytest.mark.parametrize("before", [0, 9, 27])
@pytest.mark.parametrize("pause", [0.1, 0.2])
def test_a_short_pause_changes_nothing(servos, pause, before, after):
    servos.hang = before, pause, after
    did = servos.run(2)
    assert all(do == Do(send=("goals", "read"), force=1.0, ready=True) for _, do, *_ in did)


@pytest.mark.parametrize("after", [False, True], ids=["before the look", "after it"])
@pytest.mark.parametrize("before", [0, 9, 27])
@pytest.mark.parametrize("pause", [0.3, 1.0])
@pytest.mark.parametrize("holds", [0.3, 0.65])
def test_a_longer_pause_starts_all_anew(holds, pause, before, after):
    servos = Servos(holds=holds)
    servos.run(4)
    on, servos.sent = servos.now + pause, []  # when the program goes on
    servos.hang = before, pause, after
    did = servos.run(8)
    assert max(force for *_, force, _ in did) <= 1  # never pushes without its settings
    late = [now for now in servos.sent if on - 0.01 < now < on + REST - 2 * TICK]
    assert len(late) == after  # one that was already on its way, and then not a word
    told = [do for now, do, *_ in did if on < now < on + REST - 2 * TICK]
    assert all(do.problem == HUNG and not do.switch and do.send == () and not do.ready for do in told)
    orders = [do.send for now, do, *_ in did if now > on and do.send]
    assert orders[0] == ("ping",) and next(send for send in orders if send != ("ping",))[0] == "limp"
    forces = [do.force for now, do, *_ in did if now > on]
    assert max(b - a for a, b in zip(forces, forces[1:])) <= START_FORCE + 1e-9
    assert servos.do.ready and not servos.do.problem


def test_no_pause_at_any_moment_makes_a_servo_jump():
    """Also while they wake up, with every kind of board, and a second one soon after."""
    rng = random.Random(0)
    for _ in range(150):
        servos = Servos(rise=rng.uniform(0.2, 0.5), holds=rng.uniform(0.3, 0.65))
        for _ in range(2):
            servos.run(rng.uniform(0.1, 3.5))
            pause = rng.choice([0.1, 0.24, 0.26, 0.35, 0.5, 0.7, 1.0, 3.0])
            servos.hang = rng.randrange(40), pause, rng.random() < 0.5
        did = servos.run(12)
        assert max(force for *_, force, _ in servos.did) <= 1
        assert did[-1][1].ready


def test_looks_at_the_clock_before_every_message(servos):
    servos.hang, servos.sent = (5, 0.3, False), []
    servos.round()
    assert len(servos.sent) == 5  # the other 23 of this round stay here
    assert servos.do.problem == HUNG


@pytest.mark.parametrize("seconds", [3600, 0.3, -0.1, -3600])
def test_a_clock_that_jumps(servos, seconds):
    """time.monotonic() never does. With another one he starts anew, and doesn't wait for an hour."""
    servos.jumped = seconds
    did = servos.run(0.9)
    assert did[-1][1].problem == HUNG and not did[-1][1].switch
    assert max(force for *_, force, _ in did + servos.run(5)) <= 1
    assert servos.do.ready


def test_nobody_was_silent_while_nobody_asked(servos):
    """After a pause, one bad answer is still only one, and not 0.2 s without any."""
    servos.hang = 0, LATE - 0.03, False
    servos.unplugged = {"left_knee"}
    servos.round()
    servos.unplugged = set()
    assert servos.do.ready and all(do.ready for _, do, *_ in servos.run(1))


def test_a_pause_is_no_time_in_which_a_joint_lay_still():
    """And the force doesn't grow in it."""
    servos, readings = Servos(), 0
    while not servos.do.force:
        servos.hang = 0, 0.2, False
        readings += "read" in servos.round().send
    assert readings >= 0.3 / LONGEST
    forces = []
    while not servos.do.ready:
        servos.hang = 0, 0.2, False
        forces.append(servos.round().force)
    assert max(b - a for a, b in zip(forces, forces[1:])) <= 1.01 * LONGEST / RAISE_OVER


def test_gives_up_without_power_until_somebody_looked():
    servos = Servos()
    servos.battery = False
    did = servos.run(5)
    assert [now for now, do, *_ in did if do.switch][-1] <= SWITCH_ON_WITHIN + 2 * TICK
    assert "battery" in servos.do.problem
    servos.battery = True
    assert not servos.run(3)[-1][1].switch
    servos.watch.try_again()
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
    assert "The neck servo reads 143 degrees" in servos.do.problem


def test_all_of_them_on_the_data_wire_is_no_power(servos):
    heard = Heard(True, servos.angle, volts=dict.fromkeys(JOINTS, 4.8))
    do = servos.watch.step(servos.now + TICK, heard)
    assert not do.switch and "lost their power" in do.problem


def test_one_crazy_reading_is_no_reason(servos):
    servos.lost = {"head_yaw": -13.7}  # 25.5 V, so all others look low
    servos.round()
    servos.lost = {}
    assert servos.do.ready and all(do.ready for _, do, *_ in servos.run(1))


@pytest.mark.parametrize("low, less, look", [
    (["left_ankle"], 0.7, "check the cable from the left knee servo soon"),
    (["right_hip_roll", "right_hip_pitch"], 0.6, "check the cable from the right hip turn servo soon"),
    (["head_pitch"], 1.5, "check the servo itself soon"),
    (PLUGS["neck"], 0.6, "check the neck plug on the power board soon"),
])  # fmt: skip
def test_warns_of_a_plug_that_goes_bad(servos, low, less, look):
    servos.run(COMPARE_OVER + 1)
    assert not servos.do.warning
    servos.lost = dict.fromkeys(low, less)
    did = servos.run(2 * COMPARE_OVER + 0.1)
    assert all(do.ready and do.force == 1 and not do.problem for _, do, *_ in did)  # it never stops him
    assert servos.do.warning.endswith(look + ".") and f"{less} V less" in servos.do.warning
    assert all(CALLED[joint] in servos.do.warning for joint in low)
    servos.lost = {}
    servos.run(2 * COMPARE_OVER + 0.1)
    assert not servos.do.warning


def test_a_few_tenths_are_no_reason_to_warn_nor_what_he_feels_while_walking(servos):
    servos.lost = {"left_ankle": 0.4}
    assert not servos.run(2 * COMPARE_OVER)[-1][1].warning
    servos.lost, servos.standing = {"left_ankle": 0.9}, False
    assert not servos.run(2 * COMPARE_OVER)[-1][1].warning


def test_says_where_to_look():
    knee = explain(["left_knee", "left_ankle"])
    assert knee.endswith("Check the left knee plug on the power board. If it sits well, its fuse F4 has blown.")
    assert set(FUSES) == set(PLUGS) and len(set(FUSES.values())) == len(PLUGS)
    assert explain(["right_hip_pitch"]).endswith("Check the cable from the right hip side servo.")
    assert explain(["right_hip_roll"]).endswith("the ones behind it answer.")
    assert "computer" in explain(JOINTS)
    both = explain(["left_ankle", "neck_pitch", "head_pitch", "head_yaw", "head_roll"])
    assert "left knee servo" in both and "neck plug" in both
