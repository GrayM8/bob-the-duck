"""trunk_top_back: carries the battery cradle, the motion sensor, and the servo board or later the power board.

An open cage: a shelf below, a frame at each end, and a thin plate on top that closes it into a box. That plate is also the
shield under the power board: nothing that falls down there can reach the board from below. Its front end slides into the
hollow middle of trunk_top_front. There the rear J1 screws clamp it to the floor, and two more screws hold the top. So the
shock of the battery in a fall is caught low, close to where it acts. It prints standing on its back end, without supports.
Print it in ASA only: carbon fiber conducts, and the power board sits on it.
"""
from trunk_shapes import *

UP = (1, 0, 0)
END, FACE = -109.5, -59.11          # back end (on the printer's bed), and where the top meets trunk_top_front
SHELF = 47.77, 51.2                 # underside: the feet of the battery cradle
TIP, TUBE = -42.5, 19.45            # how far it reaches into trunk_top_front, and half its width in there
FLOOR = 48.89                       # trunk_top_front's floor
SHIELD = 71.6, 73.2                 # the plate under the power board. The servo board's plugs end at 71.5
BEAM, POST = 76.4, 79.5             # top of the beams beside it, and of the four posts the power board rests on
RAIL = 25.8, 28.4, 82.5             # a rail outside the board, from y to y, and its top
CRADLE = [(x, y) for x in (-73, -101) for y in (29.5, -29.5)]    # C1-4
CRADLE_SEAT = 55.79
BOARD = [(x, y) for x in (-66.05, -103.05) for y in (14, -14)]   # servo board, underside at 58.79
SENSOR = [(x, y) for x in (-76.94, -97.26) for y in (10.16, -10.16)]   # motion sensor, top at 44.79
POWER = [(x, y) for x in (-69, -102) for y in (21.5, -21.5)]      # power board
NOTCH = -8.4, 4.8, -97              # for the battery's wires, open to the back: from y to y, and how far forward
J1_REAR, J2 = [(-49, 15.5), (-49, -15.5)], [(12.5, 76.5), (-12.5, 76.5)]
INSIDE, OUTSIDE = 17.05, 25.4       # side plates and beams. The servo board fits between them


def post(x, y):
    """A round post under one corner of the power board, pointed toward the printer's bed so it needs no support."""
    r = 3.7
    point = [(-r * 2 ** .5 + .4, -.4), (-r * 2 ** .5 + .4, .4), (-r / 2 ** .5, r / 2 ** .5), (0, 0), (-r / 2 ** .5, -r / 2 ** .5)]
    return Pos(x, y, BEAM - 1) * extrude(Circle(r) + make_face(Polyline(*point, close=True)), POST - BEAM + 1)


def half():
    (lo, hi), (under, over) = SHELF, SHIELD
    gap = FACE - .15                # the shelf stops short of trunk_top_front, so only the top and the feet touch it
    s = prism("top", [(END, 0), (END, 34), (-68, 34), (gap, 25.2), (gap, 0)], lo, hi)                              # shelf
    s += prism("side", [(END, lo), (END, CRADLE_SEAT), (-68.5, CRADLE_SEAT), (-64, hi), (-64, lo)], 25, 34)       # rail for the cradle's screws
    # front frame: side plates with a 45 degree notch for the servo board's plugs, thinner where they go into trunk_top_front
    notch = [(-76, hi - 1), (-76, hi), (-62, hi + 14), (-62, hi + 15.2), (-67.4, under), (-67.4, BEAM)]
    s += prism("side", notch + [(gap, BEAM), (gap, hi - 1)], INSIDE, OUTSIDE - .2)
    s += prism("side", [(-62, FLOOR), (-62, BEAM - .1), (-62 + POST - BEAM, POST), (-51, POST), (TIP, 71), (TIP, FLOOR)], INSIDE, TUBE) - box(-63, FACE - .1, 0, 30, 0, lo)
    s += prism("side", [(-68, hi - 1), (-63, 56.3), (TIP, 56.3), (TIP, FLOOR), (gap, FLOOR), (gap, lo), (-68, lo)], 11.4, TUBE)
    # servo board: a rail under each long edge, cut down between the corners for the pins below the board
    s += prism("side", [(END, hi - 1), (END, 58.79), (-100.5, 58.79), (-98.6, 56.4), (-70.6, 56.4), (-68.5, 58.79), (-62.6, 58.79), (-62.6, hi - 1)], 11.4, 16.9)
    # motion sensor: hangs under the shelf on two rails
    s += prism("side", [(-103.5, lo + .5), (-100.5, 44.79), (-73.7, 44.79), (-73.7, lo + .5)], 7.3, 13)
    # top: shield, a beam beside it, a rail outside the power board, and the frame at the back end
    s += box(END, -62, 0, INSIDE + 1, under, over) + box(END, FACE, INSIDE, RAIL[1], under, BEAM)
    s += box(END, FACE, RAIL[0], RAIL[1], under, RAIL[2])
    s += prism("front", [(INSIDE, lo), (INSIDE, BEAM), (RAIL[1], BEAM), (RAIL[1], 61), (34, 55.4), (34, lo)], END, END + 4)
    # ears for the upper screws. They start in front of the power board, sloping up from the shield
    ear = prism("top", [(-74.5, INSIDE + 1), (-74.5, INSIDE), (-65, 7.5), (FACE, 7.5), (FACE, INSIDE + 1)], under, 80.4)
    s += ear - prism("side", [(END, 77.2), (-65.2, 77.2), (-61.2, 81.2), (END, 81.2)], 0, 30) - box(END, -61.5, INSIDE, 30, BEAM, 90)
    # wide roots where the feet leave the shelf
    return s + (prism("top", [(-67, 12), (-67, 2), (gap, 2), (-50, 11.6), (-50, 12)], FLOOR + .2, 53) & prism("side", [(-66, FLOOR), (-66, hi - .2), (-64, 53), (-50, 53), (-50, FLOOR)], 0, 20))


def build():
    s = both(half())
    a, b, front = NOTCH
    s -= prism("top", [(END - 1, a), (END - 1, b), (front, b, 4), (front, a, 4)], SHIELD[0] - 1, SHIELD[1] + 1)
    for x, y in POWER:
        s += post(x, y)
    for x, y in CRADLE:
        s -= lying(3.4, (x, y, 40), (x, y, 60), UP) + lying(6.5, (x, y, CRADLE_SEAT), (x, y, 71), UP)
    for x, y in BOARD:   # and a way for the screwdriver through the shield, in front together with the pocket for the upper screw's head
        s -= lying(2.15, (x, y, 60), (x, y, 53), UP) + lying(5.2, (x, y, 63), (x, y, SHIELD[1] + 1), UP)
        if x > -70:
            k = math.copysign(1, y)
            s -= prism("top", [(x - 2.6, k * 11.4), (x - 2.6, k * INSIDE), (FACE - 5.5, k * INSIDE), (FACE - 4.2, k * 15.75), (FACE - 4.2, k * 11.4)], SHIELD[1], 90)
    for x, y in SENSOR:
        s -= lying(2.15, (x, y, 44), (x, y, 50.3), UP)
    for x, y in POWER:
        s -= rod(4.2, (x, y, SHIELD[0] - 1), (x, y, POST + 1))
    for x, y in J1_REAR:
        s -= lying(4.2, (x, y, FLOOR - 1), (x, y, 60), UP)
    for y, z in J2:   # the pocket for the head is open at the top
        s -= rod(3.4, (-64, y, z), (-50, y, z)) + rod(6.5, (-90, y, z), (FACE - 4.2, y, z)) + box(-90, FACE - 4.2, y - 3.25, y + 3.25, z, z + 9)
    # the feet clear the rounded corners of trunk_top_front's floor
    s -= both(prism("front", [(TUBE + 1, FLOOR - .1), (TUBE - 1.65, FLOOR - .1), (TUBE + 1, FLOOR + 2.55)], FACE - .1, TIP + 1))
    # rounded where the load turns, most of all at the roots of the feet
    s = round_inside(s, 1.5, [(FACE - .3, TIP, -26, 26, FLOOR - .1, 70)])
    s = round_inside(s, 3, [(-68, FACE, -13, 13, FLOOR, 53.1), (-78, -61, 17, 26, 51, 72), (-78, -61, -26, -17, 51, 72), (END, END + 5, -26, 26, 51, 72)])
    return round_inside(s, 1.5, [(END, -61, -26, 26, 51.1, 51.3), (END, -76, -26, 26, SHIELD[1] - .1, BEAM + .1)])


if __name__ == "__main__":
    save("trunk_top_back", build())
