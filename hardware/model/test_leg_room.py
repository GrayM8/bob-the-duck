import sys

import pytest

import check
import joints
import leg_room
import shapes
from robot import robot

sys.path.append(str(joints.TRAINING))
import sim  # noqa: E402

OURS = ("trunk_front", "trunk_mid", "trunk_tail", "pan_front", "pan_rear")
TIGHTEST = [(-20.05, 12), (-20.05, -40), (-20.05, -70), (-4, -12), (-4, -40), (0, -70), (20.05, -40), (20.05, 0)]  # lean and swing


FOLDED = [(16, 0), (8, 8), (-4, 12)]  # the same, for the foot of a folded leg


def too_close(poses: list, parts: tuple[str, ...]) -> list:
    """What of these parts of the leg comes closer than 3 mm to the body's covers."""
    leg_room.SOLIDS.clear()
    leg_room.load()
    return [row for lean, swing in poses for row in leg_room.look((lean, swing, False), parts)[1] if row[1] in OURS]


def test_the_body_leaves_the_leg_3_mm():
    assert too_close(TIGHTEST, ("bracket", "thigh", "shin")) == []


@pytest.mark.xfail(sim.KNEE_AND_ANKLE > 104, reason="With knee and ankle bent more than 104 degrees together, the toe reaches the front belly.")
def test_the_body_leaves_the_foot_3_mm():
    assert too_close(FOLDED, ("foot",)) == []


def test_without_the_rules_the_leg_hits_the_body():
    leg_room.SOLIDS.clear()
    leg_room.load()
    assert min(leg_room.look((-20.05, -70, True), ("thigh", "shin"))[1])[0] < 0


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
