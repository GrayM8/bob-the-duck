"""Draws power-board.kicad_sch and our own symbols from design.py.

    python make_schematic.py <KiCad's symbols folder>

Parts sit in blocks, one per job. Short wires end in net names: the same name is the same wire.
"""

import re
import sys
import uuid
from functools import cache
from math import cos, radians, sin
from pathlib import Path

from design import PARTS, SYMBOLS, parts
from sexp import Text as T
from sexp import dumps, find, loads

HERE = Path(__file__).parent
NAME = "power-board"
STEP = 2.54
SPACE = uuid.UUID("6d1f2f0e-5c55-4a7e-9a55-0f7b5a2c8d11")
ROOT = str(uuid.uuid5(SPACE, "sheet"))
FLAGS = ("GND", "CHG_IN", "USB_VCC", "Q3V3", "QGND", "RTN")  # nets fed from outside, so the check knows they have power

# Block title: where it is, in steps of 2.54 mm, its size, a note, and its parts with their places in it and turns
BLOCKS = {
    "1. Battery in": ((4, 6, 78, 36), "Red wire -> 10 A fuse -> reverse-battery transistor -> sensing resistor -> VP. VP is live whenever the battery is plugged in, even with the slide switch off.",
        {"J1": (12, 14), "F1": (26, 13, 90), "Q1": (36, 13), "R1": (24, 27), "C1": (32, 27), "R2": (52, 12, 90), "C2": (52, 27), "C3": (59, 27), "D1": (67, 27, 270)}),
    "2. Head supply": ((84, 6, 74, 36), "The slide switch turns this on. Cuts off above 5 A; switch off and on to try again.",
        {"R3": (90, 14), "R4": (90, 27), "C4": (97, 27), "U2": (111, 16), "R5": (127, 27), "C5": (134, 27), "C6": (141, 27), "R6": (148, 27), "C7": (137, 13), "D2": (145, 13, 270), "J2": (104, 32), "R7": (154, 13), "D3": (154, 27, 90)}),
    "3. Servo supply": ((4, 46, 100, 44), "Only on while the head has power, the battery is above 6.3 V and the computer asks for it. Cuts off above 14.7 A for 0.1 s or 31 A at once, and stays off until the computer asks again.",
        {"R8": (10, 56), "R9": (10, 70), "C8": (17, 70), "U1": (32, 58), "R10": (26, 78), "C9": (33, 78), "C10": (40, 78), "R11": (47, 78), "C11": (52, 58), "C12": (59, 58), "C13": (66, 58), "C14": (73, 58), "D4": (81, 58, 270), "D5": (89, 58, 270), "R12": (97, 56), "D6": (97, 70, 90)}),
    "4. Stop": ((108, 46, 50, 44), "The servos have power only while the computer holds DTR on and RTS off.\nOpening the port sets both, closing it or a crash clears both,\na pulled cable leaves both dead: every one of those means off.",
        {"R13": (114, 56), "C15": (122, 74), "R14": (131, 56), "Q2": (140, 74), "JP1": (150, 58, 90)}),
    "5. Tail: charging jack and slide switch": ((162, 6, 66, 58), "Stands 60 V either way round. Charges between 6.6 and 14.5 V at 2.2 A or less, robot on or off.",
        {"J8": (171, 14), "F2": (168, 34, 0), "C16": (185, 16), "U3": (200, 18), "R15": (178, 34), "R16": (186, 34), "R17": (194, 34), "R18": (204, 34), "R19": (214, 34)}),
    "6. USB and the servo data wire": ((4, 94, 154, 56), "One data wire per chain, both ways, 1 Mbps, 3.3 V. The USB chip switches the drivers by itself: they talk while TXDEN is high, and the board listens the rest of the time.",
        {"J9": (10, 104), "D7": (30, 104), "L1": (43, 104), "C17": (49, 104), "C18": (56, 104), "R20": (20, 124), "R21": (27, 124), "C20": (34, 124), "C21": (41, 124), "U4": (76, 108), "C19": (58, 128), "R22": (66, 134), "R24": (96, 104),
         "U5": (110, 103), "U7": (110, 111), "U8": (110, 119), "U9": (110, 128), "U10": (110, 138), "R25": (124, 103), "R33": (131, 103), "R34": (138, 103), "D8": (124, 118, 270), "D9": (131, 118, 270), "D10": (138, 118, 270), "C22": (124, 134), "C25": (131, 134)}),
    "7. Servo sockets": ((162, 68, 66, 48), "All five are the same. Every data wire has its own 330 ohm resistor. Legs are fed at both ends.",
        {"J3": (171, 77), "R26": (190, 78, 90), "J4": (171, 84), "R27": (190, 85, 90), "J5": (171, 91), "R28": (190, 92, 90), "J6": (171, 98), "R29": (190, 99, 90), "J7": (171, 105), "R30": (190, 106, 90)}),
    "8. Battery monitor": ((162, 120, 66, 30), "On the motion sensor's cable. If it isn't plugged in, everything else still works.",
        {"R31": (168, 131), "R32": (175, 131), "C23": (182, 131), "U6": (196, 130), "C24": (212, 131), "F3": (219, 131), "J10": (190, 143)}),
    "Holes": ((206, 68 + 36, 22, 12), "", {"H1": (204, 78), "H2": (204, 84), "H3": (204, 90), "H4": (204, 96)}),
}


def uid(*names) -> list:
    return ["uuid", T(uuid.uuid5(SPACE, "/".join(map(str, names))))]


def font(size=1.27, hide=False, justify=None):
    return (["hide", "yes"],) * hide + (["effects", ["font", ["size", size, size]], *([["justify", *justify]] if justify else [])],)


# ---------------------------------------------------------------- symbols
def box_symbol(name: str) -> list:
    """A plain box with the pins on both sides."""
    sides = SYMBOLS[name]
    rows = max(len(sides["left"]), len(sides["right"]), 1)
    chars = [max([len(re.sub(r"[~{}]", "", p[1])) for p in sides[s]] or [0]) for s in ("left", "right")]
    half = max(3, -(-(sum(chars) + 3) // 4) + 1) * STEP if chars[0] else max(3, -(-chars[1] // 2)) * STEP
    top = STEP
    pins = []
    for side, x, angle in (("left", -half - STEP, 0), ("right", half + STEP, 180)):
        for i, (number, label, kind) in enumerate(sides[side]):
            for n in (number, *sides.get("same", {}).get(number, ())):
                hidden = n != number
                pins.append(["pin", "passive" if hidden else kind, "line", ["at", x, -i * STEP, angle], ["length", STEP], *([["hide", "yes"]] if hidden else []),
                             ["name", T(label), ["effects", ["font", ["size", 1.27, 1.27]]]], ["number", T(n), ["effects", ["font", ["size", 1.27, 1.27]]]]])
    body = ["rectangle", ["start", -half, top], ["end", half, -rows * STEP], ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]
    fields = [["property", T(key), T(value), ["at", x, y, 0], *font(hide=hide)] for key, value, x, y, hide in
              (("Reference", "U", 0, top + 3.81, False), ("Value", name, 0, top + 1.27, False), ("Footprint", "", 0, 0, True), ("Datasheet", "", 0, 0, True), ("Description", "", 0, 0, True))]
    return ["symbol", T(name), ["pin_names", ["offset", 0.508]], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], *fields,
            ["symbol", T(f"{name}_0_1"), body], ["symbol", T(f"{name}_1_1"), *pins]]


@cache
def kicad_symbols(folder: Path, lib: str) -> dict:
    return {s[1]: s for s in find(loads((folder / f"{lib}.kicad_sym").read_text(encoding="utf8")), "symbol")}


def symbol(folder: Path, name: str) -> list:
    """A symbol by its full name, ready to go into a drawing."""
    if ":" not in name:
        found = box_symbol(name)
        name = f"{NAME}:{name}"
    else:
        lib, short = name.split(":")
        known = kicad_symbols(folder, lib)
        found = known[short]
        if base := find(found, "extends"):
            parent = known[base[0][1]]
            own = {p[1]: p for p in find(found, "property")}
            found = [own.get(i[1], i) if isinstance(i, list) and i[0] == "property" else i for i in parent]
            found = [[*i[:1], T(i[1].replace(parent[1], short)), *i[2:]] if isinstance(i, list) and i[0] == "symbol" else i for i in found]
    return [found[0], T(name), *found[2:]]


def pins_of(sym: list) -> list[tuple[str, float, float, float, bool]]:
    """Number, x, y, angle and whether it is hidden, for every pin."""
    out = []
    for unit in find(sym, "symbol"):
        for pin in find(unit, "pin"):
            x, y, angle = (float(v) for v in find(pin, "at")[0][1:4])
            out.append((find(pin, "number")[0][1], x, y, angle, bool(find(pin, "hide"))))
    return out


def spot(x, y, px, py, turn):
    """Where a pin lands on the sheet: symbols have y up, sheets have y down."""
    a = radians(turn)
    return round(x + px * cos(a) - py * sin(a), 4), round(y - (px * sin(a) + py * cos(a)), 4)


# ---------------------------------------------------------------- the sheet
def main(folder: Path):
    placed, used, body = parts(), {}, []

    def use(name):
        if name not in used:
            used[name] = symbol(folder, name)
        return used[name]

    def wire(a, b, *key):
        body.append(["wire", ["pts", ["xy", *a], ["xy", *b]], ["stroke", ["width", 0], ["type", "default"]], uid("wire", *key)])

    def put(name, ref, value, at, turn, fields=(), number=None, board=True):
        x, y = at
        sym = use(name)
        boxed = ":" not in name
        side = turn % 180 == 90
        ref_at = (x, y - STEP - 3.4) if boxed else ((x, y - 3.3) if side else (x + 2.3, y - 1.27))
        val_at = (x, y - STEP - 1.2) if boxed else ((x, y + 3.3) if side else (x + 2.3, y + 1.27))
        just = None if boxed or side else ("left",)
        special = name.startswith("power:")
        lib = f"{NAME}:{name}" if boxed else name
        body.append(["symbol", ["lib_id", T(lib)], ["at", x, y, turn], ["unit", 1], ["exclude_from_sim", "no"], ["in_bom", "no" if special or not board else "yes"], ["on_board", "no" if special else "yes"], ["dnp", "no"], uid("part", ref),
                     ["property", T("Reference"), T(ref), ["at", *ref_at, turn if side else 0], *font(hide=special, justify=just)],
                     ["property", T("Value"), T(value), ["at", *val_at, turn if side else 0], *font(hide=name == "power:PWR_FLAG" or special, justify=just)],
                     *[["property", T(k), T(v), ["at", x, y, 0], *font(hide=True)] for k, v in fields],
                     *[["pin", T(n), uid("pin", ref, n)] for n, *_ in pins_of(sym)],
                     ["instances", ["project", T(NAME), ["path", T(f"/{ROOT}"), ["reference", T(ref)], ["unit", 1]]]]])
        return sym

    grounds = 0
    seen = set()
    for title, ((bx, by, bw, bh), note, members) in BLOCKS.items():
        if note:
            corner = bx * STEP, by * STEP
            body.append(["rectangle", ["start", *corner], ["end", (bx + bw) * STEP, (by + bh) * STEP], ["stroke", ["width", 0.2], ["type", "dash"], ["color", 120, 120, 120, 1]], ["fill", ["type", "none"]], uid("frame", title)])
            body.append(["text", T(title), ["exclude_from_sim", "no"], ["at", corner[0] + 2, corner[1] + 3, 0], ["effects", ["font", ["size", 2.2, 2.2], ["bold", "yes"]], ["justify", "left"]], uid("title", title)])
            body.append(["text", T(note), ["exclude_from_sim", "no"], ["at", corner[0] + 2, (by + bh) * STEP - 2.5 - 1.2 * note.count("\n"), 0], ["effects", ["font", ["size", 1.4, 1.4], ["italic", "yes"]], ["justify", "left"]], uid("note", title)])
        for ref, (gx, gy, *turn) in members.items():
            part, at, turn = placed[ref], (gx * STEP, gy * STEP), (turn or [0])[0]
            seen.add(ref)
            bought = PARTS.get(part.buy)
            fields = [("Footprint", part.footprint), ("Datasheet", bought.sheet if bought else ""), ("Description", part.why)]
            if bought:
                fields += [("Maker", bought.maker), ("Part number", bought.number), ("Also fits", bought.also)]
            sym = put(part.symbol, ref, part.value, at, turn, fields, board=bool(bought))
            done = set()
            for number, px, py, angle, hidden in pins_of(sym):
                here = spot(*at, px, py, turn)
                if here in done:
                    continue
                done.add(here)
                net = part.pins.get(number)
                if net is None:
                    if number in part.pins:
                        body.append(["no_connect", ["at", *here], uid("nc", ref, number)])
                        continue
                    raise ValueError(f"{ref} pin {number} is not in the design")
                away = round(angle + turn + 180) % 360  # the way out of the part, y up
                dx, dy = round(cos(radians(away))), -round(sin(radians(away)))
                long = STEP * (2 if ":" not in part.symbol else 1)
                end = (round(here[0] + dx * long, 4), round(here[1] + dy * long, 4))
                wire(here, end, ref, number)
                if net == "GND":
                    grounds += 1
                    put("power:GND", f"#PWR{grounds:03}", "GND", end, {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[(dx, dy)])
                else:
                    turn_label = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[(dx, dy)]
                    body.append(["label", T(net), ["at", *end, turn_label], ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "right" if turn_label in (180, 270) else "left", "bottom"]], uid("label", ref, number)])
    assert seen == set(placed), seen ^ set(placed)
    for i, net in enumerate(FLAGS):
        at = ((166 + i * 10) * STEP, 50 * STEP)
        put("power:PWR_FLAG", f"#FLG{i + 1:02}", "PWR_FLAG", at, 0)
        end = (at[0], at[1] + STEP)
        wire(at, end, "flag", net)
        if net == "GND":
            put("power:GND", "#PWR000", "GND", end, 0)
        else:
            body.append(["label", T(net), ["at", *end, 270], ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "right", "bottom"]], uid("label", "flag", net)])

    sheet = ["kicad_sch", ["version", 20250610], ["generator", T("make_schematic")], ["generator_version", T("10.0")], ["uuid", T(ROOT)], ["paper", T("A2")],
             ["title_block", ["title", T("Bob the Duck: power board")], ["date", T("2026-12-29")], ["rev", T("1")], ["comment", 1, T("Not built or tested yet. Made by make_schematic.py from design.py: change it there.")]],
             ["lib_symbols", *used.values()], *body, ["sheet_instances", ["path", T("/"), ["page", T("1")]]], ["embedded_fonts", "no"]]
    (HERE / f"{NAME}.kicad_sch").write_text(dumps(sheet) + "\n", encoding="utf8", newline="\n")
    ours = ["kicad_symbol_lib", ["version", 20241209], ["generator", T("make_schematic")], ["generator_version", T("9.0")], *[box_symbol(n) for n in SYMBOLS]]
    (HERE / f"{NAME}.kicad_sym").write_text(dumps(ours) + "\n", encoding="utf8", newline="\n")
    for kind, ending in (("sym", "kicad_sym"), ("fp", "pretty")):
        table = [f"{kind}_lib_table", ["version", 7], ["lib", ["name", T(NAME)], ["type", T("KiCad")], ["uri", T(f"${{KIPRJMOD}}/{NAME}.{ending}")], ["options", T("")], ["descr", T("Our own shapes")]]]
        (HERE / f"{kind}-lib-table").write_text(dumps(table) + "\n", encoding="utf8", newline="\n")
    print(len(seen), "parts drawn")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
