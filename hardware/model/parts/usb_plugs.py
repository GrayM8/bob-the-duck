"""The plugs of the three thin USB cables in the head. ../../power-board/review/head-5v.md says how they are made.

Origin: at the mouth of the socket it sits in, in the middle; x along its wide side, z out of the socket. Only what stands
out of the socket is drawn.
"""

from functools import cache

from build123d import Box, Pos

from core import Body, Part, Port, Shape

BLACK = "#1d1e21"
LOW_OUT = 12.0  # mm that the plug we solder stands out: 9 of metal and solder tails, then half the cable, which lies across the tails, and glue
TAILS = 9.7  # mm from the socket to the middle of that cable
STRAIGHT = (12.4, 6.6, 22.0)  # wide, thick, out of the socket. 22 is all the room there is in front of the antennas' board
ANGLED = (29.0, 7.0, 12.0)  # along the cable, thick, out of the socket
ANGLED_TIP = 6.0  # mm from the plug's middle to its end without a cable
ARRIVAL = "Measure it when it arrives."


def block(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


@cache
def low_a() -> Part:
    return Part(
        "usb_low_a", "Low USB-A plug", "bought", "wire", "Joins a thin USB cable to the computer. Soldered on by hand, because no finished plug is this short. The cable leaves it sideways, so it needs no bend behind it.",
        lambda: [Body("plug", block(-6.5, 6.5, -2.75, 2.75, 0, LOW_OUT), BLACK)],
        Shape("estimated", "https://www.adafruit.com/product/1827", 1.0, "The shop gives 21 x 12 x 4.5 mm for the metal plug, and 12 mm of that go into the socket. 0.5 mm more all round and 3 mm behind are for the cable, hot glue and shrink tube. " + ARRIVAL),
        2, maker="Adafruit 1827, without its shell", price=0.95, link="https://www.adafruit.com/product/1827",
        ports=(Port("cable", (1, 0, TAILS - 0.7), (0.68, 0.25, 0.69), "4 solder joints"), Port("cable, thin side", (0, 1, TAILS), (0, 1, 0), "4 solder joints")),  # one or the other
    )  # fmt: skip


@cache
def straight_c() -> Part:
    wide, thick, out = STRAIGHT
    return Part(
        "usb_straight_c", "Straight USB-C plug", "bought", "wire", "The end of the antennas' USB cable.",
        lambda: [Body("plug", block(-wide / 2, wide / 2, -thick / 2, thick / 2, 0, out), BLACK)],
        Shape("estimated", "https://www.cdw.com/product/4xem-3ft-usb-c-to-usb-a-cable-usb-2.0-480-mbps-charge-and-sync/9045936", 3.0, "The shop gives no sizes. 12.4 x 6.6 mm is the most that the USB standard allows. A body longer than 22 mm doesn't fit in front of the little board. " + ARRIVAL),
        3, maker="4XEM 4XUSBCUSB2A3, one end of it", price=0, link="https://www.cdw.com/product/4xem-3ft-usb-c-to-usb-a-cable-usb-2.0-480-mbps-charge-and-sync/9045936",
        ports=(Port("cable", (0, 0, out), (0, 0, 1), "molded on"),),
    )  # fmt: skip


@cache
def angled_c() -> Part:
    long, thick, out = ANGLED
    return Part(
        "usb_angled_c", "Angled USB-C plug", "bought", "wire", "The end of the depth camera's USB cable.",
        lambda: [Body("plug", block(-ANGLED_TIP, long - ANGLED_TIP, -thick / 2, thick / 2, 0, out), BLACK)],
        Shape("estimated", "https://www.startech.com/en-us/cables/r2acr-30c-usb-cable", 2.0, "29 x 12 mm is what a shop gives for the sister cable with USB-C at both ends. The thickness is guessed. " + ARRIVAL),
        5, maker="StarTech USB2AC1MR, one end of it", price=0, link="https://www.cdw.com/product/startech-1m-usb-to-usb-c-right-angle/4700985",
        ports=(Port("cable", (long - ANGLED_TIP, 0, out / 2), (1, 0, 0), "molded on"),),
    )  # fmt: skip


ALL = (low_a, straight_c, angled_c)
