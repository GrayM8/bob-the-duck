"""The pin guard: a tiny board that plugs straight onto the computer's pins 17 to 36.

The servos' data comes up the neck on two thin wires. If that cable gets crushed or the servo board breaks, up to 12.6 V
can come up there, and the computer's pins stand 3.8 V at most. A resistor in each wire lets little current through, a
diode leads that into the 3.3 V, and a third resistor takes it up. Both wires at 12.6 V: 19 and 9 mA, and it takes 33.

It is only three holes tall, because the computer's fan begins right beside the pins.

You solder it yourself, as ../pin_guard.png shows. The 3D shape, that drawing and the test of the circuit all read BOARD.
"""

from functools import cache

from core import Body, Part, Port, Shape
from parts.hole_board import BLACK, GREEN, PITCH, STEEL, TAN, THICK, HoleBoard, Piece, block, one

FIRST_PIN = 14  # the column that pins 17 and 18 are in. The next ones go to the left, two in each column
WITHOUT_LEG = (19, 21, 22, 23, 25, 28, 31, 35, 36)  # the socket's legs over these pins are cut off: their holes have another job
ODD, EVEN = 3, 2  # the rows of the odd and the even pins
SOCKET = 8.5  # mm, how tall the socket under it is
WIDE, HIGH = 36.9, 7.3
BOARD = HoleBoard(
    columns=14, rows=3, size=(WIDE, HIGH), first=(-6.5 * PITCH, -PITCH),
    pieces=(
        Piece("R1", "Resistor 470 ohm", {"a": (2, 1), "b": (5, 1)}, "In the wire to pin 32, which the computer sends on."),
        Piece("R2", "Resistor 1 k", {"a": (2, 3), "b": (5, 3)}, "In the wire to pin 33, which it listens on."),
        Piece("D1", "Diode BAT85", {"plain end": (8, 1), "ringed end": (11, 1)}, "Leads a fault at pin 32 into the 3.3 V. Turned around, it would hold the wire at 3.3 V, and the servos stay silent."),
        Piece("D2", "Diode BAT85", {"plain end": (7, 3), "ringed end": (10, 3)}, "The same for pin 33."),
        Piece("R3", "Resistor 100 ohm", {"a": (12, 2), "b": (9, 2)}, "Takes up a fault's current, so that it can't lift the 3.3 V."),
        Piece("J1", "Socket with 2 x 10 holes, 8.5 mm tall", {"pin 17": (14, 3), "pin 30": (8, 2), "pin 32": (7, 2), "pin 33": (6, 3), "pin 34": (6, 2)},
              "Under the board, on the computer's pins 17 to 36. First cut off nine of its legs: " + ", ".join(map(str, WITHOUT_LEG)) + "."),
    ),
    wires={"TX from the neck": (1, 1), "ground from the neck": (1, 2), "RX from the neck": (1, 3)},
    joined={
        "3.3 V": [((10, 3), (14, 3)), ((11, 1), (12, 1), (12, 3))],
        "ground": [((1, 2), (6, 2)), ((8, 2), (9, 2))],
        "pin 32": [((5, 1), (8, 1)), ((7, 1), (7, 2))],
        "pin 33": [((5, 3), (7, 3))],
        "TX from the neck": [((1, 1), (2, 1))],
        "RX from the neck": [((1, 3), (2, 3))],
    },
)  # fmt: skip


def pin(number: int) -> tuple[int, int]:
    """The hole over one of the computer's pins 17 to 36."""
    return FIRST_PIN - (number - 17) // 2, ODD if number % 2 else EVEN


@cache
def _bodies():
    metal, tan = BOARD.bare_wires(0.4), []  # on the front, because the socket is in the way on the back
    for name in ("R1", "R2", "R3"):
        body, legs = BOARD.lying(name, 6.3, 2.4, 2.7)
        tan.append(body)
        metal += legs
    diodes = []
    for name in ("D1", "D2"):
        body, legs = BOARD.lying(name, 4.2, 1.8, 2.7)
        diodes.append(body)
        metal += legs
    (x1, _), (x0, _) = BOARD.spot(FIRST_PIN, 1), BOARD.spot(FIRST_PIN - 9, 1)
    pins = [BOARD.leg(pin(number), 0.8) for number in range(17, 37) if number not in WITHOUT_LEG]
    y = BOARD.spot(1, 2.5)[1]
    return [
        Body("board", BOARD.sheet(), GREEN, "board"),
        Body("socket", block(x0 - 1.27, x1 + 1.27, y - 2.5, y + 2.5, -THICK - SOCKET, -THICK) - block(x0 - 0.4, x1 + 0.4, y - 1.7, y + 1.7, -THICK - SOCKET - 1, -THICK - 1.0), BLACK),
        Body("resistors", one(tan), TAN),
        Body("diodes", one(diodes), "#c4642d"),
        Body("legs and bare wires", one([*metal, *pins]), STEEL, "metal"),
    ]


@cache
def pin_guard() -> Part:
    return Part(
        "pin_guard", "Pin guard", "bought", "electronics", "Keeps the battery's 12 V away from the computer's pins if the cable in the neck gets crushed.", _bodies,
        Shape("estimated", "https://www.adafruit.com/product/4785", 0.5, "Our own circuit on a strip of the same hole board as the head's little board. The parts have the usual sizes of quarter watt parts. The weight is a guess."),
        4, maker="Our own, hardware/model/pin_guard.png", price=0,  # its parts are in ../../build-page/parts.toml, one by one
        ports=(Port("servo link", (*BOARD.spot(1, 2), 0), (0, 0, 1), "3 solder holes 1.0 mm", ("TX", "GND", "RX"), row=(0, 1, 0)),),
    )  # fmt: skip


ALL = (pin_guard,)
