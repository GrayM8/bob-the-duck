"""The springs that stand in for the soft sole push back like the calculated one."""

import numpy as np
import pytest

import judge
import sole
from sim import WALK

DT = 0.0005  # s
FLAT = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])  # how a foot is turned when its sole is level: its y axis is up


def squeeze(springs, mm, tilt=0.0, aside=0.0, steps=400):
    """N and N·m on one foot that is held still like this."""
    c, s = np.cos(tilt), np.sin(tilt)
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ FLAT
    middle = turn @ sole.SOLE
    place = np.array([0, aside, -mm / 1000]) - middle
    for _ in range(steps):
        push = springs.push(np.stack([place] * 2)[None], np.stack([turn] * 2)[None], np.stack([place + middle] * 2)[None], DT)
    return push[0, 0]


@pytest.mark.parametrize("name", sole.SOLES)
def test_pushes_as_hard_as_calculated(name):
    ours = sole.SOLES[name]
    for mm in (0.5, 1, 2, 3, 4):
        assert squeeze(sole.Springs(ours), mm)[2] == pytest.approx(np.interp(mm, ours.mm, ours.newtons), rel=1e-6)
    assert squeeze(sole.Springs(ours, stiffness=0.6), 2)[2] == pytest.approx(0.6 * np.interp(2, ours.mm, ours.newtons))
    assert (squeeze(sole.Springs(ours), -1) == 0).all()  # in the air


def test_gives_way_sideways_until_it_slips():
    ours = sole.SOLES["v2"]
    springs = sole.Springs(ours, grip=0.6)
    down = squeeze(springs, 1)[2]
    held = squeeze(springs, 1, aside=0.0001)[1]
    assert held == pytest.approx(-0.1 * ours.across, rel=0.01)
    assert not springs.slid.any()
    for aside in (0.001, 0.002, 0.003, 0.004, 0.005):
        pull = squeeze(springs, 1, aside=aside)[1]
    assert pull == pytest.approx(-0.6 * down, rel=0.01)
    assert springs.slid[0, 0, 1] == pytest.approx(0.005 - 0.6 * down / ours.across / 1000, rel=0.05)


def test_resists_small_tilts():
    ours, lean = sole.SOLES["v1.1"], 0.005
    mm = np.interp(27, ours.newtons, ours.mm)  # he stands on one foot
    twist = squeeze(sole.Springs(ours), mm, lean)[3] - squeeze(sole.Springs(ours), mm, 0)[3]
    assert abs(twist) / lean == pytest.approx(5.3, rel=0.15)


@pytest.mark.parametrize("setup", [{"sole": "v2"}, {"sole": "v2", "floor": ("rug edge", 6)}])
def test_stands_still_and_walks_on_it(setup):
    robot = judge.robot_for(judge.Setup(str(WALK), None, servo="measured", **setup))
    robot.reset()
    down = []
    for i in range(200):
        if i == 100:
            robot.drive(0.25)
        robot.tick()
        down.append(robot.soles.springs.down.sum())
    weight = robot.model.body_mass.sum() * 9.81
    assert np.allclose(down[60:100], weight, rtol=0.03)
    assert not robot.fallen and robot.position[0] > 0.2
    assert max(landing[1] for landing in robot.soles.landings) < sole.HARD + 0.3
