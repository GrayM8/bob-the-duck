import pytest

import leg_room

OURS = ("trunk_front", "trunk_mid", "trunk_tail", "pan_front", "pan_rear")
TIGHTEST = [(-20.05, 12), (-20.05, -40), (-20.05, -70), (0, -70), (20.05, -40), (20.05, 0)]  # lean and swing


@pytest.mark.parametrize("shell", ["today", "new"])
def test_the_next_body_leaves_the_leg_3_mm_and_todays_does_not(shell):
    leg_room.SOLIDS.clear()
    leg_room.load(shell)
    close = [row for lean, swing in TIGHTEST for row in leg_room.look((lean, swing, False))[1] if row[1] in OURS]
    assert (close == []) == (shell == "new"), close


def test_without_the_rules_the_leg_hits_the_body():
    leg_room.SOLIDS.clear()
    leg_room.load("new")
    assert min(leg_room.look((-20.05, -70, True))[1])[0] < 0
