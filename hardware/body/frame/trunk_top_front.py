"""trunk_top_front: holds the two hip-turn servos and the neck servo. Everything else in the trunk hangs on it.

Almost every wall runs front to back, so it prints standing on its back without supports, and the push of the legs
stays inside the layers. Seen from behind it is three tubes side by side: two bays that hold the hip servos and are
open in front, and a hollow middle for wires. The neck servo stands in a pocket at the front end of the middle tube.
The neck shakes it hard sideways, so a stout post stands in front of each side wall, right on the front screws of trunk_bottom,
and neck_plate ties the two posts together: a ridge on each post sits in a groove of the plate, so the screws only hold it on.
Two screws on each side keep the servo down. The rear ones can only be reached while the bays of the hip servos are empty,
and so can the four that hold the feet of trunk_top_back from the sides.
"""
from trunk_shapes import *

UP = (1, 0, 0)                       # up on the printer
BACK, NOSE = -59.11, 17.6             # NOSE: front face of the floor and of the two posts
FLOOR, BAY_FLOOR = 44.79, 48.89      # the underside is the joint with trunk_bottom
BAY_ROOF, ROOF, BAY_TOP = 81.09, 84.2, 85.8   # the roof is thicker over the bays: the servo's raised cover slides in under it
IN, OUTSIDE = 22.44, 47.6            # sides of a bay; the servo is 22.64 to 47.36
WINDOW = 65, 68, -12, -9.5           # round the middle cover's front hook: the bar below it, from z to z, and the post in front of it, from x to x
WALL, SHELL = 2.8, 2.2               # wall between bay and middle, and the outer one
YAW, SHAFT = 35, -19
NECK_BACK, NECK_SIDE, NECK_FRONT, NECK_FLOOR, NECK_TOP = -11.56, 16.0, 13.56, 54.69, 72.5   # the pocket: 16.2 on the left, 16.0 on the right
ARM, POST, PAD = 75.5, 76.5, 75.5    # top of the pocket's side walls, under the turning neck, of the posts, and of where neck_plate holds the servo
SCREWS = 2                            # neck servo's screws on each side
PLATE, UNDER = 4.2, 2.0              # neck_plate's thickness, and what is left of it under its screws' heads
RIDGE = 13.0, 15.4, 1.6              # on the front of each post: from y to y, and how tall
HOLDER_SCREWS = [(9, 71), (-9, 71), (0, 58)]     # y, z: PA2 x 6 that hold adapter_holder on neck_plate
PLATE_SCREWS = [(k * y, z) for k in (1, -1) for y, z in ((19.2, 66), (19.2, 73), (8, 51.8))]     # y, z: PA2 x 6
J1_FRONT, J1_REAR = [(13, 17.5), (13, -17.5)], [(-49, 13), (-49, -13)]
J2 = [(12.5, 76.5), (-12.5, 76.5)]   # y, z on the back face
J3 = [(-43, 5), (-43, -5)]           # x, y of two screws from below into trunk_top_back. Their heads hang into the hollow column of trunk_bottom
J4 = [(-53.5, 60.0), (-53.5, 68.5)]  # x, z of two on each side, from the servo's bay through this wall into the foot of trunk_top_back. Countersunk, because the servo lies against the wall
SUNK = 22.42                         # how far out the mouth of its cone is. The head ends 0.1 lower
TIE = -46, 8.5                       # x, y of two slots in the roof: a cable tie holds the head's wires flat on it


def middle():
    inner = IN - WALL
    side = box(BACK, NOSE, 0, IN, FLOOR, BAY_FLOOR)                       # floor
    side += box(BACK, NECK_BACK, 0, IN, BAY_ROOF, ROOF)                   # roof
    side += prism("side", [(BACK, FLOOR), (NOSE, FLOOR), (NOSE, POST), (13.5, POST), (13.5 - POST + ARM, ARM), (-6, ARM), (-9.6, 80.5), (-9.6, ROOF), (BACK, ROOF)], inner, IN)
    # neck pocket: thick sides, and a pad behind each corner of the servo
    side += prism("top", [(NECK_BACK, 11), (NECK_BACK, NECK_SIDE), (NOSE, NECK_SIDE), (NOSE, IN), (NECK_BACK - 9, IN), (NECK_BACK - 9, inner)], BAY_FLOOR - 1, ARM)
    # the post. Its back slopes, so it prints without supports
    side += prism("top", [(NECK_FRONT, IN), (NECK_FRONT, NECK_SIDE), (NOSE, NECK_SIDE - NOSE + NECK_FRONT), (NOSE, IN)], BAY_FLOOR - 1, POST)
    side += prism("top", [(NECK_BACK, 11), (NECK_BACK, IN), (NECK_BACK - 9, IN), (NECK_BACK - 9, inner)], BAY_FLOOR - 1, ROOF - 1)
    side += prism("side", [(-20, BAY_FLOOR - 1), (-20, BAY_FLOOR), (-20 + NECK_FLOOR - BAY_FLOOR, NECK_FLOOR), (NOSE, NECK_FLOOR), (NOSE, BAY_FLOOR - 1)], 4, IN - 1)
    a, b, tall = RIDGE
    side += prism("top", [(NOSE - 1, a), (NOSE, a), (NOSE + tall, a + .3), (NOSE + tall, b - .3), (NOSE, b), (NOSE - 1, b)], 49, POST - 2)
    # bosses for the two upper screws of the back part
    side += prism("top", [(BACK, 7.8), (BACK, 15.7), (BACK + 1.15, 16.85), (BACK + 8.9, 16.85), (BACK + 8.9, 9.8), (BACK + 6.9, 7.8)], 72.6, ROOF - 1)
    return side


def bay():
    """Floor, roof and outer wall of the left bay."""
    end = OUTSIDE + SHELL
    plan = [(BACK, IN - 2.3), (BACK, end - 5), (BACK + 5, end), (-12, end), (-12, IN - 2.3)]
    s = prism("top", plan, FLOOR, BAY_FLOOR) + prism("top", plan, BAY_ROOF, BAY_TOP)
    lo, hi, half = BAY_FLOOR, BAY_ROOF, (BAY_ROOF - BAY_FLOOR) / 2
    s += prism("side", [(BACK + 5.5, lo - 1), (BACK + 5.5, lo), (BACK + 5.5 + half - 3, lo + half - 3), (BACK + 5.5 + half - 3, hi - half + 3), (BACK + 5.5, hi), (BACK + 5.5, hi + 1),
                        (-12, hi + 1), (-12, hi - 1), (-12 - half + 7, lo + half + 6), (-12 - half + 7, lo + half - 6), (-12, lo + 1), (-12, lo - 1)], OUTSIDE, end)
    # When he lands on an edge of his tail, the covers push the roof forward and up, and its rim would break at the front hook. So the wall closes round the hook
    low, top, hook, front = WINDOW
    s += box(-24, hook - .8, OUTSIDE, end, FLOOR, top)                      # the wall goes up to right below the hook. In front of it the neck servo's screwdriver passes
    s += box(hook - 1, front, OUTSIDE, end, low, top) + box(hook + .3, front, OUTSIDE, end, top - 1, BAY_TOP) + box(hook - 1, front, OUTSIDE, end, hi, BAY_TOP)
    return s


def neck_plate():
    """Closes the neck servo's pocket in front and ties the two posts together. It prints lying on its front face, and its pad holds the servo along both edges."""
    x = NOSE, NOSE + PLATE
    s = prism("front", [(IN - 3.2, 47.5), (IN - .2, 50.5), (IN - .2, POST - 1.6), (IN - 1.8, POST), (-IN + 1.8, POST), (-IN + .2, POST - 1.6), (-IN + .2, 50.5), (-IN + 3.2, 47.5)], *x)
    wide = NECK_SIDE - NOSE + NECK_FRONT - .25
    s += box(13.46, x[0] + 1, -wide, wide, NECK_FLOOR + .3, PAD) - box(0, 16, -wide + 3, wide - 3, NECK_FLOOR + 4, PAD - 4)
    a, b, tall = RIDGE   # .1 of room on each side
    s -= both(prism("top", [(x[0] - 1, a - .1), (x[0], a - .1), (x[0] + tall + .2, a + .2), (x[0] + tall + .2, b - .2), (x[0], b + .1), (x[0] - 1, b + .1)], 40, 99) & box(x[0], 99, 0, 99, 40, 99))
    for y, z in PLATE_SCREWS:
        s -= rod(2.5, (10, y, z), (30, y, z)) + rod(4.4, (x[0] + UNDER, y, z), (30, y, z))
    for y, z in HOLDER_SCREWS:
        s -= rod(1.6, (x[1] - 4.4, y, z), (30, y, z))
    return s


def openings(k):
    """What the servo on side k (1 left, -1 right) needs."""
    y = k * YAW
    s = [rod(21.2, (SHAFT, y, FLOOR - 1), (SHAFT, y, BAY_FLOOR + 1)), box(SHAFT, 30, y - 10.6, y + 10.6, FLOOR - 1, BAY_FLOOR + 1),      # horn, slides in from the front
         Pos(SHAFT, y, FLOOR - .01) * Cone(12.0, 10.6, 1.9, align=(Align.CENTER, Align.CENTER, Align.MIN)),
         box(-54.4, 30, y - 7.2, y + 7.2, 47.7, BAY_FLOOR + 1),                                                                              # label plate
         box(-49, 30, y - 9.45, y + 9.45, BAY_ROOF - 1, 83.1), box(SHAFT - 3.6, 30, y - 3.6, y + 3.6, BAY_ROOF - 1, 84.1),                  # under the roof: rear cover, and the end of the shaft. The free horn comes off
         box(-36.3, -30, y - 10.1, y + 10.1, BAY_ROOF - 1, BAY_TOP + 1)]                                                                      # plugs
    for d in (10.25, -10.25):
        for x, seat in ((-27.3, 46.76), (-48, 46.3)):
            if x > -30 and d * k < 0: continue   # the inner front screw stays out: only a thin web would be left between it and the horn, and that broke first in a fall
            s += [rod(2.5, (x, y + d, FLOOR - 1), (x, y + d, BAY_FLOOR + 1)), rod(4.8, (x, y + d, FLOOR - 1), (x, y + d, seat))]
        s.append(rod(2.5, (-51.75, y + d, BAY_ROOF - 1), (-51.75, y + d, BAY_TOP + 1)))   # 2 x 8, with their heads on top of the roof. They hold the servo when he falls: in a pocket they had too little plastic under them
    return s


def build():
    s = both(middle() + bay())
    cuts = openings(1) + openings(-1)
    cuts.append(box(NECK_BACK, NECK_FRONT, -16.0, 16.2, NECK_FLOOR, 99))
    cuts.append(prism("side", [(-9.1, NECK_TOP), (10.3, NECK_TOP), (10.3 + 99 - NECK_TOP, 99), (-9.1, 99)], -30, -14))                      # the neck servo's plugs
    # neck servo: its raised label (left) and cover (right) slide past, and two screws
    cuts += [prism("top", [(-6.2, 10), (-6.2, 17.45), (8.2, 17.45), (9.5, 16.15), (9.5, 10)], NECK_FLOOR, 99), prism("top", [(-8.45, -10), (-8.45, -18.1), (10.45, -18.1), (12.6, -15.95), (12.6, -10)], 60, 99)]
    for k, z, seat in ((1, 61, 20.6), (-1, 57.25, 20.4)):
        for x in (11.25, -9.25)[:SCREWS]:
            # 2 x 8 with 4.5 mm of plastic under their heads, for in a fall they pull hard. Any thicker, and the hip's servo couldn't slide in past the front ones and would touch the rear ones
            cuts += [lying(2.5, (x, k * 10, z), (x, k * 30, z), UP), lying(4.8, (x, k * seat, z), (x, k * 30, z), UP)]
    for y, z in PLATE_SCREWS:
        cuts.append(rod(rules.PILOT_TAPPING["M2"], (NOSE - 5, y, z), (30, y, z)))
    for x, y in J1_FRONT:
        cuts.append(lying(4.2, (x, y, FLOOR - 1), (x, y, FLOOR + 7.6), UP))
    for x, y in J1_REAR + J3:
        cuts.append(lying(3.4, (x, y, FLOOR - 1), (x, y, BAY_FLOOR + 1), UP))
    head = rules.FLAT["M3"].d + .2
    for x, z, k in ((x, z, k) for x, z in J4 for k in (1, -1)):
        cuts += [lying(3.4, (x, k * 18, z), (x, k * 24, z), UP), rod(head, (x, k * SUNK, z), (x, k * 24, z)),
                 Pos(x, k * (SUNK - (head - 3.4) / 4), z) * Rot(-k * 90, 0, 0) * Cone(1.7, head / 2, (head - 3.4) / 2)]
    for y, z in J2:
        cuts.append(rod(4.2, (BACK - 1, y, z), (BACK + 7.2, y, z)))
    for k in (1, -1):
        cuts.append(box(TIE[0] - 1.8, TIE[0] + 1.8, k * TIE[1] - .9, k * TIE[1] + .9, BAY_ROOF - 1, ROOF + 1))
    # the roots of trunk_top_back's feet are rounded: make room for that at the back edge of the middle tube
    y, r = IN - WALL, 1.8
    cuts.append(both(prism("top", [(BACK - 1, y - 1), (BACK - 1, y + r + 1), (BACK + r + 1, y - 1)], BAY_FLOOR, BAY_ROOF - 1)))
    cuts.append(prism("side", [(BACK - 1, BAY_FLOOR + 1), (BACK - 1, BAY_FLOOR - r - 1), (BACK + r + 1, BAY_FLOOR + 1)], -y - r, y + r))
    for c in cuts:
        s -= c
    # Rounded where the load turns. The corners of the servo bays and of the neck pocket stay sharp: the servos fill them
    s = round_inside(s, 3, [(-12, -1.5, 0, 20, 72.4, 84.3), (8.5, 10.6, -23, 23, 72.4, 75.6)], always=True)
    s = round_inside(s, 1, [(-12, -1.5, -23, 0, 72.4, 84.3)], always=True)   # on the right the neck servo's plugs need the room
    return round_inside(s, 1.5, [(BACK, -11.7, -20, 20, 48.8, 81.2), (BACK, -11, -20.3, 20.3, 84.1, 84.3), (-20.1, 15.5, -19.5, 19.5, 48.8, 49)])


if __name__ == "__main__":
    save("trunk_top_front", build())
    save("neck_plate", neck_plate())
