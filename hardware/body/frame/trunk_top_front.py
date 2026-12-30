"""trunk_top_front: holds the two hip-turn servos and the neck servo. Everything else in the trunk hangs on it.

Almost every wall runs front to back, so it prints standing on its back without supports, and the push of the legs
stays inside the layers. Seen from behind it is three tubes side by side: two bays that hold the hip servos and are
open in front, and a hollow middle for wires. The neck servo stands in a pocket at the front end of the middle tube.
The pocket is open in front, and neck_plate closes it. Together they take the neck's push; two screws keep the servo down.
All of that can be reached with the hips in place, so the neck servo comes out forward without touching them.
"""
from trunk_shapes import *

UP = (1, 0, 0)                       # up on the printer
BACK, NOSE = -59.11, 17.6
FLOOR, BAY_FLOOR = 44.79, 48.89      # the underside is the joint with trunk_bottom
BAY_ROOF, ROOF, BAY_TOP = 81.09, 84.2, 85.8   # the roof is thicker over the bays: the servo's raised cover slides in under it
IN, OUTSIDE = 22.44, 47.6            # sides of a bay; the servo is 22.64 to 47.36
WALL, SHELL = 2.8, 2.2               # wall between bay and middle, and the outer one
YAW, SHAFT = 35, -19
NECK_BACK, NECK_SIDE, NECK_FRONT, NECK_FLOOR, NECK_TOP = -11.56, 16.0, 13.56, 54.69, 72.5   # the pocket: 16.2 on the left, 16.0 on the right
NECK_END, NECK_HIGH = 15.5, 76       # front end of its side walls, where neck_plate sits, and their top there
PLATE = 3.0                          # neck_plate's thickness
PLATE_SCREWS = [(k * y, z) for k in (1, -1) for y, z in ((19.3, 65.6), (19.3, 71.8), (8, 51.8))]     # y, z: PA2 x 6
J1_FRONT, J1_REAR = [(13, 17.5), (13, -17.5)], [(-49, 15.5), (-49, -15.5)]
J2 = [(12.5, 76.5), (-12.5, 76.5)]   # y, z on the back face


def middle():
    inner = IN - WALL
    side = box(BACK, NECK_END, 0, IN, FLOOR, BAY_FLOOR) + box(NECK_END - 1, NOSE, 13.5, IN, FLOOR, BAY_FLOOR)      # floor
    side += box(BACK, NECK_BACK, 0, IN, BAY_ROOF, ROOF)                   # roof
    side += prism("side", [(BACK, FLOOR), (NECK_END, FLOOR), (NECK_END, NECK_HIGH), (8, NECK_HIGH), (8 - NECK_HIGH + NECK_TOP, NECK_TOP), (-2, NECK_TOP), (-9.2, 82), (-9.2, ROOF), (BACK, ROOF)], inner, IN)
    # neck pocket: thick sides, and a pad behind each corner of the servo
    side += prism("top", [(NECK_BACK, 11), (NECK_BACK, NECK_SIDE), (NECK_END, NECK_SIDE), (NECK_END, IN), (NECK_BACK - 9, IN), (NECK_BACK - 9, inner)], BAY_FLOOR - 1, NECK_TOP)
    side += prism("top", [(NECK_BACK, 11), (NECK_BACK, IN), (NECK_BACK - 9, IN), (NECK_BACK - 9, inner)], BAY_FLOOR - 1, ROOF - 1)
    side += prism("side", [(-20, BAY_FLOOR - 1), (-20, BAY_FLOOR), (-20 + NECK_FLOOR - BAY_FLOOR, NECK_FLOOR), (NECK_END, NECK_FLOOR), (NECK_END, BAY_FLOOR - 1)], 4, IN - 1)
    side += box(NECK_END - 1, NOSE, 13.5, IN - .6, BAY_FLOOR - 1, NECK_FLOOR)                                  # round the front inserts
    side += prism("side", [(8 - NECK_HIGH + NECK_TOP, NECK_TOP - 1), (8 - NECK_HIGH + NECK_TOP, NECK_TOP), (8, NECK_HIGH), (NECK_END, NECK_HIGH), (NECK_END, NECK_TOP - 1)], NECK_SIDE, IN)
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
    return s


def neck_plate():
    """Closes the neck servo's pocket in front. It prints lying on its front face, and its pad holds the servo along both edges."""
    x = NECK_END, NECK_END + PLATE
    s = prism("front", [(13, 49.4), (13, NECK_FLOOR + .3), (IN - .2, NECK_FLOOR + .3), (IN - .2, NECK_HIGH - 3), (IN - 3.2, NECK_HIGH), (-IN + 3.2, NECK_HIGH), (-IN + .2, NECK_HIGH - 3), (-IN + .2, NECK_FLOOR + .3), (-13, NECK_FLOOR + .3), (-13, 49.4)], *x)
    s += box(13.46, x[0] + 1, -15.7, 15.9, NECK_FLOOR + .4, NECK_HIGH)
    for y, z in PLATE_SCREWS:
        s -= rod(2.5, (10, y, z), (30, y, z)) + rod(4.8, (x[0] + 2.2, y, z), (30, y, z))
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
            s += [rod(2.5, (x, y + d, FLOOR - 1), (x, y + d, BAY_FLOOR + 1)), rod(4.8, (x, y + d, FLOOR - 1), (x, y + d, seat))]
        s += [rod(2.5, (-51.75, y + d, BAY_ROOF - 1), (-51.75, y + d, BAY_TOP + 1)), rod(4.8, (-51.75, y + d, 83.75), (-51.75, y + d, BAY_TOP + 1))]
    return s


def build():
    s = both(middle() + bay())
    cuts = openings(1) + openings(-1)
    cuts.append(box(NECK_BACK, 30, -16.0, 16.2, NECK_FLOOR, 99))
    cuts.append(prism("side", [(-9.1, NECK_TOP), (10.3, NECK_TOP), (13.8, NECK_HIGH), (13.8, 99), (-9.1, 99)], -30, -14))                    # the neck servo's plugs
    # neck servo: its raised label (left) and cover (right) slide past, and two screws
    cuts += [prism("top", [(-6.2, 10), (-6.2, 17.45), (8.2, 17.45), (9.5, 16.15), (9.5, 10)], NECK_FLOOR, 99), prism("top", [(-8.45, -10), (-8.45, -18.1), (10.45, -18.1), (12.6, -15.95), (12.6, -10)], 60, 99)]
    for k, z, seat in ((1, 61, 18.7), (-1, 57.25, 18.45)):
        cuts += [lying(2.5, (11.25, k * 10, z), (11.25, k * 30, z), UP), lying(4.8, (11.25, k * seat, z), (11.25, k * 30, z), UP)]
    for y, z in PLATE_SCREWS:
        cuts.append(rod(rules.PILOT_TAPPING["M2"], (NECK_END - 5, y, z), (30, y, z)))
    for x, y in J1_FRONT:
        cuts.append(lying(4.2, (x, y, FLOOR - 1), (x, y, FLOOR + 7.6), UP))
    for x, y in J1_REAR:
        cuts.append(lying(3.4, (x, y, FLOOR - 1), (x, y, BAY_FLOOR + 1), UP))
    for y, z in J2:
        cuts.append(rod(4.2, (BACK - 1, y, z), (BACK + 7.2, y, z)))
    # the roots of trunk_top_back's feet are rounded: make room for that at the back edge of the middle tube
    y, r = IN - WALL, 1.8
    cuts.append(both(prism("top", [(BACK - 1, y - 1), (BACK - 1, y + r + 1), (BACK + r + 1, y - 1)], BAY_FLOOR, BAY_ROOF - 1)))
    cuts.append(prism("side", [(BACK - 1, BAY_FLOOR + 1), (BACK - 1, BAY_FLOOR - r - 1), (BACK + r + 1, BAY_FLOOR + 1)], -y - r, y + r))
    for c in cuts:
        s -= c
    # Rounded where the load turns. The corners of the servo bays and of the neck pocket stay sharp: the servos fill them
    s = round_inside(s, 3, [(-12, -1.5, -20, 20, 72.4, 84.3)])
    return round_inside(s, 1.5, [(BACK, -11.7, -20, 20, 48.8, 81.2), (BACK, -11, -20.3, 20.3, 84.1, 84.3), (-20.1, NECK_END, -19.5, 19.5, 48.8, 49)])


if __name__ == "__main__":
    save("trunk_top_front", build())
    save("neck_plate", neck_plate())
