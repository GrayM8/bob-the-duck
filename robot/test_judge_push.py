from functools import partial

from judge_push import topples

import sole
from sim import WALK


def test_a_hard_push_topples_him_and_none_does_not():
    push = partial(topples, str(WALK), sole.IN_USE, 0.5)
    assert push(("standing", "head", 12.0, 0, 0))
    assert not push(("standing", "head", 0.0, 0, 0))
