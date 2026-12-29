"""trunk_top_back: carries the battery cradle, the servo board, the motion sensor and the power board.

An open cage: a shelf below, two beams above, a frame at the back end. Two fingers reach into the hollow middle of
trunk_top_front, where the rear J1 screws clamp them to its floor, and two more screws hold the beams. So the
battery's shock in a fall is caught low, close to where it acts. It prints standing on its back end, without supports.
"""
from shapes import *

UP = (1, 0, 0)
END, FACE = -109.5, -59.11          # back end (on the printer's bed), and where the beams meet trunk_top_front
SHELF = 47.77, 51.2                 # underside: the feet of the battery cradle
FINGER = 48.89, 56.6, -42.5         # bottom (trunk_top_front's floor), top, tip
CRADLE = [(x, y) for x in (-73, -101) for y in (29.5, -29.5)]    # C1-4
CRADLE_SEAT = 55.79
BOARD = [(x, y) for x in (-66.05, -103.05) for y in (14, -14)]   # servo board, underside at 58.79
SENSOR = [(x, y) for x in (-76.94, -97.26) for y in (10.16, -10.16)]   # motion sensor, top at 44.79
POWER = [(x, y) for x in (-69, -102) for y in (21.5, -21.5)]      # power board
POWER_FACE = 79.5                    # its underside
J1_REAR, J2 = [(-49, 15.5), (-49, -15.5)], [(12.5, 77.5), (-12.5, 77.5)]


def half():
    lo, hi = SHELF
    s = prism("top", [(END, 0), (END, 34), (-68, 34), (-59, 25), (-59, 0)], lo, hi)                              # shelf
    s += prism("side", [(END, lo), (END, CRADLE_SEAT), (-68.5, CRADLE_SEAT), (-64, hi), (-64, lo)], 25, 34)     # rail for the cradle's screws
    # finger, with a wide root
    s += prism("top", [(-72, 11.4), (-72, 21), (-62.5, 21), (-61, 19.4), (FINGER[2], 19.4), (FINGER[2], 11.4)], FINGER[0], FINGER[1]) - box(-59.2, 0, 0, 30, 0, FINGER[0])
    # servo board: a rail under each long edge, cut down between the corners for the pins below the board
    s += prism("side", [(END, hi - 1), (END, 58.79), (-98.8, 58.79), (-96.5, 56.5), (-72.7, 56.5), (-70.4, 58.79), (-62.6, 58.79), (-62.6, hi - 1)], 11.4, 16.9)
    # motion sensor: hangs under the shelf on two rails
    s += prism("side", [(-103.5, lo + .5), (-100.5, 44.79), (-73.7, 44.79), (-73.7, lo + .5)], 7.3, 13)
    # upper beam, the frame at the back end, and the ear for the upper screw
    s += prism("side", [(END, 71.8), (END, POWER_FACE), (-63.5, POWER_FACE), (-59.11, 83.9), (-59.11, 71.8)], 17.4, 25.4)
    s += prism("front", [(17.4, lo), (17.4, 80), (25.4, 80), (25.4, 62), (34, 53.4), (34, lo)], END, END + 3.6)
    s += prism("top", [(-72, 18.4), (-72, 17.4), (-63.5, 8), (-59.11, 8), (-59.11, 18.4)], 73, 82)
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
        s -= lying(4.2, (x, y, POWER_FACE - 6.9), (x, y, POWER_FACE + 9), UP)
    for x, y in J1_REAR:
        s -= lying(4.2, (x, y, 48), (x, y, FINGER[0] + 6.0), UP)
    for y, z in J2:
        s -= rod(3.4, (-90, y, z), (-50, y, z)) + rod(6.5, (-90, y, z), (FACE - 4.2, y, z))
    return s


if __name__ == "__main__":
    save("trunk_top_back", build())
