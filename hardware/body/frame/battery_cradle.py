"""battery_cradle and battery_bar: hold the battery, the charging jack and the power switch.

The battery slides in from behind. battery_bar goes across behind it from the robot's left and one screw holds it.
The bar is a fork: its two prongs pass above and below the battery's wires, so it can't pinch them.
In a fall on the tail the battery pushes on it with 260 N. As a beam from wall to wall it holds about that much in ASA and twice as much
in carbon nylon, so it is printed in that.
The feet stand on the side walls, so the battery's weight runs straight up them into trunk_top_back.
The cradle prints standing on its back plate, the bar lying on the side that faces the battery.
"""
from trunk_shapes import *
from trunk_top_back import CRADLE

UP, UP_BAR = (1, 0, 0), (-1, 0, 0)
FOAM, WALL = 1.5, 2.4                         # foam all round the battery, and the walls round that
X0, X1, SIDE, Z0, Z1 = -129.5, -53.2, 30.5, 8.5, 32.5     # room for a battery of 72 x 58 x 21 with its foam, 1 mm more in front
BACK, PLATE = -145.1, 3.0                      # back plate
DECK = 47.77                                   # top of the feet: the underside of trunk_top_back
ROUND = 4.0                                    # the bar's two outer edges at the back are round, so its slot has no corners where a crack could start
BAR = -136.6                                   # back of the bar. It is 7 deep, because the battery pushes on it in a fall
PRONGS = (13, 17.5), (23.5, 29.5)              # z of the two prongs. The wires leave the battery at 20.5
EAR = -141.3, 37.3                             # the bar's screw, M3 x 8
JACK = -30, 46                                 # y, z of the charging jack
JACK_HOLE, JACK_PLATE = 8.6, 2.4               # from its maker's drawing
SWITCH = Plane((-134.92, -.65, 88.25), x_dir=(1, 0, 1), z_dir=(0, 1, 0))    # middle of the edge the slider sticks out of; y points into the body
GROOVE = 21.0, 23.4, 2.0                       # for the switch board: wide, deep, thick


def on_switch(a, b):
    """Side view point (x, z), from the switch board's own x and y."""
    return SWITCH.origin.X + (a + b) * .5 ** .5, SWITCH.origin.Z + (a - b) * .5 ** .5


def corners(x0, x1, z0, z1, cut):
    """A rectangle with its corners cut at 45 degrees, so it prints standing up."""
    return [(x0 + cut, z0), (x1 - cut, z0), (x1, z0 + cut), (x1, z1 - cut), (x1 - cut, z1), (x0 + cut, z1), (x0, z1 - cut), (x0, z0 + cut)]


def slot(room):
    """The bar from the side, with some room round it."""
    x, low, high, front, r = BAR + ROUND, PRONGS[0][0] + ROUND, PRONGS[1][1] - ROUND, X0 + room, ROUND + room
    turn = [math.radians(a) for a in range(0, 91, 15)]
    return [(front, low - r), (front, high + r)] + [(x - r * math.sin(a), high + r * math.cos(a)) for a in turn] + [(x - r * math.cos(a), low - r * math.sin(a)) for a in turn]


def cradle():
    out = SIDE + WALL
    s = box(BACK, X1 + WALL, -out, out, Z0 - WALL, Z1 + WALL)                                                    # tube round the battery
    jy, jz = JACK
    s += prism("front", [(-41, Z1 - 6), (9, Z1 - 6), (9, 71), (5, 75), (-5, 75), (-9, 71), (-9, jz + 7), (-13, jz + 11), (-36, jz + 11), (-41, jz + 6)], BACK, BACK + PLATE)
    # fin and two rails for the switch board. Tie the wires to the fin through its window
    s += prism("side", [(BACK, Z1), (BACK, 75), on_switch(-14, 1.5), on_switch(12.8, 1.5), on_switch(12.8, 25.5), on_switch(-8.7, 25.5), (-116, 58.8), (-116, Z1)], -6.1, -3.7) - prism("side", corners(-137.5, -122.5, 42, 58, 5), -9, 0)
    s += SWITCH * box(8.7, 12.8, 1.5, 25.5, -3.2, 2.55) + SWITCH * box(-12.8, -8.7, 1.5, 25.5, -3.2, 2.55)
    s += prism("top", [(BACK, SIDE), (BACK, SIDE + 8.5), (BACK + 2.7, SIDE + 11.2), (BAR - .7, SIDE + 11.2), (BAR - .7, SIDE)], Z0 - WALL, PRONGS[0][0] - .05)     # the bar's screw
    # behind the bar's slot the side walls are taller: in a fall on the tail the battery pushes the bar back, and pulls hard on what is above the slot
    # the jack leaves less room on the right, but the left side carries more, for the bar's screw is there
    for tall, y in ((44, SIDE), (39, -out)):
        s += prism("side", [(BACK, Z1), (BACK, tall), (-129, tall), (tall - 164, 35), (tall - 164, Z1)], y, y + WALL)
    # feet: the side walls go on up, with a block round each insert
    web = prism("side", [(-126, Z1), (-126 + DECK - Z1, DECK), (-66, DECK), (-66, Z1)], SIDE, out)
    for x in {x for x, _ in CRADLE}:
        web += prism("top", [(x - 10.2, SIDE + .1), (x - 4.7, 25), (x + 4.7, 25), (x + 4.7, 34), (x - 5.8, 34), (x - 7, out - .1)], DECK - 10, DECK)
    s += both(web)

    # the battery's room narrows by 2.2 at its front end, so the front wall is a short bridge. The bar goes behind the battery
    s -= prism("side", [(BACK - 1, Z0), (X1 - 2.2, Z0), (X1, Z0 + 2.2), (X1, Z1 - 2.2), (X1 - 2.2, Z1), (BACK - 1, Z1)], -SIDE, SIDE)       # the battery
    # behind the battery the side walls are thicker inside: the battery just passes, without its foam
    s += both(box(BACK, X0 - .1, SIDE - .9, SIDE + .1, Z0 - .1, Z1 + .1))
    s -= prism("side", slot(.25), -50, 50)                                                                         # the bar
    s -= box(BACK - 1, BAR - .3, 10, 27, Z1 - 1, Z1 + WALL + 1)                                                   # wires up to the switch
    s -= rod(JACK_HOLE, (BACK - 1, jy, jz), (BACK + 4, jy, jz)) + rod(16, (BACK + JACK_PLATE, jy, jz), (BACK + 4, jy, jz))
    wide, deep, thick = GROOVE
    middle = -.785                                                                                                # of the board's thickness
    s -= SWITCH * box(-wide / 2, wide / 2, 0, deep, middle - thick / 2, middle + thick / 2)
    s -= SWITCH * box(-9.6, 9.6, 17, 26, -8.1, 0) + SWITCH * box(-wide / 2, wide / 2, 18.5, deep, -8.1, 3)            # solder and wires on both sides
    for x in (-122, -89):                                                                                          # lighter, and lets heat out
        s -= prism("side", corners(x, x + 25, 13, 28, 5), -50, 50)
        s -= both(prism("top", corners(x, x + 25, 4, 22, 7), Z0 - WALL - 1, Z1 + WALL + 1))
    for x, y in CRADLE:
        s -= lying(4.2, (x, y, DECK - 11), (x, y, DECK + 1), UP)
    return s - lying(4.2, (*EAR, 0), (*EAR, 20), UP)


def bar():
    (a, b), (c, d) = PRONGS
    out, ear = SIDE + WALL, SIDE + 11.2
    s = prism("front", [(-out, a + 1), (-out + 1, a), (out + 1, a), (out + 1, d), (-out + 1, d), (-out, d - 1), (-out, c + 1.5), (-out + 1.5, c), (13, c), (16, c - 3), (13, b), (-out + 1.5, b), (-out, b - 1.5)], BAR, X0)
    s &= prism("side", slot(0), -50, 50)
    s += prism("top", [(BAR, out + .3), (X0, out + .3), (X0, ear - 4), (X0 - 4, ear), (BAR, ear)], a, d)            # grip
    return s + prism("top", [(BACK, out + .4), (BACK, SIDE + 8.5), (BACK + 2.7, ear), (BAR + 1, ear), (BAR + 1, out + .4)], a, a + 3.4) - lying(3.4, (*EAR, 0), (*EAR, 40), UP_BAR)


if __name__ == "__main__":
    save("battery_cradle", cradle())
    save("battery_bar", bar())
