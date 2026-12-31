"""When he may wander by himself, and everything that ends it. How well he wanders is judge_wander.py's job."""

from dataclasses import replace

import numpy as np
import pytest

import care
from control import Control
from edges import Edges
from network import Network, router
from roaming import ALONE, BLIND, CARRIED, ON_A_TABLE, RUGS, SAY_FOR, STOPS, TIME_UP, TOUCHED, UNREACHABLE
from robot import Reading, Said, State
from test_seeing import standing

from judge_wander import Trial, Wandering  # isort: skip  test_seeing finds the training folder

TICK = 0.02


class Room:
    """The rules and somebody at the page, without a body: he stands on floor that he knows."""

    def __init__(self):
        self.control, self.page, self.now = Control(Edges()), object(), 100.0
        self.state = State("standing", 0, 0, 90, "", 30)
        self.said, self.walk, self.look = Said(), [0, 0, 0], [0, 0]
        self.control.take(self.page, False, self.now)
        self.run(5)

    def run(self, seconds, until=lambda: False):
        for _ in range(round(seconds / TICK)):
            self.now += TICK
            self.control.edges.nearby.floor[:] = True
            if self.control.driver is self.page:
                self.control.wish("app", self.walk, self.look, self.now)
            self.orders = self.control.step(self.state, self.now, self.said)
            if until():
                return True
        return False

    def wander(self, on=True, minutes=5, page=None):
        self.control.wander(page or self.page, on, minutes)
        self.run(0.1)
        return self.control.wandering

    @property
    def says(self):
        return self.control.report(self.page, self.now)["wandering"]["says"]


@pytest.fixture
def bob():
    room = Room()
    assert not room.control.wandering and room.wander()
    return room


def test_wanders_until_the_time_is_up(bob):
    assert bob.wander(minutes=1) and bob.says == RUGS
    assert bob.run(10, lambda: bob.orders.walk[0] > 0.1)
    assert bob.run(SAY_FOR, lambda: bob.says == STOPS)
    bob.run(SAY_FOR + 0.1)
    assert not bob.says and bob.control.report(bob.page, bob.now)["wandering"]["minutes_left"] == 1
    assert bob.orders.look[0] == pytest.approx(np.radians(-13), abs=0.01)  # he looks at what is close
    assert bob.run(60, lambda: not bob.control.wandering) and bob.says == TIME_UP
    bob.run(2)
    assert not bob.orders.walk.any() and not bob.orders.look.any()


@pytest.mark.parametrize("walk, look", [([-1, 0, 0], [0, 0]), ([0, 0, 0.3], [0, 0]), ([0, 0, 0], [0, 1])])
def test_a_push_on_any_stick_ends_it_at_once(bob, walk, look):
    bob.run(8)
    bob.walk, bob.look = walk, look
    bob.run(TICK)
    assert not bob.control.wandering
    bob.run(1)
    assert np.sign(bob.orders.walk).tolist() == np.sign(walk).tolist() and np.sign(bob.orders.look[1]) == look[1]
    bob.walk, bob.look = [0, 0, 0], [0, 0]
    bob.run(5)
    assert not bob.control.wandering and not bob.orders.walk.any()


def fall(bob):
    bob.state = replace(bob.state, doing="fallen")


def empty(bob):
    bob.said = Said(readings={"left_knee": Reading(0.0, 0.0, 0.1, care.BATTERY["sit_below"] - 0.1, 30.0, 0.1)})


ENDS = {
    "stop": (lambda bob: bob.control.stop(), ""),
    "the button": (lambda bob: bob.control.wander(bob.page, False, 5), ""),
    "a fall": (fall, ""),
    "no pictures": (lambda bob: setattr(bob, "state", replace(bob.state, sees=False)), BLIND),
    "a servo": (lambda bob: setattr(bob, "state", replace(bob.state, problem="No answer from it.")), ""),
    "the battery": (empty, ""),
    "picked up": (lambda bob: setattr(bob, "state", replace(bob.state, lifted=True)), CARRIED),
    "on a table": (lambda bob: bob.control.on_table(bob.page, True), ON_A_TABLE),
}


@pytest.mark.parametrize("why", ENDS)
def test_what_ends_it(bob, why):
    bob.run(8)
    good, (happens, says) = (bob.state, bob.said), ENDS[why]
    happens(bob)
    assert bob.run(15, lambda: not bob.control.wandering) and bob.says == says
    if why != "the battery":
        bob.run(TICK)
        assert not bob.orders or not bob.orders.walk.any() or bob.orders.walk[0] < 0.25
    bob.state, bob.said = good
    bob.control.on_table(bob.page, False)
    bob.control.carry_on(bob.page)
    bob.run(5)
    assert not bob.control.wandering  # and it never begins again by itself


def test_goes_on_when_the_page_is_closed_and_anybody_can_stop_it(bob):
    bob.control.let_go(bob.page)
    bob.run(30)
    assert bob.control.wandering
    bob.control.stop()
    bob.run(TICK)
    assert not bob.control.wandering


def test_the_page_says_when_he_met_a_shoe(bob, monkeypatch):
    wander = bob.control.roaming.wander
    step = wander.step

    def meets_one(*args):
        wander.touches += 1
        monkeypatch.setattr(wander, "step", step)
        return step(*args)

    monkeypatch.setattr(wander, "step", meets_one)
    bob.run(0.1)
    assert bob.says == TOUCHED


def test_without_a_network_he_sits_down_after_a_minute_and_says_why(bob):
    bob.control.let_go(bob.page)
    bob.state = replace(bob.state, online=False)
    bob.run(ALONE - 1)
    assert bob.control.wandering
    bob.run(1.2)
    assert not bob.control.wandering and bob.orders.rest == "sit" and bob.control.care.problem == UNREACHABLE
    bob.run(100)
    bob.state = replace(bob.state, online=True)
    bob.run(5)
    assert bob.control.stopped and bob.control.care.problem == UNREACHABLE  # still, for whoever comes back
    bob.control.take(bob.page, False, bob.now)
    bob.control.carry_on(bob.page)
    bob.run(1)
    assert not bob.control.stopped and not bob.control.care.problem and not bob.control.wandering


@pytest.mark.parametrize("who", ["a page", "a controller", "gone for a short time"])
def test_wanders_on_while_somebody_can_reach_him(bob, who):
    bob.control.let_go(bob.page)
    bob.state = replace(bob.state, online=False)
    bob.control.watched = who == "a page"
    for second in range(150):
        if who == "a controller":
            bob.control.wish("controller", [0, 0, 0], [0, 0], bob.now)
        if who == "gone for a short time":
            bob.state = replace(bob.state, online=second % 50 == 49)
        bob.run(0.5)
    assert bob.control.wandering


def test_finds_the_router(tmp_path):
    """As Linux writes it: the numbers are hex and backwards. The VPN's connection leads to no router."""
    routes = tmp_path / "route"
    routes.write_text(
        "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\n"
        "tailscale0\t00000000\t00000000\t0001\t0\t0\t0\t00000000\n"
        "wlan0\t00000000\t0101A8C0\t0003\t0\t0\t600\t00000000\n"
        "wlan0\t0001A8C0\t00000000\t0001\t0\t0\t600\t00FFFFFF\n"
    )
    for name, carrier in (("tailscale0", "1"), ("wlan0", "1")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "carrier").write_text(carrier + "\n")
    assert router(routes, tmp_path) == "192.168.1.1"
    (tmp_path / "wlan0" / "carrier").write_text("0\n")
    assert router(routes, tmp_path) is None and router(tmp_path / "nothing", tmp_path) is None


def test_when_he_has_a_network():
    there, answers = "192.168.1.1", False
    network = Network(lambda: there, lambda _: answers)
    network.look()
    assert network.online  # this router may never answer a ping
    answers = True
    network.look()
    assert network.online
    answers = False
    network.look()
    assert not network.online  # but this one did, so it hangs
    answers = True
    network.look()
    assert network.online
    there = None
    network.look()
    assert not network.online


def test_who_can_start_it_and_when():
    bob = Room()
    assert not bob.wander(page=object())
    bob.control.stop()
    assert not bob.wander()
    bob.control.carry_on(bob.page)
    bob.state = replace(bob.state, sees=False)
    bob.run(0.1)
    assert not bob.wander() and bob.says == BLIND
    bob.state = replace(bob.state, sees=True)
    bob.control.on_table(bob.page, True)
    bob.run(0.1)
    assert not bob.wander() and bob.says == ON_A_TABLE
    bob.control.on_table(bob.page, False)
    assert bob.wander()


def test_the_maps_clock_goes_on_meanwhile():
    """Or somebody who stood there minutes ago would seem to have just moved in."""
    bob = Room()
    nearby, before = bob.control.edges.nearby, bob.control.edges.nearby.now
    bob.run(10)
    assert nearby.now == pytest.approx(before + 10)
    bob.wander()
    bob.run(10)
    assert nearby.now == pytest.approx(before + 20.1)


def test_nothing_of_it_is_left_when_it_ends(bob):
    assert bob.run(10, lambda: bob.orders.walk[0] > 0.2)
    bob.control.let_go(bob.page)
    bob.control.roaming.left = TICK / 2
    bob.run(0.14)  # as long as slowing down takes
    assert not bob.control.wandering and not bob.orders.walk.any()


def test_walks_exactly_as_in_the_judge():
    """judge_wander.py asks for the walk itself. So what it counts only holds for the page if both do the same."""
    judge, page = (Wandering(Trial(500, "depth", stroll=True, page=page)) for page in (False, True))
    page.control.last_step = judge.control.last_step = -TICK
    step = page.wander.step
    page.wander.step = lambda at, bump, passed, held, nose: step(at, bump, TICK, held, nose)  # not 1e-17 off
    for _ in range(1000):
        judge.tick()
        page.tick()
    assert np.linalg.norm(judge.bob.position[:2] - judge.home.start[:2]) > 1
    assert (judge.bob.data.qpos == page.bob.data.qpos).all()


def test_the_real_robot_wanders_through_the_room():
    """The whole program, with its bytes and its own steps, only without a real part."""
    drill = standing(start=(-1.0, 0.0, 0.0))
    drill.control.wander(drill.page, True, 5)
    drill.run(3.5)  # he looks around first
    way, before, did = 0.0, drill.hardware.body.position[:2].copy(), set()
    for _ in range(25):
        drill.run(1, lambda drill: did.add(drill.state.doing))
        here = drill.hardware.body.position[:2].copy()
        way, before = way + np.linalg.norm(here - before), here
    print(f"{way:.1f} m in 25 s, {did}")
    assert drill.control.wandering and way > 1.5 and did <= {"standing", "walking"}
    drill.hardware.camera.gone = True
    assert drill.run(0.7, lambda drill: not drill.control.wandering) and drill.control.stopped


def test_ends_it_in_somebodys_hand():
    """There he goes on walking, so his knees don't tell until he stands."""
    drill = standing(start=(-1.0, 0.0, 0.0))
    drill.control.wander(drill.page, True, 5)
    drill.run(8)
    assert drill.control.wandering
    drill.hardware.hang = 0.45
    assert drill.run(15, lambda drill: not drill.control.wandering)
    assert drill.control.roaming.says == CARRIED


def test_goes_on_when_he_only_could_not_turn(bob):
    """At a glass door, for example. He stands for a moment, and his knees carry him."""
    bob.run(8)
    roaming = bob.control.roaming
    roaming.wander.step = lambda *_: np.array([0.0, 0.0, 0.8])  # and in this room he never gets around
    stood = []
    bob.run(12, lambda: stood.append(not bob.orders.walk.any()))
    assert 1 < sum(stood) * TICK < 8 and bob.control.wandering
