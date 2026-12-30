"""trunk_bottom: holds the two hip bearings under the trunk.

A thin-walled tube between the hips, wide at the top and narrow at the foot, with two bearing rings at its foot.
Four long M3 screws go up through its ears from below: the front two into trunk_top_front, the rear two through its
floor into the fingers of trunk_top_back. It prints standing up, without supports.
"""
from trunk_shapes import *

UP = (0, 0, 1)
FACE = 44.79                       # where it meets trunk_top_front
FRONT_SCREWS, REAR_SCREWS = [(13, 17.5), (13, -17.5)], [(-49, 13), (-49, -13)]   # J1, all M3 x 16
FRONT_EAR, REAR_EAR = 8.7, 4.6     # plastic under the heads: the rear screws also pass 4.1 mm of trunk_top_front
SEAT, FOOT = -20.38, -26.9         # shoulder the bearings rest on, underside
RIM, RIM_BACK = -15.2, -17.0       # top of the bearing rings, and at the back, where the hip bracket passes
HALF, WALL = 13.2, 2.4             # the column: half its width, and its walls
NOSE, TAIL = 17.8, -53.8           # its ends at the top
SIDE = [(4, FOOT), (4, -14), (NOSE, 36), (NOSE, FACE), (TAIL, FACE), (TAIL, 40.6), (-50.2, 35), (-40, -14), (-40, FOOT)]   # seen from the side
HOLLOW = [(4 - WALL, FOOT + WALL), (4 - WALL, -13.7), (NOSE - 2.6, 36.3), (NOSE - 2.6, FACE + 1), (TAIL + 3, FACE + 1), (TAIL + 3, 39.8), (-47.7, 34.6), (-40 + WALL, -13.7), (-40 + WALL, FOOT + WALL)]
WINDOW = [(-21, 1, 3), (-15, 1, 3), (-5, 13, 4), (-5, 18, 4), (-15, 32, 2), (-21, 32, 2), (-31, 18, 4), (-31, 13, 4)]   # in both side walls: lighter, and a way through for wires
AX = -19, 35                       # left bearing's axis
ROUND = 19.9                       # outside radius of a bearing ring
SKIN = .2                          # one printed layer
FLATS = {                          # the hip bracket passes in front and behind: a leaning flat on the ring for each
    -4: (18.05, .24, 26),           # degrees from straight ahead toward the outside: distance from the axis at the rim, how much it
    12: (18.1, .21, 30),
    28: (18.1, .21, 30),           # grows per mm further down, and how far toward the middle (y) the flat goes
    43: (18.6, .15, 30),
    132: (18.3, .08, 30),
    146: (17.2, .35, 30),
    163: (17.05, .35, 29),
    180: (17.1, .35, 28),
}


def seat(s, k):
    """Cuts the left (k = 1) or right (k = -1) bearing seat into the foot, with everything that keeps clear of the hip."""
    x, y = AX[0], k * AX[1]
    for turn, (near, lean, inner) in FLATS.items():
        wedge = prism("side", [(near, 0), (near, RIM), (near + 9 * lean, RIM - 9), (near + 30, RIM - 9), (near + 30, 0)], -30, 30)
        s -= Pos(x, y, 0) * Rot(0, 0, k * turn) * wedge & box(-70, 30, k * inner, k * 70, -60, 0)
    # the rim steps down at the back in a slope, so no sharp corner is left
    s -= prism("side", [(-27, RIM + 1), (-27, RIM), (-32, RIM_BACK), (-60, RIM_BACK), (-60, RIM + 1)], *sorted((k * 28.8, k * 60)))
    # and its outer corner further in, where the bracket's lower edge comes down with the leg leaned and turned in
    s -= prism("side", [(-36, RIM + 1), (-36, RIM), (-37.8, RIM_BACK), (-60, RIM_BACK), (-60, RIM + 1)], *sorted((k * 25.5, k * 29)))
    bearing = rules.BEARING["6804ZZ"]
    return s - rod(bearing.bore, (x, y, SEAT), (x, y, 0)) - rod(bearing.opening, (x, y, FOOT - 1), (x, y, 0))


def foot():
    """Left half of the foot: a ring, and a hollow arm that is open at the top."""
    x, y = AX
    s = Pos(x, y, FOOT) * extrude(Circle(ROUND), RIM - FOOT)
    s -= Pos(x, y, FOOT) * (extrude(Circle(40), 4.6) - Cone(18.7, ROUND + .1, 4.6, align=(Align.CENTER, Align.CENTER, Align.MIN)))   # lower down the hip comes closer from the side
    # the arm's front and back walls run straight into those of the tube
    s += prism("top", [(4, 0), (4, HALF), (-1, 29), (-37, 31), (-40, HALF), (-40, 0)], FOOT, RIM)
    pocket = prism("top", [(.9, HALF), (-2.2, 24.5), (-34.6, 24.5), (-36.8, HALF)], FOOT + 2.4, 0) - rod(2 * 16.075 + 6.4, (x, y, -60), (x, y, 10))
    return s - pocket


def column():
    s = prism("side", SIDE, -HALF, HALF)
    y = HALF - WALL
    hollow = prism("side", HOLLOW, -y, y)                   # open at the top: trunk_top_front closes the tube
    for k in (1, -1):
        # ears, with 45 degree undersides that stay inside the column's outline
        for wide, ear, plan in ((22.2, FRONT_EAR, [(1, 13), (1, 14.5), (6.5, 22.2), (NOSE - 3.2, 22.2), (NOSE, 19), (NOSE, 13)]), (20.4, REAR_EAR, [(-38, 13), (-38, 14.5), (-43.7, 20.4), (TAIL + 2, 20.4), (TAIL, 18.4), (TAIL, 13)])):
            drop = FACE - ear - (wide - HALF)
            bracket = prism("front", [(k * 13, drop - .6), (k * HALF, drop), (k * wide, FACE - ear), (k * wide, FACE), (k * 13, FACE)], -60, 30)
            s += bracket & prism("top", [(x, k * y) for x, y in plan], -40, FACE) & prism("side", SIDE, -40, 40)
        for x, yy in REAR_SCREWS:   # the driver runs along the column's rear corners: keep a wall round its way
            hollow -= rod(6.6 + 6.4, (x, yy, FOOT), (x, yy, FACE + 2))
    return s, hollow + prism("side", WINDOW, -30, 30) + prism("top", [(-28, -8, 3), (-28, 8, 3), (-8, 8, 3), (-8, -8, 3)], FOOT - 1, FOOT + 4)


def build(for_printing=False):
    """for_printing: with a skin of one layer over each screw hole, so that the seat for the head doesn't droop. The screw breaks it."""
    s, hollow = column()
    s = s + both(foot()) - hollow
    # the ears carry the legs' sideways push into the tube: big radii there, smaller ones in the hollows
    s = round_inside(s, 4, [(-60, 20, -23, 23, 26.5, 44.7)])
    s = round_inside(s, 1.5, [(-60, 20, -26, 26, FOOT + 1, 26.4)])
    for k in (1, -1):
        s = seat(s, k)
    for screws, ear in ((FRONT_SCREWS, FRONT_EAR), (REAR_SCREWS, REAR_EAR)):
        for x, y in screws:
            s -= rod(3.4, (x, y, 20), (x, y, FACE + 1)) + rod(6.6, (x, y, FOOT - 1), (x, y, FACE - ear))
            if x > 0:
                s -= box(x, x + 9, y - 3.3, y + 3.3, FOOT, FACE - ear)   # no sliver in front of the driver's way
            if for_printing:
                s += rod(3.8, (x, y, FACE - ear), (x, y, FACE - ear + SKIN))
    return s


if __name__ == "__main__":
    save("trunk_bottom", build())
