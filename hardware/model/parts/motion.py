"""Servos, their horns and cables, the servo board and the motion sensor.

Millimeters. Every number comes from the maker's drawing unless the comment says it was read off the
picture (about 0.1 off) or estimated.
"""

from functools import cache
from math import cos, pi, sin

from build123d import Box, Circle, Cylinder, Location, Plane, Polygon, Pos, Rot, extrude, fillet

from core import Body, Hole, Part, Port, Room, Shape

ALU, BRASS, STEEL, NYLON, GOLD = "#c9ccd1", "#c9a34e", "#8d9197", "#efe9d9", "#d9b65c"
CASE, CASE_MIDDLE = "#28292c", "#303135"


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def rod(x, y, d, z0, z1):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)


def slab(sketch, z0, z1, taper=0):
    """A flat outline made z0 to z1 thick. Taper in degrees leans its sides inward as z goes up."""
    return Pos(0, 0, z0) * extrude(sketch, z1 - z0, taper=taper)


def flipped(solid):
    """Upside down about the x axis: what was at z is at -z."""
    return Rot(180, 0, 0) * solid


def join(solids):
    first, *rest = solids
    return first + rest if rest else first


# ------------------------------------------------------------------ the 2.5 mm servo plug and socket
# Molex 5264-N plug (50-37-5033) and 5267-NA socket (22-03-5035): the pins are 2.5 apart.
# Origin on the middle pin at the socket's mouth, z out of the socket, x along the row of pins.

MOLEX = "https://www.molex.com/en-us/products/part-detail/50375033"
SOCKET_TALL, SOCKET_DEEP = 5.9, 4.0
PLUG_OUT = 5.0  # a plug is 9.0 long, so this much stays outside the socket
SERVO_PINS = ("GND", "12 V", "data")


def servo_socket():
    """The socket's white housing and its three pins."""
    shell = box(-4.95, 4.95, -3.07, 1.83, -SOCKET_TALL, 0)
    inside = Polygon((-4.25, -2.38), (4.25, -2.38), (4.25, .6), (3.65, 1.25), (-3.65, 1.25), (-4.25, .6), align=None)
    shell -= slab(inside, -SOCKET_DEEP, 0)
    for s in (-1, 1):
        shell -= box(*sorted((s * 4, s * 5)), -1.6, -.7, -SOCKET_DEEP, 0)  # the slots the plug's side bumps catch in
    pins = join([rod(x, 0, .7, -SOCKET_DEEP - 1, -.5) for x in (-2.5, 0, 2.5)])
    return shell, pins


def servo_plug():
    """The plug, pushed all the way in."""
    top = PLUG_OUT
    nose = Polygon((-4.15, -2.3), (4.15, -2.3), (4.15, .5), (3.65, 1.0), (-3.65, 1.0), (-4.15, .5), align=None)
    plug = slab(nose, -SOCKET_DEEP, .2) + box(-4.15, 4.15, -2.3, 1.6, .2, top - 1)
    plug += box(-4.95, 4.95, -3.1, 1.6, top - 1.8, top - 1)  # the rim you pull on
    for s in (-1, 1):
        plug += box(*sorted((s * 3.3, s * 4.95)), -1.5, .6, top - 1, top)
    for x in (-2.5, 0, 2.5):
        plug -= box(x - .45, x + .45, -2.5, -1.4, -2.6, -.85)  # the windows where the contacts latch
        plug -= rod(x, 0, .9, -SOCKET_DEEP, -.5)
        plug -= rod(x, 0, 1.75, top - 3, top)
    return plug


# ------------------------------------------------------------------ Feetech STS3215-C018
# Origin on the shaft's axis, halfway between the two mounting faces. z out of the side with the toothed
# shaft (the drive side), x from the shaft along the case. The back has the free shaft and the sockets.

FEETECH = "https://www.feetechrc.com/525603.html"
NEAR, FAR, SIDE = -10.11, 35.12, 12.365  # the case is 45.23 x 24.73
END, FACE = 14.5, 16.0  # 29 thick at the shaft, 32 between the mounting faces
LABEL_TOP, COVER_TOP = 17.1, 17.85  # the raised areas, 35 in all. The split between them is read off the picture
SHAFT_TOP, AXLE_END = 17.9, 18.6  # 36.5 in all: the shaft stands out 3.4, the free shaft 4.1
FRONT_HOLES = [(x, y) for x in (8.30, 29.00) for y in (10.25, -10.25)]
BACK_HOLES = [(x, y) for x in (8.30, 32.75) for y in (10.25, -10.25)]
FRONT_DEEP, BACK_DEEP = 4.1, 5.0  # not on the maker's drawing: see FRAME.md. Measure on a real servo
SOCKETS = [(13.3, -4.95), (13.3, 4.95)]  # middle pin of each

# Horns: 19.95 across, four M3 threads on a 14 circle, 9 wide hub
HORN, HUB, HORN_CIRCLE = 19.95, 9.0, 14.0
DRIVE_HORN_FACE = 18.8  # outer face, if the shaft's end sits on the bottom of the horn's 3.6 deep socket
FREE_HORN_FACE = 17.7  # outer face, if the hub rests on the case. It can slide out 0.9, to the end of the shaft
HORN_HOLES = [(7, 0), (0, 7), (-7, 0), (0, -7)]

IN_THE_BOX = "9 screws M3 x 6, 8 self-tapping screws 2 x 6, 1 self-tapping screw 3 x 5 with a wide head, 2 horns, a 15 cm cable"


def case_outline():
    c = 2.67  # corners by the shaft
    points = (NEAR + c, -SIDE), (FAR, -SIDE), (FAR, SIDE), (NEAR + c, SIDE), (NEAR, SIDE - c), (NEAR, c - SIDE)
    outline = Polygon(*points, align=None)
    return fillet(outline.vertices(), 2.1)


def spline(outside, root, teeth=25):
    """A toothed shaft's outline. 25 teeth and 5.9 outside are the maker's; the teeth's depth is estimated."""
    points = []
    for i in range(teeth):
        for part, r in ((.0, root), (.22, root), (.42, outside), (.8, outside)):
            a = 2 * pi * (i + part) / teeth
            points.append((r / 2 * cos(a), r / 2 * sin(a)))
    return Polygon(*points, align=None)


def cross_screw(x, y, d, z0, z1):
    """The head of a small cross-slot screw, seen from +z."""
    head = rod(x, y, d, z0, z1)
    for w, h in ((.34 * d, .06 * d), (.06 * d, .34 * d)):
        head -= box(x - w, x + w, y - h, y + h, z1 - .5, z1)
    return head


def digits(text, tall, thick):
    """Numbers drawn as on a pocket calculator, so they look the same on every computer."""
    lit = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "5": "afgcd", "8": "abcdefg"}
    w, h, t = tall * .5, tall / 2, tall * .13
    bar = {"a": (0, w, 2 * h - t, 2 * h), "d": (0, w, 0, t), "g": (0, w, h - t / 2, h + t / 2),
           "b": (w - t, w, h, 2 * h), "c": (w - t, w, 0, h), "f": (0, t, h, 2 * h), "e": (0, t, 0, h)}
    pieces = [box(x0 + i * tall * .75, x1 + i * tall * .75, y0, y1, 0, thick)
              for i, c in enumerate(text) for x0, x1, y0, y1 in (bar[k] for k in lit[c])]
    return Pos(-(len(text) * .75 - .25) * tall / 2, -tall / 2, 0) * join(pieces)


def servo_label(number, x, z):
    """The place for the black sticker with the servo's number, and the sticker itself, with its top at z."""
    place = box(x - 7.95, x + 7.95, -5.5, 5.5, z - .15, z + 1)
    sticker = box(x - 7.95, x + 7.95, -5.5, 5.5, z - .15, z - .05)
    ink = Location((x - 1.5, 0, z - .05), (0, 0, 90)) * digits(number, 3.4, .05)
    stripes = box(x + 2.2, x + 2.8, -4.4, 4.4, z - .05, z) + box(x + 4, x + 5.6, -4.4, 1.5, z - .05, z)
    return place, [Body("label", sticker, "#0e0f10"), Body("label, number", ink, "#ffe100"), Body("label, stripes", stripes, "#d8352b")]


@cache
def sts3215_bodies():
    outline = case_outline()

    # Drive side
    front = slab(outline, 8.4, END)
    step = outline & (Polygon((5.4, -20), (40, -20), (40, 20), (5.4, 20), align=None) - Circle(10.7))
    front += slab(step, END, FACE, 26.5)
    raised = Pos(21.6, 0) * Polygon((-15, -6.9), (12.3, -6.9), (12.3, 6.9), (-15, 6.9), align=None) - Circle(11.45)
    front += slab(raised, FACE - .2, LABEL_TOP, 10)
    front -= rod(0, 0, 10.5, END - .6, END)  # depth estimated
    label_place, label = servo_label("3215", 22.4, LABEL_TOP)
    front -= label_place
    for y in (-1, 1):
        front -= box(30.6, 40, *sorted((y * 8, y * 20)), END, 20)  # room for the case screws
        front -= rod(-7.1, y * 9.4, 4.0, END - 1.2, END)
    front -= join([rod(x, y, 1.6, FACE - FRONT_DEEP, FACE) for x, y in FRONT_HOLES])
    screws = join([cross_screw(-7.1, y, 3.6, END - 1.2, END - .1) for y in (-9.4, 9.4)] +
                  [cross_screw(32.6, y, 3.7, END, END + 1.2) for y in (-10, 10)])

    # Back, drawn upside down: z is the height above the middle of the servo
    back = slab(outline, 4.4, END)
    shoulder = Polygon((5.4, -20), (40, -20), (40, 20), (5.4, 20), (5.4, 9.5), (9.2, 6.6), (11.5, 6.6), (11.5, -6.6), (9.2, -6.6), (5.4, -9.5), align=None)
    back += slab(outline & shoulder, END, FACE, 26.5)
    cover = Plane.XZ * Polygon((17.4, FACE - .2), (17.4, FACE), (19.66, COVER_TOP), (29.35, COVER_TOP), (29.65, FACE), (29.65, FACE - .2), align=None)
    back += extrude(cover, 8.95, both=True)
    back -= box(21.4, 27.5, -5.96, 5.96, COVER_TOP - .3, 20)  # depth estimated
    back += rod(0, 0, 10.0, END, END + .1)
    back -= box(10.95, 17.28, -10.5, 10.5, 8, 17)  # the well the sockets sit in
    back -= join([rod(x, y, 1.6, FACE - BACK_DEEP, FACE) for x, y in BACK_HOLES])
    back -= box(NEAR - 1, -5.4, -.95, .95, 11.8, 15)
    light = box(NEAR + .05, -5.4, -.95, .95, 11.8, END - .05)
    axle = rod(0, 0, 6.0, END - 1, AXLE_END) - rod(0, 0, 2.6, AXLE_END - 6, AXLE_END)  # depth of the hole estimated
    axle -= rod(0, 0, 10, 0, END + .1) - rod(0, 0, 6.0, 0, END + .1)

    shaft = slab(spline(5.9, 5.3), END - .6, SHAFT_TOP) - rod(0, 0, 2.5, SHAFT_TOP - 6, SHAFT_TOP)  # depth of the hole estimated
    shells, pins = [], []
    for x, y in SOCKETS:
        place = Location((x, y, -FACE), (180, 0, 0)) * Rot(0, 0, 90)
        shell, pin = servo_socket()
        shells.append(place * shell); pins.append(place * pin)
    return [
        Body("case, drive side", front, CASE),
        Body("case, middle", slab(outline, -4.4, 8.4), CASE_MIDDLE),
        Body("case, back", flipped(back), CASE),
        Body("case screws", screws, "#18191b", "metal"),
        Body("output shaft, 25 teeth", shaft, BRASS, "metal"),
        Body("free shaft", flipped(axle), "#1b1c1e"),
        Body("sockets", join(shells), NYLON),
        Body("socket pins", join(pins), STEEL, "metal"),
        Body("light", flipped(light), "#d2382f", "glass"),
        *label,
    ]


def servo_ports():
    return tuple(Port(name, (x, y, -FACE), (0, 0, -1), "Molex 5264 3-pin", SERVO_PINS) for name, (x, y) in zip(("a", "b"), SOCKETS))


def servo_rooms():
    """A plug goes straight in and out, and its wires bend over behind it."""
    reach = PLUG_OUT + SOCKET_DEEP + 2
    return [Room(f"plug {name}", box(x - 1.7, x + 3.2, y - 5, y + 5, -FACE - reach, -FACE)) for name, (x, y) in zip(("a", "b"), SOCKETS)]


STS3215 = Part(
    id="sts3215", name="Servo", kind="bought", layer="servo", purpose="Turns one joint and reports its angle, load and temperature.",
    bodies=sts3215_bodies, grams=55, maker="Feetech STS3215-C018, 12 V, 30 kg cm", price=14.43, link=FEETECH, material="plastic case, steel gears",
    shape=Shape("maker drawing", "https://akizukidenshi.com/goodsaffix/STS3215-C018.pdf", .1,
                "Outside, screw places, shafts and sockets are from Feetech's drawing. Hole depths, tooth shape and how deep the "
                "sockets sit are estimated. Newer ones have a round light in place of the slot."),
    ports=servo_ports(),
    holes=tuple(Hole((x, y, FACE), (0, 0, 1), 1.6, f"2 mm self-tapping screw, at most {FRONT_DEEP} deep") for x, y in FRONT_HOLES)
    + tuple(Hole((x, y, -FACE), (0, 0, -1), 1.6, f"2 mm self-tapping screw, at most {BACK_DEEP} deep") for x, y in BACK_HOLES)
    + (Hole((0, 0, SHAFT_TOP), (0, 0, 1), 2.5, "M3 thread, for M3 x 6"), Hole((0, 0, -AXLE_END), (0, 0, -1), 2.6, "3 x 5 self-tapping screw with a wide head")),
    rooms=servo_rooms,
)


# Horns use the servo's own origin: give a horn the same `at` and `turn` as its servo.

def horn_blank(thick, hub):
    """Flange with its outer face at z = 0 and the hub pointing to -z."""
    disc = rod(0, 0, HORN, -thick, 0)
    disc = disc.chamfer(.3, None, disc.edges())
    disc += rod(0, 0, HUB, -hub, -thick)
    return disc - [rod(x, y, 2.5, -thick - .5, 0) for x, y in HORN_HOLES]


@cache
def drive_horn_bodies():
    horn = horn_blank(2.5, 4.5)
    horn -= slab(spline(5.96, 5.36), -4.5, -1.2) + rod(0, 0, 6.2, -1.2, -.9)  # the teeth with .03 of play all round
    horn -= rod(0, 0, 3.2, -4, 0)
    return [Body("horn", Pos(0, 0, DRIVE_HORN_FACE) * horn, ALU, "metal")]


@cache
def free_horn_bodies():
    horn = horn_blank(2.1, 3.1) - rod(0, 0, 6.05, -4, 0)
    return [Body("horn", flipped(Pos(0, 0, FREE_HORN_FACE) * horn), ALU, "metal")]


HORN_DRAWING = "https://akizukidenshi.com/goodsaffix/STS3215-C018.pdf"
DRIVE_HORN = Part(
    id="drive_horn", name="Servo's driving horn", kind="bought", layer="servo", purpose="Grips the servo's toothed shaft and turns the next part.",
    bodies=drive_horn_bodies, grams=2.0, maker="Feetech, comes with the STS3215", material="aluminum 6061", link=FEETECH,
    shape=Shape("maker drawing", HORN_DRAWING, .03, "The horn itself is exact. How far it sits from the servo is worked out, not measured: outer face 18.8 from the middle, 0.3 either way."),
    holes=tuple(Hole((x, y, DRIVE_HORN_FACE), (0, 0, 1), 2.5, "M3 thread, 2.5 deep") for x, y in HORN_HOLES) + (Hole((0, 0, DRIVE_HORN_FACE), (0, 0, 1), 3.2, "M3 clearance, into the shaft"),),
)
FREE_HORN = Part(
    id="free_horn", name="Servo's free horn", kind="bought", layer="servo", purpose="Turns freely on the servo's back and holds the other side of the joint.",
    bodies=free_horn_bodies, grams=1.5, maker="Feetech, comes with the STS3215", material="aluminum 6061", link=FEETECH,
    shape=Shape("maker drawing", HORN_DRAWING, .03, "The horn itself is exact. It is drawn resting on the case, outer face 17.7 from the middle, and can slide out by 0.9."),
    holes=tuple(Hole((x, y, -FREE_HORN_FACE), (0, 0, -1), 2.5, "M3 thread, 2.1 deep: a longer screw hits the servo") for x, y in HORN_HOLES),
)

PARTS = [STS3215, DRIVE_HORN, FREE_HORN]
