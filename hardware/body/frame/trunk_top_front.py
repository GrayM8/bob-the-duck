"""trunk_top_front: holds the two hip-turn servos and the neck servo. Everything else in the trunk hangs on it.

Almost every wall runs front to back, so it prints standing on its back without supports, and the push of the legs
stays inside the layers. Seen from behind it is three tubes side by side: two bays that hold the hip servos and are
open in front, and a hollow middle for wires. The neck servo stands in a pocket at the front end of the middle tube.
The pocket is open in front: neck_strap closes it, so the neck servo comes out without touching the hips.
"""
from trunk_shapes import *

UP = (1, 0, 0)                       # up on the printer
BACK, NOSE = -59.11, 17.6
FLOOR, BAY_FLOOR = 44.79, 48.89      # the underside is the joint with trunk_bottom
BAY_ROOF, ROOF, BAY_TOP = 81.09, 84.2, 85.8   # the roof is thicker over the bays: the servo's raised cover slides in under it
IN, OUTSIDE = 22.44, 47.6            # sides of a bay; the servo is 22.64 to 47.36
WALL, SHELL = 2.8, 2.2               # wall between bay and middle, and the outer one
YAW, SHAFT = 35, -19
NECK_BACK, NECK_SIDE, NECK_FRONT, NECK_FLOOR, NECK_TOP = -11.56, 16.0, 14.2, 54.69, 72.5   # the pocket: 16.2 on the left, 16.0 on the right
J1_FRONT, J1_REAR = [(13, 17.5), (13, -17.5)], [(-49, 15.5), (-49, -15.5)]
J2 = [(12.5, 76.5), (-12.5, 76.5)]   # y, z on the back face


def middle():
    inner = IN - WALL
    side = box(BACK, NOSE, 0, IN, FLOOR, BAY_FLOOR)                       # floor
    side += box(BACK, NECK_BACK, 0, IN, BAY_ROOF, ROOF)                   # roof
    side += prism("side", [(BACK, FLOOR), (NOSE, FLOOR), (NOSE, BAY_FLOOR), (NECK_FRONT, BAY_FLOOR), (NECK_FRONT, NECK_TOP), (-2, NECK_TOP), (-9.2, 82), (-9.2, ROOF), (BACK, ROOF)], inner, IN)
    # neck pocket: thick sides, and a pad behind each corner of the servo
    side += prism("top", [(NECK_BACK, 11), (NECK_BACK, NECK_SIDE), (NECK_FRONT, NECK_SIDE), (NECK_FRONT, IN), (NECK_BACK - 9, IN), (NECK_BACK - 9, inner)], BAY_FLOOR - 1, NECK_TOP)
    side += prism("top", [(NECK_BACK, 11), (NECK_BACK, IN), (NECK_BACK - 9, IN), (NECK_BACK - 9, inner)], BAY_FLOOR - 1, ROOF - 1)
    side += prism("side", [(-20, BAY_FLOOR - 1), (-20, BAY_FLOOR), (-20 + NECK_FLOOR - BAY_FLOOR, NECK_FLOOR), (NECK_FRONT, NECK_FLOOR), (NECK_FRONT, BAY_FLOOR - 1)], 4, IN - 1)
    side += box(NECK_FRONT - 1, NOSE, 13.5, IN - .6, BAY_FLOOR - 1, NECK_FLOOR)                                  # round the front inserts
    side += box(NECK_FRONT - 1, 15.6, NECK_SIDE, IN, NECK_FLOOR - 1, 65.1)                                        # round the neck's front screws
    # bosses for the two upper screws of the back part
    side += prism("top", [(BACK, 7.8), (BACK, 16.85), (BACK + 8.6, 16.85), (BACK + 8.6, 9.5), (BACK + 6.9, 7.8)], 72.6, ROOF - 1)
    return side


def bay():
    """Floor, roof and outer wall of the left bay."""
    end = OUTSIDE + SHELL
    plan = [(BACK, IN - 1), (BACK, end - 5), (BACK + 5, end), (-12, end), (-12, IN - 1)]
    s = prism("top", plan, FLOOR, BAY_FLOOR) + prism("top", plan, BAY_ROOF, BAY_TOP)
    lo, hi, half = BAY_FLOOR, BAY_ROOF, (BAY_ROOF - BAY_FLOOR) / 2
    s += prism("side", [(BACK + 5.5, lo - 1), (BACK + 5.5, lo), (BACK + 5.5 + half - 3, lo + half - 3), (BACK + 5.5 + half - 3, hi - half + 3), (BACK + 5.5, hi), (BACK + 5.5, hi + 1),
                        (-12, hi + 1), (-12, hi - 1), (-12 - half + 7, lo + half + 6), (-12 - half + 7, lo + half - 6), (-12, lo + 1), (-12, lo - 1)], OUTSIDE, end)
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
        for x in (-27.3, -51.75):
            s.append(rod(2.5, (x, y + d, BAY_ROOF - 1), (x, y + d, BAY_TOP + 1)))                                                             # PA2 x 8, heads on the flat top
    return s


def build():
    s = both(middle() + bay())
    cuts = openings(1) + openings(-1)
    cuts.append(box(NECK_BACK, 30, 0, 16.2, NECK_FLOOR, 99))
    cuts.append(box(-9.1, 30, -30, -14, NECK_TOP, 99))                    # the neck servo's plugs
    # neck servo: its raised label (left) and cover (right) slide past, and its four lower screws
    cuts += [box(1 - 7.2, 1 + 7.2, 10, 17.45, NECK_FLOOR, 99), box(1 - 9.45, 1 + 9.45, -18.1, -10, 60, 99)]
    for x in (11.25, -9.25):
        for k, z, seat in ((1, 61, 18.7), (-1, 57.25, 18.45)):
            cuts += [lying(2.5, (x, k * 10, z), (x, k * 30, z), UP), lying(4.8, (x, k * seat, z), (x, k * 30, z), UP)]
    for x, y in J1_FRONT:
        cuts.append(lying(4.2, (x, y, FLOOR - 1), (x, y, FLOOR + 7.6), UP))
    for x, y in J1_REAR:
        cuts.append(lying(3.4, (x, y, FLOOR - 1), (x, y, BAY_FLOOR + 1), UP))
    for y, z in J2:
        cuts.append(rod(4.2, (BACK - 1, y, z), (BACK + 6.9, y, z)))
    for c in cuts:
        s -= c
    return s


if __name__ == "__main__":
    save("trunk_top_front", build())
