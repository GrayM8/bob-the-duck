"""trunk_bottom: holds the two hip bearings under the trunk.

A thin-walled box column between the hips, two bearing rings at its foot, and four ears at its top. Long M3 screws go up
through the ears from below: the front two into trunk_top_front, the rear two through its floor into the fingers of
trunk_top_back. It prints standing up, without supports.
"""
from shapes import *

UP = (0, 0, 1)
FACE = 44.79                       # where it meets trunk_top_front
FRONT_SCREWS, REAR_SCREWS = [(13, 17.5), (13, -17.5)], [(-49, 15.5), (-49, -15.5)]   # J1, all M3 x 16
FRONT_EAR, REAR_EAR = 8.7, 4.6     # plastic under the heads: the rear screws also pass 4.1 mm of trunk_top_front
SEAT, FOOT = -20.38, -26.9         # shoulder the bearings rest on, underside
RIM, RIM_BACK = -15.2, -17.0       # top of the bearing rings, and at the back, where the hip bracket passes
HALF, FRONT, BACK = 13.6, 4, -40   # the column, outside
WALL = 2.4
AX = -19, 35                       # left bearing's axis
ROUND = 20.3                       # outside radius of a bearing ring
FLATS = {                          # the hip bracket passes in front and behind: a leaning flat on the ring for each
    22: (18.4, .33, 33),           # degrees from straight ahead toward the outside: distance from the axis at the rim, how much it
    167: (17.17, .35, 26),         # grows per mm further down, and how far toward the middle (y) the flat goes
}


def ring(s, k):
    """Cuts the left (k = 1) or right (k = -1) bearing seat into the foot, with everything that keeps clear of the hip."""
    x, y = AX[0], k * AX[1]
    for turn, (near, lean, inner) in FLATS.items():
        wedge = prism("side", [(near, 0), (near, RIM), (near + 9 * lean, RIM - 9), (near + 30, RIM - 9), (near + 30, 0)], -30, 30)
        s -= Pos(x, y, 0) * Rot(0, 0, k * turn) * wedge & box(-70, 30, k * inner, k * 70, -60, 0)
    # the rim steps down at the back in a long slope, so no sharp corner is left
    s -= prism("side", [(-24, RIM + 1), (-24, RIM), (-31, RIM_BACK), (-60, RIM_BACK), (-60, RIM + 1)], *sorted((k * 28, k * 60)))
    bearing = rules.BEARING["6804ZZ"]
    s -= rod(bearing.bore, (x, y, SEAT), (x, y, 0)) + rod(bearing.opening, (x, y, FOOT - 1), (x, y, 0))
    return s


def foot():
    """Left half of the foot: a ring, and a hollow arm that is open at the top."""
    x, y = AX
    s = Pos(x, y, FOOT) * extrude(Circle(ROUND), RIM - FOOT)
    s -= Pos(x, y, FOOT) * (extrude(Circle(40), 4.6) - Cone(18.7, ROUND + .1, 4.6, align=(Align.CENTER, Align.CENTER, Align.MIN)))   # lower down the hip comes closer from the side
    s += prism("top", [(-1.2, 0), (-1.2, y - 2), (-36.8, y - 2), (-36.8, 0)], FOOT, RIM)
    pocket = prism("top", [(-3.8, HALF), (-3.8, 24), (-34.2, 24), (-34.2, HALF)], FOOT + 2.4, 0) - rod(2 * 16.075 + 6.4, (x, y, -60), (x, y, 10))
    return s - pocket


def column():
    """The box column with its flared top. The hollow inside follows the flare and closes with a 45 degree roof."""
    nose, tail = 17.8, -53.8
    flare = nose - FRONT                                    # 45 degrees
    hi = FACE - REAR_EAR
    mirror_y = lambda h: h + [(x, -y) for x, y in h[::-1] if y]
    low = mirror_y([(FRONT, 0), (FRONT, HALF - 1), (FRONT - 1, HALF), (0, HALF), (-37, HALF), (BACK + 1, HALF), (BACK, HALF - 1), (BACK, 0)])
    top = mirror_y([(nose, 0), (nose, 19), (nose - 3.2, 22.2), (6.5, 22.2), (0, HALF), (-37, HALF), (-43.5, 20.2), (tail + 3.2, 20.2), (tail, 17), (tail, 0)])
    s = prism("top", low, FOOT, hi) + prism("top", top, hi, FACE) + loft([Pos(0, 0, hi - flare) * outline(low), Pos(0, 0, hi) * outline(top)], ruled=True)
    s += box(6, nose, -22.2, 22.2, FACE - FRONT_EAR, hi + .1) & prism("top", top, 0, FACE)   # thicker front ears
    c = WALL * math.sqrt(2) - WALL                          # keeps the slanted walls as thick as the upright ones
    side = [(BACK + WALL, FOOT + WALL), (FRONT - WALL, FOOT + WALL), (FRONT - WALL, hi - flare + c - 1), (FRONT + 7.6, hi - flare + c + 8.2), (FRONT + 7.6, FACE), (BACK - 8.6, FACE), (BACK - 8.6, hi - flare + c + 9.2), (BACK + WALL, hi - flare + c - 1)]
    y = HALF - WALL
    hollow = prism("side", side, -y, y) & prism("front", [(-y, FOOT), (y, FOOT), (y, FACE - 2.4 - y), (0, FACE - 2.4), (-y, FACE - 2.4 - y)], -60, 30)
    return s, hollow


def build():
    s, hollow = column()
    s = s + both(foot()) - hollow
    for k in (1, -1):
        s = ring(s, k)
    for screws, ear in ((FRONT_SCREWS, FRONT_EAR), (REAR_SCREWS, REAR_EAR)):
        for x, y in screws:
            s -= rod(3.4, (x, y, 20), (x, y, FACE + 1)) + rod(6.6, (x, y, FOOT - 1), (x, y, FACE - ear))
    return s


if __name__ == "__main__":
    save("trunk_bottom", build())
