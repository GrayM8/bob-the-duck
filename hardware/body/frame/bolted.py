"""Parts that only make sense screwed together, joined into one solid for the strength check: trunk_top is the front deck, the neck
plate and the back cage, nod_link and turn_link are the links in the neck. In hardware/model:

    uv run ../body/frame/bolted.py                                          # writes _out/trunk_top.step, nod_link.step and turn_link.step
    uv run strength.py trunk_top --shape ../body/frame/_out/trunk_top.step

The parts are joined only in a disc round each screw that holds them together, and where the posts' ridges sit in the neck plate. Elsewhere a thin gap keeps
them apart, because faces that only touch can't pull on each other. The corners stay sharp here: that saves most of the
time, and the real, rounded corners hold a little more.
"""
import os

os.environ["SHARP"] = "1"

import neck_links as links
import trunk_top_back as cage
import trunk_top_front as deck
from trunk_shapes import *


def trunk_top():
    x = cage.FACE
    floor = box(cage.TOE + .5, x - .1, -19.6, 19.6, cage.FLOOR - .01, cage.FLOOR + .15)
    for a, y in cage.J1_REAR + cage.J3:
        floor -= rod(7 if (a, y) in cage.J3 else 10, (a, y, 40), (a, y, 60))
    # only the ears and beams stop at the front deck. The side walls run on into it, so they aren't cut
    face = box(x - .15, x + .01, -60, 60, 40, 90) - both(box(x - 1, x + 1, cage.INSIDE, cage.TUBE + .1, 40, cage.POST + .1) + box(x - 1, x + 1, 5.9, cage.TUBE + .1, 40, 56.4))
    for y, z in cage.J2:
        face -= rod(11, (x - 9, y, z), (x + 9, y, z))
    # the screws from the sides press the cage's feet and the deck's walls together, over a gap of a tenth of a millimeter
    sides = both(sum((rod(8, (a, cage.TUBE, z), (a, 20, z)) - rod(4.2, (a, 19, z), (a, 21, z)) for a, z in cage.J4), start=Part()))
    # neck_plate, joined at its screws and along its two grooves
    n, (a, b, _) = deck.NOSE, deck.RIDGE
    front = box(n - .01, n + .15, -60, 60, 40, 90) - both(box(n - 1, n + 9, a - .2, b + .2, 49, deck.POST - 2))
    front -= box(n - 1, n + 9, -11.75, 11.75, deck.NECK_FLOOR + .2, 99)   # the plate's pad reaches in between the posts
    for y, z in deck.PLATE_SCREWS:
        front -= rod(5.4, (n - 9, y, z), (n + 9, y, z))
    grooves = both(box(n - .01, n + deck.RIDGE[2] + .3, a - .2, b + .2, 49, deck.POST - 2))
    both_parts = deck.build() + (cage.build() - floor - face) + sides + (deck.neck_plate() + grooves - front)
    return max(both_parts.solids(), key=lambda s: s.volume)


def nod_link():
    """Its three screws press the cheek on harder than any fall pulls at it, so the whole face counts as joined. The brass inserts are
    melted in and fill their holes."""
    both_parts = links.neck_head_link() + links.nod_cheek()
    for x, z in links.CHEEK_SCREWS:
        both_parts += rod(4.4, (x, links.RIGHT, z), (x, links.RIGHT + 5.7, z))
    return max(both_parts.solids(), key=lambda s: s.volume)


def turn_link():
    both_parts, (_, y), top = links.head_neck_link() + links.head_yoke(), links.AXIS, links.YOKE[3]
    for q, a in links.YOKE_SCREWS:
        both_parts += rod(8, (a, y + q, top - .05), (a, y + q, top + .15)) - rod(4.2, (a, y + q, top - 1), (a, y + q, top + 1))
    return max(both_parts.solids(), key=lambda s: s.volume)


if __name__ == "__main__":
    for build in (trunk_top, nod_link, turn_link):
        if not sys.argv[1:] or build.__name__ in sys.argv[1:]:
            save(build.__name__, build())
