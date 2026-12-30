"""Can every part really come off the way robot.py says? Slides each one out and tells what stops it.

    uv run pull_out.py                      # every part, in the order robot.py gives
    uv run pull_out.py battery trunk_tail   # only these
    uv run pull_out.py --shell new          # the next version of body, thigh covers and neck

Before a part's turn, everything in its area with a lower `order` is gone, and so is what holds it.
Shell parts come off the whole robot. For the parts inside, all shells are off and their area, such
as a leg, lies on the bench by itself. A part may rub by as much as it does in its place, and after
20 mm it is free: from there you can turn it.
"""

import argparse

import numpy as np

import check
import shapes
from core import Item
from robot import FRAMES, LEGS, SHELLS, robot

FAR = 20  # mm


def gone_before(item: Item, items: list[Item]) -> set[str]:
    """What is already off when it is this part's turn, and what comes off together with it."""
    off = {other.id for other in items if other.area == item.area and other.order < item.order}
    off |= set(item.held_by) | set(item.after)
    if item.part.layer != "shell":
        off |= {other.id for other in items if other.area != item.area or other.part.layer == "shell"}
    rides = {item.id}  # parts held by this one stay on it
    while more := {other.id for other in items if rides & set(other.held_by)} - rides:
        rides |= more
    return off | rides


def stopped_by(solid: check.Solid, others: list[check.Solid]) -> tuple[check.Solid, float, float] | None:
    """The first part in the way: which one, after how many mm, and how deep it would have to go through."""
    way = np.array(solid.item.pull, float)
    way /= np.linalg.norm(way)
    rubs = {}
    for far in range(1, FAR + 1):
        move = np.eye(3), way * far
        for other in others:
            if not check.close(other, solid.low + move[1], solid.high + move[1], 0):
                continue
            if check.gap(other, solid, move)[0] > 0:
                continue
            if other.id not in rubs:
                rubs[other.id] = check.overlap(other.whole, solid.whole)[0]
            deep = check.overlap(other.whole, solid.whole, move)[0]
            if deep > max(rubs[other.id], check.PRESS):
                return other, far, deep
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="*", metavar="ITEM", help="ids in robot.py")
    parser.add_argument("--shell", choices=SHELLS, default="today")
    parser.add_argument("--legs", choices=LEGS, default="today")
    parser.add_argument("--frame", choices=FRAMES, default="today")
    args = parser.parse_args()
    items = [item for item in robot(shell=args.shell, legs=args.legs, frame=args.frame).items if item.part.kind != "wire"]
    if unknown := set(args.parts) - {item.id for item in items}:
        parser.error(f"not in robot.py: {', '.join(unknown)}")
    solids = [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in items]
    stuck = 0
    chosen = [solid for solid in solids if not args.parts or solid.id in args.parts]
    for solid in sorted(chosen, key=lambda s: (s.item.area, s.item.order)):
        gone = gone_before(solid.item, items)
        found = stopped_by(solid, [other for other in solids if other.id not in gone])
        if found:
            other, far, deep = found
            stuck += 1
            print(f"{solid.item.part.name} hits {other.item.part.name} after {far:g} mm, {deep:.1f} mm deep  [{solid.id}, {other.id}]", flush=True)
    print(f"{len(chosen) - stuck} of {len(chosen)} come off freely.")


if __name__ == "__main__":
    main()
