import math

import mujoco
import numpy as np
import pytest

import senses  # noqa: F401  finds the training folder
from judge_unlike import chance, span
from senses import Senses
from sim import build_model, our_robot
from unlike import CAMERA, Unlike

from rooms import make_home
from sensors import World, mount


def built(unlike: Unlike):
    robot = our_robot()
    unlike.robot(robot)

    def furnish(spec):
        mount(spec, CAMERA, math.radians(15))
        unlike.build(spec)

    bob = unlike.bob(build_model(robot, furnish), robot)
    bob.reset()
    return bob


def middle(bob) -> np.ndarray:
    mujoco.mj_forward(bob.model, bob.data)
    return bob.data.subtree_com[bob.model.body("base").id].copy()


def test_weight_and_its_middle():
    usual, other = built(Unlike()), built(Unlike(weight=10, middle=(5, -3)))
    assert other.model.body_subtreemass[1] == pytest.approx(1.1 * usual.model.body_subtreemass[1])
    assert middle(other) - middle(usual) == pytest.approx([0.005, -0.003, 0], abs=1e-6)


def test_motion_sensor_leaning_ahead_makes_him_think_his_nose_is_down():
    assert built(Unlike()).nose == pytest.approx(0, abs=1e-6)
    assert built(Unlike(leans=(2, 0))).nose == pytest.approx(math.radians(2))
    assert built(Unlike(leans=(0, 2))).sense()[1] == pytest.approx([0, math.sin(math.radians(2)), -math.cos(math.radians(2))])


@pytest.mark.parametrize("unlike, down, left", [
    (Unlike(leans=(2, 0)), 2, 0),  # he thinks the camera looks further down than it does
    (Unlike(leans=(0, 2)), 0, 2),
    (Unlike(camera=(2, 0)), -2, 0),  # it does look further down, but he doesn't know
    (Unlike(camera=(0, 2)), 0, -2),
])
def test_where_he_thinks_the_camera_looks(unlike, down, left):
    """down and left: how much further down and to the left it leans in his mind than in truth."""
    bob = built(unlike)
    one = Senses(bob, World(make_home(3)), [CAMERA], 3, {})
    before = one.head_off[CAMERA].copy()
    unlike.fool(one)
    nod, tilt = np.degrees(one.head_off[CAMERA] - before)
    wrong = np.array([[1, 0, nod], [0, 1, -tilt], [-nod, tilt, 1]])  # as in Senses.picture()
    assert -wrong[2, 0] == pytest.approx(down, abs=1e-9)
    assert -wrong[2, 1] == pytest.approx(left, abs=1e-9)
    # And what the camera really does: its own axes in the world.
    now, usual = (one.data.site(CAMERA).xmat.reshape(3, 3) for one in (bob, built(Unlike())))
    assert np.degrees(np.arcsin(-now[2, 0]) - np.arcsin(-usual[2, 0])) == pytest.approx(unlike.camera[0], abs=0.05)
    assert np.degrees(np.arcsin(-now[2, 1]) - np.arcsin(-usual[2, 1])) == pytest.approx(unlike.camera[1], abs=0.1)  # about its line of sight


def test_weaker_servos_push_less():
    usual, weak = built(Unlike()).servos.servo, built(Unlike(servos=0.85)).servos.servo
    assert weak.most(1, 11) == pytest.approx(0.85 * usual.most(1, 11))
    assert weak.stiffness(20, 11) == pytest.approx(0.85 * usual.stiffness(20, 11))


def test_he_stands_with_play_and_his_servos_see_it():
    bob = built(Unlike(play=2))
    for _ in range(100):
        bob.tick()
    assert bob.upright > 0.99
    slack = np.degrees(bob.data.qpos[bob.loose[0]])
    assert 0.5 < np.abs(slack).max() < 1.2
    assert bob.sense()[2][bob.LOOSE] == pytest.approx(bob.data.qpos[bob.qpos[bob.LOOSE]] + bob.data.qpos[bob.loose[0]])


def test_late_and_with_play():
    bob = built(Unlike(play=2, delay=10, leans=(1, 0)))
    for _ in range(50):
        bob.tick()
    now = []
    for _ in range(6):
        bob.step()
        now.append(bob.now())
    for late, then in zip(bob.sense(), now[0], strict=True):
        assert late == pytest.approx(then)
    assert bob.surely()[1] == pytest.approx(now[-1][2])


def test_chance():
    home = {"falls": [], "gave up": 0, "crossed": 4}
    same, falls = [home] * 20, [{**home, "falls": [(1, "rug")]}] * 20
    assert chance(falls, same, "falls") < 0.001 and chance(same, falls, "falls") == 1
    assert chance([{**home, "gave up": 1}] * 20, same, "turned back at edges") < 0.001


def test_span():
    assert span(0, 1) == pytest.approx((0, 3.69), abs=0.01)
    assert span(10, 2) == pytest.approx((4.80 / 2, 18.39 / 2), abs=0.01)
