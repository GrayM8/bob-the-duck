"""The springs that stand in for the soft sole push back like the calculated one."""

import numpy as np
import pytest

import judge
import sole
from sim import WALK
from sole_wear import Sliding

DT = 0.0005  # s
FLAT = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])  # how a foot is turned when its sole is level: its y axis is up


def squeeze(springs, mm, tilt=0.0, aside=0.0, steps=400, pitch=0.0):
    """N and N·m on one foot that is held still like this. tilt: to the side, pitch: onto its toe."""
    c, s, d, t = np.cos(tilt), np.sin(tilt), np.cos(pitch), np.sin(pitch)
    turn = np.array([[d, 0, t], [0, 1, 0], [-t, 0, d]]) @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ FLAT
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
    ours = sole.SOLES["v2.1"]
    springs = sole.Springs(ours, grip=0.6)
    down = squeeze(springs, 1)[2]
    held = squeeze(springs, 1, aside=0.0001)[1]
    assert held == pytest.approx(-0.1 * ours.across, rel=0.01)
    assert not springs.slid.any()
    for aside in (0.001, 0.002, 0.003, 0.004, 0.005):
        pull = squeeze(springs, 1, aside=aside)[1]
    assert pull == pytest.approx(-0.6 * down, rel=0.01)
    assert springs.slid[0, 0, 1] == pytest.approx(0.005 - 0.6 * down / ours.across / 1000, rel=0.05)


def test_rubbing_is_load_times_way():
    """What sole_wear.py adds up. Nothing else about the sole may change by it."""
    ours = sole.SOLES["v2.1"]
    springs, plain = Sliding(ours), sole.Springs(ours)
    for aside in (0, 0.001, 0.002, 0.003, 0.004, 0.005):
        push = squeeze(springs, 1, aside=aside)
        assert (push == squeeze(plain, 1, aside=aside)).all()
    assert springs.rubbed[0].sum() == pytest.approx(push[2] * springs.slid[0, 0, 1], rel=0.01)
    assert not springs.rubbed[0, 1:].any()  # flat on the floor


def test_tips_over_its_flank():
    springs = sole.Springs(sole.SOLES["v2.1"])
    levers = []
    for lean in np.radians((5, 25)):  # about the middle of the sole's lower side
        push = squeeze(springs, 1 - 1000 * 0.008 * np.sin(lean), lean)
        levers.append(abs(push[3]) / push[2])
    assert levers[0] < 0.0085 and levers[1] > 0.0095


def test_tilted_it_pushes_about_as_hard_as_calculated():
    lean, edge = np.radians(8), 0.008  # m from the middle to each row of springs
    for mm, newtons in ((1, 25), (1.5, 33), (2, 38), (3, 68), (4, 113)):
        middle = mm - 1000 * edge * np.sin(lean)
        assert squeeze(sole.Springs(sole.SOLES["v2.1"]), middle, lean)[2] == pytest.approx(newtons, rel=0.15)


@pytest.mark.parametrize("degrees", [4, 8, -4, -8])
def test_on_heel_and_toe_it_pushes_about_as_hard_as_calculated(degrees):
    """Until December 31, 2026 it was only half as hard there. From squeeze_sole.py whole --pitch 4, 8 and -8, less 5 % for its
    coarse mesh, as flat on the floor. At 15 degrees the springs push half as hard as calculated, but he hardly ever loads a foot
    like that: 0.4 % of what heels and toes carry while he walks."""
    calculated = {4: ((1, 7.1), (1.5, 13.6), (2, 21.5), (2.5, 29.4), (3, 41.7)), 8: ((1, 4.6), (1.5, 9.6), (2, 15.2), (2.5, 23.9), (3, 30.2))}
    lean, springs = np.radians(degrees), sole.Springs(sole.SOLES["v2.1"])
    up = FLAT.T @ [-np.sin(lean), 0, np.cos(lean)]
    above = 1000 * (sole.SOLE @ up - (np.asarray(springs.places) @ up).min())  # mm, the sole's middle over its lowest end
    for mm, newtons in calculated[abs(degrees)]:
        assert squeeze(sole.Springs(sole.SOLES["v2.1"]), mm - above, pitch=lean)[2] == pytest.approx(newtons, rel=0.2)


def test_counts_what_holds_the_foot_besides_the_springs():
    """He stands on soles that have no force left: on the hard blocks. The springs feel nothing, but his weight is there."""
    robot = judge.robot_for(judge.Setup(str(WALK), None, servo="measured", sole="v2.1", sole_stiffness=1e-6))
    robot.reset()
    down = []
    for _ in range(60):
        robot.tick()
        down.append(robot.soles.down.copy())
    weight = robot.model.body_mass.sum() * 9.81
    assert robot.soles.springs.down.sum() < 0.1 and np.sum(down[30:], 1).mean() == pytest.approx(weight, rel=0.03)


@pytest.mark.parametrize("setup", [{"sole": "v2.1"}, {"sole": "v2.1", "floor": ("rug edge", 6)}])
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
