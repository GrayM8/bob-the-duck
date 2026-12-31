"""The power button: a small black key in the tail's 45 degree face, with a slit of light above it.

Nothing of it hangs on the tail cover but a bead of clear plastic in the slit. Key, switch and light sit in a housing on the battery cradle,
so the tail comes off over them, straight along `OUT`, and needs no plug.

The switch is an E-Switch TL2230EE, which stays in when pressed: 1.0 mm lower when on, 1.8 mm at most. So the key stands 1 mm out when the
robot is off and is flush when it is on, as drawn here: no flat floor can press it.
The key goes into the housing from behind. Its rim is wider than the hole in front, so it can't fall out. Pressed hard, the rim lands on
the switch's case, not on the works inside. The board comes in after it, and the seat on the cradle closes the housing.

    uv run ../frame/power_button.py     in hardware/model: draws key, housing and bead into _out/ here
The housing prints standing on its open back, the key on its face, the bead on its wide side, all without supports.
"""
import math
from trunk_shapes import *

r2 = .5 ** .5
FACE = -143.0, 0.0, 83.09                      # middle of the tail's 45 degree face, outside
OUT = Vector(-r2, 0, r2)                       # straight out of it. The tail comes off this way
UP_FACE = Vector(r2, 0, r2)
KEY, CORNER, KEY_UP = (11.0, 7.0), 1.8, -1.6   # the key's face, its cut corners, and how far its middle sits above the face's middle
SLIT, SLIT_UP = (6.0, 1.0), 5.0                # the slit of light
ROOM_TAIL, ROOM = .5, .2                       # air round the key in the tail, and in its guide, on each side. It touches the guide first
FRONT, GUIDE = -4.6, -7.4                      # d of the housing's front, 2.2 behind the tail's wall, so that the wall can bend in a fall, and of the guide's inner end. d: mm out from the face
RIM, RIM_WIDE, RIM_TOP = 1.4, 1.2, .35         # the key's rim: how thick, how much wider at the sides and below, and above, where the light is near
PLUNGER = 11.5                                 # top of the switch's plunger over its board when on. 12.5 when off
CASE = 7.0                                     # top of the switch's case over its board
BOARD = -18.0                                  # d of the board's front
BOARD_SIZE, BOARD_UP = (14.0, 17.0, 1.6), 1.0  # a piece of perforated board, 5 x 6 holes
LED_UP = 6.7                                   # 3 mm LED, right on the board: its middle
PLUG_ROOM = -133.0, 5.4, 81.0                  # in front of this x, above this z and further out than this y is room for the power board's plugs
WIDE, WALL = 17.6, 1.7                         # the housing, and its walls round the board
SEAT = 3.5                                     # thickness of the sloped seat on the cradle
EARS, EAR = 12.7, 5.6                          # the two screws are this far left and right, and the housing's ears this thick
SCREW_UP = 1.0


def at(d, up=0.0, right=0.0):
    """A plane d mm out from the face. x to the right, seen from behind the robot, y up the slope."""
    return Plane(Vector(*FACE) + OUT * d + UP_FACE * up + Vector(0, -right, 0), x_dir=(0, -1, 0), z_dir=OUT)


def cut_corners(wide, high, c, low=None):
    """An outline with cut corners round the middle. low: how far down it goes, if not as far as up."""
    a, b, l = wide / 2, high / 2, high / 2 if low is None else low
    return [(-a + c, -l), (a - c, -l), (a, -l + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -l + c)]


def face(d, points, up=0.0):
    return at(d, up) * make_face(Polyline(*points, close=True))


def block(d0, d1, points, up=0.0):
    return extrude(face(min(d0, d1), points, up), abs(d1 - d0), dir=OUT)


def post(d0, d1, r, up=0.0, right=0.0):
    return extrude(at(min(d0, d1), up, right) * Circle(r), abs(d1 - d0), dir=OUT)


def keyed(room, d0, d1):
    """The key's outline with some room round it."""
    return block(d0, d1, cut_corners(KEY[0] + 2 * room, KEY[1] + 2 * room, CORNER + room * .6), KEY_UP)


def rim(room, d0, d1):
    a, b = KEY[0] / 2 + RIM_WIDE + room, KEY[1] / 2
    return block(d0, d1, [(-a + 2.2, -b - RIM_WIDE - room), (a - 2.2, -b - RIM_WIDE - room), (a, -b - RIM_WIDE - room + 2.2), (a, b + RIM_TOP + room - 1.2), (a - 1.2, b + RIM_TOP + room),
                          (-a + 1.2, b + RIM_TOP + room), (-a, b + RIM_TOP + room - 1.2), (-a, -b - RIM_WIDE - room + 2.2)], KEY_UP)


def key():
    """Pushed onto the switch's plunger, whose head is 3 x 2 with a groove under it. Drawn switched on."""
    floor, back = BOARD + PLUNGER, BOARD + CASE + 1.0
    a, b = KEY
    front = keyed(0, back, -.6) + loft([face(-.6, cut_corners(a, b, CORNER), KEY_UP), face(0, cut_corners(a - 1.2, b - 1.2, CORNER - .25), KEY_UP)])
    whole = front + rim(0, back, back + RIM)
    hold = block(floor - 1.0, floor + .1, cut_corners(3.2, 2.2, .2), KEY_UP) + block(floor - 1.9, floor - 1.0, cut_corners(2.9, 1.9, .2), KEY_UP) + block(floor - 2.8, floor - 1.9, cut_corners(3.2, 2.2, .2), KEY_UP)
    return whole - hold - block(back - .1, floor - 2.8, cut_corners(4.8, 4.8, .4), KEY_UP)


def housing():
    a, b, _ = BOARD_SIZE
    low, high = BOARD_UP - b / 2 - .15 - WALL, BOARD_UP + b / 2 + .15 + WALL
    end = BOARD - BOARD_SIZE[2]
    side = [(low, end), (high, end), (high, -12), (SLIT_UP + 3.6, FRONT), (KEY_UP - KEY[1] / 2 - 1.9, FRONT), (low, FRONT - 5.0)]   # (up, d). The corner behind the catch is cut off, so the tail passes it
    s = extrude(Plane(Vector(*FACE) + Vector(0, WIDE / 2, 0), x_dir=UP_FACE, z_dir=Vector(0, -1, 0)) * make_face(Polyline(*[(u, d if UP_FACE.cross(Vector(0, -1, 0)).dot(OUT) < 0 else -d) for u, d in side], close=True)), WIDE, dir=(0, -1, 0))
    s += block(end, end + EAR, cut_corners(2 * EARS + 7.6, 9.0, 2.4), SCREW_UP)
    s -= keyed(ROOM, GUIDE - .1, 1) + loft([face(FRONT - .6, cut_corners(KEY[0] + 2 * ROOM, KEY[1] + 2 * ROOM, CORNER + .12), KEY_UP), face(FRONT + .01, cut_corners(KEY[0] + 2 * ROOM + 1.2, KEY[1] + 2 * ROOM + 1.2, CORNER + .4), KEY_UP)])
    s -= rim(.25, end - 1, GUIDE)
    s -= block(end - 1, BOARD, cut_corners(a + .3, b + .3, .3), BOARD_UP)
    # the light's own shaft, 2 mm of black plastic away from the key's
    tip, bend, eight = BOARD + 5.4, -6.2, lambda wide, high: cut_corners(wide, high, min(wide, high) * .29)
    s -= block(end - 1, tip, eight(4.7, 4.7), LED_UP)
    s -= loft([face(tip - .01, eight(4.7, 4.7), LED_UP), face(bend, eight(5.0, 2.8), SLIT_UP + .5)], ruled=True)
    s -= loft([face(bend - .01, eight(5.0, 2.8), SLIT_UP + .5), face(FRONT + .01, cut_corners(6.6, 1.8, .5), SLIT_UP)], ruled=True)
    x, y, z = PLUG_ROOM
    s -= both(box(x, -100, y, 30, z, 100))
    for right in (EARS, -EARS):
        s -= post(end - 1, end + EAR + 1, 1.7, SCREW_UP, right) + post(end + EAR - .01, end + 40, 3.4, SCREW_UP, right)
    return s


def light_bar():
    """The clear bead in the tail's slit. Its rim sits in a pocket inside the wall, so it can only go inward."""
    a, b = SLIT
    return block(-1.05, -.15, cut_corners(a - .1, b - .1, .26), SLIT_UP) + block(-2.2, -1.05, cut_corners(8.6, 3.0, .6), SLIT_UP)


def opening():
    """What the tail cover loses: the key's hole with a bevel for the fingertip, the slit, and a pocket behind it."""
    a, b = KEY[0] + 2 * ROOM_TAIL, KEY[1] + 2 * ROOM_TAIL
    s = keyed(ROOM_TAIL, -9, 2) + loft([face(-.9, cut_corners(a, b, CORNER + .15), KEY_UP), face(.02, cut_corners(a + 1.54, b + 1.54, CORNER + .5), KEY_UP)])
    s += block(-6, -3, cut_corners(2 * (WIDE / 2 + .8), 1.0, .2), -7.75)   # inside, where the tail slides over the housing
    return s + block(-9, 2, cut_corners(*SLIT, .28), SLIT_UP) + block(-9, -1.0, cut_corners(9.0, 3.4, .7), SLIT_UP)


def seat(back):
    """What the cradle gains. It grows from its back plate, whose inside is at x = back, at 45 degrees, so it prints without supports."""
    front = BOARD - BOARD_SIZE[2]
    rear = front - SEAT
    low = (back - .5 - FACE[0] + r2 * front) / r2       # where the plate meets the back plate
    high = BOARD_UP + BOARD_SIZE[1] / 2 + WALL
    a, e = 9.0, EARS + 4.2
    plate = [(-a, low - 6), (a, low - 6), (a, SCREW_UP - 6 - (e - a)), (e, SCREW_UP - 6), (e, SCREW_UP + 4.8), (e - 4, high), (-e + 4, high), (-e, SCREW_UP + 4.8), (-e, SCREW_UP - 6), (-a, SCREW_UP - 6 - (e - a))]
    s = block(rear, front, plate) & box(back - 1, -121, -50, 50, 0, 200)   # the battery's wires go down in front of it
    for right in (EARS, -EARS):
        s += post(front - 8.7, front, 4.2, SCREW_UP, right)
    return s


def seat_cuts():
    """The way for the pins and wires behind the board, and the holes for the two brass inserts."""
    front = BOARD - BOARD_SIZE[2]
    s = block(front - 30, front + 1, cut_corners(10.6, 13.6, 1.5), BOARD_UP)
    for right in (EARS, -EARS):
        middle = at(front, SCREW_UP, right).origin
        s += lying(4.2, tuple(middle + OUT), tuple(middle - OUT * 6.9), (1, 0, 0))
    return s


def switch():
    """What is bought and soldered, in one piece: board, switch and light."""
    a, b, thick = BOARD_SIZE
    works = block(BOARD, BOARD + CASE, cut_corners(7, 7, .3), KEY_UP) + block(BOARD + CASE, BOARD + PLUNGER - 3, cut_corners(4, 4, .2), KEY_UP) + block(BOARD + CASE, BOARD + PLUNGER, cut_corners(3, 2, .2), KEY_UP)
    return block(BOARD - thick, BOARD, cut_corners(a, b, .2), BOARD_UP) + works + post(BOARD, BOARD + 1, 1.9, LED_UP) + post(BOARD, BOARD + 5, 1.5, LED_UP)


if __name__ == "__main__":
    for name, draw in (("button_key", key), ("button_housing", housing), ("light_bar", light_bar)):
        save(name, draw())
