"""Can every part really come off the way robot.py says? Slides each one out and tells what stops it.

    uv run pull_out.py                      # every part, in the order robot.py gives
    uv run pull_out.py battery trunk_tail   # only these

Before a part's turn, everything in its area with a lower `order` is gone, and so is what holds it.
Shell parts come off the whole robot. For the parts inside, all shells are off and their area, such
as a leg, lies on the bench by itself. A part may rub by as much as it does in its place, and after
20 mm it is free: from there you can turn it, and a plug sooner. The hip swing servos don't come out in a straight line: they follow
the tilted way that robot.py's building step describes.

It ends with an error if a part is stuck, and GitHub runs it for every change.
"""

import argparse
import sys

import numpy as np

import check
import joints
import shapes
from core import Item, left_behind
from robot import robot

FAR = 20  # mm
PLUGS = {"usb_camera": 13, "usb_antennas": 13, "usb_ears": 13, "usb_antennas_end": 7, "left_antenna_plug": 5, "right_antenna_plug": 5}  # mm: a plug is free once it is out of its socket. 12 mm of a USB-A plug are in there, 6.7 of a USB-C one and 4 of a servo's
TURNED = {"nod_cheek": {"head_yaw": -100.0}}  # what only comes off with a joint turned: here the wire tray's opening has to face the right

# The hip swing servo's way out of its bracket: mm forward, mm up, and degrees of tilt round the middle of its case, front edge last
TILTED = [(0, 0, 0), (-2.5, -1, -6), (-5.5, -2.5, -12), (-8.5, -4.5, -18), (-11.5, -7.5, -24), (-14.5, -10.5, -30), (-17.5, -13.5, -36), (-20.5, -16.5, -42), (-23.5, -19.5, -48), (-25, -34, -60)]
CASE = np.array([-15.0, 90.0, 0.0])  # the middle of the left one's case
ON_THE_SERVO = "hip_pitch_horn", "hip_pitch_free_horn", "thigh_inner_plate", "thigh_spacer"  # screwed to it before it goes in, so they come out with it. test_hips.py moves them too
FIRST = {"neck_collar": (4.0, 0, 0)}  # mm a part goes before it follows its `pull`: here until its hook is free
SNAPS = {"trunk_mid": 2.2, "pan_edge": 0.4}  # mm its hooks spring aside, or its soft bulb gets squeezed
TILTED_RUB = 0.6  # mm. The bracket holds the servo without play, so on this way it may rub


def tilted(x: float, z: float, tilt: float, side: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """One place on that way, as a turn and a shift. side: 1 for the left servo, -1 for the right one."""
    a, middle = np.radians(tilt), CASE * (1, side, 1)
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    return turn, middle - turn @ middle + (x, 0, z)


def ways(item: Item) -> list[tuple[float, tuple[np.ndarray, np.ndarray]]]:
    """Every place on a part's way out: how many mm it has gone, and the turn and shift from where it sits."""
    if item.id.endswith("_hip_pitch_servo"):
        side = 1 if item.id.startswith("left") else -1
        spots = [spot for one, two in zip(TILTED, TILTED[1:]) for spot in np.linspace(one, two, 7)[1:]]
        return [(float(np.hypot(x, z)), tilted(x, z, tilt, side)) for x, z, tilt in spots]
    way = np.array(item.pull, float)
    way /= np.linalg.norm(way)
    first = np.array(FIRST.get(item.id, (0, 0, 0)), float)
    long = round(float(np.linalg.norm(first)))
    begin = [(far, (np.eye(3), first * far / long)) for far in range(1, long + 1)]
    return begin + [(long + far, (np.eye(3), first + way * far)) for far in range(1, PLUGS.get(item.id, FAR) + 1)]


def gone_before(item: Item, items: list[Item]) -> set[str]:
    """What is already off when it is this part's turn, and what comes off together with it."""
    if item.part.id.startswith(("insert_", "nut_")):  # pressed into the bare part before anything else goes on, and they stay in it
        return {other.id for other in items}
    if item.rides:
        return left_behind(item, items) | {item.id} | {other.id for other in items if item.id in other.held_by}
    off = {other.id for other in items if other.area == item.area and other.order < item.order}
    off |= set(item.held_by) | set(item.after)
    if item.id.endswith("_hip_pitch_servo"):
        side = item.id.partition("_")[0]
        off |= {other.id for other in items if other.id.startswith(tuple(f"{side}_{part}" for part in ON_THE_SERVO))}
    if item.part.layer != "shell":
        off |= {other.id for other in items if other.area != item.area or other.part.layer == "shell"}
    off |= {other.id for other in items if other.part.id.startswith("insert_") and other.held_by[0] in off}  # an insert goes with its part
    rides = {item.id} | {other.id for other in items if other.rides == item.id}  # parts held by this one stay on it
    while more := {other.id for other in items if rides & set(other.held_by)} - rides:
        rides |= more
    return off | rides


def stopped_by(solid: check.Solid, others: list[check.Solid]) -> tuple[check.Solid, float, float] | None:
    """The first part in the way: which one, after how many mm, and how deep it would have to go through."""
    rubs, moved = {}, joints.pose(TURNED.get(solid.id, {}))
    may_rub = TILTED_RUB if solid.id.endswith("_hip_pitch_servo") else SNAPS.get(solid.id, check.PRESS)
    for far, (turned, gone) in ways(solid.item):
        for other in others:
            turn, shift = check.between(moved[other.item.on], moved[solid.item.on])
            move = turn @ turned, shift + turn @ gone
            spots = solid.corners @ move[0].T + move[1]
            if not check.close(other, spots.min(0), spots.max(0), 0):
                continue
            if check.gap(other, solid, move)[0] > 0:
                continue
            if other.id not in rubs:
                rubs[other.id] = check.overlap(other.whole, solid.whole, (turn, shift))[0]
            deep = check.overlap(other.whole, solid.whole, move)[0]
            if deep > max(rubs[other.id], may_rub):
                return other, far, deep
    return None


def stuck(chosen=()) -> list[str]:
    """What stops each of these parts, or of all, one line for each that doesn't come off freely."""
    items = [item for item in robot().items if item.part.kind != "wire"]
    solids, found = [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in items], []
    for solid in sorted((solid for solid in solids if not chosen or solid.id in chosen), key=lambda s: (s.item.area, s.item.order)):
        gone = gone_before(solid.item, items)
        if stop := stopped_by(solid, [other for other in solids if other.id not in gone]):
            other, far, deep = stop
            found.append(f"{solid.item.part.name} hits {other.item.part.name} after {far:g} mm, {deep:.1f} mm deep  [{solid.id}, {other.id}]")
            print(found[-1], flush=True)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="*", metavar="ITEM", help="ids in robot.py")
    args = parser.parse_args()
    known = {item.id for item in robot().items if item.part.kind != "wire"}
    if unknown := set(args.parts) - known:
        parser.error(f"not in robot.py: {', '.join(unknown)}")
    count = len(args.parts or known)
    caught = len(stuck(args.parts))
    print(f"{count - caught} of {count} come off freely.")
    sys.exit(bool(caught))


if __name__ == "__main__":
    main()
