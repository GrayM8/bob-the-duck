"""trunk_top_back: carries the battery cradle, the servo board, the motion sensor and the power board.

An open cage: a shelf below, two beams above, a frame at each end. Its front end slides into the hollow middle of
trunk_top_front. There the rear J1 screws clamp it to the floor, and two more screws hold the beams. So the shock of the
battery in a fall is caught low, close to where it acts. It prints standing on its back end, without supports.
"""
from trunk_shapes import *

UP = (1, 0, 0)
END, FACE = -109.5, -59.11          # back end (on the printer's bed), and where the beams meet trunk_top_front
SHELF = 47.77, 51.2                 # underside: the feet of the battery cradle
TIP, TUBE = -42.5, 19.45            # how far it reaches into trunk_top_front, and half its width in there
FLOOR = 48.89                       # trunk_top_front's floor
BEAM = 71.8, 79.5                   # upper beams. The power board rests on them
CRADLE = [(x, y) for x in (-73, -101) for y in (29.5, -29.5)]    # C1-4
CRADLE_SEAT = 55.79
BOARD = [(x, y) for x in (-66.05, -103.05) for y in (14, -14)]   # servo board, underside at 58.79
SENSOR = [(x, y) for x in (-76.94, -97.26) for y in (10.16, -10.16)]   # motion sensor, top at 44.79
POWER = [(x, y) for x in (-69, -102) for y in (21.5, -21.5)]      # power board
J1_REAR, J2 = [(-49, 15.5), (-49, -15.5)], [(12.5, 76.5), (-12.5, 76.5)]
INSIDE, OUTSIDE = 17.05, 25.4       # beams and side plates. The servo board fits between them


def half():
    (lo, hi), (under, top) = SHELF, BEAM
    gap = FACE - .15                # the shelf stops short of trunk_top_front, so only the beams and the foot touch it
    s = prism("top", [(END, 0), (END, 34), (-68, 34), (gap, 25.2), (gap, 0)], lo, hi)                              # shelf
    s += prism("side", [(END, lo), (END, CRADLE_SEAT), (-68.5, CRADLE_SEAT), (-64, hi), (-64, lo)], 25, 34)       # rail for the cradle's screws
    # front frame: side plates with a 45 degree notch for the servo board's plugs, thinner where they go into trunk_top_front
    notch = [(-76, hi - 1), (-76, hi), (-62, hi + 14), (-62, hi + 15.2), (-67.4, under), (-67.4, top - .5)]
    s += prism("side", notch + [(gap, top - .5), (gap, hi - 1)], INSIDE, OUTSIDE - .2)
    s += prism("side", [(-62, FLOOR), (-62, top), (-51, top), (TIP, 71), (TIP, FLOOR)], INSIDE, TUBE) - box(-63, FACE - .1, 0, 30, 0, lo)
    s += prism("side", [(-68, hi - 1), (-63, 56.3), (TIP, 56.3), (TIP, FLOOR), (gap, FLOOR), (gap, lo), (-68, lo)], 11.4, TUBE)
    # servo board: a rail under each long edge, cut down between the corners for the pins below the board
    s += prism("side", [(END, hi - 1), (END, 58.79), (-100.5, 58.79), (-98.6, 56.4), (-70.6, 56.4), (-68.5, 58.79), (-62.6, 58.79), (-62.6, hi - 1)], 11.4, 16.9)
    # motion sensor: hangs under the shelf on two rails
    s += prism("side", [(-103.5, lo + .5), (-100.5, 44.79), (-73.7, 44.79), (-73.7, lo + .5)], 7.3, 13)
    # upper beams, the frame at the back end, and the ears for the upper screws
    s += box(END, FACE, INSIDE, OUTSIDE, under, top)
    s += prism("front", [(INSIDE, lo), (INSIDE, top), (OUTSIDE, top), (OUTSIDE, 64), (34, 55.4), (34, lo)], END, END + 4)
    ear = prism("top", [(-74.5, INSIDE + 1), (-74.5, INSIDE), (-65, 7.5), (FACE, 7.5), (FACE, INSIDE + 1)], 71.6, 80.4)
    s += ear - prism("side", [(END, 77.4), (-65.4, 77.4), (-61.4, 81.4), (END, 81.4)], 0, 30)   # below the power board
    # wide roots where the feet leave the shelf
    s += prism("top", [(-64, 12), (-64, 2), (gap, 2), (-50, 11.6), (-50, 12)], FLOOR + .2, 53)
    return s


def build():
    s = both(half())
    for x, y in CRADLE:
        s -= lying(3.4, (x, y, 40), (x, y, 60), UP) + lying(6.5, (x, y, CRADLE_SEAT), (x, y, 70), UP)
    for x, y in BOARD:
        s -= lying(2.15, (x, y, 60), (x, y, 53), UP)
    for x, y in SENSOR:
        s -= lying(2.15, (x, y, 44), (x, y, 50.3), UP)
    for x, y in POWER:
        s -= lying(4.2, (x, y, BEAM[0] - 1), (x, y, BEAM[1] + 1), UP)
    for x, y in J1_REAR:
        s -= lying(4.2, (x, y, FLOOR - 1), (x, y, 60), UP)
    for y, z in J2:   # the pocket for the head is open at the top
        s -= rod(3.4, (-90, y, z), (-50, y, z)) + rod(6.5, (-90, y, z), (FACE - 4.2, y, z)) + box(-90, FACE - 4.2, y - 3.25, y + 3.25, z, z + 9)
    return s


if __name__ == "__main__":
    save("trunk_top_back", build())
