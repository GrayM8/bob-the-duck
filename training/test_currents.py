"""Are the sums in currents.py right? The scenes themselves are the simulator's."""

import numpy as np
import pytest

from currents import CABLES, CHAINS, CONTACTS, FUSE, SIM_DT, fuse_used, given_back, grounds, smooth
from sim import JOINTS


def test_every_servo_hangs_on_one_cable():
    fed = [joint for both in CABLES.values() for joints in both for joint in joints]
    assert sorted(fed) == sorted(JOINTS)
    assert sorted(fed) == sorted(joint for chain in CHAINS.values() for joint in chain)


@pytest.mark.parametrize("amps, seconds", [(8.0, 1.0), (12.0, 0.1)])
def test_the_fuse_opens_when_its_sheet_says(amps, seconds):
    steady = np.full(round(seconds / SIM_DT), amps)
    assert fuse_used(steady) == pytest.approx(1, rel=0.01)
    assert fuse_used(-steady) == pytest.approx(1, rel=0.01)


def test_the_fuse_does_not_mind_what_it_is_made_for():
    assert fuse_used(np.full(5000, FUSE)) == 0
    assert fuse_used(np.full(round(0.2 / SIM_DT), 5.2)) < 0.01


def test_ground_rise():
    for contacts, ohms in CONTACTS.items():
        net = grounds()[contacts]
        for cable, both in CABLES.items():
            v = net[cable]
            assert v.shape == (len(both[0]),) * 2
            assert np.allclose(v, v.T) and (v > 0).all()  # current anywhere lifts all of them
        # Along the hip each servo's ground lies higher than the one before it.
        assert (np.diff(np.diag(net["hip"])) > 2 * ohms).all()
    good, worn = grounds().values()
    assert all((worn[c] > good[c]).all() for c in CABLES)


def test_averages_and_energy():
    assert smooth(np.array([0.0, 3.0, 3.0, 0.0]), 2 * SIM_DT).max() == 3
    # 2 W back for 10 steps, a bit used in between, then 1 W back for 10.
    watts = np.array([5.0] + [-2.0] * 10 + [4.0] + [-1.0] * 10)
    assert given_back(watts) == pytest.approx((20 - 4 + 10) * SIM_DT)
