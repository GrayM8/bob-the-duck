"""The head's little board: it shares out 5 V to the eyes, the lamp and the antennas, and lets the computer switch the lamp.

You solder it yourself on half a hole board of 4 x 6 cm, as ../head_board.png shows. The 3D shape, that drawing and the
test of the circuit all read BOARD.
"""

from functools import cache

from build123d import Cylinder, Pos

from core import Body, Hole, Part, Port, Room, Shape
from parts.hole_board import BLACK, CUT, GREEN, STEEL, TAN, THICK, WHITE, HoleBoard, Piece, block, one, rod

WIDE, HIGH = 40.0, 30.0
BOARD = HoleBoard(
    columns=14, rows=10, size=(WIDE, HIGH), first=(-16.51, -9.13),
    screws=((-17.6, -12.6), (17.6, -12.6)),  # the board's own holes, 2 mm, next to row 1
    pieces=(
        Piece("F1", "Fuse that resets itself, Littelfuse RUEF110", {"in": (7, 9), "out": (5, 9)}, "Opens if an antenna servo or its cable has a short, so the eyes and the computer stay on."),
        Piece("C1", "Capacitor 470 uF, 10 V, 8 mm across", {"plus": (2, 9), "minus": (2, 7)}, "Keeps the antennas' 5 V steady. The striped side is minus."),
        Piece("D1", "Diode 1N5817", {"plain end": (11, 8), "ringed end": (11, 5)}, "Keeps a USB cable in the left eye from powering the rest of him."),
        Piece("D2", "Diode 1N5817", {"plain end": (13, 8), "ringed end": (13, 5)}, "The same for the right eye."),
        Piece("R1", "Resistor 5.6 ohm, 2 W", {"a": (8, 10), "b": (14, 10)}, "Keeps the lamp from burning out. It gets hot: solder it 1.5 mm above the board."),
        Piece("Q1", "Transistor IRLB8721, lying on its back", {"gate": (9, 3), "drain": (9, 4), "source": (9, 5)}, "Switches the lamp."),
        Piece("R2", "Resistor 10 k", {"a": (10, 2), "b": (10, 6)}, "Keeps the lamp off while the computer isn't plugged in."),
        Piece("J1", "Socket with 2 pins, JST B2B-PH-K", {"plus": (13, 2), "minus": (12, 2)}, "For the lamp's plug."),
    ),
    wires={
        "5 V in": (9, 8), "ground in": (8, 7),
        "antennas 5 V": (1, 6), "antennas ground": (5, 7),
        "left eye 5 V": (12, 5), "left eye ground": (12, 7), "left eye data": (13, 3),
        "right eye 5 V": (13, 4), "right eye ground": (12, 6), "right eye data": (12, 4),
        "eyes' data in": (12, 3), "lamp switch in": (9, 1),
    },
    joined={
        "5 V": [((7, 9), (7, 8), (13, 8)), ((8, 8), (8, 10))],
        "ground": [((2, 7), (13, 7)), ((9, 5), (9, 7)), ((10, 6), (10, 7)), ((12, 6), (12, 7))],
        "antennas 5 V": [((2, 9), (5, 9)), ((2, 9), (1, 9), (1, 6))],
        "lamp plus": [((14, 10), (14, 2), (13, 2))],
        "lamp minus": [((9, 4), (11, 4), (11, 2), (12, 2))],
        "lamp switch": [((9, 1), (9, 3)), ((9, 2), (10, 2))],
        "left eye 5 V": [((11, 5), (12, 5))],
        "right eye 5 V": [((13, 5), (13, 4))],
        "eyes' data": [((12, 4), (12, 3), (13, 3))],
    },
)  # fmt: skip


@cache
def _bodies():
    spot, metal, black = BOARD.spot, BOARD.bare_wires(), []
    for name in ("D1", "D2"):
        body, legs = BOARD.lying(name, 5.2, 2.7, 1.5)
        black.append(body)
        metal += legs
    hot, legs = BOARD.lying("R1", 10.0, 3.9, 3.5)
    small, more = BOARD.lying("R2", 6.3, 2.4, 1.3)
    metal += legs + more
    x, y = spot(6, 9)
    fuse = block(x - 3.7, x + 3.7, y - 1.5, y + 1.5, 2.0, 14.2)
    can = rod((*spot(2, 8), 0.8), (*spot(2, 8), 13.0), 8.0)
    metal += [BOARD.leg(hole, 2.2) for hole in ((5, 9), (7, 9), (2, 7), (2, 9))]
    x, y = spot(9, 4)  # the transistor: its legs go down 3.5 mm in front of its case
    black.append(block(x - 12.7, x - 3.5, y - 5.33, y + 5.33, 0.1, 4.6))
    metal.append(block(x - 19.2, x - 12.7, y - 5.2, y + 5.2, 0.1, 1.4) - Pos(x - 15.9, y) * Cylinder(1.9, 9))
    for row in (3, 4, 5):
        y = spot(9, row)[1]
        metal += [block(x - 3.5, x + 0.4, y - 0.4, y + 0.4, 2.4, 2.9), block(x - 0.3, x + 0.3, y - 0.4, y + 0.4, -THICK - CUT, 2.9)]
    x, y = spot(12.5, 2)
    socket = block(x - 2.95, x + 2.95, y - 2.8, y + 1.7, 0, 6.0) - block(x - 2.2, x + 2.2, y - 2.1, y + 1.0, 0.8, 7)
    metal += [block(x + s - 0.25, x + s + 0.25, y - 0.25, y + 0.25, -THICK - CUT, 4.4) for s in (-1, 1)]
    return [
        Body("board", BOARD.sheet(), GREEN, "board"),
        Body("fuse", fuse, "#d8b23a"),
        Body("capacitor", can, "#23252b"),
        Body("transistor and diodes", one(black), BLACK),
        Body("lamp's resistor", hot, "#b03a2e"),
        Body("small resistor", small, TAN),
        Body("lamp's socket", socket, WHITE),
        Body("legs and bare wires", one(metal), STEEL, "metal"),
    ]


def _ports():
    ports = [Port(name, (*BOARD.spot(*hole), 0), (0, 0, 1), "solder hole 1.0 mm") for name, hole in BOARD.wires.items() if "eye " not in name]
    # each eye's three wires lie side by side, so they count as one cable from the middle of their three holes
    for side in ("left", "right"):
        holes = [BOARD.spot(*hole) for name, hole in BOARD.wires.items() if name.startswith(f"{side} eye")]
        ports.append(Port(f"{side} eye", (sum(p[0] for p in holes) / 3, sum(p[1] for p in holes) / 3, 0), (0, 0, 1), "3 solder holes 1.0 mm", ("5 V", "GND", "data"), row=(0, 1, 0)))
    return (*ports, Port("lamp", (*BOARD.spot(12.5, 2), 8.0), (0, 0, 1), "the lamp's plug, JST PH", ("+", "-"), row=(1, 0, 0)))


@cache
def head_board() -> Part:
    x, y = BOARD.spot(12.5, 2)
    return Part(
        "head_board", "Head's little board", "bought", "electronics", "Shares out 5 V to the eyes, the lamp and the antennas, and lets the computer switch the lamp.", _bodies,
        Shape("estimated", "https://www.adafruit.com/product/4785", 0.5,
              "Our own circuit on half a hole board of 4 x 6 cm: sawn through the middle, it keeps two of its own screw holes, 35.2 mm apart. The parts have the sizes of their data sheets. How thick the board is and the weight are guesses."),
        9, maker="Our own, hardware/model/head_board.png", price=0,  # its parts are in ../../build-page/parts.toml, one by one
        ports=_ports(), holes=tuple(Hole((*at, 0), (0, 0, 1), 2.2, "M2 clearance, drilled up from 2.0") for at in BOARD.screws),
        rooms=lambda: [Room("lamp's plug and its wires", block(x - 3.0, x + 3.0, y - 2.8, y + 1.7, 6.0, 13.0))],
    )  # fmt: skip


ALL = (head_board,)
