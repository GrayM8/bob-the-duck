"""Servos, their horns and cables, the servo board and the motion sensor.

Millimeters. Every number comes from the maker's drawing unless the comment says it was read off the
picture (about 0.1 off) or estimated.
"""

from functools import cache
from math import cos, pi, sin

from build123d import Box, Circle, Cylinder, Extrinsic, Location, Plane, Polygon, Pos, Rot, extrude, fillet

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
PLUG_PINS = ("data", "12 V", "GND")  # along +x, looking into the socket with its cut corners up


# How to turn a plug so it goes into a port, in the frame of the part with the port (a turn as in core.py)
PLUG_TURN = {"servo": (180, 0, -90), "servo_adapter": (0, 0, 0)}


def servo_socket(legs=1.0):
    """The socket's white housing and its three pins, which come out `legs` below it."""
    shell = box(-4.95, 4.95, -3.07, 1.83, -SOCKET_TALL, 0)
    inside = Polygon((-4.25, -2.38), (4.25, -2.38), (4.25, .6), (3.65, 1.25), (-3.65, 1.25), (-4.25, .6), align=None)
    shell -= slab(inside, -SOCKET_DEEP, 0)
    for s in (-1, 1):
        shell -= box(*sorted((s * 4, s * 5)), -1.6, -.7, -SOCKET_DEEP, 0)  # the slots the plug's side bumps catch in
    pins = join([rod(x, 0, .7, -SOCKET_TALL - legs, -.5) for x in (-2.5, 0, 2.5)])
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


def servo_label(number, x, z, metal):
    """What to cut from the case for the servo's label, and the label: a black sticker, or engraved on a metal case."""
    if metal:
        frame = box(x - 8, x + 8, -5.6, 5.6, z - .05, z) - box(x - 7.6, x + 7.6, -5.2, 5.2, z - 1, z + 1)
        ink = join([frame, Location((x, 0, z - .05), (0, 0, 90)) * digits(number, 3.4, .05)])
        return ink, [Body("label", ink, "#cfd2d6")]
    place = box(x - 7.95, x + 7.95, -5.5, 5.5, z - .15, z + 1)
    sticker = box(x - 7.95, x + 7.95, -5.5, 5.5, z - .15, z - .05)
    ink = Location((x - 1.5, 0, z - .05), (0, 0, 90)) * digits(number, 3.4, .05)
    stripes = box(x + 2.2, x + 2.8, -4.4, 4.4, z - .05, z) + box(x + 4, x + 5.6, -4.4, 1.5, z - .05, z)
    return place, [Body("label", sticker, "#0e0f10"), Body("label, number", ink, "#ffe100"), Body("label, stripes", stripes, "#d8352b")]


@cache
def servo_bodies(number="3215", metal=False):
    """An STS3215, or one of its stronger brothers in the same case made of metal."""
    outline = case_outline()
    lean, plate_end, color, finish = (0, 34.9, "#1d1e21", "metal") if metal else (26.5, 33.9, CASE, "plastic")

    # Drive side
    front = slab(outline, 8.4, END)
    step = outline & (Polygon((5.4, -20), (40, -20), (40, 20), (5.4, 20), align=None) - Circle(10.7))
    front += slab(step, END, FACE, lean)
    raised = Polygon((6.6, -6.9), (plate_end, -6.9), (plate_end, 6.9), (6.6, 6.9), align=None) - Circle(11.45)
    front += slab(raised, FACE - .2, LABEL_TOP, 10)
    front -= rod(0, 0, 10.5, END - .6, END)  # depth estimated
    label_place, label = servo_label(number, 22.4, LABEL_TOP, metal)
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
    back += slab(outline & shoulder, END, FACE, lean)
    cover = Plane.XZ * Polygon((17.4, FACE - .2), (17.4, FACE), (19.66, COVER_TOP), (29.35, COVER_TOP), (29.65, FACE), (29.65, FACE - .2), align=None)
    back += extrude(cover, 9.05, both=True)
    if not metal:
        back -= box(21.4, 27.5, -5.96, 5.96, COVER_TOP - .3, 20)  # depth estimated
    back += rod(0, 0, 10.0, END, END + .1)
    back -= box(10.95, 17.28, -10.5, 10.5, 8, 17)  # the well the sockets sit in
    back -= join([rod(x, y, 1.6, FACE - BACK_DEEP, FACE) for x, y in BACK_HOLES])
    back -= box(NEAR - 1, -5.4, -.95, .95, 11.8, 15)
    light = box(NEAR + .05, -5.4, -.95, .95, 11.8, END - .05)
    axle = rod(0, 0, 6.0, END - 1, AXLE_END) - rod(0, 0, 2.5, AXLE_END - 6, AXLE_END)  # depth of the hole estimated
    axle -= rod(0, 0, 10, 0, END + .1) - rod(0, 0, 6.0, 0, END + .1)

    shaft = slab(spline(5.9, 5.3), END - .6, SHAFT_TOP) - rod(0, 0, 2.5, SHAFT_TOP - 6, SHAFT_TOP)  # depth of the hole estimated
    shells, pins = [], []
    for x, y in SOCKETS:
        place = Location((x, y, -FACE), PLUG_TURN["servo"], Extrinsic.XYZ)
        shell, pin = servo_socket()
        shells.append(place * shell); pins.append(place * pin)
    return [
        Body("case, drive side", front, color, finish),
        Body("case, middle", slab(outline, -4.4, 8.4), CASE_MIDDLE, finish),
        Body("case, back", flipped(back), color, finish),
        Body("case screws", screws, "#18191b", "metal"),
        Body("output shaft, 25 teeth", shaft, STEEL if metal else BRASS, "metal"),
        Body("free shaft", flipped(axle), "#1b1c1e"),
        Body("sockets", join(shells), NYLON),
        Body("socket pins", join(pins), STEEL, "metal"),
        Body("light", flipped(light), "#d2382f", "glass"),
        *label,
    ]


def servo_ports():
    """Seen from the back with the shaft up, the pins are data, 12 V, GND from left to right: GND is at the lower y."""
    return tuple(Port(name, (x, y, -FACE), (0, 0, -1), "Molex 5264 3-pin", PLUG_PINS) for name, (x, y) in zip(("a", "b"), SOCKETS))


def servo_rooms():
    """A plug goes straight in and out, and its wires bend over behind it."""
    reach = PLUG_OUT + SOCKET_DEEP + 2
    return [Room(f"plug {name}", box(x - 1.7, x + 3.2, y - 5, y + 5, -FACE - reach, -FACE)) for name, (x, y) in zip(("a", "b"), SOCKETS)]


def feetech_servo(screw, axle_screw, **about):
    """The parts' shared places: the same on all three servos."""
    return Part(
        kind="bought", layer="servo", purpose="Turns one joint and reports its angle, load and temperature.", ports=servo_ports(), rooms=servo_rooms,
        holes=tuple(Hole((x, y, FACE), (0, 0, 1), 1.6, screw.format(FRONT_DEEP)) for x, y in FRONT_HOLES)
        + tuple(Hole((x, y, -FACE), (0, 0, -1), 1.6, screw.format(BACK_DEEP)) for x, y in BACK_HOLES)
        + (Hole((0, 0, SHAFT_TOP), (0, 0, 1), 2.5, "M3 thread, for M3 x 6"), Hole((0, 0, -AXLE_END), (0, 0, -1), 2.5, axle_screw)),
        **about)


# Feetech sells two 12 V, 1:345 versions, C018 and C047, with the same promises on paper. Only the label tells which. Register 14
# (highest voltage) read 140 on the 12 V ones people measured and less on the 7.4 V ones. Register 3 reads 777 on all of them.
C018_DRAWING = "https://akizukidenshi.com/goodsaffix/STS3215-C018.pdf"
STS3215 = feetech_servo(
    "2 mm self-tapping screw, at most {} deep", "3 x 5 self-tapping screw with a wide head",
    id="sts3215", name="Servo", bodies=servo_bodies, grams=55, maker="Feetech STS3215-C018, 12 V, 30 kg cm", price=14.43, link=FEETECH, material="plastic case, steel gears",
    shape=Shape("maker drawing", C018_DRAWING, .1,
                "Outside, screw places, shafts and sockets are from Feetech's drawing. Hole depths, tooth shape and how deep the "
                "sockets sit are estimated. Newer ones have a round light in place of the slot."),
)
STS3250 = feetech_servo(
    "M2 thread, for M2 x 6. Its depth is on no drawing", "M3 thread, for the short M3 screw with a wide head",
    id="sts3250", name="Stronger servo", bodies=lambda: servo_bodies("3250", True), grams=74.5, maker="Feetech STS3250, 12 V, 50 kg cm", price=89.0,
    link="https://www.feetechrc.com/562636.html", material="aluminum case, steel gears",
    shape=Shape("maker drawing", "https://www.feetechrc.com/562636.html", .15,
                "Same size, shafts and screw places as the STS3215, but the case has M2 threads. The drawing is of the C001; a seller's "
                "photos of the C002 show the same back shaft, holes and horns. The drawing has the two sockets turned around, the "
                "photos don't: check the G V S marks before plugging in."),
)
ST3235 = feetech_servo(
    "M2 thread, for M2 x 6. Its depth is on no drawing", "wide-head screw: which one isn't on the drawing",
    id="st3235", name="Servo with a metal case", bodies=lambda: servo_bodies("3235", True), grams=70.5, maker="Waveshare ST3235, 12 V, 30 kg cm", price=40.29,
    link="https://www.waveshare.com/st3235-servo.htm", material="aluminum case, steel gears",
    shape=Shape("maker drawing", "https://www.waveshare.com/st3235-servo.htm", .15,
                "Same size, shafts and screw places as the STS3215, but the case has M2 threads and its own horns are 19.2 across, not 19.95."),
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


DRIVE_HORN = Part(
    id="drive_horn", name="Servo's driving horn", kind="bought", layer="servo", purpose="Grips the servo's toothed shaft and turns the next part.",
    bodies=drive_horn_bodies, grams=2.0, maker="Feetech, comes with the STS3215 and STS3250", material="aluminum 6061", link=FEETECH,
    shape=Shape("maker drawing", C018_DRAWING, .03, "The horn itself is exact. How far it sits from the servo is worked out, not measured: outer face 18.8 from the middle, 0.3 either way."),
    holes=tuple(Hole((x, y, DRIVE_HORN_FACE), (0, 0, 1), 2.5, "M3 thread, 2.5 deep") for x, y in HORN_HOLES) + (Hole((0, 0, DRIVE_HORN_FACE), (0, 0, 1), 3.2, "M3 clearance, into the shaft"),),
)
FREE_HORN = Part(
    id="free_horn", name="Servo's free horn", kind="bought", layer="servo", purpose="Turns freely on the servo's back and holds the other side of the joint.",
    bodies=free_horn_bodies, grams=1.5, maker="Feetech, comes with the STS3215 and STS3250", material="aluminum 6061", link=FEETECH,
    shape=Shape("maker drawing", C018_DRAWING, .03, "The horn itself is exact. It is drawn resting on the case, outer face 17.7 from the middle, and can slide out by 0.9."),
    holes=tuple(Hole((x, y, -FREE_HORN_FACE), (0, 0, -1), 2.5, "M3 thread, 2.1 deep: a longer screw hits the servo") for x, y in HORN_HOLES),
)

# ------------------------------------------------------------------ the servo cable

WIRES = (("data", -2.5, "#e9e9e6"), ("12 V", 0, "#c5202a"), ("GND", 2.5, "#1c1c1e"))


@cache
def servo_cable_bodies(length=150):
    """Lying straight along z: one plug at each end and `length` of wire between them. The first plug has the
    origin of its socket, so this end can be put straight onto a port."""
    start, end = PLUG_OUT - 2.8, PLUG_OUT + length + 2.8
    far = Location((0, 0, 2 * PLUG_OUT + length), (180, 0, 0)) * servo_plug()
    wires = [Body(f"wire, {name}", rod(x, 0, 1.5, start, end), color, "rubber") for name, x, color in WIRES]
    return [Body("plug", servo_plug(), NYLON), Body("other plug", far, NYLON), *wires]


@cache
def servo_plug_bodies():
    """Just the plug with the first bit of its wires, to show it pushed into a socket."""
    return [Body("plug", servo_plug(), NYLON)] + [Body(f"wire, {name}", rod(x, 0, 1.5, PLUG_OUT - 2.8, PLUG_OUT + 2), color, "rubber") for name, x, color in WIRES]


PLUG_NOTE = "The plug is Molex's own drawing. The makers of the cables may use a copy. How thick the wires are is on no page: ask for 22 AWG."
SERVO_CABLE = Part(
    id="servo_cable", name="Servo cable, 15 cm", kind="wire", layer="wire", purpose="Carries power and data from one servo to the next.",
    bodies=servo_cable_bodies, grams=4, maker="Feetech, comes with each servo", link=FEETECH, shape=Shape("maker drawing", MOLEX, .3, PLUG_NOTE),
)
SERVO_PLUG = Part(
    id="servo_plug", name="Servo cable's plug", kind="wire", layer="wire", purpose="Plugs a servo cable in. Put it on a servo port with the same origin.",
    bodies=servo_plug_bodies, grams=.5, maker="Molex 50-37-5033 (5264-N) or a copy", link=MOLEX, shape=Shape("maker drawing", MOLEX, .1, PLUG_NOTE),
)


# ------------------------------------------------------------------ boards
# Origin in the middle of the board's underside, z up through the parts.

def board(wide, deep, thick, corner, holes, d):
    sheet = Polygon((-wide / 2, -deep / 2), (wide / 2, -deep / 2), (wide / 2, deep / 2), (-wide / 2, deep / 2), align=None)
    if corner:
        sheet = fillet(sheet.vertices(), corner)
    return slab(sheet, 0, thick) - [rod(x, y, d, -1, thick + 1) for x, y in holes]


def chip(x, y, wide, deep, tall, z):
    return box(x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2, z, z + tall)


def pin_row(places, z, up=6.1, down=1.4):
    """Square pins with their black foot, standing at z."""
    foot = join([box(x - 1.27, x + 1.27, y - 1.25, y + 1.25, z, z + 2.5) for x, y in places])
    return foot, [box(x - .32, x + .32, y - .32, y + .32, z - 1.6 - down, z + 2.5 + up) for x, y in places]


TOP = 1.6  # both boards are 1.6 thick
ADAPTER_HOLES = [(x, y) for x in (-18.5, 18.5) for y in (-14, 14)]
ADAPTER_SOCKETS = [(-10.6, 15.0), (1.65, 15.0)]  # middle pins, read off Waveshare's picture like everything on this board but its outline and holes


@cache
def adapter_bodies():
    sheet = board(42, 33, TOP, 2.5, ADAPTER_HOLES, 2.5)
    rings = join([rod(x, y, 4.6, TOP, TOP + .04) - rod(x, y, 2.5, 0, 3) for x, y in ADAPTER_HOLES])
    shells, metal = [], []
    for x, y in ADAPTER_SOCKETS:
        shell, pins = servo_socket(legs=3.5)
        shells.append(Pos(x, y, TOP + SOCKET_TALL) * shell)
        metal.append(Pos(x, y, TOP + SOCKET_TALL) * pins)

    # Round power jack, for a 5.5 x 2.1 plug, center positive
    jack = box(-16.0, -6.9, -17.6, -14.2, TOP, TOP + 11) + box(-16.0, -6.9, -14.2, -3.1, TOP, TOP + 6.5)
    jack += Location((-11.45, -8.65, TOP + 6.5), (90, 0, 0)) * Cylinder(4.55, 11.1)
    jack -= Location((-11.45, -12.6, TOP + 6.5), (90, 0, 0)) * Cylinder(2.9, 10.1)
    metal.append(Location((-11.45, -12.0, TOP + 6.5), (90, 0, 0)) * Cylinder(1.0, 9))
    metal += [box(-13.0, -9.9, -3.1, -2.6, TOP, TOP + 5), box(-6.9, -6.4, -8.8, -5.2, TOP, TOP + 5), box(-13.0, -9.9, -3.3, -2.8, -1.4, TOP)]

    # Screw terminal
    block = box(-3.7, 4.0, -17.3, -10.0, TOP, TOP + 8.6)
    for x in (-1.6, 1.9):
        block -= rod(x, -13.6, 3.0, TOP + 6.6, TOP + 9) + box(x - 1.3, x + 1.3, -18, -12, TOP + 1.2, TOP + 4.2)
        metal += [rod(x, -13.6, 2.9, TOP + 6, TOP + 7.8) - box(x - 2, x + 2, -13.9, -13.3, TOP + 7.2, TOP + 9), rod(x, -13.6, 1.0, -1.4, TOP)]

    # USB-C
    usb = slab(fillet((Pos(11.25, 0) * Polygon((-4.47, 0), (4.47, 0), (4.47, 3.26), (-4.47, 3.26), align=None)).vertices(), 1.2), 0, 7.3)
    usb = Location((0, -10.1, TOP), (90, 0, 0)) * usb
    usb -= box(11.25 - 4.1, 11.25 + 4.1, -18, -11.2, TOP + .35, TOP + 2.9)
    tongue = box(11.25 - 3.3, 11.25 + 3.3, -16.6, -11, TOP + 1.3, TOP + 2.0)

    uart, uart_pins = pin_row([(10.1, 15.2), (12.64, 15.2), (15.18, 15.2)], TOP)
    jumper, jumper_pins = pin_row([(x, y) for x in (14.2, 16.74) for y in (4.2, 1.66, -.88)], TOP)
    caps = [box(x - 1.2, x + 1.2, -2.1, 2.9, TOP + 2.6, TOP + 8.6) for x in (14.2, 16.74)]
    caps = join([c - [box(x - .4, x + .4, y - .4, y + .4, TOP, TOP + 12) for x in (14.2, 16.74) for y in (1.66, -.88)] for c in caps])
    chips = [chip(-.4, -4.1, 4.9, 3.9, 1.5, TOP), chip(10.95, -4.25, 3.3, 3.3, .8, TOP), chip(2.9, 5.7, 3.4, 6.3, 1.6, TOP), chip(-18.7, -7.6, 2.6, 4.2, 2.1, TOP),
             chip(-15.2, 2.5, 1.7, 2.9, 1.1, TOP), chip(-8.0, 2.5, 1.7, 2.9, 1.1, TOP), chip(-13.5, 6.9, 1.4, 2.9, 1.1, TOP)]
    legs = [box(x - .2, x + .2, -7.2, -1.0, TOP, TOP + .3) for x in (-2.3, -1.03, .23, 1.5)] + [box(5.0, 6.8, 4.0, 7.4, TOP, TOP + .4)]
    legs += [box(-.9, 1.2, y - .4, y + .4, TOP, TOP + .4) for y in (3.4, 5.7, 8.0)] + [box(-19.6, -17.8, -10.7, -4.5, TOP, TOP + .3)]
    return [
        Body("board", sheet, "#17181a", "board"),
        Body("hole rings", rings, "#c3c7cc", "metal"),
        Body("servo sockets", join(shells), NYLON),
        Body("power jack", jack, "#1a1a1c"),
        Body("screw terminal", block, "#57b36a"),
        Body("USB-C socket", usb, "#b9bdc2", "metal"),
        Body("USB-C tongue", tongue, "#161618"),
        Body("pin feet", uart + jumper, "#141416"),
        Body("pins", join(uart_pins + jumper_pins), GOLD, "metal"),
        Body("jumper caps, set to USB", caps, "#f2cf1d"),
        Body("coil", chip(5.05, -5.35, 4.2, 4.2, 2.0, TOP), "#54565a"),
        Body("chips", join(chips), "#141416"),
        Body("chip legs", join([part - join(chips) for part in legs]), STEEL, "metal"),
        Body("power light", chip(19.0, -7.1, .9, 1.7, .7, TOP), "#f4f1dc", "glass"),
        Body("solder and contacts", join(metal), STEEL, "metal"),
    ]


def adapter_rooms():
    mouth, reach = TOP + SOCKET_TALL, PLUG_OUT + SOCKET_DEEP + 2
    plugs = [Room(f"servo plug {i + 1}", box(x - 5, x + 5, y - 3.2, y + 1.9, mouth, mouth + reach)) for i, (x, y) in enumerate(ADAPTER_SOCKETS)]
    return plugs + [Room("USB-C plug and cable", box(5.0, 17.5, -52, -17.4, 0, TOP + 6.5)), Room("wires into the screw terminal", box(-3.7, 4.0, -29, -17.3, TOP, TOP + 5.4)),
                    Room("screwdriver on the terminal", box(-3.7, 4.0, -15.5, -11.7, TOP + 8.6, TOP + 60))]


SERVO_ADAPTER = Part(
    id="servo_adapter", name="Servo board", kind="bought", layer="electronics", purpose="Lets the computer talk to all the servos over one USB cable.",
    bodies=adapter_bodies, grams=16, maker="Waveshare Bus Servo Adapter (A)", link="https://www.waveshare.com/bus-servo-adapter-a.htm",
    shape=Shape("maker drawing", "https://docs.waveshare.com/Bus_Servo_Adapter_A", .4,
                "The board's outline and holes are exact. The places of the plugs are read off Waveshare's picture. All heights are estimated from what such plugs usually measure: about 11 above the board, 2 below."),
    ports=(*(Port(f"servo {i + 1}", (x, y, TOP + SOCKET_TALL), (0, 0, 1), "Molex 5264 3-pin", PLUG_PINS) for i, (x, y) in enumerate(ADAPTER_SOCKETS)),
           Port("power", (.15, -17.3, TOP + 2.7), (0, -1, 0), "screw terminal, two wires", ("9 to 12.6 V", "GND")),
           Port("usb", (11.25, -17.4, TOP + 1.63), (0, -1, 0), "USB-C"),
           Port("power jack", (-11.45, -17.6, TOP + 6.5), (0, -1, 0), "5.5 x 2.1 mm round plug", ("center 9 to 12.6 V", "sleeve GND")),
           Port("serial", (12.64, 15.2, TOP + 8.6), (0, 0, 1), "2.54 mm pins", ("TX", "RX", "GND"))),
    holes=tuple(Hole((x, y, TOP), (0, 0, 1), 2.5, "M2.5 clearance") for x, y in ADAPTER_HOLES),
    rooms=adapter_rooms,
)

IMU_HOLES = [(x, y) for x in (-10.16, 10.16) for y in (-10.16, 10.16)]
IMU_ROWS = {-11.43: ("GND", "3.3 V", "SDA", "SCL", "POCI", "CS"), 11.43: ("INT2", "INT1", "OCS", "SCX", "SDX", "POCIX")}


@cache
def imu_bodies():
    pads = [(-6.35 + 2.54 * i, y) for y in IMU_ROWS for i in range(6)]
    sheet = board(25.4, 25.4, TOP, 0, IMU_HOLES, 3.05) - [rod(x, y, 1.0, -1, 3) for x, y in pads]
    rings = join([rod(x, y, 1.9, TOP, TOP + .05) + rod(x, y, 1.9, -.05, 0) - rod(x, y, 1.0, -1, 3) for x, y in pads])
    shells, metal = [], []
    for side in (1, -1):  # JST SM04B-SRSS-TB, 1 mm apart, lying down and open toward the board's edge
        shell = box(7.95, 12.2, -3, 3, TOP, TOP + 2.95) - box(9.6, 13, -2.4, 2.4, TOP + .5, TOP + 2.4)
        pins = [piece for y in (-1.5, -.5, .5, 1.5) for piece in (box(6.9, 8.0, y - .15, y + .15, TOP, TOP + .35), box(9.5, 11.6, y - .15, y + .15, TOP + 1.2, TOP + 1.5))]
        pins += [box(10.2, 12.0, *sorted((s * 3, s * 3.7)), TOP, TOP + .8) for s in (-1, 1)]
        turn = Rot(0, 0, 0 if side == 1 else 180)
        shells.append(turn * shell); metal += [turn * (p - shell) for p in pins]
    small = [(-2.07, -3.55), (0, -3.55), (2.07, -3.55), (4.5, -3.55), (4.5, 1.85), (-3.1, 1.85), (-2.6, 6.2), (2.5, 6.2)]
    return [
        Body("board", sheet, "#c4202b", "board"),
        Body("sensor chip", chip(0, 0, 3.0, 2.5, .83, TOP), "#1a1b1d"),
        Body("cable sockets", join(shells), "#202124"),
        Body("contacts", join(metal), STEEL, "metal"),
        Body("solder rings", rings, "#c9ccd1", "metal"),
        Body("small parts", join([chip(x, y, .8, 1.6, .5, TOP) for x, y in small]), "#5a4a3c"),
        Body("power light", chip(-11.1, 5.6, .8, 1.6, .7, TOP), "#f4f1dc", "glass"),
        Body("arrow along the sensor's x", box(-12.0, -9.6, -5.35, -5.05, TOP, TOP + .03) + slab(Polygon((-12.5, -5.2), (-11.6, -5.8), (-11.6, -4.6), align=None), TOP, TOP + .03), "#f2f2f0"),
    ]


IMU = Part(
    id="motion_sensor", name="Motion sensor", kind="bought", layer="electronics", purpose="Feels which way is down and how fast the robot turns, so it can balance.",
    bodies=imu_bodies, grams=2.5, maker="SparkFun SEN-21325, with an ST LSM6DSV16X", price=24.54, link="https://www.sparkfun.com/sparkfun-6dof-imu-breakout-lsm6dsv16x-qwiic.html",
    shape=Shape("maker drawing", "https://docs.sparkfun.com/SparkFun_6DoF_LSM6DSV16X/assets/BoardFiles/SparkFun_6DoF_LSM6DSV16X-BoardOutline.png", .15,
                "Outline, holes and pins are SparkFun's drawing. Hole width from the board file. Thickness, socket height and weight are estimated. The sensor's x points to the board's -x, its y to -y, its z up."),
    ports=(*(Port(name, (s * 12.2, 0, TOP + 1.45), (s, 0, 0), "SH1.0 4-pin (Qwiic)", ("GND", "3.3 V", "SDA", "SCL")) for name, s in (("qwiic a", -1), ("qwiic b", 1))),),
    holes=tuple(Hole((x, y, TOP), (0, 0, 1), 3.05, "M3 clearance") for x, y in IMU_HOLES),
    rooms=lambda: [Room(f"cable {n}", box(*sorted((s * 12.7, s * 24)), -3, 3, TOP, TOP + 3)) for n, s in (("a", -1), ("b", 1))],
)


# ------------------------------------------------------------------ WAGO 221-415 lever connector
# Origin in the middle of its underside. The wires go in from -y.

WAGO_WIRES = [-11.36 + 5.68 * i for i in range(5)]


@cache
def wago_bodies():
    side = Polygon((-9.3, 0), (9.3, 0), (9.3, 7.3), (8.3, 8.3), (-6.6, 8.3), (-9.3, 5.6), align=None)
    house = extrude(Plane.YZ * side, 14.95, both=True)
    house -= [box(x - 2.45, x + 2.45, -10, -3.5, 1.0, 5.0) + box(x - 2.0, x + 2.0, -3.6, 1.8, 1.4, 4.6) + box(x - 2.65, x + 2.65, -10, 2.4, 6.5, 9) for x in WAGO_WIRES]
    lever = extrude(Plane.YZ * Polygon((2.3, 6.55), (2.3, 8.25), (-6.4, 8.25), (-8.6, 6.95), (-8.6, 6.55), align=None), 2.55, both=True)
    levers = [Pos(x, 0, 0) * lever for x in WAGO_WIRES]
    bar = box(-13.6, 13.6, 2.4, 7.5, 1.6, 2.6)
    return [Body("housing", house - bar, "#dde6ea", "glass"), Body("levers", join(levers), "#ee7a1a"), Body("metal bar", bar, "#b9bdc2", "metal")]


WAGO_5 = Part(
    id="wago_5", name="5-wire lever connector", kind="bought", layer="electronics", purpose="Joins up to five wires: lift a lever, push the bare wire in, press the lever down.",
    bodies=wago_bodies, grams=4, maker="WAGO 221-415, 32 A", price=1.13, link="https://www.wago.com/221-415",
    shape=Shape("maker drawing", "https://hallaweb.jlab.org/tech/Detectors/public_html/manuals/data_sheets-manuals/W/wago/221-415.pdf", .3,
                "The outside size is exact. The openings and levers are read off WAGO's picture, and how high the levers swing is estimated."),
    ports=tuple(Port(str(i + 1), (x, -9.3, 3.0), (0, -1, 0), "bare wire, 11 mm, 24 to 12 AWG") for i, x in enumerate(WAGO_WIRES)),
    rooms=lambda: [Room("levers open", box(-14.95, 14.95, -9.3, 9.3, 8.3, 19)), Room("wires", box(-14, 14, -21, -9.3, .8, 5.2))],
)


# ------------------------------------------------------------------ antenna servos
# Origin on the shaft's axis. z out of the shaft's side, x from the shaft along the case.
# TowerPro SG92R: z = 0 is the underside of its two ears.

TOWERPRO = "https://www.towerpro.com.tw/product/sg92r-7/"
EAR_HOLES = [(-8.4, 0), (19.2, 0)]  # 27.6 apart, read off a photo
SG92R_ARM_TOP = 18.5


@cache
def sg92r_bodies():
    lower = box(-6, 16.8, -6.3, 6.3, -15.4, -4.5) + box(-4.4, 15.2, -6.3, 6.3, -16, -15.4)
    upper = box(-6, 16.8, -6.3, 6.3, -4.5, 6.7)
    ears = box(-10.85, 21.65, -6.3, 6.3, 0, 2.5)
    for x, y in EAR_HOLES:
        ears -= rod(x, y, 2.05, -1, 3) + box(*((-12, x) if x < 0 else (x, 23)), -.5, .5, -1, 3)
    tower = rod(0, 0, 11.9, 6.7, 10.7) + rod(6.1, 0, 5.8, 6.7, 10.7)
    wires = [Body(f"wire, {name}", Location((-10, y, -14.6), (0, 90, 0)) * Cylinder(.6, 9), color, "rubber") for name, y, color in (("GND", -1.25, "#6b4226"), ("5 V", 0, "#c62f28"), ("signal", 1.25, "#e8892b"))]
    return [
        Body("case, lower half", lower, "#2438b0"),
        Body("case, upper half with ears", upper + ears + tower, "#2b45cf"),
        Body("toothed shaft", slab(spline(4.8, 4.3, 21), 10.7, 13.8) - rod(0, 0, 2.0, 9, 14), "#232427"),
        Body("label", box(-3.5, 14.5, -6.36, -6.3, -14, -5), "#6d2f80"),
        Body("label, middle", box(-2.5, 13.5, -6.4, -6.36, -11.3, -7.7), "#111113"),
        *wires,
    ]


@cache
def sg92r_arm_bodies():
    top = SG92R_ARM_TOP
    tip = Pos(0, 0, top - 1.5) * extrude(Polygon((0, -3), (14.3, -1.8), (14.3, 1.8), (0, 3), align=None), 1.5)
    arm = rod(0, 0, 7, top - 4.9, top) + tip + rod(14.3, 0, 3.6, top - 1.5, top)
    arm -= rod(0, 0, 4.86, top - 6, 13.9) + rod(0, 0, 2.3, 13, top + 1) + rod(0, 0, 4.6, top - 1.6, top + 1)
    return [Body("arm", arm - [rod(x, 0, 1.0, top - 3, top + 1) for x in (6, 8, 10, 12, 14)], "#1b1c1e")]


SG92R = Part(
    id="sg92r", name="Small servo", kind="bought", layer="servo", purpose="Moves one antenna.", bodies=sg92r_bodies, grams=9, maker="TowerPro SG92R", link=TOWERPRO,
    shape=Shape("maker drawing", TOWERPRO, .5, "Case 22.8 x 12.6, 32.5 over the ears and 26.7 tall are TowerPro's numbers. Its 34.5 total only fits with an arm on, so the shaft's "
                "own height is estimated, and the holes are read off a photo. TowerPro's and Adafruit's pages differ by up to 1 mm."),
    ports=(Port("cable", (-14.5, 0, -14.6), (-1, 0, 0), "2.54 mm 3-pin servo plug", ("GND", "5 V", "signal")),),
    holes=tuple(Hole((x, y, 2.5), (0, 0, 1), 2.05, "2 mm screw from the box") for x, y in EAR_HOLES),
    rooms=lambda: [Room("cable", box(-21, -6, -2.2, 2.2, -16, -13))],
)
SG92R_ARM = Part(
    id="sg92r_arm", name="Small servo's arm", kind="bought", layer="servo", purpose="Turns the antenna. Give it the same place as its servo.", bodies=sg92r_arm_bodies, grams=.4,
    maker="TowerPro, comes with the SG92R", link=TOWERPRO, shape=Shape("estimated", TOWERPRO, 1, "Read off a photo. The box also has a two-sided and a four-sided arm, two screws for the ears and one for the shaft."),
    holes=(Hole((0, 0, SG92R_ARM_TOP), (0, 0, 1), 4.6, "head of the shaft's screw"),),
)

# ROBOTIS XL330-M077-T: z = 0 is the front of its case, behind the horn. It is 20 x 34 x 26 over the horn.
XL330_PAGE = "https://emanual.robotis.com/docs/en/dxl/x/xl330-m077/"
XL330_HOLES = [(x, y) for x in (-7.7, 22.3) for y in (-8, 8)]
XL330_PINS = [6.4, 8.9, 11.4]


@cache
def xl330_bodies():
    outline = Polygon((-9.7, -10), (24.3, -10), (24.3, 10), (-9.7, 10), align=None)
    outline = fillet(outline.vertices(), 1.2)
    front, middle, back = slab(outline, -4, 0), slab(outline, -18, -4), slab(outline, -23, -18)
    front -= join([rod(x, y, 1.6, -4, 1) for x, y in XL330_HOLES] + [rod(x, y, 3.4, -1.6, 1) for x, y in ((-4.9, 8.6), (-4.9, -8.6), (18.6, -8.6), (22.4, 4.4))])
    front -= box(12.2, 19.0, -6.7, 6.7, -.05, 1)
    back -= join([rod(x, y, 1.6, -24, -19) for x, y in XL330_HOLES]) + rod(0, 0, 11, -24, -21.5)
    back -= box(-10, -8.6, -2.65, 2.65, -24, -20.7)
    pins, housings = [], []
    for s in (-1, 1):
        well = box(3.7, 14.1, *sorted((s * 5.9, s * 11)), -24, -13.5)
        middle, back = middle - well, back - well
        housings.append(box(3.8, 14.0, *sorted((s * 6.0, s * 9.9)), -15, -13.6))
        pins += [box(x - .32, x + .32, *sorted((s * 7.6, s * 8.24)), -21.5, -15) for x in XL330_PINS]
    return [
        Body("case, front", front, "#2a2b2e"), Body("case, middle", middle, "#323337"), Body("case, back", back, "#2a2b2e"),
        Body("sockets", join(housings), NYLON), Body("socket pins", join(pins), STEEL, "metal"),
        Body("light", box(-9.6, -8.6, -2.6, 2.6, -23, -20.7), "#e8e8e4", "glass"),
        Body("label", box(12.2, 19.0, -6.7, 6.7, -.05, 0), "#e9e9ea"),
        Body("free side's bearing", (rod(0, 0, 10.9, -23, -21.5) - rod(0, 0, 6.0, -24, -21)), "#8a8c90"),
    ]


@cache
def xl330_horn_bodies():
    horn = rod(0, 0, 16, .1, 3) - [rod(x, y, 1.6, 0, 4) for x, y in ((6, 0), (0, 6), (-6, 0), (0, -6))] - rod(0, 0, 6.2, 1.6, 4)
    return [Body("horn", horn, "#c5c8cc"), Body("screw", cross_screw(0, 0, 5.0, 1.6, 2.9), STEEL, "metal")]


XL330 = Part(
    id="xl330", name="Small smart servo", kind="bought", layer="servo", purpose="Moves one antenna and reports its angle.", bodies=xl330_bodies, grams=17,
    maker="ROBOTIS DYNAMIXEL XL330-M077-T", price=27.49, link=XL330_PAGE,
    shape=Shape("estimated", XL330_PAGE, .5, "ROBOTIS gives 20 x 34 x 26 and 18 g with the horn. The hole places (16 x 30 apart) and the horn's 12 circle are worked out from its assembly picture. Its drawing could not be opened: check it before printing a mount."),
    ports=tuple(Port(name, (XL330_PINS[1], s * 7.92, -21.5), (0, 0, -1), "JST EH 2.5 mm 3-pin", ("GND", "5 V", "data")) for name, s in (("a", -1), ("b", 1))),
    holes=tuple(Hole((x, y, 0), (0, 0, 1), 1.6, "2 mm self-tapping screw") for x, y in XL330_HOLES) + tuple(Hole((x, y, -23), (0, 0, -1), 1.6, "2 mm self-tapping screw") for x, y in XL330_HOLES),
    rooms=lambda: [Room(f"plug {n}", box(3.7, 14.1, *sorted((s * 5.9, s * 10)), -34, -23)) for n, s in (("a", -1), ("b", 1))],
)
XL330_HORN = Part(
    id="xl330_horn", name="Small smart servo's horn", kind="bought", layer="servo", purpose="Turns the antenna. Give it the same place as its servo.", bodies=xl330_horn_bodies, grams=1,
    maker="ROBOTIS, comes with the XL330", link=XL330_PAGE, shape=Shape("estimated", XL330_PAGE, .3, "16 across and 3 thick, from ROBOTIS's screw picture. The 12 circle is worked out from the assembly picture."),
    holes=tuple(Hole((x, y, 3), (0, 0, 1), 1.6, "M2 x 6 self-tapping screw through a 3 mm part. M2 x 8 breaks the servo") for x, y in ((6, 0), (0, 6), (-6, 0), (0, -6))),
)

PARTS = [STS3215, DRIVE_HORN, FREE_HORN, SERVO_CABLE, SERVO_PLUG, SERVO_ADAPTER, IMU, STS3250, ST3235, WAGO_5, SG92R, SG92R_ARM, XL330, XL330_HORN]
