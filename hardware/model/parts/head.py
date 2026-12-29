"""The electronics in the robot's head: computers, camera, depth sensors, eyes, ears and voice.

Every board lies flat in its own frame: its middle at x = y = 0, the face with the plugs (or the lens) at z = 0,
looking up along +z. Numbers without a comment come from the maker's drawing named in the part's `shape`.
"""

from functools import cache
from math import radians, tan

from build123d import Align, Box, Compound, Cylinder, Pos, Rectangle, RectangleRounded, Rot, extrude, loft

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
        _pi_box(65.23, 68.23, 49.0, 54.99, 0, 4.4),  # fan plug; height guessed from the two below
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


def _cooler_bodies():
    """The Active Cooler sits on the board of the Pi 5, in the board's frame. Drawn from the maker's photo."""
    plate = _pi_box(5.5, 60.0, 8.6, 47.5, 2.6, 4.6) + _pi_box(0.5, 10, 6.5, 13, 2.6, 4.6) + _pi_box(56, 64.4, 43, 49, 2.6, 4.6)
    plate -= _pi_box(-1, 24.4, 33.5, 60, 0, 9)  # clear of the Wi-Fi chip
    fins = [_pi_box(x, x + 1.4, y, y + 4, 4.6, 12.6) for x in (39.5, 43.2, 46.9, 50.6, 54.3, 58.0) for y in (10, 17, 24, 31, 38)]
    fx, fy = _pi(22.5, 24.5)
    fan = _pi_box(7.5, 37.5, 9.5, 39.5, 4.6, 12.6) - post(fx, fy, 11, 14, 22)
    fan -= _pi_box(-1, 24.4, 33.5, 60, 0, 6.5)
    pins_ = [post(*_pi(x, y), -3.3, 9.0, 2.6) + post(*_pi(x, y), 9.0, 11.5, 6) for x, y in ((3.5, 9.5), (61.5, 46.5))]
    return [
        Body("cooler plate", plate, "#d3d6d9", "metal"),
        Body("fins", many(*fins), "#d3d6d9", "metal"),
        Body("fan case", fan, "#d3d6d9", "metal"),
        Body("fan wheel", post(fx, fy, 10.4, 12.2, 21), BLACK),
        Body("push pins", many(*pins_), WHITE),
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
        rooms.append(Room("air into the fan", post(*_pi(22.5, 24.5), 12.6, 20, 30)))
        rooms.append(Room("air out of the fins", _pi_box(39, 60, 8, 46, 12.6, 16)))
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
            "Heights are read off the side view, which is to scale; only some carry a number. The maker calls the drawing approximate. "
            "The cooler is estimated from a photo: no drawing of it was found, and its 12.6 mm height above the board could be 2 mm off.",
        ),
        grams=50 + (29 if cooler else 0),  # board: shops say 62 to 64 g, probably with its box; not published. Cooler: Waveshare's page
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
