"""Front deck, neck plate and back cage as one solid, for the strength check. In hardware/model:

    uv run ../body/frame/bolted.py                                          # writes _out/trunk_top.step
    uv run strength.py trunk_top --shape ../body/frame/_out/trunk_top.step

The parts are joined only in a disc round each screw that holds them together, and where the posts' ridges sit in the neck plate. Elsewhere a thin gap keeps
them apart, because faces that only touch can't pull on each other. The corners stay sharp here: that saves most of the
time, and the real, rounded corners hold a little more.
"""
import os

os.environ["SHARP"] = "1"

import trunk_top_back as cage
import trunk_top_front as deck
from trunk_shapes import *


def build():
    x = cage.FACE
    floor = box(cage.TIP - .5, x - .1, -19.6, 19.6, cage.FLOOR - .01, cage.FLOOR + .15)
    for a, y in cage.J1_REAR:
        floor -= rod(10, (a, y, 40), (a, y, 60))
    face = box(x - .15, x + .01, -60, 60, 40, 90)
    for y, z in cage.J2:
        face -= rod(9, (x - 9, y, z), (x + 9, y, z))
    # neck_plate, joined at its screws and along its two grooves
    n, (a, b, _) = deck.NOSE, deck.RIDGE
    front = box(n - .01, n + .15, -60, 60, 40, 90) - both(box(n - 1, n + 9, a - .2, b + .2, 49, deck.POST - 2))
    for y, z in deck.PLATE_SCREWS:
        front -= rod(5.4, (n - 9, y, z), (n + 9, y, z))
    grooves = both(box(n - .01, n + deck.RIDGE[2] + .3, a - .2, b + .2, 49, deck.POST - 2))
    both_parts = deck.build() + (cage.build() - floor - face) + (deck.neck_plate() + grooves - front)
    return max(both_parts.solids(), key=lambda s: s.volume)


if __name__ == "__main__":
    save("trunk_top", build())
