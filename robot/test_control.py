"""The safety rules, without a network or a robot. Time is just a number here."""

import numpy as np
import pytest

from control import FASTEST, FASTEST_BACK, GIVE_UP, LATE, LOOK_LIMIT, PAUSE, SILENCE
from control import WANDERING, Control
from robot import State

TICK = 0.02
STILL = {"forward": 0, "left": 0, "turn_left": 0, "look_up": 0, "look_left": 0}


class Drive:
    """A driver and the clock."""

    def __init__(self):
        self.control = Control()
        self.now = 100.0
        self.number = 0
        self.doing = "standing"
        self.trouble = {}  # with the servos
        self.gets = 0.9  # share of the walk it really gets
        self.orders = None
        self.control.take("me", False, self.now)

    def say(self, page="me", age=0.05, number=None, **sticks):
        self.number += 1
        message = {
            **STILL, **sticks,
            "seen": int((self.now - age) * 1000),
            "number": self.number if number is None else number,
        }
        return self.control.drive(page, message, self.now)

    def run(self, seconds, page="me", **sticks):
        """Hold the controls like this for a while. With sticks=None nothing is sent."""
        for _ in range(round(seconds / TICK)):
            self.now += TICK
            if sticks.get("silent") is None:
                self.say(page, **sticks)
            state = State(self.doing, 0.0, 0.0, 90.0, "left knee", 30.0, going=tuple(self.gets * self.control.walk[:2]), **self.trouble)
            self.orders = self.control.step(state, self.now)
        return self.orders

    @property
    def speed(self):
        return self.orders.walk[0]


@pytest.fixture
def me():
    drive = Drive()
    drive.run(0.1)
    return drive


def test_walks_when_told(me):
    assert me.run(1, forward=0.5).walk == pytest.approx([FASTEST[0] / 2, 0, 0])
    assert me.run(1).walk == pytest.approx([0, 0, 0])


def test_never_faster_than_the_walk_can(me):
    assert me.run(3, forward=1).walk == pytest.approx([FASTEST[0], 0, 0])
    assert me.run(3, left=1).walk == pytest.approx([0, FASTEST[1], 0])
    assert me.run(3, turn_left=1).walk == pytest.approx([0, 0, FASTEST[2]])
    assert me.run(3, forward=-1).walk == pytest.approx([-FASTEST_BACK, 0, 0])
    me.control.wish("app", [9, 9, 9], [9, 9], me.now)
    assert (np.abs(me.run(1, silent=True).walk) <= FASTEST).all()


def test_something_in_its_way_stops_it_until_a_new_command(me):
    assert me.run(1, forward=1).walk[0] > 0
    me.gets = 0.0
    assert me.run(2, forward=1).walk == pytest.approx([0, 0, 0])
    assert me.control.report("me", me.now)["held_back"] == "blocked"
    assert me.run(5, forward=1).walk == pytest.approx([0, 0, 0])  # it doesn't try by itself
    me.gets = 0.9
    assert me.run(0.5, forward=-1).walk[0] < 0
    assert me.control.report("me", me.now)["held_back"] == ""
    assert me.run(1, forward=1).walk[0] > 0
    me.gets = 0.0
    me.run(2, forward=1)
    me.run(0.1)
    assert me.run(0.5, forward=1).walk[0] > 0


def test_a_servo_he_can_walk_without_stops_him_until_carry_on(me):
    assert me.run(1, forward=1).walk[0] > 0
    me.trouble = {"problem": "No answer from the head turn servo."}
    assert me.run(1, forward=1) is None
    me.control.carry_on("me")
    assert me.run(0.5, forward=1).walk[0] == 0  # the controls have to be let go first
    me.run(0.1)
    assert me.run(1, forward=1).walk[0] > 0  # although it is still missing
    me.trouble = {"problem": "The head turn servo answers again."}
    assert me.run(0.5, forward=1).walk[0] > 0
    me.trouble = {}
    assert me.run(0.5, forward=1).walk[0] > 0
    me.trouble = {"problem": "No answer from the head turn servo."}  # and the next time again
    assert me.run(0.1, forward=1) is None


def test_no_walking_without_a_hip_servo_whatever_anybody_presses(me):
    me.trouble = {"problem": "No answer from the left hip turn servo.", "stay": True}
    me.run(0.1)
    for _ in range(3):
        me.control.carry_on("me")
        me.run(0.1)
        assert me.run(1, forward=1) is None
    me.trouble = {}
    assert me.run(1, forward=1) is None  # somebody has to look first
    me.control.carry_on("me")
    me.run(0.1)
    assert me.run(1, forward=1).walk[0] > 0


def test_a_problem_that_puts_him_down_needs_no_button(me):
    """He gets up by himself once the servo is back, like after any fall."""
    me.trouble, me.doing = {"problem": "No answer from left knee."}, "fallen"
    assert me.run(0.5, forward=1) is not None
    me.trouble, me.doing = {}, "standing"
    me.run(0.1)
    assert me.run(1, forward=1).walk[0] > 0


def test_never_faster_at_an_angle_and_slower_while_wandering(me):
    ahead, left, turn = me.run(3, forward=1, left=1, turn_left=1).walk
    assert np.hypot(ahead, left) == pytest.approx(FASTEST[0]) and turn == FASTEST[2]
    me.run(PAUSE + 0.1, silent=True)
    for push in (0, 1):
        for _ in range(100):
            me.now += TICK
            me.control.wish("wandering", [push, 0, 0], [0, 0], me.now)
            orders = me.control.step(State("walking", 0, 0, 90, "", 0), me.now)
    assert orders.walk[0] == pytest.approx(WANDERING)


def test_changes_speed_smoothly(me):
    last = np.zeros(3)
    for sticks in ({"forward": 1, "turn_left": 1}, {"forward": -1, "left": 1}, {}):
        for _ in range(50):
            now = me.run(TICK, **sticks).walk
            assert (np.abs(now - last) <= np.array([2.5, 1.0, 8.0]) * TICK + 1e-9).all()
            last = now


def test_stops_when_commands_stop_coming(me):
    me.run(1, forward=1)
    me.run(SILENCE - 2 * TICK, silent=True)
    assert me.speed == pytest.approx(FASTEST[0])
    me.run(4 * TICK, silent=True)
    assert me.speed < FASTEST[0]
    me.run(0.2, silent=True)
    assert me.speed == 0


def test_a_short_gap_only_interrupts_but_after_a_long_one_the_controls_must_be_let_go(me):
    me.run(1, forward=1)
    me.run(0.6, silent=True)
    assert me.speed == 0
    assert me.run(1, forward=1).walk[0] == pytest.approx(FASTEST[0])

    me.run(PAUSE + 0.1, silent=True)
    assert me.run(1, forward=1).walk[0] == 0
    assert me.control.report("me", me.now)["let_go_first"]
    me.run(0.1)
    assert me.run(1, forward=1).walk[0] > 0


def test_drops_old_and_out_of_order_commands(me):
    assert me.say(forward=1)
    newest = me.number
    assert not me.say(forward=1, number=newest)
    assert not me.say(forward=1, number=newest - 5)
    assert not me.say(forward=1, age=LATE + 0.01)
    assert not me.say(forward=1, age=-1)  # nobody has seen the future
    assert me.say(forward=1)


def test_a_flood_of_old_commands_does_not_keep_it_walking(me):
    me.run(1, forward=1)
    me.run(1, forward=1, age=LATE + 0.2)
    assert me.speed == 0


def test_stop_beats_everything_until_the_driver_carries_on(me):
    me.run(1, forward=1)
    me.control.stop()
    assert me.run(TICK, forward=1) is None  # at once
    assert me.run(3, forward=1) is None
    me.control.carry_on("somebody else")
    assert me.run(0.1, forward=1) is None
    me.control.carry_on("me")
    assert me.run(1, forward=1).walk[0] == 0  # not while the stick is still held
    me.run(0.1)
    assert me.run(1, forward=1).walk[0] == pytest.approx(FASTEST[0])


def test_stop_works_without_a_driver():
    control = Control()
    control.stop()
    assert control.step(State("standing", 0, 0, 90, "", 0), 1.0) is None


def test_only_one_drives(me):
    assert not me.control.take("you", False, me.now)
    assert not me.say("you", forward=1)
    me.control.let_go("you")  # not theirs to let go
    assert me.run(1, forward=1).walk[0] > 0
    assert me.control.report("me", me.now)["driver"] == "you"
    assert me.control.report("you", me.now)["driver"] == "someone else"


def test_taking_over_stops_it_first(me):
    me.run(1, forward=1)
    assert me.control.take("you", True, me.now)
    assert not me.say("me", forward=1)
    me.run(1, page="you", forward=1)  # already pushing
    assert me.speed == 0
    me.run(0.1, page="you")
    assert me.run(1, page="you", forward=1).walk[0] == pytest.approx(FASTEST[0])


def test_letting_go_stops_it_and_frees_the_place(me):
    me.run(1, forward=1)
    me.control.let_go("me")
    assert me.run(0.5, silent=True).walk[0] == 0
    assert me.control.report("me", me.now)["driver"] == "nobody"
    assert me.control.take("you", False, me.now)


def test_a_silent_driver_loses_the_place(me):
    me.run(GIVE_UP - 0.5, silent=True)
    assert me.control.driver == "me"
    me.run(1, silent=True)
    assert me.control.driver is None


def test_ignores_driving_while_it_is_down(me):
    me.run(1, forward=1, look_left=1)
    for doing in ("fallen", "getting up"):
        me.doing = doing
        orders = me.run(1, forward=1, look_left=1)
        assert not orders.walk.any() and not orders.look.any()
    me.doing = "standing"
    assert me.run(1, forward=1).walk[0] == 0  # still held since before the fall
    me.run(0.1)
    assert me.run(1, forward=1).walk[0] > 0


def test_stop_also_holds_while_it_is_getting_up(me):
    me.doing = "getting up"
    me.control.stop()
    assert me.run(1) is None


def test_the_head_moves_stays_and_comes_back(me):
    left = me.run(0.5, look_left=1).look[1]
    assert left > 0.5
    assert me.run(1).look[1] == pytest.approx(left)
    assert me.run(9, look_left=1, look_up=-1).look == pytest.approx([-LOOK_LIMIT[0], LOOK_LIMIT[1]])
    me.control.look_ahead("me")
    assert me.run(0.1, silent=True).look[1] < LOOK_LIMIT[1]
    assert me.run(2).look == pytest.approx([0, 0])


def test_the_controller_beats_the_app_and_the_app_beats_the_rest(me):
    push = {"controller": 0.2, "app": 0.4, "voice": 0.6, "wandering": 1}

    def hold(*sources):
        for forward in (0, 1):  # let go first
            for _ in range(100):
                me.now += TICK
                for source in sources:
                    me.control.wish(source, [forward * push[source], 0, 0], [0, 0], me.now)
                me.orders = me.control.step(State("walking", 0, 0, 90, "", 0), me.now)
        return me.speed / FASTEST[0]

    assert hold(*push) == pytest.approx(0.2)
    assert me.control.report("me", me.now)["driver"] == "controller"
    assert hold("app", "voice", "wandering") == pytest.approx(0.4)
    assert hold("wandering", "voice") == pytest.approx(0.6)
    assert hold("wandering") == pytest.approx(WANDERING / FASTEST[0])  # less than it wants
