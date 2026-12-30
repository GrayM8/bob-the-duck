"""head_servo_mount: a cap over the upper end of the tilt servo that carries the head's deck.

Drawn from the servo's data and the free room round it. The case pushes on a roof and four walls, so in a fall the four
small screws only hold it in place. Two short shelves on each side carry the deck's rails, one at each screw, and the roof and
both end walls tie them together, for in front the deck has nothing else that joins them. It prints standing on the edge below, without supports.
"""
from trunk_shapes import *

MIDDLE = .1                                 # y of the servo's middle
CASE = 45.0, 77.0, 12.56, 229.25            # rear and front face of the servo's case, half its width and its top, with .2 to .3 of room: the roof is a bridge of 25 mm and sags a little
RAISED = (43.55, 7.45, 228.2), (79.25, 9.6, 224.0)      # what stands out of the case behind and in front: how far, half its width, and up to which height
BACK, FRONT = 41.1, 81.4                    # the neck's links turn past behind, the depth camera's plate stands in front
WALL, ROOF = 2.4, 231.0                     # side walls, and the top. The microphones' board is 3 mm above
SHELF, TOP = 32.0, 223.8                    # how far out the shelves reach, and where the deck's rails lie on them
THICK = 3.8                                 # of the shelves
LINK = 193.85, 20.4, 43.0                   # the round end of the turn and tilt link turns in here: height of its axis, the arch's radius, and up to which x. The link's face is at 42.2 and 19 in radius, and it widens at 45 degrees like the arch
LOW = 206.0, 211.0                          # lower edge of the rear and the front wall. The servo's plugs are below the front one
SCREWS = (222.84, 2.3), (226.6, 2.7)        # height of the two case screws behind and in front, 2 x 6, and the plastic under their heads
DECK = [(x, s * 27.4) for x in (46, 76) for s in (1, -1)]       # M3 x 8 up into the deck
SHELVES = (BACK, 51.5), (70.5, FRONT)       # from x to x
RIBS = (BACK, 42.8), (49.6, 51.5), (70.5, 72.4), (79.2, FRONT)  # under them, from x to x. Between them the printer bridges 7 mm
SEAT = 3.5                                  # plastic under their heads


def head_servo_mount():
    x0, x1, half, top = CASE
    m, out = MIDDLE, half + WALL
    s = box(BACK, FRONT, m - out, m + out, LOW[0], ROOF)
    # shelves, each on two ribs that slope at 45 degrees and need no supports
    low = TOP - THICK - (SHELF - out)
    slope = Part() + [box(a, b, out - 1, SHELF, TOP - THICK, TOP) for a, b in SHELVES]
    for a, b in RIBS:
        slope += prism("front", [(out - 1, low - 1), (SHELF, TOP - THICK), (SHELF, TOP), (out - 1, TOP)], a, b)
    slope -= box(0, 99, 0, 60, 0, LOW[0])      # level with the rim, or the part would stand on the ribs' points on the printer
    s += slope + mirror(slope, about=Plane.XZ)
    s -= box(x0, x1, m - half, m + half, 0, top) + box(x1 - 1, FRONT + 1, m - half, m + half, 0, LOW[1])
    for (reach, wide, high), end in zip(RAISED, (x0 + 1, x1 - 1)):
        s -= box(reach, end, m - wide, m + wide, 0, high)
    # an arch over the link's round end. It widens at 45 degrees toward the back, so it prints without supports
    z, r, x = LINK
    s -= Pos(x, m, z) * Rot(0, -90, 0) * Cone(r, r + 4, 4, align=(Align.CENTER, Align.CENTER, Align.MIN))
    for y in (m - 10.25, m + 10.25):
        for (z, seat), x, k in zip(SCREWS, (x0, x1), (-1, 1)):
            s -= rod(2.5, (x - k, y, z), (x + 20 * k, y, z)) + rod(4.8, (x + k * seat, y, z), (x + 20 * k, y, z))
    for x, y in DECK:
        s -= rod(3.4, (x, y, 200), (x, y, 240)) + rod(6.4, (x, y, 190), (x, y, TOP - SEAT))
    return s


if __name__ == "__main__":
    save("head_servo_mount", head_servo_mount())
