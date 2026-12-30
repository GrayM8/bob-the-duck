"""Our own power board, v3.3: fuses, the main switch, the servos' switch with its timer, servo sockets and the charger's guard.

Origin in the middle of the four screw holes, on the board's top face. x points to the robot's front, y to its left, z up,
as it sits in the robot. Where its parts sit comes from hardware/power-board-v3/layout.py, the same file the board itself
is made from.
"""

import runpy
from functools import cache
from math import cos, radians, sin
from pathlib import Path

from build123d import Polygon, Pos, Rot, fillet
from core import Body, Hole, Part, Port, Room, Shape

from parts import motion, power
from parts.motion import box, join, rod, slab

SOURCE = "https://github.com/GrayM8/bob-the-duck/tree/main/hardware/power-board-v3"
LAYOUT = runpy.run_path(str(Path(__file__).parents[2] / "power-board-v3" / "layout.py"))
WIDE, DEEP = LAYOUT["SIZE"]  # side to side, front to back
THICK = 1.6
HOLDER = 16.0, 6.73, 7.37  # the fuse's closed holder, Keystone 3568: long, wide, tall. The fuse rests on top of it
LOWEST = 2.0  # how far the cut wire ends reach down
LIFT = 2.5  # the main switch stands on the plastic of its pins
GREEN, BLACK, WHITE, STEEL, BLUE, TAN, BROWN = "#1d5c3f", "#1b1c1f", "#efe9d9", "#c3c7cc", "#2b3f7a", "#a5866a", "#7a4a2b"

# Socket on the board -> port of this part
SERVOS = {"J3": "left hip", "J4": "left knee", "J5": "right hip", "J6": "right knee", "J7": "neck"}
SMALL = {"J9": ("servo data", 4, ("GND", "12 V", "data", "empty")), "J12": ("talk", 2, ("TX", "GND"))}  # JST PH: port, pins, what is on them
TAIL = ("on", "feed", "charger plus", "on 2", "light", "ground")  # the charger's minus and the light share the last one
HEAD = ("head plus", "head minus")  # two pins and two wires each, side by side

# Parts with wire legs: where the legs are, along the pad pattern. From KiCad's pad patterns, like the sizes further down
R, C, WIDE_C, LONG = (0, 2.54), (0, 2.5), (0, 5), (0, 10.16)
LEGS = {
    **dict.fromkeys((f"R{n}" for n in range(3, 22)), R), **dict.fromkeys((f"F{n}" for n in range(3, 8)), LONG), **dict.fromkeys(("C8", "C4", "F2", "F8"), WIDE_C),
    **dict.fromkeys(("Q2", "Q3", "Q4", "U3", "Q1"), (0, 2.54, 5.08)), "C1": C, "C2": (0, 3.5), "C5": (0, 2), "C9": (0, 2), "C3": C, "C6": C, "C7": C, "D1": (0, 5.08), "D2": (0, 5.08), "D3": (0, 3.81), "D5": (0, 3.81), "D4": R,
}  # fmt: skip
UPRIGHT = {"R": (2.5, 0.5, 6.8, 8.6), "D1": (5.3, 0.5, 10, 12), "D2": (5.3, 0.5, 10, 12), "D3": (1.9, 0.6, 4.5, 5.6), "D5": (1.9, 0.6, 4.5, 5.6)}  # thick, from, to, top of its bent wire
CANS = {"C1": (6.3, 1.25, 11.2), "C2": (8.0, 1.75, 11.5), "C5": (5.0, 1.0, 11.5), "C9": (5.0, 1.0, 11.5)}  # thick, middle, tall


def spot(x, y):
    """From the layout's corner, x to the right and y to the back, to this part's frame."""
    return LAYOUT["MIDDLE"][1] - y, LAYOUT["MIDDLE"][0] - x


def local(ref, u, v):
    """A place on a part, in its own pad pattern, in this part's frame."""
    x, y, turn = LAYOUT["TOP"][ref]
    c, s = cos(radians(turn)), sin(radians(turn))
    return spot(x + u * c + v * s, y - u * s + v * c)


def block(ref, u0, u1, v0, v1, z0, z1):
    """A box on a part, given in its own pad pattern."""
    (x0, y0), (x1, y1) = local(ref, u0, v0), local(ref, u1, v1)
    return box(*sorted((x0, x1)), *sorted((y0, y1)), z0, z1)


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


def sheet():
    """The bare board, with the two notches for the frame's screws."""
    corners = [(0, 0), *[p for a, b in LAYOUT["NOTCHES"] for p in ((a, 0), (a, LAYOUT["DEEP"]), (b, LAYOUT["DEEP"]), (b, 0))], (WIDE, 0), (WIDE, DEEP), (0, DEEP)]
    outline = Polygon(*(spot(*p) for p in reversed(corners)), align=None)
    outer = [v for v in outline.vertices() if abs(abs(v.Y) - WIDE / 2) < 0.01]
    drill = [rod(*spot(x, y), 3.2, -3, 1) for x, y in LAYOUT["HOLES"]]
    drill += [rod(*local("J1", u, 6), 2.8, -3, 1) for u in (-4.1, 4.1)] + [rod(*local("Q1", 2.54, -16.66), 3.4, -3, 1), rod(*local("J10", 0, 3.4), 2.0, -3, 1)]
    return slab(fillet(outer, 2), -THICK, 0) - drill


def main_switch():
    """Pololu 2815 on its pins, its slider toward the robot's right: its bodies by name."""
    x, y = local("U1", 0, 11.43)
    place = Pos(x, y, LIFT + power.SWITCH_BOARD[2]) * Rot(0, 0, LAYOUT["TOP"]["U1"][2] - 90)
    return {body.name: place * body.solid for body in power.power_switch().bodies()}


@cache
def bodies():
    shells, metal, dark, chips, tan, small = [], [], [], [], [], []
    for ref in SERVOS:
        (x, y), turn = servo_place(ref)
        shell, pins = motion.servo_socket(legs=2.8)
        shells.append(Pos(x, y, motion.SOCKET_TALL) * Rot(0, 0, turn) * shell)
        metal.append(Pos(x, y, motion.SOCKET_TALL) * Rot(0, 0, turn) * pins)
    for ref, columns in (("J8", 3), ("J2", 2)):
        shell, pins = lying_socket(ref, columns)
        dark.append(shell)
        metal += pins

    for ref, (_, pins, _) in SMALL.items():
        last = 2 * (pins - 1)
        shells.append(block(ref, -1.95, last + 1.95, -1.7, 2.8, 0, 6.0) - block(ref, -1.2, last + 1.2, -1.0, 2.1, 0.8, 7))
        metal += [block(ref, 2 * i - 0.25, 2 * i + 0.25, -0.25, 0.25, -THICK - LOWEST, 4.4) for i in range(pins)]

    for ref, legs in LEGS.items():
        up = UPRIGHT.get(ref) or UPRIGHT.get(ref[0])
        tall = up[3] if up else 2.5 if ref in ("Q2", "Q4", "U3") else 4.0 if ref == "Q3" else 1.2
        metal += [block(ref, u - 0.3, u + 0.3, -0.3, 0.3, -THICK - LOWEST, tall) for u in legs]
        if up:  # stands on one wire, the other is bent down beside it
            thick, low, high, top = up
            metal.append(block(ref, 0, legs[-1], -0.3, 0.3, top - 0.6, top))
            (tan if ref[0] == "R" else chips).append(rod(*local(ref, 0, 0), thick, low, high))
    metal += [box(x - 0.3, x + 0.3, y - 0.3, y + 0.3, -THICK - LOWEST, 1.0) for u in (0, 7.62) for n in range(8) for x, y in [local("U2", u, 2.54 * n)]]
    chips.append(block("U2", 0.6, 7.0, -0.8, 18.6, 0.5, 4.1))
    for ref in ("Q2", "Q4", "U3"):
        chips.append(rod(*local(ref, 2.54, 0), 4.8, 2.4, 7.2) - block(ref, -1, 6, 1.75, 3, 2, 8))
    chips += [block("Q3", -2.5, 7.6, -1.9, 1.3, 4.0, 13.2), block("Q1", -2.5, 7.6, -13.1, -4.4, 0.1, 4.5)]
    metal += [block("Q3", -2.4, 7.5, -3.2, -1.9, 4.0, 19.5), block("Q1", -2.4, 7.5, -19.4, -13.1, 0.05, 1.3) - rod(*local("Q1", 2.54, -16.66), 3.6, -1, 3), *[block("Q1", u - 0.4, u + 0.4, -4.4, 0.3, 1.2, 1.8) for u in LEGS["Q1"]]]
    tan += [block(f"F{n}", 1.5, 8.7, -1.4, 1.4, 1.0, 3.8) for n in range(3, 8)]
    small += [block(ref, sum(LEGS[ref]) / 2 - 2.5, sum(LEGS[ref]) / 2 + 2.5, -1.25, 1.25, 1.2, 7.0) for ref in ("C3", "C4", "C6", "C8")]
    small += [block("C7", -0.25, 2.75, -0.8, 0.8, 1.2, 5.0), *[block(ref, -1.25, 6.25, -1.25, 1.25, 1.2, 9.0) for ref in ("F2", "F8")]]
    metal += [box(x - 0.3, x + 0.3, y - 0.3, y + 0.3, -THICK - LOWEST, LIFT + 2.5) for u in (-8.89, 8.89) for n in range(6) for x, y in [local("U1", u, -6.35 + 2.54 * n)]]
    metal += [rod(*local("U1", u, -9.14), 1.0, -THICK - LOWEST, LIFT + 2.5) for u in (-7.5, -2.5, 2.5, 7.5)]
    dark += [block("U1", u - 1.25, u + 1.25, -7.6, 7.6, 0, LIFT) for u in (-8.89, 8.89)]

    module = main_switch()
    (long, wide, tall), (x, y) = HOLDER, local("F1", 4.96, 1.7)
    fuse = power.fuse().bodies()
    turn = Pos(x, y, tall) * Rot(0, 0, 90)
    holder = box(x - wide / 2, x + wide / 2, y - long / 2, y + long / 2, 0, tall) - [box(x - 1.9, x + 1.9, y + s * 4.05 - 2, y + s * 4.05 + 2, 0.8, tall + 1) for s in (-1, 1)]
    metal += [rod(*local("F1", u, v), 1.5, -THICK - 1.19, 0) for u in (0, 9.92) for v in (0, 3.4)]

    d = power.WIRE_18
    red, black = (block("J1", u - d / 2, u + d / 2, -0.6, 9.1, 0.2, 0.2 + d) for u in (-2.35, 2.35))
    metal += [rod(*local("J1", u, 0), 1.2, -THICK - LOWEST, 0.2) for u in (-2.35, 2.35)]
    tie = block("J1", -4.9, 4.9, 4.75, 7.25, 0.2 + d, 1.4 + d) + block("J1", -4.9, 4.9, 4.75, 7.25, -THICK - 1.2, -THICK) + [block("J1", *side, 4.75, 7.25, -THICK - 1.2, 1.4 + d) for side in ((-4.9, -3.6), (3.6, 4.9))]
    return [
        Body("board", sheet(), GREEN, "board"),
        Body("servo sockets", join(shells), WHITE),
        Body("head and tail sockets", join(dark), BLACK),
        Body("contacts and wire ends", join(metal), STEEL, "metal"),
        Body("fuse holder", holder, BLACK),
        Body("fuse", turn * fuse[0].solid, BROWN),
        Body("fuse blades", turn * fuse[1].solid, fuse[1].color, "metal"),
        Body("main switch", module["board"], "#2d8a4e", "board"),
        Body("main switch's transistors", join([module["switching transistors"], module["small parts"], module["slider"]]), BLACK),
        Body("main switch's metal", join([module["transistor legs"], module["slide switch"]]), STEEL, "metal"),
        Body("capacitor cans", join([rod(*local(ref, middle, 0), thick, 0.3, tall) for ref, (thick, middle, tall) in CANS.items()]), BLUE),
        Body("chips and diodes", join(chips), BLACK),
        Body("resistors and servo fuses", join(tan), TAN),
        Body("ceramic capacitors", join(small), "#c9772f"),
        Body("light", rod(*local("D4", 1.27, 0), 3.0, 1.5, 7.0), "#7ee04a", "glow"),
        Body("battery wire, plus", red, power.RED, "rubber"),
        Body("battery wire, minus", black, power.WIRE_BLACK, "rubber"),
        Body("cable tie", tie, BLACK),
    ]


def rooms():
    mouth, reach = motion.SOCKET_TALL, motion.PLUG_OUT + motion.SOCKET_DEEP + 2
    out = []
    for ref, name in SERVOS.items():
        (x, y), turn = servo_place(ref)
        out.append(Room(f"{name} plug on its way in", Pos(x, y, 0) * Rot(0, 0, turn) * box(-5, 5, -3.2, 1.9, mouth, mouth + reach)))
    for ref, (name, pins, _) in SMALL.items():
        out.append(Room(f"{name} plug on its way in", block(ref, -2.0, 2 * pins, -1.8, 2.9, 6.0, 16.0)))
    back = local("J8", 0, -8.97)[0]
    out += [Room(f"{name} plug and its latch", box(back - 25, back, *sorted((y - wide / 2, y + wide / 2)), 0, 10.3)) for name, y, wide in (("tail", local("J8", 3, 0)[1], 10.3), ("head", local("J2", 1.5, 0)[1], 7.3))]
    x, y = local("F1", 4.96, 1.7)
    return [*out, Room("fingers on the fuse", box(x - 5, x + 5, y - 6, y + 6, HOLDER[2] + 9, HOLDER[2] + 26))]


def ports():
    found = []
    for ref, name in SERVOS.items():
        (x, y), turn = servo_place(ref)
        found.append(Port(name, (x, y, motion.SOCKET_TALL), (0, 0, 1), "Molex 5264 3-pin", motion.PLUG_PINS, row=(round(cos(radians(turn))), round(sin(radians(turn))), 0)))
    for ref, (name, pins, holds) in SMALL.items():
        (x, y), (x0, y0), (x1, y1) = local(ref, pins - 1, 0), local(ref, 0, 0), local(ref, 1, 0)
        found.append(Port(name, (round(x, 3), round(y, 3), 6.0), (0, 0, 1), f"JST PH, {pins} pins", holds, row=(round(x0 - x1), round(y0 - y1), 0)))
    for i, name in enumerate(TAIL):  # pins 1 to 3 below, 4 to 6 above
        x, y = local("J8", 3 * (i % 3), -8.97)
        found.append(Port(name, (round(x, 3), round(y, 3), 2.5 + 3 * (i // 3)), (-1, 0, 0), "Micro-Fit 3.0, 6 pins", (str(i + 1),)))
    for i, name in enumerate(HEAD):
        x, y = local("J2", 1.5, -8.97)
        found.append(Port(name, (round(x, 3), round(y, 3), 2.5 + 3 * i), (-1, 0, 0), "Micro-Fit 3.0, 4 pins", (str(2 * i + 1), str(2 * i + 2))))
    for name, u, sign in (("battery plus", -2.35, "+"), ("battery minus", 2.35, "-")):  # where they leave over the back edge
        x, y = local("J1", u, 9.1)
        found.append(Port(name, (round(x, 3), round(y, 3), 0.2 + power.WIRE_18 / 2), (-1, 0, 0), "18 AWG wire, soldered", (sign,)))
    found.append(Port("neck ground", (*local("J10", 0, 3.4), 0), (0, 0, 1), "22 AWG wire, soldered", ("GND",)))
    return tuple(found)


POWER_BOARD = Part(
    id="power_board", name="Power board", kind="bought", layer="electronics",
    purpose="Shares out the battery's power, protects against shorts and wrong chargers, and lets the computer cut the servos' power.",
    bodies=bodies, grams=48, maker="Our own design, hardware/power-board-v3/", price=59, link=SOURCE,  # hardware/power-board-v3/prices.md, without the servo adapter
    shape=Shape("estimated", SOURCE, 0.5,
                "Not built yet. Outline, holes and every part's place are the board's own drawing. Heights are KiCad's 3D shapes or the makers' drawings, but the lying head and tail sockets (8.0) and the weight are guesses. "
                "The upright transistor at the front left is the tallest part, 19.5 above the board, then the fuse with 16.2. Cut wire ends reach 2 mm below it."),
    ports=ports(), holes=tuple(Hole((*spot(x, y), 0), (0, 0, 1), 3.2, "M3 clearance") for x, y in LAYOUT["HOLES"]), rooms=rooms,
)  # fmt: skip
