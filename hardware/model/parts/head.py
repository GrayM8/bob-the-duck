"""The electronics in the robot's head: computers, camera, depth sensors, eyes, ears and voice.

Every board lies flat in its own frame: its middle at x = y = 0, the face with the plugs (or the lens) at z = 0,
looking up along +z. Numbers without a comment come from the maker's drawing named in the part's `shape`.
"""

from functools import cache
from math import cos, radians, sin, tan

from build123d import Align, Axis, Box, Circle, Compound, Cylinder, Polyline, Pos, Rectangle, RectangleRounded, RegularPolygon, Rot, extrude, fillet, loft, make_face

from core import Body, Hole, Part, Port, Room, Shape

GREEN, BLUE, BLACK, STEEL, BRASS = "#1f6b3f", "#16508a", "#1b1c1e", "#b9bcc0", "#c9a24a"
CHIP, WHITE, BEIGE = "#26272a", "#e9e6da", "#d8cfb8"


# ---------------------------------------------------------------- small shapes
def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def post(x, y, z0, z1, d):
    """A round post or hole standing on the board."""
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def board(length, width, thick, radius, holes=(), d=2.7):
    """A flat board with rounded corners and its screw holes, front face at z = 0."""
    solid = extrude(RectangleRounded(length, width, radius), -thick)
    return solid - [post(x, y, -thick - 1, 1, d) for x, y in holes] if holes else solid


def many(*solids):
    """Several loose solids as one shape."""
    return Compound(children=[s for shape in solids for s in shape.solids()])


def view(at, across, up, far=250.0, wide=(4.0, 4.0)):
    """What a lens sees: a pyramid along +z that starts as wide as the lens. Angles in degrees."""
    x, y, z = at
    a, b = (w + 2 * far * tan(radians(v / 2)) for w, v in zip(wide, (across, up)))
    return loft([Pos(x, y, z) * Rectangle(*wide), Pos(x, y, z + far) * Rectangle(a, b)])


def socket(x0, x1, y0, y1, z0, z1, out, wall=0.4, deep=6.0):
    """A metal plug socket, open on the side `out` points to: "+x", "-x", "+y" or "-y"."""
    hollow = [x0 + wall, x1 - wall, y0 + wall, y1 - wall]
    i = {"+x": 1, "-x": 0, "+y": 3, "-y": 2}[out]
    sign = 1 if i % 2 else -1
    end = [x0, x1, y0, y1][i]
    hollow[i], hollow[i - sign] = end + sign, end - sign * deep
    return box(x0, x1, y0, y1, z0, z1) - box(*hollow, z0 + wall, z1 - wall)


def pins(columns, rows, x, y, top, bottom=0.0, pitch=2.54, thick=0.64):
    """Square header pins; x and y are the middle of the first one."""
    t = thick / 2
    return many(*[box(x + i * pitch - t, x + i * pitch + t, y + j * pitch - t, y + j * pitch + t, bottom, top) for i in range(columns) for j in range(rows)])


# The 40-pin header, the same on every Raspberry Pi and on the Radxa Zero 3W. Pin 1 first.
PI_PINS = tuple(
    "3.3 V|5 V|GPIO2 SDA|5 V|GPIO3 SCL|GND|GPIO4|GPIO14 TX|GND|GPIO15 RX|GPIO17|GPIO18|GPIO27|GND|GPIO22|GPIO23|3.3 V|GPIO24|GPIO10|GND|"
    "GPIO9|GPIO25|GPIO11|GPIO8|GND|GPIO7|GPIO0|GPIO1|GPIO5|GND|GPIO6|GPIO12|GPIO13|GND|GPIO19|GPIO16|GPIO26|GPIO20|GND|GPIO21".split("|")
)


def header40(x, y, top):
    """The 2 x 20 header: x, y is pin 1; even numbers sit one row further along +y."""
    return [Body("header", box(x - 1.27, x + 19.5 * 2.54, y - 1.24, y + 3.78, 0, 2.5), BLACK), Body("header pins", pins(20, 2, x, y, top, -2.9), BRASS, "metal")]


# ---------------------------------------------------------------- Raspberry Pi 5
def _pi(x, y):
    """The maker's drawing counts from the corner of the board; we count from its middle."""
    return x - 42.5, y - 28


def _pi_box(x0, x1, y0, y1, z0, z1):
    return box(x0 - 42.5, x1 - 42.5, y0 - 28, y1 - 28, z0, z1)


def _pi_socket(x0, x1, y0, y1, z0, z1, out):
    return socket(x0 - 42.5, x1 - 42.5, y0 - 28, y1 - 28, z0, z1, out)


PI_HOLES = [_pi(x, y) for x in (3.5, 61.5) for y in (3.5, 52.5)]


def _usb_pair(y0, y1, top):
    """Two USB-A sockets on top of each other, with their tongues."""
    x0, x1, y0, y1 = 70.94 - 42.5, 88.0 - 42.5, y0 - 28, y1 - 28
    shell = box(x0, x1, y0, y1, 0.4, top)
    for z in (1.6, 9.2):
        shell -= box(x1 - 9, x1 + 1, y0 + 0.7, y1 - 0.7, z, z + 5.6)
    return shell, many(*[box(x1 - 9.2, x1 - 1, y0 + 1.6, y1 - 1.6, z + 3, z + 4.9) for z in (1.6, 9.2)])


def _pi5_bodies():
    usb = [_usb_pair(21.76, 36.37, 16.4), _usb_pair(39.72, 54.29, 16.4)]
    metal = [
        _pi_socket(6.81, 15.56, -1.31, 5.99, 0, 3.2, "-y"),  # USB-C
        _pi_socket(22.6, 29.0, -1.66, 6.87, 0, 3.4, "-y"),  # micro HDMI
        _pi_socket(36.0, 42.4, -1.66, 6.87, 0, 3.4, "-y"),
        _pi_socket(66.75, 87.98, 2.22, 18.20, 0.6, 13.9, "+x"),  # network
        _pi_box(-1.0, 13.7, 21.6, 34.6, -3.0, -1.41),  # microSD slot underneath
    ]
    white = [
        _pi_box(47.24, 50.20, 0.70, 16.19, 0, 4.1),  # camera sockets
        _pi_box(53.45, 56.37, 0.70, 16.19, 0, 4.1),
        _pi_box(1.23, 4.20, 24.76, 35.27, 0, 4.1),  # PCIe socket
        _pi_box(65.23, 68.23, 49.0, 54.99, 0, 4.3),  # fan plug
        _pi_box(16.97, 20.99, 3.31, 6.20, 0, 4.4),  # clock battery
        _pi_box(29.67, 35.00, 2.29, 5.50, 0, 4.4),  # debug port
    ]
    chips = [
        _pi_box(52.39, 64.38, 28.99, 40.99, 0, 1.4),  # RP1
        _pi_box(25.89, 40.39, 34.04, 44.06, 0, 1.1),  # memory
        _pi_box(8.18, 14.18, 12.20, 18.20, 0, 1.0),  # power chip
        _pi_box(65.33, 69.64, 40.35, 47.66, 0, 2.9),
        Pos(63.98 - 42.5, 23.51 - 28, 0.5) * Rot(0, 0, 45) * Box(6, 6, 1),
        _pi_box(58.98, 63.99, 7.02, 11.99, 0, 2.5),  # power-over-Ethernet pins
    ]
    x, y = _pi(8.36, 51.24)
    return [
        Body("board", board(85, 56, 1.41, 3, PI_HOLES + [_pi(3.5, 9.5), _pi(61.5, 46.5)]), GREEN, "board"),
        Body("USB sockets", many(*[u[0] for u in usb]), STEEL, "metal"),
        Body("USB tongues", many(*[u[1] for u in usb]), "#2a62b8"),
        Body("metal sockets", many(*metal), STEEL, "metal"),
        Body("white sockets", many(*white), WHITE),
        Body("processor", _pi_box(24.59, 41.59, 14.32, 31.29, 0, 2.4), STEEL, "metal"),
        Body("Wi-Fi", _pi_box(7.20, 17.67, 35.80, 48.89, 0, 1.6), "#c9ccd0", "metal"),
        Body("chips", many(*chips), CHIP),
        Body("power button", many(_pi_box(0.39, 2.93, 16.15, 20.67, 0, 3.28), _pi_box(-0.45, 0.39, 17.4, 19.4, 0.8, 2.6)), WHITE),
        Body("solder legs", many(*[_pi_box(a, a + 1.4, b, b + 1.4, -3.35, -1.41) for a in (73.9, 79.6) for b in (6, 13, 24, 33, 42, 51)]), STEEL, "metal"),
        *header40(x, y, 8.57),
    ]


COOLER = 2.7  # underside of the cooler above the board: the processor is 2.3 tall, plus the soft pad (guessed)


def _cooler_bodies():
    """The Active Cooler sits on the Pi 5, in the board's frame."""
    outline = [(58.1, 6.9), (0.95, 6.9), (0.95, 38.0), (18.95, 38.0), (28.5, 46.9), (58.1, 46.9)]
    plate = extrude(Pos(0, 0, COOLER) * make_face(Polyline(*[_pi(x, y) for x, y in outline], close=True)), 1.6)
    spots = [_pi(3.5, 9.5), _pi(61.5, 46.5)]
    plate += [post(x, y, COOLER, COOLER + 1.6, 6.2) for x, y in spots] + [_pi_box(57, 62, 43.4, 46.9, COOLER, COOLER + 1.6)]
    fins = [_pi_box(38.4 + 3.39 * i, 40.5 + 3.39 * i, 7.1 + 4.66 * j, 9.9 + 4.66 * j, COOLER + 1.6, COOLER + 9.4) for i in range(6) for j in range(9)]
    fx, fy = _pi(23.2, 22.4)
    fan = _pi_box(7.4, 37.5, 8.0, 38.0, COOLER + 2.5, COOLER + 9.4) - post(fx, fy, COOLER + 3.5, 20, 21)
    screws = [post(*_pi(x, y), COOLER + 9.4, COOLER + 10.5, 3.6) for x, y in ((33.6, 9.7), (10.5, 10.5), (10.5, 35.5))]
    # pressed in, the pins stand lower than in the drawing, where the springs are loose
    clips = [post(x, y, -2.9, 9.4, 2.6) + post(x, y, 9.4, 10.8, 6) for x, y in spots]
    return [
        Body("cooler plate", plate, "#d3d6d9", "metal"),
        Body("fins", many(*fins), "#d3d6d9", "metal"),
        Body("fan case", fan, "#c9ccd0", "metal"),
        Body("fan screws", many(*screws), STEEL, "metal"),
        Body("fan wheel", post(fx, fy, COOLER + 3.6, COOLER + 8.8, 20) - post(fx, fy, COOLER + 8.2, COOLER + 9, 12), BLACK),
        Body("push pins", many(*clips), WHITE),
    ]


def _pi5_rooms(cooler=True):
    x, y = _pi(32.5, 52.5)
    rooms = [
        Room("header plug: a flat 40-wire cable, 15 mm above the board", box(x - 27.5, x + 27.5, y - 3.2, y + 3.2, 2.5, 15)),
        Room("right-angle USB-A plugs", _pi_box(88, 106, 21.76, 54.29, 0.4, 16.4)),
        Room("camera cable, bending away", _pi_box(46.8, 56.8, 0.7, 16.2, 4.1, 12)),
        Room("memory card on its way out", _pi_box(-16, -1, 22.6, 33.6, -3.0, -1.41)),
    ]
    if cooler:
        rooms.append(Room("air into the fan", post(*_pi(23.2, 22.4), 13.3, 20, 30)))
        rooms.append(Room("air out of the fins", _pi_box(39, 58, 8, 46, 12.1, 16)))
    return rooms


PI_DRAWING = "https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-008347-DS-1-raspberry-pi-5-mechanical-drawing.pdf"


def _pi_ports(pin1, usb_y, camera_x):
    x, y = _pi(*pin1)
    return (
        Port("header", (x, y, 8.5), (0, 0, 1), "2 x 20 pins, 2.54 mm", PI_PINS),
        *[Port(f"usb {i + 1}", (45.5, v - 28, z), (1, 0, 0), "USB-A") for i, (v, z) in enumerate((v, z) for v in usb_y for z in (4.4, 12.0))],
        *[Port(f"camera {i}", (*_pi(v, 8.4), 4.1), (0, 0, 1), "ribbon, 22-pin 0.5 mm") for i, v in enumerate(camera_x)],
        Port("usb-c power", (*_pi(11.2, -1.3), 1.6), (0, -1, 0), "USB-C, not used: power comes in through the header"),
    )


@cache
def raspberry_pi_5(cooler=True):
    """Raspberry Pi 5, with the official Active Cooler unless told otherwise."""
    return Part(
        id="raspberry_pi_5",
        name="Raspberry Pi 5" + (" with fan" if cooler else ""),
        kind="bought",
        layer="electronics",
        purpose="The robot's main computer: walking, video, hearing and talking to your phone.",
        bodies=lambda: _pi5_bodies() + (_cooler_bodies() if cooler else []),
        shape=Shape(
            "maker drawing",
            PI_DRAWING,
            0.3,
            "Checked against the maker's 3D file: every plug is in the same place, and heights agree within 0.6 mm. Where they differ, the taller one is drawn. "
            "The cooler has its own maker's drawing. Its highest point, 13.2 mm above the board, rests on a guess for the soft pad under it (0.4 mm).",
        ),
        grams=52 + (29 if cooler else 0),  # board: 50 to 53 g by shops, not published by the maker. Cooler: 29 g on Waveshare's page, 20 g elsewhere
        maker="Raspberry Pi 5 4 GB, SC1111" + (", with Active Cooler SC1148" if cooler else ""),
        price=110 + (12.95 if cooler else 0),
        link="https://www.pishop.us/product/raspberry-pi-5-4gb/",
        ports=(
            *_pi_ports((8.36, 51.24), (29.1, 47.0), (48.7, 54.9)),
            Port("fan", (*_pi(66.7, 52), 4.4), (0, 0, 1), "SH1.0 4-pin"),
        ),
        holes=tuple(Hole((x, y, 0), (0, 0, 1), 2.7, "M2.5 clearance") for x, y in PI_HOLES),
        rooms=lambda: _pi5_rooms(cooler),
    )


# ---------------------------------------------------------------- camera
def _camera_bodies():
    holes = [(x, y) for x in (-10.5, 10.5) for y in (-12.4, 0.1)]
    return [
        Body("board", Pos(0, -2.47, 0) * board(25, 23.86, 1.12, 2, [(x, y + 2.47) for x, y in holes], 2.2), GREEN, "board"),
        Body("lens block", box(-5.4, 5.4, -5.4, 5.4, 0, 4.07), CHIP),
        Body("lens", post(0, 0, 4.07, 8.13, 6.95) - post(0, 0, 7.6, 9, 5.2), "#0f1012"),
        Body("glass", post(0, 0, 7.2, 7.7, 5.2), "#26324a", "glass"),
        Body("chip ribbon", box(-3, 5.9, -12.7, -5.4, 0, 0.5), "#b5772c"),
        Body("ribbon socket", box(-9.8, 9.8, 3.75, 9.46, -3.87, -1.12), WHITE),
    ]


@cache
def wide_camera():
    """The wide camera with a fixed lens. Origin on the lens axis, at the front of the board."""
    return Part(
        id="wide_camera",
        name="Wide camera",
        kind="bought",
        layer="electronics",
        purpose="The live video you drive by: 102 degrees across, with a lens that can't shake loose.",
        bodies=_camera_bodies,
        shape=Shape(
            "estimated",
            "https://pip-assets.raspberrypi.com/categories/1207-design-files/documents/RP-008155-DS-1-camera-module-3-wide-mechanical-drawing.pdf",
            1.0,
            "Drawn from Raspberry Pi's Camera Module 3 Wide, which has the same sensor and board size. A shop lists the Arducam as 25 x 23.86 x 11.5 mm; "
            "its holes and lens place are not confirmed. Measure the real one before printing its mount.",
        ),
        grams=8,  # Arducam's page, as quoted by a search engine
        maker="Arducam B0309 or B0639 (Sony IMX708, fixed focus)",
        price=38.02,
        link="https://www.robotshop.com/products/arducam-12mp-imx708-102-wide-angle-fixed-focus-hdr-high-snr-camera-rpi",
        ports=(Port("ribbon", (0, 9.46, -2.5), (0, 1, 0), "ribbon, 15-pin 1 mm, 16 mm wide"),),
        holes=tuple(Hole((x, y, 0), (0, 0, 1), 2.2, "M2 clearance") for x in (-10.5, 10.5) for y in (-12.4, 0.1)),
        rooms=lambda: [
            Room("sees 102 x 67 degrees", view((0, 0, 8.13), 102, 67)),
            Room("ribbon, bending back", box(-8.2, 8.2, 9.46, 15.5, -9, -1.12)),
        ],
    )


# ---------------------------------------------------------------- RealSense D421
def _d421_bodies():
    plate = extrude(RectangleRounded(95, 32, 2.5), -3)
    plate -= [post(x, y, -4, 1, d) for x in (-43.5, 43.5) for y, d in ((-12, 3.1), (0, 2.5), (12, 3.1))]
    lenses = [(box(x - 4.1, x + 4.1, -4, 4, 1.8, 5.6), post(x, 0, 5.6, 7.2, 7.6) - post(x, 0, 6.7, 8, 5.5), post(x, 0, 6.4, 6.8, 5.5)) for x in (-25, 25)]
    return [
        Body("metal base", plate, "#cfd2d5", "metal"),
        Body("board", box(-39.8, 39.8, -15, 15, 0, 1.8), GREEN, "board"),
        Body("lens blocks", many(*[a for a, _, _ in lenses]), BLACK),
        Body("lenses", many(*[b for _, b, _ in lenses]), "#0f1012"),
        Body("glass", many(*[c for _, _, c in lenses]), "#5a1520", "glass"),
        Body("pattern projector", box(-2.1, 1.5, -2, 2, 1.8, 5.0), CHIP),
        Body("USB-C socket", socket(2.0, 11.1, -15.36, -7.4, 1.8, 5.0, "-y"), STEEL, "metal"),
        Body("chips", many(box(-14, -6, -4, 4, 1.8, 2.8), box(13, 18, 5, 10, 1.8, 2.8)), CHIP),
    ]


@cache
def depth_camera():
    """RealSense D421. Origin in the middle of the metal base, on the side the board is on."""
    return Part(
        id="depth_camera",
        name="Depth camera",
        kind="bought",
        layer="electronics",
        purpose="Measures how far away everything ahead is, down to chair legs, also in the dark.",
        bodies=_d421_bodies,
        shape=Shape(
            "maker drawing",
            "https://www.realsenseai.com/wp-content/uploads/2026/02/D421-Datasheet-v1.4.pdf",
            0.4,
            "The metal base, its holes, the lens places and the depth of 10.2 mm carry numbers (one table says 10.5). The board, the lens blocks and the USB-C socket "
            "are measured off the same drawing. Where the projector sits up and down, and the chips, are guessed.",
        ),
        grams=37.5,
        maker="RealSense D421, 82635DSD421",
        price=85.94,
        link="https://www.digikey.com/en/products/detail/realsense/82635DSD421/24775599",
        ports=(Port("usb-c", (6.55, -15.36, 3.4), (0, -1, 0), "USB-C"),),
        holes=(
            *[Hole((x, 0, 0), (0, 0, 1), 2.5, "M3 thread, 0.5 N.m at most") for x in (-43.5, 43.5)],
            *[Hole((x, y, 0), (0, 0, 1), 3.1, "M3 clearance") for x in (-43.5, 43.5) for y in (-12, 12)],
        ),
        rooms=lambda: [
            Room("sees 75 x 50 degrees, left", view((25, 0, 7.2), 75, 50, wide=(5.5, 5.5))),
            Room("sees 75 x 50 degrees, right", view((-25, 0, 7.2), 75, 50, wide=(5.5, 5.5))),
            Room("light from the projector", view((-0.3, 0, 5.0), 75, 50, wide=(3, 3))),
            Room("right-angle USB-C plug", box(0.3, 12.8, -28, -15.4, 0.1, 6.7)),
        ],
    )


# ---------------------------------------------------------------- reSpeaker Flex: main board and ring of microphones
EARS_NOTE = "The board is 1.51 mm thick in the maker's 3D file and 1.2 mm in the drawing; drawn at 1.51."


def _ears_bodies():
    cans = [post(x, 11.8, 1.2, 7.8, 6.3) for x in (-25.2, -12.15)]
    y0, y1 = -26.1, 26.1
    return [
        Body("board", board(70.5, 52.2, 1.51, 1, [(x, y) for x in (-31.25, 31.25) for y in (-22.1, 22.1)], 3.3), BLACK, "board"),
        Body("USB-C socket", socket(-5.8, 3.2, y0 - 1.33, y0 + 5.9, 0, 3.4, "-y"), STEEL, "metal"),
        Body("USB plug, 4 pins", box(-26.6, -14.6, y0 + 0.3, y0 + 8.9, 0, 5.7), WHITE),
        Body("headphone jack", box(19.2, 25.7, y0, y0 + 12.6, 0, 5.3) + Pos(22.5, y0, 2.5) * Rot(90, 0, 0) * Cylinder(2.4, 2, align=(Align.CENTER, Align.CENTER, Align.MIN)), "#2c2d30"),
        Body("speaker plug", box(-23.9, -17.9, y1 - 5.3, y1 - 0.6, 0, 6.1), WHITE),
        Body("microphone ribbon socket", box(-7.75, 7.75, y1 - 5.9, y1, 0, 2.0), WHITE),
        Body("power terminal", box(14.3, 21.4, y1 - 7.4, y1, 0, 8.7), "#2f9e5b"),
        Body("cans", many(*cans, *[box(x - 3.3, x + 3.3, 8.3, 15.3, 0, 1.2) for x in (-25.2, -12.15)]), "#c5c8cc", "metal"),
        Body("sound chip", box(-13.2, -5.8, -6.2, 1.2, 0, 1), CHIP),
        Body("other chips", many(box(6, 11, -14, -9, 0, 1), box(-4, 1, 4, 9, 0, 1.2), box(27.1, 33.7, 10.6, 17.2, 0, 2.9)), CHIP),
        Body("buttons", many(box(4.9, 9.4, y0, y0 + 3, 0, 1.8), box(11.7, 16.2, y0, y0 + 3, 0, 1.8)), WHITE),
    ]


EARS_LINK = "https://files.seeedstudio.com/wiki/reSpeaker_flex/reSpeaker_xvf3800_flex_Separate_2d.dxf"
FLEX_PRICE = 62.73  # both boards and the ribbon


@cache
def ears_board():
    """Main board of the reSpeaker Flex XVF3800."""
    y0, y1 = -26.1, 26.1
    return Part(
        id="ears_board",
        name="Hearing and voice board",
        kind="bought",
        layer="electronics",
        purpose="Cleans up what the microphones hear, removes the robot's own voice, and drives the speaker.",
        bodies=_ears_bodies,
        shape=Shape(
            "maker drawing",
            EARS_LINK,
            0.4,
            "Heights are measured on the maker's 3D file. The ribbon socket and the green terminal are missing there and come from the drawing. The file also shows a 4-pin header 9 mm tall that the maker's photo doesn't have, so it is left out. " + EARS_NOTE,
        ),
        grams=20,  # guess: not published
        maker="Seeed reSpeaker Flex XVF3800 Circular-4, 100005504",
        price=FLEX_PRICE,
        link="https://www.robotshop.com/products/respeaker-flex-xvf3800-circular-4-ai-powered-microphone-array-for-robotics-embedded-applications",
        ports=(
            Port("usb-c", (-1.3, y0 - 1.33, 1.6), (0, -1, 0), "USB-C"),
            Port("usb", (-20.6, y0 + 0.3, 2.9), (0, -1, 0), "PH2.0 4-pin, locking", ("5 V", "D-", "D+", "GND")),
            Port("speaker", (-20.9, y1 - 3.0, 6), (0, 0, 1), "PH2.0 2-pin"),
            Port("microphones", (0, y1, 1), (0, 1, 0), "ribbon, 24-pin 0.5 mm"),
            Port("power", (17.8, y1, 4), (0, 1, 0), "screw terminal, 5 or 12 V"),
        ),
        holes=tuple(Hole((x, y, 0), (0, 0, 1), 3.3, "M3 clearance") for x in (-31.25, 31.25) for y in (-22.1, 22.1)),
        rooms=lambda: [
            Room("USB plug, 4 pins, and its wires", box(-26.6, -14.6, y0 - 7, y0, 0, 7)),  # JST's drawing: the plug sticks out 2 mm, then the wires bend
            Room("speaker plug and its wires", box(-24.4, -17.4, y1 - 6, y1 - 0.4, 6, 14)),
            Room("ribbon, bending away", box(-6.5, 6.5, y1, y1 + 6, 0, 7)),
        ],
    )


def _ring_bodies():
    spots = [(-31.25, 0), (15.625, 27.06), (15.625, -27.06)]
    mics = [(x, y) for x in (-22, 22) for y in (-22, 22)]
    ring = post(0, 0, -1.51, 0, 72.5) - post(0, 0, -2, 1, 52.5) - [post(x, y, -2, 1, 3.3) for x, y in spots] - [post(x, y, -2, 1, 0.6) for x, y in mics]
    return [
        Body("ring", ring, BLACK, "board"),
        Body("microphones", many(*[Pos(x, y, 0.7) * Rot(0, 0, 45) * Box(4, 3.0, 1.39) for x, y in mics]), "#cfae5e", "metal"),
        Body("ribbon socket", box(28.1, 33.8, -7.75, 7.75, 0, 2.05), WHITE),
        Body("chip", Pos(26.5, -15, 0.5) * Rot(0, 0, 45) * Box(4.5, 4.5, 1), CHIP),
    ]


@cache
def microphone_ring():
    """Ring with the four microphones. They hear through small holes in the back, so the back (-z) faces out."""
    return Part(
        id="microphone_ring",
        name="Microphone ring",
        kind="bought",
        layer="electronics",
        purpose="Four microphones that hear you and can tell which direction you are in.",
        bodies=_ring_bodies,
        shape=Shape(
            "maker drawing",
            "https://files.seeedstudio.com/wiki/reSpeaker_flex/reSpeaker_xvf3800_flex_circular_2d.dxf",
            0.3,
            "That the sound goes in through the back is drawn (four 0.6 mm holes). The chip is placed from the maker's photo. " + EARS_NOTE,
        ),
        grams=6,  # guess: not published
        maker="part of the Seeed reSpeaker Flex XVF3800 Circular-4",
        price=0,  # comes with the board
        link="https://wiki.seeedstudio.com/respeaker_flex_introduction/",
        ports=(Port("ribbon", (33.8, 0, 1), (1, 0, 0), "ribbon, 24-pin 0.5 mm, 200 mm long"),),
        holes=tuple(Hole((x, y, 0), (0, 0, 1), 3.3, "M3 clearance") for x, y in ((-31.25, 0), (15.625, 27.06), (15.625, -27.06))),
        rooms=lambda: [
            Room("sound comes in", post(0, 0, -5, -1.51, 72.5) - post(0, 0, -6, 0, 52.5)),
            Room("ribbon, bending away", box(33.8, 41, -6.5, 6.5, 0, 6)),
        ],
    )


def _speaker_bodies():
    case = extrude(RectangleRounded(60, 33, 1.5), -17.8)
    ears = []
    for s in (1, -1):
        ears.append(box(*sorted((s * 29, s * 41.75)), -2.65, 11.35, -8.9, -6.8) - post(s * 36, 4.35, -10, -6, 6.8))
        side = make_face(Polyline((s * 29, 0, -8.9), (s * 38.2, 0, -8.9), (s * 38.2, 0, -10.3), (s * 30, 0, -13.8), (s * 29, 0, -13.8), close=True))
        ears += [Pos(0, y, 0) * extrude(side, 0.65, both=True) for y in (-2, 10.7)]
    cone = extrude(RectangleRounded(37, 24.6, 12.2), 0.1)
    return [Body("case", case.fuse(*ears), BLACK), Body("cone under the cloth", Pos(0, 0, -0.1) * cone, "#2a2c30")]


@cache
def speaker():
    """Same Sky's closed 4 ohm, 2 W speaker. Origin in the middle of its cloth front; its two ears sit 4.35 mm off its middle."""
    return Part(
        id="speaker",
        name="Speaker",
        kind="bought",
        layer="electronics",
        purpose="The robot's voice, music and sounds.",
        bodies=_speaker_bodies,
        shape=Shape(
            "maker drawing",
            "https://www.sameskydevices.com/product/resource/ces-603318-24pm.pdf",
            0.5,
            "How thick the ears and their ribs are is measured off the drawing. The two rubber rings in the ears are left out: take them out, the head holds the case itself. "
            "Its wire is 65 mm long with a JST GH plug, so it needs a longer one with a PH plug for the hearing board. It gets quiet below about 500 Hz. "
            "The hearing board's echo canceling was tuned for the Seeed 114993346 (50 x 45 x 22 mm, 5 W, $2.00): buy one too, and compare the two.",
        ),
        grams=27,
        maker="Same Sky CES-603318-24PM",
        price=7.42,
        link="https://www.digikey.com/en/products/detail/same-sky-formerly-cui-devices/CES-603318-24PM/10821311",
        ports=(Port("wire", (0, 0, -17.8), (0, 0, -1), "JST GH 2-pin on its own 65 mm wire"),),
        holes=tuple(Hole((x, 4.35, -6.8), (0, 0, 1), 6.8, "through the ear") for x in (-36, 36)),
        rooms=lambda: [Room("sound goes out", extrude(RectangleRounded(37, 24.6, 12.2), 5))],
    )


# ---------------------------------------------------------------- eyes
def _amoled_bodies():
    holes = [(15.87, 0), (-10.8, 11.04), (-10.8, -11.04)]
    return [
        Body("glass", post(0, 0, -1.3, 0, 36.4), "#0a0b0d", "glass"),
        Body("lit circle", post(0, 0, 0, 0.02, 33.75), "#101216", "glow"),
        Body("screen", post(0, 0, -2.7, -1.3, 36.3), "#15161a"),
        Body("frame", post(0, 0, -5.3, -2.7, 36.5) - [post(x, y, -5.4, -4, 2.2) for x, y in holes], "#3a3c40", "metal"),
        Body("screen ribbon", box(-5, 5, 17.0, 18.97, -3.5, -2.9), "#b5772c"),
        Body("board", post(0, 0, -6.5, -5.3, 36.4) - [post(x, y, -7, 0, 2.2) for x, y in holes], BLUE, "board"),
        Body("standoffs", many(*[post(x, y, -10, -6.5, 3.5) - post(x, y, -11, -6, 2.0) for x, y in holes]), BRASS, "metal"),
        Body("USB-C socket", socket(-4.79, 4.79, -18.72, -11.2, -9.75, -6.5, "-y"), STEEL, "metal"),
        Body("12-pin socket", box(-7.17, 7.17, 8.64, 13.74, -9.53, -6.5), WHITE),
        Body("battery and speaker sockets", many(*[box(-16.05, -10.5, *sorted((s * 0.81, s * 8.93)), -11.3, -6.5) for s in (1, -1)]), WHITE),
        Body("processor", box(3.3, 10.5, -3.8, 3.4, -7.5, -6.5), CHIP),
        Body("chips", many(box(-4.6, -1.2, -2, 1.5, -7.4, -6.5), box(-3.6, -0.5, 5.0, 8.1, -7.4, -6.5), box(1.4, 4.3, 5.1, 7.7, -7.6, -6.5)), CHIP),
        Body("buttons", many(box(13.9, 18.28, 2.3, 7.8, -8.3, -6.5), box(9.9, 14.6, 8.8, 13.6, -8.3, -6.5)), WHITE),
        Body("microphone", box(-9.6, -5.3, -16.6, -12.65, -7.5, -6.5), STEEL, "metal"),
    ]


@cache
def amoled_eye():
    """Waveshare's 1.32 inch AMOLED. Seen from the front with the USB socket down; origin in the middle of the glass."""
    return Part(
        id="amoled_eye",
        name="Eye screen",
        kind="bought",
        layer="electronics",
        purpose="One of the robot's eyes: a round screen whose black is truly black.",
        bodies=_amoled_bodies,
        shape=Shape(
            "maker file",
            "https://files.waveshare.com/wiki/ESP32-S3-Touch-AMOLED-1.32/ESP32-S3-Touch-AMOLED-1.32-3dFile.rar",
            0.2,
            "Our own shape, measured on the maker's 3D file and drawing. The 10 mm depth on the maker's page goes to the screw posts: the battery and speaker sockets reach 11.3 mm. "
            "The processor and small chips are placed from the maker's photo.",
        ),
        grams=14,  # guess: the maker's 32.5 g seems to include its box
        maker="Waveshare ESP32-S3-Touch-AMOLED-1.32",
        price=21.99,
        link="https://www.waveshare.com/esp32-s3-touch-amoled-1.32.htm",
        ports=(
            Port("usb-c", (0, -18.72, -8.1), (0, -1, 0), "USB-C, for loading software"),
            Port("wires", (0, 13.74, -8.0), (0, 1, 0), "SH1.0 12-pin", ("GND", "VSYS 5 V", "3.3 V", "GPIO0", "GPIO1", "GPIO2", "SCL", "SDA", "D-", "D+", "TX", "RX")),
        ),
        holes=tuple(Hole((x, y, -6.5), (0, 0, -1), 2.0, "M2 thread") for x, y in ((15.87, 0), (-10.8, 11.04), (-10.8, -11.04))),
        rooms=lambda: [
            Room("must stay clear in front", post(0, 0, 0.02, 12, 33.75)),
            Room("12-pin plug and its wires", box(-7.4, 7.4, 13.74, 21, -10.5, -6.5)),
            Room("USB-C plug", box(-6.4, 6.4, -46, -18.72, -11.6, -4.6)),
        ],
    )


def _lcd_bodies():
    end = make_face(Polyline((-12.64, -13.26), (-4.96, -20.61), (4.96, -20.61), (12.64, -13.26), close=True))
    return [
        Body("touch glass", post(0, 0, -1.3, 0, 38.51), "#0a0b0d", "glass"),
        Body("lit circle", post(0, 0, 0, 0.02, 32.4), "#101216", "glow"),
        Body("screen", post(0, 0, -2.85, -1.3, 35.6), "#15161a"),
        Body("board", post(0, 0, -4.45, -2.85, 37.5) + extrude(Pos(0, 0, -4.45) * end, 1.6), BLUE, "board"),
        Body("USB-C socket", socket(-4.79, 4.79, -21.6, -14.07, -7.7, -4.45, "-y"), STEEL, "metal"),
        Body("12-pin socket", box(-7.5, 7.5, 7.8, 13.0, -7.45, -4.45), WHITE),
        Body("battery socket", box(-18.0, -12.5, -4.5, 2.3, -8.05, -4.45), WHITE),
        Body("processor", box(6.2, 13.3, -4.6, 2.5, -5.45, -4.45), CHIP),
        Body("chips", many(box(5.9, 11.2, -13.0, -7.7, -5.45, -4.45), box(-2.4, 1.5, -11.0, -9.0, -6.94, -4.45), box(-0.6, 2.0, 1.2, 4.4, -5.3, -4.45)), CHIP),
        Body("buttons", many(*[box(*sorted((s * 8.65, s * 13.3)), 9.2, 12.2, -6.95, -4.45) for s in (1, -1)]), WHITE),
    ]


@cache
def lcd_eye():
    """Waveshare's 1.28 inch touch LCD. Seen from the front with the USB socket down; origin in the middle of the glass."""
    return Part(
        id="lcd_eye",
        name="Eye screen, LCD",
        kind="bought",
        layer="electronics",
        purpose="The cheaper eye: a round screen whose black glows a little in the dark.",
        bodies=_lcd_bodies,
        shape=Shape(
            "maker file",
            "https://files.waveshare.com/wiki/RP2350-Touch-LCD-1.28/RP2350-Touch-LCD-1.28.step.zip",
            0.5,
            "Our own shape, measured on the maker's 3D file and drawing. The file leaves out the touch glass and the 12-pin and battery sockets. "
            "The glass is 38.51 mm wide by the drawing; its 1.3 mm thickness is a guess, taken from the maker's AMOLED eye. "
            "The two sockets are placed from the maker's photo, and their heights are guessed. The black corners of the glass beside the USB end are not drawn.",
        ),
        grams=8.3,  # the weight our parts list has used so far
        maker="Waveshare RP2350-Touch-LCD-1.28",
        link="https://www.waveshare.com/rp2350-touch-lcd-1.28.htm",
        ports=(
            Port("usb-c", (0, -21.6, -6.1), (0, -1, 0), "USB-C, for loading software"),
            Port(
                "wires",
                (0, 13.0, -6.0),
                (0, 1, 0),
                "SH1.0 12-pin",
                ("GND", "VSYS 5 V", "RUN", "BOOT", "GND", "ADC_AVDD", "GPIO16", "GPIO17", "GPIO18", "GPIO26", "GPIO27", "GPIO28"),
            ),
        ),
        rooms=lambda: [
            Room("must stay clear in front", post(0, 0, 0.02, 12, 32.4)),
            Room("12-pin plug and its wires", box(-7.7, 7.7, 13.0, 20.3, -8.4, -4.45)),
            Room("USB-C plug", box(-6.4, 6.4, -49, -21.6, -9.6, -2.6)),
        ],
    )


# ---------------------------------------------------------------- bumper sensor, headlamp, USB hub
def _bumper_bodies():
    pads = [(-5.08, 10.18 - 2.54 * i) for i in range(9)] + [(5.08, 2.56 - 2.54 * i) for i in range(4)]
    return [
        Body("board", board(12.7, 22.9, 1.02, 0.1, [(3.85, 8.95), (3.85, -8.95)], 2.18) - [post(x, y, -2, 1, 1.02) for x, y in pads], GREEN, "board"),
        Body("solder rings", many(*[post(x, y, 0, 0.04, 1.7) - post(x, y, -1, 1, 1.02) for x, y in pads]), BRASS, "metal"),
        Body("sensor", box(-3.25, 3.15, -1.55, 1.45, 0, 1.8), CHIP),
        Body("sensor windows", many(box(-0.85, 1.25, -0.75, 0.65, 1.8, 1.82), box(-2.1, -1.4, -0.4, 0.3, 1.8, 1.82)), "#3b2f4a", "glass"),
        Body("chips", many(box(-2.7, -1.0, 5.1, 8.0, 0, 1.1), box(0.5, 3.4, 3.8, 5.5, 0, 1.1), box(-3.4, 1.1, -7.6, -5.1, 0, 0.9)), CHIP),
    ]


@cache
def bumper_sensor():
    """Seen from the front with the two screw holes on the right. Origin in the middle of the board's front face."""
    return Part(
        id="bumper_sensor",
        name="Bumper sensor",
        kind="bought",
        layer="electronics",
        purpose="Measures the distance to what is close ahead in 64 spots, even in the dark, so the robot stops in time.",
        bodies=_bumper_bodies,
        shape=Shape(
            "maker drawing",
            "https://www.pololu.com/file/0J2032/vl53l8cx-carrier-dimensions.pdf",
            0.3,
            "The maker's 3D file agrees: 12.7 x 22.86 x 2.85 mm over all. The small chips are placed by eye from the drawing.",
        ),
        grams=0.7,  # without pins, product page
        maker="Pololu 3419 (VL53L8CX)",
        price=29.95,
        link="https://www.pololu.com/product/3419",
        ports=(
            Port("wires", (-5.08, 0, -1.02), (0, 0, -1), "9 solder holes, 2.54 mm", ("CORE/IOVDD", "AVDD", "VIN", "GND", "SDA", "SCL", "MISO", "CS", "INT")),
            Port("options", (5.08, -1.25, -1.02), (0, 0, -1), "4 solder holes, 2.54 mm", ("GND", "SPI/I2C", "LP", "SYNC")),
        ),
        holes=tuple(Hole((3.85, y, 0), (0, 0, 1), 2.18, "M2 clearance") for y in (8.95, -8.95)),
        rooms=lambda: [
            Room("sees 45 x 45 degrees", view((-0.05, -0.05, 1.83), 45, 45, wide=(5.4, 2.4))),
            Room("wires, soldered on", box(-6.35, -3.8, -11.45, 11.45, -7, -1.02)),
        ],
    )


def _headlamp_bodies():
    star = extrude(RegularPolygon(20 / 3**0.5, 6), -1.5) - [post(11.547 * cos(radians(60 * i)), 11.547 * sin(radians(60 * i)), -2, 1, 3.2) for i in range(6)]
    dome = Pos(0, 0, 2.6) * Cylinder(3, 2.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    cup = loft([Pos(0, 0, 1.0) * Circle(5.2), Pos(0, 0, 12) * Circle(10)]) - loft([Pos(0, 0, 0.99) * Circle(4.4), Pos(0, 0, 12.01) * Circle(9.2)])
    return [
        Body("metal star", star, "#d3d6d9", "metal"),
        Body("LED", post(0, 0, 0, 2.6, 8), WHITE),
        Body("LED lens", fillet(dome.edges().group_by(Axis.Z)[-1], 2.2), "#f4e9a8", "glass"),
        Body("reflector", cup, "#c9cdd2", "metal"),
        Body("solder pads", many(*[Pos(7 * cos(radians(a)), 7 * sin(radians(a)), 0.05) * Rot(0, 0, a) * Box(1.8, 2.6, 0.1) for a in (30, 150, 210, 330)]), BRASS, "metal"),
    ]


@cache
def headlamp():
    """A white LED on its metal star, with a small reflector. Origin in the middle of the star's front face."""
    return Part(
        id="headlamp",
        name="Headlamp",
        kind="bought",
        layer="electronics",
        purpose="Lights the way in the dark.",
        bodies=_headlamp_bodies,
        shape=Shape(
            "estimated",
            "https://cdn-shop.adafruit.com/datasheets/BL-HP20AxxxL.pdf",
            1.5,
            "The LED and its star are from the maker's drawing. The reflector, 20 mm wide and 12 mm tall, is a guess: none is chosen yet.",
        ),
        grams=5,  # guess: 1.3 g of aluminum, the LED and a plastic reflector
        maker="Adafruit 518",
        price=3.95,
        link="https://www.adafruit.com/product/518",
        ports=(Port("wires", (6.1, 3.5, 0.1), (0, 0, 1), "2 wires, soldered on", ("+", "-")),),
        rooms=lambda: [Room("light goes out", loft([Pos(0, 0, 12) * Circle(9.2), Pos(0, 0, 60) * Circle(37)]))],
    )


def _hub_bodies():
    corners = [(x, y) for x in (-13.26, 13.26) for y in (-7.66, 7.66)]
    pads = [(-8.89 + 2.54 * i, y) for i in range(8) for y in (-7.66, 7.66)] + [(-13.26, 3.81 - 2.54 * i) for i in range(4)]
    return [
        Body("board", board(31.6, 20.4, 1.6, 2.5, corners, 2.5) - [post(x, y, -2, 1, 1.0) for x, y in pads], "#1b1c1e", "board"),
        Body("solder rings", many(*[post(x, y, 0, 0.04, 1.8) - post(x, y, -1, 1, 1.0) for x, y in pads]), BRASS, "metal"),
        Body("USB-C socket", socket(9.1, 16.4, -4.47, 4.47, 0, 3.2, "+x"), STEEL, "metal"),
        Body("chip", box(-2.5, 1.5, -2, 2, 0, 0.8), CHIP),
        Body("small parts", many(box(-9.6, -7.6, -1.2, 1.2, 0, 1.3), box(-9.6, -7.6, 2.6, 5.0, 0, 1.3), box(5.2, 7.4, 1.2, 3.2, 0, 1.3), box(5.2, 7.4, -3.4, -1.4, 0, 1.3)), BEIGE),
    ]


@cache
def usb_hub():
    """Seen from above with the USB-C socket on the right. Origin in the middle of the board's top."""
    row = ("GND", "D-", "D+", "5 V") * 2
    return Part(
        id="usb_hub",
        name="USB hub",
        kind="bought",
        layer="electronics",
        purpose="Turns the Compute Module's one USB socket into four.",
        bodies=_hub_bodies,
        shape=Shape(
            "estimated",
            "https://www.adafruit.com/product/5997",
            0.8,
            "The shop gives 31.6 x 20.4 x 4.8 mm over all. Holes and parts are placed from its photo. The four ports are solder holes, not sockets.",
        ),
        grams=2.9,
        maker="Adafruit 5997 (CH334F)",
        price=4.95,
        link="https://www.adafruit.com/product/5997",
        ports=(
            Port("in, usb-c", (16.4, 0, 1.6), (1, 0, 0), "USB-C, or the 4 solder holes at the other end"),
            Port("out 3 and 1", (0, 7.66, 0), (0, 0, 1), "8 solder holes, 2.54 mm", row),
            Port("out 4 and 2", (0, -7.66, 0), (0, 0, 1), "8 solder holes, 2.54 mm", row),
        ),
        holes=tuple(Hole((x, y, 0), (0, 0, 1), 2.5, "M2.5, or M2 with room") for x in (-13.26, 13.26) for y in (-7.66, 7.66)),
        rooms=lambda: [Room("USB-C plug", box(16.4, 42, -6.2, 6.2, -1.9, 5.1)), Room("wires, soldered on", box(-15.8, 9, -10.2, 10.2, -6, -1.6))],
    )


# ---------------------------------------------------------------- the two other computers
def _pi4_bodies():
    usb = [_usb_pair(20.5, 33.6, 16.0), _usb_pair(2.5, 15.7, 16.0)]
    metal = [
        _pi_socket(6.75, 15.6, -1.1, 6.2, 0, 3.2, "-y"),  # USB-C
        _pi_socket(23.0, 29.2, -1.1, 6.6, 0, 3.0, "-y"),  # micro HDMI
        _pi_socket(36.4, 42.7, -1.1, 6.6, 0, 3.0, "-y"),
        _pi_socket(66.5, 88.0, 38.0, 53.5, 0.6, 13.5, "+x"),  # network
        _pi_box(-2.4, 12.5, 22, 34, -2.9, -1.4),  # memory card in its slot underneath
    ]
    x, y = _pi(8.36, 51.24)
    return [
        Body("board", board(85, 56, 1.4, 3, PI_HOLES), GREEN, "board"),
        Body("USB sockets", many(*[u[0] for u in usb]), STEEL, "metal"),
        Body("USB tongues", many(*[u[1] for u in usb]), "#2a62b8"),
        Body("metal sockets", many(*metal), STEEL, "metal"),
        Body("camera and screen sockets", many(_pi_box(45, 49, 0.4, 22.7, 0, 5.5), _pi_box(1.4, 5.4, 16.8, 39.3, 0, 5.5)), "#33343a"),
        Body("headphone jack", _pi_box(50.4, 57.6, -2.5, 12.5, 0, 6.0), BLACK),
        Body("processor", _pi_box(21.8, 36.8, 25, 40, 0, 2.4), STEEL, "metal"),
        Body("Wi-Fi", _pi_box(6.6, 17.4, 36.2, 49.2, 0, 1.6), "#c9ccd0", "metal"),
        Body("chips", many(_pi_box(39, 50.6, 25, 40, 0, 1.1), _pi_box(55.5, 63.5, 20, 28, 0, 1), _pi_box(59, 64, 44, 49, 0, 2.5)), CHIP),
        Body("heatsink", many(*[_pi_box(21.8 + 3 * i, 23.4 + 3 * i, 25, 40, 2.4, 10.4) for i in range(5)], _pi_box(21.8, 36.8, 25, 40, 2.4, 4)), "#33363b", "metal"),
        *header40(x, y, 8.5),
    ]


@cache
def raspberry_pi_4():
    """Raspberry Pi 4 with a small stick-on heatsink."""
    x, y = _pi(32.5, 52.5)
    return Part(
        id="raspberry_pi_4",
        name="Raspberry Pi 4",
        kind="bought",
        layer="electronics",
        purpose="The fallback for the main computer: slower, but it makes video in hardware and needs no fan.",
        bodies=_pi4_bodies,
        shape=Shape(
            "maker drawing",
            "https://pip-assets.raspberrypi.com/categories/545-raspberry-pi-4-model-b/documents/RP-008343-DS-1-raspberry-pi-4-mechanical-drawing.pdf",
            0.4,
            "The heights are printed on the drawing. Board thickness, the memory card slot and the heatsink (15 x 15 x 8 mm) are guessed.",
        ),
        grams=50,  # 46 g for the board as shops list it, plus a heatsink; not published by the maker
        maker="Raspberry Pi 4 Model B 2 GB",
        price=67.50,
        link="https://www.pishop.us/product/raspberry-pi-4-model-b-2gb/",
        ports=(
            Port("header", (_pi(8.36, 51.24) + (8.5,)), (0, 0, 1), "2 x 20 pins, 2.54 mm", PI_PINS),
            *[Port(f"usb {i + 1}", (45.5, v - 28, z), (1, 0, 0), "USB-A") for i, (v, z) in enumerate((v, z) for v in (9, 27) for z in (4.4, 12.0))],
            Port("camera", (*_pi(47, 11.5), 5.5), (0, 0, 1), "ribbon, 15-pin 1 mm"),
        ),
        holes=tuple(Hole((a, b, 0), (0, 0, 1), 2.7, "M2.5 clearance") for a, b in PI_HOLES),
        rooms=lambda: [
            Room("header plug: a flat 40-wire cable, 15 mm above the board", box(x - 27.5, x + 27.5, y - 3.2, y + 3.2, 2.5, 15)),
            Room("right-angle USB-A plugs", _pi_box(88, 106, 2.5, 33.6, 0.4, 16.0)),
            Room("camera cable, bending away", _pi_box(43, 50, 2.5, 20.5, 5.5, 14)),
        ],
    )


def _cm5_bodies():
    legs = [(x, y) for x in (-24, 24) for y in (-16.5, 16.5)]
    module = Pos(0, 0, -5.25) * board(55, 40, 1.24, 3, legs, 2.7)
    fins = [box(-28 + 4.4 * i, -26.2 + 4.4 * i, -20.5, 20.5, -19.2, -10.6) for i in range(13)]
    x, y = -24.13, -1.47
    return [
        Body("carrier board", board(56, 41, 1.25, 3), BLUE, "board"),
        Body("USB-A socket", socket(11.5, 26.0, 7.9, 22.4, 0, 7.55, "+y", deep=9), STEEL, "metal"),
        Body("USB tongue", box(13.2, 24.3, 13, 21, 3.9, 5.8), "#2a62b8"),
        Body("network socket", socket(10.1, 26.5, -23, -7, -1.25, 9.5, "-y", deep=11), STEEL, "metal"),
        Body("mini HDMI socket", socket(-26.4, -14.5, 12.3, 20.9, 0, 3.2, "+y"), BRASS, "metal"),
        Body("USB-C socket", socket(-25.6, -15.6, -21.7, -14.1, 0, 3.22, "-y"), STEEL, "metal"),
        Body("headphone jack", box(-28, -16, -10.6, -4.2, 0, 4.73), BLACK), Body("headphone tip", box(-29.1, -28, -9.6, -5.2, 0.1, 4.5), BLACK),
        Body("camera sockets", many(box(-8.3, 8.4, 14.4, 18.8, 0, 2.0), box(-8.3, 8.4, 6.6, 10.7, 0, 2.0)), "#33343a"),
        Body("fan plug", box(3.3, 8.7, -19.7, -15.7, 0, 3.4), WHITE),
        Body("chips", many(box(-6.2, 8.9, -12, -4.9, 0, 5.0), box(-15, -10.5, -9.5, -4.5, 0, 1), box(-22.8, -18, 3, 7.6, 0, 3)), CHIP),
        Body("header holes", many(*[post(x + 2.54 * i, y + 2.54 * j, 0, 0.05, 1.7) - post(x + 2.54 * i, y + 2.54 * j, -1, 1, 1.0) for i in range(20) for j in range(2)]), BRASS, "metal"),
        Body("connectors between the boards", many(box(-13, 9, 15.7, 19.3, -5.25, -1.25), box(-13, 9, -19.3, -15.7, -5.25, -1.25)), BLACK),
        Body("Compute Module 5", module, GREEN, "board"),
        Body("processor", box(-4, 13, -11.5, 5.5, -8.69, -6.49), STEEL, "metal"),
        Body("cooler", many(box(-28, 28, -20.5, 20.5, -10.6, -8.69).fuse(*fins)), "#2b2d31", "metal"),
    ]


@cache
def compute_module_5():
    """Compute Module 5 with its cooler under Waveshare's CM5-NANO-B carrier. Origin in the middle of the carrier's plug side."""
    return Part(
        id="compute_module_5",
        name="Compute Module 5 on a small carrier",
        kind="bought",
        layer="electronics",
        purpose="The compact choice for the main computer: as fast as the Pi 5 on two thirds of the floor, but with one USB socket.",
        bodies=_cm5_bodies,
        shape=Shape(
            "estimated",
            "https://www.waveshare.com/img/devkit/CM5-NANO-B/CM5-NANO-B-details-size.jpg",
            1.5,
            "The carrier is measured on Waveshare's 3D file, which leaves out the network, HDMI and camera sockets: those are read off the maker's photo with guessed heights. "
            "The module follows Raspberry Pi's file and datasheet. Its cooler is 56 x 41 x 12.7 mm by its brief. Guessed: 4 mm between the boards (it may be 1.5) and that the cooler's 12.7 mm count from the module's board.",
        ),
        grams=68,  # module 13 g, carrier 19 g and cooler 36 g, all from sellers; another seller says 10 g for the cooler
        maker="Raspberry Pi Compute Module 5 4 GB wireless, Waveshare CM5-NANO-B, passive cooler SC1752",
        price=218.95,  # the module only comes in its $195 kit at the moment
        link="https://www.pishop.us/product/raspberry-pi-compute-module-5-development-kit-us-rev-2/",
        ports=(
            Port("usb 1", (18.8, 22.4, 3.8), (0, 1, 0), "USB-A"),
            Port("camera 0", (0, 18.8, 1), (0, 1, 0), "ribbon, 22-pin 0.5 mm"),
            Port("camera 1", (0, 10.7, 1), (0, 1, 0), "ribbon, 22-pin 0.5 mm"),
            Port("header", (-24.13, -1.47, 0), (0, 0, 1), "2 x 20 solder holes, 2.54 mm; pin 1's place not confirmed", PI_PINS),
            Port("fan", (6, -19.7, 1.7), (0, -1, 0), "SH1.0 4-pin"),
        ),
        rooms=lambda: [
            Room("right-angle USB-A plug", box(10.5, 27.5, 22.4, 40.4, 0, 9)),
            Room("camera cable", box(-6, 6, 18.8, 26, 0, 7)),
            Room("wires on the header", box(-26, 26, -3.5, 3, 0, 6)),
            Room("air for the cooler", box(-28, 28, -20.5, 20.5, -24.5, -19.2)),
        ],
    )
