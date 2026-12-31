"""Do the training's soles do the same as the simulator's? Needs no graphics card."""

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).parent.parent))
from sole import SOLE, SOLES, Springs


FLAT = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])


def tipped(onto_toe: float, aside: float) -> np.ndarray:
    """How a foot is turned that is tilted by so many degrees."""
    a, b = np.radians((onto_toe, aside))
    along = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    return along @ np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]]) @ FLAT


@pytest.mark.parametrize("tilt", [(0, 0), (8, 0), (-8, 0), (0, 8), (0, -8), (-5, 12)], ids=["flat", "toe", "heel", "left", "right", "corner"])
def test_thousands_push_like_one(tilt):
    rng = np.random.default_rng(0)
    stiffness, damping, grip = rng.uniform(0.5, 4.0, 5), rng.uniform(0.2, 1.8, 5), rng.uniform(0.3, 1.0, 5)
    left = rng.uniform(0.5, 1.0, 5)

    def array(values):
        return torch.tensor(np.array(values), dtype=torch.float64)

    def each(values):
        return array(values).view(-1, 1, 1)

    many = Springs(SOLES["v2.1"], 0.006, 5, each(grip), each(stiffness), each(damping), torch, array, each(left))
    single = [
        Springs(SOLES["v2.1"], 0.006, 1, *settings, left=share)
        for *settings, share in zip(grip, stiffness, damping, left, strict=True)
    ]
    turn = np.stack([np.stack([tipped(*tilt)] * 2)] * 5)
    lowest = (single[0].places @ tipped(*tilt).T)[:, 2].min()
    place = np.zeros((5, 2, 3)) + [0, 0, -lowest - 0.002]  # 2 mm in the floor

    def rug(x, y):
        return 5.0 * (x > 0.03)

    for _ in range(300):
        place = place + rng.normal(0, 0.0002, place.shape)
        pushes = many.push(array(place), array(turn), array(place), 0.002, rug)
        alone = [one.push(place[[i]], turn[[i]], place[[i]], 0.002, rug)[0] for i, one in enumerate(single)]
        assert np.allclose(pushes.numpy(), alone, atol=1e-6)
    assert many.slid.max() > 0 and many.stuck.any() | (many.down > 1).any()


def test_softened_soles_are_flat_as_ever():
    """The training caps how stiff a sole may get, because it takes longer steps. That must not depend on the place: flat on
    the floor it stays the calculated curve with the cap, and what is softer than the cap stays as it is."""
    ours, most, stiffness = SOLES["v2.1"], 480, torch.tensor([0.5, 1.0, 4.0]).view(-1, 1, 1).double()
    springs = Springs(ours, robots=3, stiffness=stiffness, damping=0.0, xp=torch, array=lambda x: torch.tensor(np.array(x)).double())
    springs.soften(most)
    turn = torch.tensor(np.stack([np.stack([FLAT] * 2)] * 3))
    for mm in (0.5, 1.0, 2.0, 3.0, 4.0, 4.9):
        place = torch.tensor(np.tile([0, 0, -SOLE[1] - mm / 1000], (3, 2, 1)))
        springs.push(place, turn, place, 1e9)
        for times, down in zip((0.5, 1.0, 4.0), springs.down[:, 0], strict=True):
            slopes = np.minimum(times * np.diff(ours.newtons) / np.diff(ours.mm), most)
            capped = np.append(0, np.cumsum(slopes * np.diff(ours.mm)))
            assert float(down) == pytest.approx(np.interp(mm, ours.mm, capped), rel=1e-6)
