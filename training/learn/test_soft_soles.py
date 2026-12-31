"""Do the training's soles do the same as the simulator's? Needs no graphics card."""

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent.parent))
from sole import SOLES, Springs


def test_thousands_push_like_one():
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
    place = np.zeros((5, 2, 3)) + [0, 0, 0.036]
    turn = np.stack([np.stack([[[1.0, 0, 0], [0, 0, -1], [0, 1, 0]]] * 2)] * 5)

    def rug(x, y):
        return 5.0 * (x > 0.03)

    for _ in range(300):
        place = place + rng.normal(0, 0.0002, place.shape)
        pushes = many.push(array(place), array(turn), array(place), 0.002, rug)
        alone = [one.push(place[[i]], turn[[i]], place[[i]], 0.002, rug)[0] for i, one in enumerate(single)]
        assert np.allclose(pushes.numpy(), alone, atol=1e-6)
    assert many.slid.max() > 0 and many.stuck.any() | (many.down > 1).any()
