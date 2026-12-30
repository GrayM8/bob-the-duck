import pytest

import check
import joints
import leg_room
import shapes
from robot import LEGS, robot

OURS = ("trunk_front", "trunk_mid", "trunk_tail", "pan_front", "pan_rear")
TIGHTEST = [(-20.05, 12), (-20.05, -40), (-20.05, -70), (0, -70), (20.05, -40), (20.05, 0)]  # lean and swing


@pytest.mark.parametrize("legs", LEGS)
def test_the_body_leaves_the_leg_3_mm(legs):
    leg_room.SOLIDS.clear()
    leg_room.load(legs)
    close = [row for lean, swing in TIGHTEST for row in leg_room.look((lean, swing, False))[1] if row[1] in OURS]
    assert close == []


def test_without_the_rules_the_leg_hits_the_body():
    leg_room.SOLIDS.clear()
    leg_room.load()
    assert min(leg_room.look((-20.05, -70, True))[1])[0] < 0


def test_the_hip_blocks_turn_without_touching_the_body():
    """They sit in a pocket of the body, so they get 1 mm, not 3."""
    solids = {item.id: check.Solid(item.id, shapes.build(item.part).bodies, item) for item in robot().items if item.id.endswith(("hip_upper", "hip_lower")) or item.id in OURS}
    for side in ("left", "right"):
        for turn in range(-20, 21, 4):
            places = joints.pose({f"{side}_hip_yaw": turn})
            move = check.between(places["trunk"], places[f"{side}_hip"])
            for block in ("upper", "lower"):
                for cover in OURS:
                    gap = leg_room.distance(solids[cover].tree, solids[f"{side}_hip_{block}"].tree, move)
                    assert gap > 1, (cover, side, block, turn)
