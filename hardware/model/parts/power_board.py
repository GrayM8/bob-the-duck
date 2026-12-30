"""Our own power board: fuse, electronic switches, servo sockets, servo data, battery monitor and charging guard.

Origin in the middle of the board's top face. x points to the robot's front, y to its left, z up, as it sits in the robot.
Where its parts sit comes from hardware/power-board/layout.py, the same file the board itself is made from.
"""

import runpy
from functools import cache
from math import cos, radians, sin
from pathlib import Path

from build123d import Polygon, Pos, Rot, fillet
from core import Body, Hole, Part, Port, Room, Shape

from parts import motion, power
from parts.motion import box, join, rod, slab

SOURCE = "https://github.com/GrayM8/bob-the-duck/tree/main/hardware/power-board"
LAYOUT = runpy.run_path(str(Path(__file__).parents[2] / "power-board" / "layout.py"))
WIDE, DEEP = LAYOUT["SIZE"]  # side to side, front to back
THICK = 1.6
HOLDER = 16.0, 6.73, 7.37  # the fuse's closed holder, Keystone 3568: long, wide, tall. The fuse rests on top of it
LOWEST = 2.2  # how far the tallest part under the board reaches down
WIRE_TOP = 6.0  # the battery's wires loop this high before they go down through the board
GREEN, BLACK, WHITE, STEEL, GOLD, TAN = "#1d5c3f", "#1b1c1f", "#efe9d9", "#c3c7cc", "#d9b65c", "#a5866a"

# Socket on the board -> port of this part
SERVOS = {"J3": "left hip", "J4": "left knee", "J5": "right hip", "J6": "right knee", "J7": "neck"}
TAIL = ("charger plus", "plug sensor", "switch in", "charger minus", "switch ground", "switch out")
HEAD = ("head plus", "head minus")  # two pins and two wires each, side by side

# How far lying parts reach to each side along and across, and how tall they are. From KiCad's own 3D shapes, or its pads
SMALL = {
    "R0603": (1.6, 0.8, 0.45), "C0603": (1.6, 0.8, 0.8), "R1206": (3.2, 1.6, 0.55), "C1206": (3.2, 1.6, 1.6), "SMA": (4.4, 2.7, 2.2), "SMB": (4.4, 3.6, 2.15), "SMC": (7.0, 5.9, 2.31),
    "LED": (1.6, 0.8, 0.8), "SOD": (2.8, 1.6, 1.26), "SC70": (2.1, 2.0, 1.1), "SOT23": (2.8, 2.9, 1.45), "QFN4": (4, 4, 1.0), "MSOP": (4.9, 3, 1.1), "VSSOP": (3.1, 2, 0.9), "HTSSOP": (6.4, 5, 1.2), "SO8": (6.15, 5.15, 1.1),
}
KINDS = {
    "Q1": "SO8", "D1": "SMB", "D2": "SMA", "D3": "LED", "D4": "SMC", "D5": "SMA", "D6": "LED", "D7": "SOT23", "D8": "SOD", "D9": "SOD", "D10": "SOD", "Q2": "SC70", "U1": "QFN4", "U2": "QFN4", "U3": "HTSSOP",
    "U4": "QFN4", "U5": "SC70", "U6": "MSOP", "U7": "SC70", "U8": "SC70", "U9": "SC70", "U10": "SC70", "U11": "VSSOP", "R2": "R1206", "F2": "R1206", "F3": "R1206", "L1": "C0603",
    **dict.fromkeys(("C2", "C3", "C7", "C13", "C14", "C16"), "C1206"), **dict.fromkeys(("R26", "R27", "R28", "R29", "R30", "F4", "F5", "F6", "F7", "F8"), "R1206"),
}  # fmt: skip


def spot(x, y):
    """From the layout's corner, x to the right and y to the back, to this part's frame."""
    return DEEP / 2 - y, WIDE / 2 - x


def local(ref, u, v):
    """A place on a part, in its own pad pattern, in this part's frame. For parts on top."""
    x, y, turn = LAYOUT["TOP"][ref]
    c, s = cos(radians(turn)), sin(radians(turn))
    return spot(x + u * c + v * s, y - u * s + v * c)


def servo_place(ref):
    """The middle pin, and how to turn a socket there: its x runs from data to ground."""
    return local(ref, 2.5, 0), LAYOUT["TOP"][ref][2] + 90


def lying_socket(ref, columns):
    """A Micro-Fit socket that opens to the back."""
    wide = 3 * columns + 1.24
    (x0, y0), (x1, y1) = local(ref, 1.5 * (columns - 1) - wide / 2, -8.97), local(ref, 1.5 * (columns - 1) + wide / 2, 1.04)
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    shell = box(x0, x1, y0, y1, 0, 8.0) - box(x0 - 1, x1 - 2, y0 + 0.9, y1 - 0.9, 0.9, 7.1)
    pins = []
    for row in range(2):
        for column in range(columns):
            x, y = local(ref, 3 * column, 3 * row)
            pins += [box(x0 + 1.5, x + 0.3, y - 0.32, y + 0.32, 2.2 + 3 * row, 2.84 + 3 * row), box(x - 0.3, x + 0.3, y - 0.32, y + 0.32, -THICK - 1.5, 2.84 + 3 * row)]
    peg = local(ref, 1.5 * (columns - 1), -4.32)
    return shell + rod(*peg, 2.9, -THICK - 0.8, 0.5), pins


def standing_socket(ref, wide, deep, tall):
    x, y, _ = LAYOUT["TOP"][ref]
    x, y = spot(x, y)
    return box(x - deep / 2, x + deep / 2, y - wide / 2, y + wide / 2, 0, tall) - box(x - deep / 2 + 0.6, x + deep / 2 - 0.6, y - wide / 2 + 0.6, y + wide / 2 - 0.6, 1.2, tall + 1)


@cache
def bodies():
    drill = [rod(*spot(x, y), 3.2, -3, 1) for x, y in LAYOUT["HOLES"]]
    fuse_at = local("F1", 4.96, 1.7)
    lead = [(local("J1", u, 0), local("J1", u, -3.9)) for u in (-3, 3)]
    drill += [rod(*hole, 2.8, -3, 1) for hole, _ in lead]
    outline = Polygon((-DEEP / 2, -WIDE / 2), (DEEP / 2, -WIDE / 2), (DEEP / 2, WIDE / 2), (-DEEP / 2, WIDE / 2), align=None)
    sheet = slab(fillet(outline.vertices(), 2), -THICK, 0) - drill

    shells, metal, chips, small, cans, foot = [], [], [], [], [], []
    for ref in SERVOS:
        (x, y), turn = servo_place(ref)
        shell, pins = motion.servo_socket(legs=2.8)
        shells.append(Pos(x, y, motion.SOCKET_TALL) * Rot(0, 0, turn) * shell)
        metal.append(Pos(x, y, motion.SOCKET_TALL) * Rot(0, 0, turn) * pins)
    dark = []
    for ref, columns in (("J8", 3), ("J2", 2)):
        shell, pins = lying_socket(ref, columns)
        dark.append(shell)
        metal += pins
    shells += [standing_socket("J9", 8.24, 4.25, 4.2), standing_socket("J10", 6.0, 2.9, 4.25)]

    for ref in ("C11", "C12"):
        x, y = spot(*LAYOUT["TOP"][ref][:2])
        cans.append(rod(x, y, 8.0, 1.0, 10.4))
        foot.append(box(x - 4.15, x + 4.15, y - 4.15, y + 4.15, 0, 1.0))
    for side, places in ((1, LAYOUT["TOP"]), (-1, LAYOUT["BACK"])):
        for ref, (x, y, turn) in places.items():
            if ref[0] == "J" or ref[:2] == "TP" or ref in ("C11", "C12", "F1"):
                continue
            along, across, tall = SMALL[KINDS.get(ref, "R0603" if ref[0] == "R" else "C0603")]
            if turn % 180 == 0:
                along, across = across, along  # this part's x runs to the front, across a part that isn't turned
            x, y = spot(x, y)
            z = (0, tall) if side > 0 else (-THICK - tall, -THICK)
            (chips if ref[0] in "UQD" else small).append(box(x - along / 2, x + along / 2, y - across / 2, y + across / 2, *z))
    x, y = spot(*LAYOUT["TOP"]["JP1"][:2])
    small.append(box(x - 1.1, x + 1.1, y - 0.75, y + 0.75, 0, 0.05))

    (long, wide, tall), (x, y) = HOLDER, fuse_at
    fuse = power.fuse().bodies()
    turn = Pos(x, y, tall) * Rot(0, 0, 90)
    holder = box(x - wide / 2, x + wide / 2, y - long / 2, y + long / 2, 0, tall) - [box(x - 1.9, x + 1.9, y + s * 4.05 - 2, y + s * 4.05 + 2, 0.8, tall + 1) for s in (-1, 1)]
    metal += [rod(*local("F1", u, v), 1.5, -THICK - 1.19, 0) for u in (0, 9.92) for v in (0, 3.4)]

    red, black = (join([rod(*hole, power.WIRE_18, -THICK - 8, WIRE_TOP), rod(*pad, power.WIRE_18, 0, WIRE_TOP), rod(*pad, 1.2, -THICK - 1.2, 0),
                        box(min(hole[0], pad[0]), max(hole[0], pad[0]), hole[1] - power.WIRE_18 / 2, hole[1] + power.WIRE_18 / 2, WIRE_TOP - power.WIRE_18, WIRE_TOP)]) for hole, pad in lead)
    return [
        Body("board", sheet, GREEN, "board"),
        Body("servo sockets and cable sockets", join(shells), WHITE),
        Body("head and tail sockets", join(dark), BLACK),
        Body("contacts", join(metal), STEEL, "metal"),
        Body("fuse holder", holder, BLACK),
        Body("fuse", turn * fuse[0].solid, fuse[0].color),
        Body("fuse blades", turn * fuse[1].solid, fuse[1].color, "metal"),
        Body("capacitor cans", join(cans), STEEL, "metal"),
        Body("capacitor feet", join(foot), BLACK),
        Body("chips", join(chips), BLACK),
        Body("small parts", join(small), TAN),
        Body("battery wire, plus", red, power.RED, "rubber"),
        Body("battery wire, minus", black, power.WIRE_BLACK, "rubber"),
    ]


def rooms():
    mouth, reach = motion.SOCKET_TALL, motion.PLUG_OUT + motion.SOCKET_DEEP + 2
    out = []
    for ref, name in SERVOS.items():
        (x, y), turn = servo_place(ref)
        out.append(Room(f"{name} plug on its way in", Pos(x, y, 0) * Rot(0, 0, turn) * box(-5, 5, -3.2, 1.9, mouth, mouth + reach)))
    back = -DEEP / 2 - 1.5
    out += [Room(f"{name} plug and its latch", box(back - 25, back, *sorted((y - wide / 2, y + wide / 2)), 0, 10.3)) for name, y, wide in (("tail", local("J8", 3, 0)[1], 10.3), ("head", local("J2", 1.5, 0)[1], 7.3))]
    out += [Room(name, box(x - 4, x + 4, y - 5, y + 5, 4.3, 16)) for name, (x, y) in (("USB plug", spot(*LAYOUT["TOP"]["J9"][:2])), ("sensor plug", spot(*LAYOUT["TOP"]["J10"][:2])))]
    x, y = local("F1", 4.96, 1.7)
    return [*out, Room("fingers on the fuse", box(x - 5, x + 5, y - 6, y + 6, HOLDER[2] + 9, HOLDER[2] + 26))]


def ports():
    found = []
    for ref, name in SERVOS.items():
        (x, y), turn = servo_place(ref)
        found.append(Port(name, (x, y, motion.SOCKET_TALL), (0, 0, 1), "Molex 5264 3-pin", motion.PLUG_PINS, row=(round(cos(radians(turn))), round(sin(radians(turn))), 0)))
    for i, name in enumerate(TAIL):  # pins 1 to 3 below, 4 to 6 above
        x, y = local("J8", 3 * (i % 3), -8.97)
        found.append(Port(name, (round(x, 3), round(y, 3), 2.5 + 3 * (i // 3)), (-1, 0, 0), "Micro-Fit 3.0, 6 pins", (str(i + 1),)))
    for i, name in enumerate(HEAD):
        x, y = local("J2", 1.5, -8.97)
        found.append(Port(name, (round(x, 3), round(y, 3), 2.5 + 3 * i), (-1, 0, 0), "Micro-Fit 3.0, 4 pins", (str(2 * i + 1), str(2 * i + 2))))
    found.append(Port("usb", (*spot(*LAYOUT["TOP"]["J9"][:2]), 4.2), (0, 0, 1), "JST GH 1.25 mm, 4 pins", ("5 V", "D-", "D+", "GND")))
    found.append(Port("sensor", (*spot(*LAYOUT["TOP"]["J10"][:2]), 4.25), (0, 0, 1), "SH1.0 4-pin (Qwiic)", ("GND", "3.3 V", "SDA", "SCL")))
    found += [Port(name, (*local("J1", u, 0), -THICK - 8), (0, 0, -1), "18 AWG wire, soldered", (sign,)) for name, u, sign in (("battery plus", -3, "+"), ("battery minus", 3, "-"))]
    found.append(Port("neck ground", (*local("J11", 0, 0), 0), (0, 0, 1), "22 AWG wire, soldered", ("GND",)))
    return tuple(found)


POWER_BOARD = Part(
    id="power_board", name="Power board", kind="bought", layer="electronics",
    purpose="Shares out the battery's power, protects against shorts, talks to the servos and lets the computer cut their power.",
    bodies=bodies, grams=32, maker="Our own design, hardware/power-board/", price=228, link=SOURCE,  # one of two, assembled, with duty and shipping: hardware/power-board/review/cost.md
    shape=Shape("estimated", SOURCE, 0.5,
                "Not built yet. Outline, holes and every part's place are the board's own drawing. Heights are KiCad's 3D shapes or the makers' drawings, but the lying head and tail sockets (8.0) and the weight are guesses. "
                "The fuse is the tallest part, 16.2 above the board. Below it nothing reaches farther than 2.2, except the two battery wires, which come up from there."),
    ports=ports(), holes=tuple(Hole((*spot(x, y), 0), (0, 0, 1), 3.2, "M3 clearance") for x, y in LAYOUT["HOLES"]), rooms=rooms,
)  # fmt: skip
