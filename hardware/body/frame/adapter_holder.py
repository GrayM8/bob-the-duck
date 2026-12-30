"""adapter_holder: carries the servo adapter upright in front of the neck plate, its servo sockets at the top.

The neck plate has carbon in it, which conducts, and the adapter has bare metal on its back. So this part is ASA, and
the adapter's board stands more than 7 mm in front of the plate. It prints lying on its back.
"""
from trunk_shapes import *
from trunk_top_front import HOLDER_SCREWS as SCREWS
from trunk_top_front import NOSE, PLATE

UP = (1, 0, 0)
BACK = NOSE + PLATE                         # lies on the neck plate
SEAT = 31.0                                 # the back of the adapter's board
MIDDLE = 60.0                               # height of the board's middle
HOLES = [(y, MIDDLE + z) for y in (18.5, -18.5) for z in (14, -14)]     # y, z of the adapter's holes: M2.5 x 6
THICK, HEAD = 2.8, 1.8                      # the bars, and what is left of them under the screws' heads


def holder():
    front = BACK + THICK
    bar = lambda a, b, wide=9.0: prism("front", _bar(a, b, wide), BACK, front)
    s = bar(HOLES[0], HOLES[2]) + bar((0, HOLES[0][1]), (0, HOLES[1][1])) + bar(HOLES[1], HOLES[3], 7)     # narrower below, so the neck plate's screws stay free
    for y, z in HOLES:
        s += rod(6.6, (BACK, y, z), (SEAT, y, z))
    for y, z in SCREWS:
        s += rod(8, (BACK, y, z), (front, y, z))
    for y, z in HOLES:
        s -= rod(2.15, (SEAT - 5.2, y, z), (SEAT + 1, y, z))
    for y, z in SCREWS:
        s -= rod(2.5, (BACK - 1, y, z), (front + 1, y, z)) + rod(4.8, (BACK + HEAD, y, z), (front + 9, y, z))
    return s


def _bar(a, b, wide):
    """A straight bar between two points."""
    (y0, z0), (y1, z1) = a, b
    long = math.hypot(y1 - y0, z1 - z0); ny, nz = -(z1 - z0) / long * wide / 2, (y1 - y0) / long * wide / 2
    return [(y0 + ny, z0 + nz), (y1 + ny, z1 + nz), (y1 - ny, z1 - nz), (y0 - ny, z0 - nz)]


if __name__ == "__main__":
    save("adapter_holder", holder())
