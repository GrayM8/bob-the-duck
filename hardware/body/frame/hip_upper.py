"""left_hip_upper: a cap over the upper end of the servo that leans the leg, on the horn of the servo that turns it.

Drawn from the servos' data and the free room between them. Four walls round the case take the leg's twisting and
bending, so the four small screws only hold the case in the cap. The other end of the servo sits in left_hip_lower, and the
two never touch. It prints standing on the horn's face, open side up, without supports: that is why it widens slowly.
"""
from trunk_shapes import *

AXIS = -19.0, 35.0                          # x, y of the axis the leg turns about
HORN = 46.19                                # face of the turn servo's horn
CASE = (-35.15, -2.85), 12.52, 35.25        # the side servo's case: rear and front face, half its width, and its top, with .15 to .2 of room
RAISED = (-37.3, 9.55, 30.0), (-1.55, 7.4, 34.4)       # what stands out of it behind and in front: how far, half its width, and up to which height
OUT = (-39.2, 1.4), (-15.2, 14.4)           # rear and front face of the cap, and how far it reaches inward and outward
CORNER, EDGE = 5.2, 3.0                     # cut off its four corners, and off its lower edge outside, where the body and the bracket pass
LOW = 24.6                                  # lower edge. Below, the thigh and the bracket come close
WIDENS = [(9.7, 46.19), (9.7, 44.1), (13, 42.2), (37, 23)]     # how wide it may be at which height: first it stands in the front deck's opening
SCREWS = (32.67, -38.0), (28.92, 0.0)       # height of the case screws behind and in front, 2 x 6, and where their heads rest
SEAT = 3.0                                  # plastic under the heads of the horn's screws, M3 x 6
# A finger behind holds the two cables that would break first, straight and in line with the leg's turning, right above their plugs.
# Flat waxed cord goes round each, with its knot between the two pads: a cable tie's head would come close to the battery cradle
CABLES = (32.5, -46.0), (41.5, -46.8)       # y and x of the middle of the hip side servo's cable, and of the hip swing servo's
CABLE = 4.6, 1.5                            # both are flat, and lie with the flat side on the finger
BED = 20.0, 24.0                            # from which height to which it holds them
FINGER = -40.6, 1.4, 2.8                    # its front face, and the tunnel for the cord: how deep and how tall


def left_hip_upper():
    x, y = AXIS
    (x0, x1), half, top = CASE
    (back, front), (inner, outer) = OUT
    c = CORNER
    s = prism("top", [(back + c, y + inner), (front - c, y + inner), (front, y + inner + c), (front, y + outer - c), (front - c, y + outer), (back + c, y + outer), (back, y + outer - c), (back, y + inner + c)], LOW, HORN)
    s -= prism("front", [(y + outer + .1, LOW - .1), (y + outer + .1, LOW + EDGE), (y + outer - EDGE * .6, LOW - .1)], back - 1, front + 1)
    s &= Pos(x, y) * revolve(Plane.XZ * outline([(0, HORN), *WIDENS, (0, WIDENS[-1][1])]), Axis.Z)
    s -= box(x0, x1, y - half, y + half, 0, top)
    for (reach, side, high), end in zip(RAISED, (x0 + 1, x1 - 1)):
        s -= box(reach, end, y - side, y + side, 0, high)
    s += finger()      # before the screws, whose heads need their way past it
    s -= rod(6.8, (x, y, 0), (x, y, 60))
    for a, b in ((7, 0), (-7, 0), (0, 7), (0, -7)):
        s -= rod(3.4, (x + a, y + b, 0), (x + a, y + b, 60)) + rod(6.4, (x + a, y + b, 0), (x + a, y + b, HORN - SEAT))
    for q in (y - 10.25, y + 10.25):
        for (z, rest), face, k in zip(SCREWS, (x0, x1), (-1, 1)):
            s -= rod(2.5, (face - k, q, z), (face + 20 * k, q, z)) + rod(4.8, (rest, q, z), (rest + 20 * k, q, z))
    return s


def finger():
    """Slopes down from the rear wall at 45 degrees, for the printer, to a pad for each cable."""
    (low, high), (front, deep, tall), wall = BED, FINGER, OUT[0][0] + .1
    s = None
    for y, x in CABLES:
        face, half = x + CABLE[1] / 2, CABLE[0] / 2 + .4
        pad = prism("side", [(face, low), (face, high), (wall, high + wall - face), (wall, LOW), (front, low)], y - half, y + half)
        # rounded where the cable leaves it, above most of all: there its loop begins
        pad = fillet([e for e in pad.edges() if abs(e.center().X - face) < .01 and abs(e.center().Z - high) < .01], 1.5)
        pad = fillet([e for e in pad.edges() if abs(e.center().X - face) < .01 and abs(e.center().Z - low) < .01], .6)
        s = pad if s is None else s + pad
    first, last = CABLES[0], CABLES[1]
    web = -42.7
    s += prism("side", [(web, low), (web, high + wall - web - 3.4), (wall, high + wall - web), (wall, LOW), (front, low)], first[0], last[0])
    return s - box(web - deep, web, 0, 99, low + .8, low + .8 + tall)


def right_hip_upper():
    return mirror(left_hip_upper(), about=Plane.XZ)


if __name__ == "__main__":
    save("left_hip_upper", left_hip_upper())
