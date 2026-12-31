"""trunk_top_back: carries the battery cradle, the motion sensor and the power board.

A box, open at the back: a shelf below, two side walls, and a thin plate on top. That plate is also the shield under the
power board: nothing that falls down there can reach the board from below. The side walls run straight on into the
hollow middle of trunk_top_front. There the rear J1 screws clamp their feet to the floor, two more on each side hold the
foot against the deck's wall, and two hold the top. So the shock of the battery in a fall goes straight along the walls.
A long steel screw lies in each foot and helps the plastic there, because the battery pulls its layers apart.
It prints standing on its back end, without supports. Print it in ASA only: carbon fiber conducts, and the power board sits on it.
"""
from trunk_shapes import *

UP = (1, 0, 0)
END, FACE = -109.5, -59.11          # back end (on the printer's bed), and where the top meets trunk_top_front
GAP = FACE - .15                    # the rest stops short of it, so only the top and the feet touch
SHELF = 47.77, 51.2                 # underside: the feet of the battery cradle
TIP, INSIDE, TUBE = -42.5, 17.05, 19.45   # how far the side walls reach into trunk_top_front, and their two faces
ROOT, HIGH = 7.0, 72.2              # how far in the feet reach, and their top
RIM = 7.5                           # how much thicker the shelf is round the hole for the motion sensor's cable
TOE, TIE = -39.0, 58.5              # front end of the feet, and the top of the block that joins the two. It holds J3
CURVE = -58.0, 14.0                 # the feet's lower edges are beveled to clear the deck's floor. From this x on the bevel runs out backward in a curve of this radius: where it ended at once, the cage would break in a fall
WEDGE = -90.0, 58.0, 72.0           # where the wedge between rail and foot begins, and its top outside and beside the wall
FLOOR = 48.89                       # trunk_top_front's floor
SHIELD = 71.6, 73.2                 # the plate under the power board, whose lowest parts end at 77.3
BEAM, POST = 76.4, 79.5             # top of the beams beside it, and of the four posts the power board rests on
OUTSIDE = 25.4                      # the beams end here, so a screwdriver gets past them to the cradle's screws
CRADLE = [(x, y) for x in (-73, -101) for y in (29.5, -29.5)]    # C1-4
CRADLE_SEAT = 55.79
SENSOR = [(x, y) for x in (-76.94, -97.26) for y in (10.16, -10.16)]   # motion sensor, top at 44.79
POWER = [(x, y) for x in (-69, -102) for y in (21.5, -21.5)]      # power board
FIN = -66.6, 41.6, 55.1              # front face, outer edge and top of the fin on each side, where the two cables of a leg are tied
J1_REAR, J2 = [(-49, 13), (-49, -13)], [(12.5, 76.5), (-12.5, 76.5)]    # J1 in the middle of each foot: closer to its side, the foot tears behind the insert in a fall on the tail
J3 = [(-43, 5), (-43, -5)]          # two more from below through trunk_top_front's floor. The battery hangs far below J2, so in a fall its pull is doubled at the feet, and eight screws share it
J4 = [(-53.5, 60.0), (-53.5, 68.5)] # x, z of two on each side, from the bay of the hip servo through the deck's wall. When he falls on his side and tail at once, the battery twists the cage, and out there they hold that best. Both at the rear edge: one farther in front would carry little
PAD = .1                            # round J4 the foot is this much wider, so that tightening it hardly bends the deck's wall
HOLLOW = 5.0, -57.9                 # radius, and where it leaves the foot: the corner between foot and rail. The deck's wall starts right in front of it, so it is cut backward into the rail
SOLID = -92.0                       # how far forward the solid rear ends under the beams reach
LONG = 17.25, 52.0, -44.5, 30.0, 10.5    # a steel screw lengthwise in each foot, M2.5 x 30: y, z, x under its head, its length, how much of it holds in the plastic. In a fall on the back the battery pulls the feet's layers apart, and there it carries a part, as a bar does in concrete
BAR = 5.5, 4.6                      # how thick the bar between the rear ends is, and how far it reaches down below the plate
TAIL = -21.0, 63.0                  # y, z of the insert for the tail's screw, from behind. The tail's rib pushes above it, from z 67 on
BEVEL = .6                          # of the cable slot's lower edge
EAR = 3.2                           # plastic under J2's heads. They must stay in front of the power board, which starts at -65.5


def post(x, y):
    """A round post under one corner of the power board, pointed toward the printer's bed so it needs no support."""
    r = 3.7
    point = [(-r * 2 ** .5 + .4, -.4), (-r * 2 ** .5 + .4, .4), (-r / 2 ** .5, r / 2 ** .5), (0, 0), (-r / 2 ** .5, -r / 2 ** .5)]
    return Pos(x, y, BEAM - 1) * extrude(Circle(r) + make_face(Polyline(*point, close=True)), POST - BEAM + 1)


def half():
    (lo, hi), (under, over) = SHELF, SHIELD
    s = prism("top", [(END, 0), (END, 34), (-68, 34), (GAP, 25.2), (GAP, 0)], lo, hi)                              # shelf
    s += prism("side", [(END, lo), (END, CRADLE_SEAT), (-68.5, CRADLE_SEAT), (-64, hi), (-64, lo)], 25, 34)       # rail for the cradle's screws
    # a fin beside each rail. One of the leg's cables runs down its front face, tied through both slots, the other down its outer edge
    x, y, z = FIN
    s += prism("top", [(x - 9.5, 33), (x - 9.5, 34), (x - 2, y), (x, y), (x, 33)], lo, z) - box(x - 20, x + 1, 34.7, 36.3, 50.4, 53.4) - box(x - 20, x + 1, 38.3, 39.9, 49.4, 53.4)
    # side wall, in one line from the back end to its foot
    s += prism("side", [(END, lo), (END, BEAM), (-62, BEAM), (-62 + POST - BEAM, POST), (-51, POST), (TIP, 71), (TIP, FLOOR), (GAP, FLOOR), (GAP, lo)], INSIDE, TUBE)
    # the feet. The cradle hangs on the rails farther out, and in a fall on the tail it pulls backward there, so the roots of the feet are wide
    s += prism("side", [(-80, hi - 1), (-80 + HIGH - hi + 1, HIGH), (-49.6, HIGH), (-46.2, 61.5), (TOE, 57.4), (TOE, FLOOR), (GAP, FLOOR), (GAP, lo), (-80, lo)], ROOT, TUBE)
    # a wedge on the shelf from each rail to its foot. In a fall on the tail the battery pulls at the rails, and the pull turns the corner to the foot here
    # It is higher beside the wall, and doesn't end in one step where the wall goes on alone
    a, low, high = WEDGE
    for top, outer in ((low, [(-69, 25.6), (-68, 31), (GAP, 25.2)]), (high, [(GAP, 25.2)])):
        s += prism("top", [(a, INSIDE + 1), (a, 25.6), *outer, (GAP, INSIDE + 1)], lo, top) & prism("side", [(a, hi - 1), (a + 1, hi), (a + 1 + top - hi, top), (GAP, top), (GAP, hi - 1)], 0, 40)
    # a thicker rim round the hole for the motion sensor's cable
    s += prism("side", [(-80, hi - 1), (-80 + RIM + 1, hi + RIM), (GAP, hi + RIM), (GAP, hi - 1)], 0, ROOT + .1)
    # a tie between the two feet, in one piece with the shelf's front edge
    s += prism("side", [(GAP - 1, FLOOR + .1), (GAP - 1, hi), (GAP - 1 - (TIE - hi), hi), (GAP - 1, TIE), (TOE - 1, TIE), (TOE, TIE - 1), (TOE, FLOOR)], 0, ROOT + .1)
    # slopes that stiffen the corners between wall, shelf and shield, and carry the beam
    for corner in ([(INSIDE, hi), (INSIDE - 4, hi), (INSIDE, hi + 4)], [(TUBE, hi), (25, hi), (TUBE, hi + 5.55)], [(INSIDE, under), (INSIDE - 4, under), (INSIDE, under - 4)], [(TUBE, under), (OUTSIDE, under), (TUBE, under - 5.95)]):
        s += prism("front", corner, END, GAP)
    # motion sensor: hangs under the shelf on two rails
    s += prism("side", [(-103.5, lo + .5), (-100.5, 44.79), (-73.7, 44.79), (-73.7, lo + .5)], 7.3, 13)
    # top: shield, and a beam beside it
    s += box(END, -62, 0, INSIDE + 1, under, over) + box(END, FACE, INSIDE, OUTSIDE, under, BEAM)
    # The rear ends are solid from the rail up: when he lands on his tail, its two ribs push on them, and that runs straight along into trunk_top_front.
    # The tail also pushes them sideways then, so they are beveled where they stand on the rail
    a, b = SOLID, SOLID + OUTSIDE - TUBE
    s += prism("top", [(END, INSIDE), (END, OUTSIDE), (a, OUTSIDE), (b, TUBE), (b, INSIDE)], hi - .1, under + .1)
    s += prism("front", [(OUTSIDE - .1, CRADLE_SEAT - .1), (OUTSIDE + 2.5, CRADLE_SEAT - .1), (OUTSIDE - .1, CRADLE_SEAT + 2.5)], END, a)
    # a bar ties the two ends together, for a push on one of them from the side
    back, low = END + BAR[0], under - BAR[1]
    s += box(END, back, 0, INSIDE + .1, low, under + .1) + prism("front", [(INSIDE + .1, low + .1), (INSIDE - 5, low + .1), (INSIDE - 5, low), (INSIDE, low - 5), (INSIDE + .1, low - 5)], END, back)
    # ears for the upper screws. They start in front of the power board, sloping up from the shield
    ear = prism("top", [(-74.5, INSIDE + 1), (-74.5, INSIDE), (-65, 7.5), (FACE, 7.5), (FACE, INSIDE + 1)], under, 80.4)
    s += ear - prism("side", [(END, BEAM), (-65.2, BEAM), (-60.4, 81.2), (END, 81.2)], 0, 30) - box(END, -65.2, INSIDE, 30, BEAM, 90)
    # where the screws from the side pull the foot against the deck
    x, z = J4[0][0] + 4.4, [z for _, z in J4]
    s += prism("top", [(x - 8.8, TUBE - 1), (x - 8.8, TUBE + PAD), (x, TUBE + PAD), (x + PAD, TUBE), (x + PAD, TUBE - 1)], min(z) - 4.4, max(z) + 4.4)
    # wide roots where the feet leave the shelf
    return s + (prism("top", [(-67, 12), (-67, 6), (GAP, 6), (-50, 11.6), (-50, 12)], FLOOR + .2, 53) & prism("side", [(-66, FLOOR), (-66, hi - .2), (-64, 53), (-50, 53), (-50, FLOOR)], 0, 20))


def build():
    s = both(half())
    # the motion sensor's cable: up through the shelf, then past the front edge of the shield. The slot is narrow because the battery pulls along it in a fall. The plug, 5 x 3 mm, goes through lengthwise
    slot = outline([(-74, -2.8, 2.79), (-74, 2.8, 2.79), (-67.5, 2.8, 2.79), (-67.5, -2.8, 2.79)])
    s -= prism("top", slot, SHELF[0] - 1, SHELF[1] + RIM + 1)
    # its lower edge in front is beveled, because the cable bends round it right behind its plug. Not farther back: there the battery's pull runs past
    s -= Pos(-70.29, 0, SHELF[0] + BEVEL / 2) * Cone(2.79 + BEVEL, 2.79, BEVEL) & box(-68.6, -60, -9, 9, 40, 60)
    s -= prism("top", [(-65.2, -6.5, 2), (-65.2, 6.5, 2), (-50, 6.5), (-50, -6.5)], SHIELD[0] - 1, SHIELD[1] + 1)
    s -= rod(4.2, (END - 1, *TAIL), (END + 7.2, *TAIL))
    for x, y in POWER:
        s += post(x, y)
    for x, y in CRADLE:
        s -= lying(3.4, (x, y, 40), (x, y, 60), UP) + lying(6.5, (x, y, CRADLE_SEAT), (x, y, 71), UP)
    for x, y in SENSOR:
        s += rod(6.4, (x, y, SHELF[1] - 1), (x, y, SHELF[1] + .3))   # so that 1.6 mm stay above the hole
        s -= lying(2.15, (x, y, 44), (x, y, 49.85), UP)
    for x, y in POWER:
        s -= rod(4.2, (x, y, POST - 8.7), (x, y, POST + 1))   # M3 x 10 through the board, 8.4 deep
    for x, y in J1_REAR:
        s -= lying(4.2, (x, y, FLOOR - 1), (x, y, FLOOR + 7.5), UP)
    for x, y in J3:
        s -= lying(4.2, (x, y, FLOOR - 1), (x, y, FLOOR + 6.8), UP)
    for x, z in J4:
        for k in (1, -1):
            s -= lying(4.2, (x, k * (TUBE + 1), z), (x, k * (TUBE - 6.8), z), UP)
    for y, z in J2:   # the pocket for the head is open at the top
        s -= rod(3.4, (-64, y, z), (-50, y, z)) + rod(6.5, (-90, y, z), (FACE - EAR, y, z)) + box(-90, FACE - EAR, y - 3.25, y + 3.25, z, z + 9)
    # the feet clear the rounded corners of trunk_top_front's floor. The shelf in front of the rails is cut back below in the same line:
    # a step right behind the feet would be where they tear off in a fall
    s -= both(prism("front", [(TUBE + 1, FLOOR - .1), (TUBE - 1.65, FLOOR - .1), (TUBE + 1, FLOOR + 2.55)], FACE - .1, TOE + 1))
    (lo, hi), top, far = SHELF, FLOOR - .1, -73.6   # far: the rails for the motion sensor start behind it
    s -= both(prism("side", [(-59.4 - (top - lo) / math.tan(math.radians(10)), lo - .1), (-59.4, top), (FACE, top), (FACE, 40), (far, 40), (far, lo - .1)], 0, 40))
    x, r = CURVE
    under = prism("side", [(-68.3, lo - .2), (x, lo - .2 + x + 68.3), (x, 40), (-68.3, 40)], 5, 40)
    for back in range(0, 9):   # flat pieces of the curve, each a bit steeper than the one before
        under &= Plane((x - back, TUBE - 1.65 + back ** 2 / 2 / r, top), x_dir=(0, 1, 1), z_dir=(back / r, 1, -1)) * Box(90, 90, 40, align=(Align.CENTER, Align.CENTER, Align.MIN))
    s -= both(under)
    # the long screws go in from the front, before the cage goes into the deck. They cut their own thread. The foot is cut out round the heads, and there the deck covers them
    y, z, x, long, grip = LONG
    s -= both(box(x, TOE + 1, y - 2.5, TUBE + 1, FLOOR - 1, z + 2.5))
    for k in (1, -1):
        s -= rod(2.7, (x - long + grip, k * y, z), (x + 1, k * y, z)) + rod(2.2, (x - long - 1, k * y, z), (x, k * y, z))
    # the corner between foot and rail
    r, x = HOLLOW
    arc = [(x - r * math.sin(math.radians(q)), TUBE + r * (1 - math.cos(math.radians(q)))) for q in range(0, 91, 9)]
    s -= both(prism("top", [(x + 1, TUBE), *arc, (x - r, 28), (x + 1, 28)], 40, 71))
    # rounded where the load turns, most of all at the roots of the feet
    return round_inside(s, 1.5, [(GAP - .1, TIP, -20, 20, FLOOR - .1, 70), (-68, FACE, -13, 13, FLOOR, 53.1), (END, -76, -26, 26, SHIELD[1] - .1, BEAM + .1)])


if __name__ == "__main__":
    save("trunk_top_back", build())
