"""Draws power-board.kicad_sch and our own symbols from design.py and drawing.py.

    python make_schematic.py <KiCad's symbols folder>
"""

import re
import sys
import uuid
from functools import cache
from math import cos, radians, sin
from pathlib import Path

from design import ANY, PARTS, SYMBOLS, parts
from drawing import BLOCKS, FLAGS, PAGE
from sexp import Text as T
from sexp import dumps, find, loads

HERE = Path(__file__).parent
NAME = "power-board"
PAIR = "Dual N-channel MOSFET"
DATE, VERSION = "2026-12-29", "1"
STEP = 2.54
HALF = STEP / 2  # what drawing.py counts in
SPACE = uuid.UUID("6d1f2f0e-5c55-4a7e-9a55-0f7b5a2c8d11")
ROOT = str(uuid.uuid5(SPACE, "sheet"))


def uid(*names) -> list:
    return ["uuid", T(uuid.uuid5(SPACE, "/".join(map(str, names))))]


def font(size=1.27, hide=False, justify=None):
    return (["hide", "yes"],) * hide + (["effects", ["font", ["size", size, size]], *([["justify", *justify]] if justify else [])],)


# ---------------------------------------------------------------- symbols
def box_symbol(name: str) -> list:
    """A plain box with the pins on both sides."""
    sides = SYMBOLS[name]
    rows = max(len(sides["left"]), len(sides["right"]), 1)
    chars = [max([len(re.sub(r"[~{}]", "", p[1])) for p in sides[s] if p] or [0]) for s in ("left", "right")]
    half = max(3, -(-(sum(chars) + 3) // 4) + 1) * STEP if chars[0] else max(3, -(-chars[1] // 2)) * STEP
    top = STEP
    pins = []
    for side, x, angle in (("left", -half - STEP, 0), ("right", half + STEP, 180)):
        for i, (number, label, kind) in ((i, pin) for i, pin in enumerate(sides[side]) if pin):
            for n in (number, *sides.get("same", {}).get(number, ())):
                hidden = n != number
                pins.append(["pin", ANY if hidden else kind, "line", ["at", x, -i * STEP, angle], ["length", STEP], *([["hide", "yes"]] if hidden else []),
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
        found = pair_symbol(folder) if name == PAIR else box_symbol(name)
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


def pair_symbol(folder: Path) -> list:
    """Two N-channel transistors in one case, drawn one by one: gate, source and drain of each half."""
    one = symbol(folder, "Transistor_FET:2N7002")
    units = []
    for unit, new in ((1, {"1": "2", "2": "1", "3": "6"}), (2, {"1": "5", "2": "4", "3": "3"})):
        inside = [i for part in find(one, "symbol") for i in part[2:]]
        inside = [[*(["number", T(new[p[1]]), *p[2:]] if isinstance(p, list) and p[0] == "number" else p for p in i)] if i[0] == "pin" else i for i in inside]
        units.append(["symbol", T(f"{PAIR}_{unit}_1"), *inside])
    return [*[T(PAIR) if n == 1 else i for n, i in enumerate(one) if not (isinstance(i, list) and i[0] == "symbol")], *units]


def pins_of(sym: list, half: int = 1) -> list[tuple[str, float, float, float, bool]]:
    """Number, x, y, angle and whether it is hidden, for every pin. half: which part of a symbol drawn in two"""
    out = []
    for unit in find(sym, "symbol"):
        if unit[1].split("_")[-2] not in ("0", str(half)):
            continue
        for pin in find(unit, "pin"):
            x, y, angle = (float(v) for v in find(pin, "at")[0][1:4])
            out.append((find(pin, "number")[0][1], x, y, angle, bool(find(pin, "hide"))))
    return out


def spot(x, y, px, py, turn, mirror=False):
    """Where a pin lands on the sheet: symbols have y up, sheets have y down."""
    a = radians(turn)
    px, py = px * cos(a) - py * sin(a), px * sin(a) + py * cos(a)
    return round(x + (-px if mirror else px), 4), round(y - py, 4)


# ---------------------------------------------------------------- wires
def split(segments: list, touching: set) -> set:
    """Cuts the wires wherever something touches them."""
    ends = touching | {p for s in segments for p in s}
    pieces = set()
    for a, b in segments:
        k = 0 if a[1] == b[1] else 1
        assert a[1 - k] == b[1 - k], ("a slanted wire", a, b)
        inner = sorted((p for p in ends if p[1 - k] == a[1 - k] and min(a[k], b[k]) <= p[k] <= max(a[k], b[k])), key=lambda p: p[k])
        pieces |= set(zip(inner, inner[1:]))
    return pieces


def main(folder: Path):
    placed, used, body = parts(), {}, []

    def use(name):
        if name not in used:
            used[name] = symbol(folder, name)
        return used[name]

    def text(words, x, y, size, *key, **look):
        body.append(["text", T(words), ["exclude_from_sim", "no"], ["at", x, y, 0], ["effects", ["font", ["size", size, size], *([["bold", "yes"]] if look.get("bold") else []), *([["italic", "yes"]] if look.get("italic") else [])], ["justify", "left"]], uid("text", *key)])

    def put(name, ref, value, at, turn=0, mirror=False, half=1, fields=(), board=True):
        x, y = at
        sym = use(name)
        boxed = ":" not in name and name != PAIR
        special = name.startswith("power:")
        if boxed:
            ref_at, val_at, just = (x, y - STEP - 3.4), (x, y - STEP - 1.2), None
        elif name.startswith("74xGxx:"):
            ref_at, val_at, just = (x + 5, y - 8.6), (x + 5, y - 6.4), ("left",)
        elif name.startswith(("Transistor", PAIR)):
            ref_at, val_at, just = ((x, y - 9), (x, y - 6.8), None) if turn else ((x + 6, y - 1.27), (x + 6, y + 1.27), ("left",))
        elif name.startswith("Connector:TestPoint"):
            ref_at, val_at, just = (x, y - 5.4), (x, y - 5.4), None
        elif abs(pins_of(sym)[0][1 if turn % 180 == 0 else 2]) < 0.1:  # its pins are above and below
            ref_at, val_at, just = (x + 2.3, y - 1.27), (x + 2.3, y + 1.27), ("right" if turn else "left",)
        else:
            ref_at, val_at, just = (x, y - 3.1), (x, y + 3.1), None
        lib = f"{NAME}:{name}" if ":" not in name else name
        kept = turn if turn % 180 == 90 else 0  # a turned part turns its text too, so turn it back
        body.append(["symbol", ["lib_id", T(lib)], ["at", x, y, turn], *([["mirror", "y"]] if mirror else []), ["unit", half], ["exclude_from_sim", "no"], ["in_bom", "no" if special or not board else "yes"], ["on_board", "no" if special else "yes"], ["dnp", "no"], uid("part", ref, *([half] if half > 1 else [])),
                     ["property", T("Reference"), T(ref), ["at", *ref_at, kept], *font(hide=special, justify=just)],
                     ["property", T("Value"), T(value), ["at", *val_at, kept], *font(hide=special or name in ("Mounting hole", "Connector:TestPoint"), justify=just)],
                     *[["property", T(k), T(v), ["at", x, y, 0], *font(hide=True)] for k, v in fields],
                     *[["pin", T(n), uid("pin", ref, n)] for n, *_ in pins_of(sym, half)],
                     ["instances", ["project", T(NAME), ["path", T(f"/{ROOT}"), ["reference", T(ref)], ["unit", half]]]]])
        return pins_of(sym, half)

    grounds = 0

    def ground(at, turn=0):
        nonlocal grounds
        grounds += 1
        put("power:GND", f"#PWR{grounds:03}", "GND", at, turn)

    def label(net, at, way):
        angle = {"right": 0, "up": 90, "left": 180, "down": 270}[way]
        body.append(["label", T(net), ["at", *at, angle], ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "right" if angle in (180, 270) else "left", "bottom"]], uid("label", net, *at)])

    seen = {}
    for block in BLOCKS:
        (bx, by), (bw, bh), title = block["at"], block["size"], block["title"]
        body.append(["rectangle", ["start", bx * HALF, by * HALF], ["end", (bx + bw) * HALF, (by + bh) * HALF], ["stroke", ["width", 0.2], ["type", "dash"], ["color", 120, 120, 120, 1]], ["fill", ["type", "none"]], uid("frame", title)])
        text(title, bx * HALF + 2, by * HALF + 3, 2.2, title, bold=True)
        if block["note"]:
            text(block["note"], bx * HALF + 2, (by + bh) * HALF - 2.5 - 1.2 * block["note"].count("\n"), 1.4, title, "note", italic=True)

        def here(x, y):
            return round((bx + float(x)) * HALF, 4), round((by + float(y)) * HALF, 4)

        pins, segments, wired = {}, [], set()
        for line in block["parts"].split(";"):
            name, x, y, *more = line.split()
            ref, _, half = name.partition("/")
            half, mirror, turn = int(half or 1), "m" in more, int(([v for v in more if v != "m"] or [0])[0])
            part, bought = placed[ref], PARTS.get(placed[ref].buy)
            seen[ref] = seen.get(ref, 0) + 1
            fields = [("Footprint", part.footprint), ("Datasheet", bought.sheet if bought else ""), ("Description", part.why)]
            if bought:
                fields += [("Maker", bought.maker), ("Part number", bought.number), ("Also fits", bought.also)]
            at = here(x, y)
            for number, px, py, angle, hidden in put(part.symbol, ref, part.value, at, turn, mirror, half, fields, bool(bought)):
                spot_ = spot(*at, px, py, turn, mirror)
                if spot_ in [p[0] for n, p in pins.items() if n.startswith(f"{ref}.")]:
                    continue  # hidden behind another pin of the same net
                assert number in part.pins, (ref, number)
                away = (angle + turn + 180) % 360
                pins[f"{ref}.{number}"] = spot_, (180 - away) % 360 if mirror else away, part.pins[number]

        for line in filter(str.strip, block["wires"].split(";")):
            first, *rest = line.split()
            now = pins[first][0] if first in pins else here(*first.split(","))
            wired.add(first)
            for step in rest:
                if step[0] in "xy" and step not in pins:
                    to = (here(step[1:], 0)[0], now[1]) if step[0] == "x" else (now[0], here(0, step[1:])[1])
                    corners = [to]
                else:
                    to = pins[step][0]
                    wired.add(step)
                    corners = [(to[0], now[1]), to]
                for corner in corners:
                    if corner != now:
                        segments.append((now, corner))
                        now = corner
        names = [(net, here(x, y), way) for net, x, y, way in (line.split() for line in filter(str.strip, block["names"].split(";")))]
        for name, (at, away, net) in pins.items():
            if net is None:
                body.append(["no_connect", ["at", *at], uid("nc", name)])
            elif net == "GND" and name not in wired:
                if away in (90, 270):
                    ground(at, 180 if away == 90 else 0)
                else:
                    end = round(at[0] + (STEP if away == 0 else -STEP), 4), at[1]
                    segments.append((at, end))
                    ground(end)
            elif name.startswith("TP"):
                end = at[0], at[1] + 3 * HALF
                segments.append((at, end))
                label(net, end, "right")
            elif name not in wired and at not in [p for s in segments for p in s] + [p for _, p, _ in names]:
                raise ValueError(f"{name} hangs loose")
        for name in names:
            label(*name)
        for line in filter(str.strip, block.get("grounds", "").split(";")):
            ground(here(*line.split()))

        pieces = split(segments, {at for at, *_ in pins.values()})
        meets = {}
        for piece in sorted(pieces):
            body.append(["wire", ["pts", ["xy", *piece[0]], ["xy", *piece[1]]], ["stroke", ["width", 0], ["type", "default"]], uid("wire", *piece[0], *piece[1])])
            for p in piece:
                meets[p] = meets.get(p, 0) + 1
        for at, *_ in pins.values():
            meets[at] = meets.get(at, 0) + 1
        for p, n in meets.items():
            if n > 2:
                body.append(["junction", ["at", *p], ["diameter", 0], ["color", 0, 0, 0, 0], uid("dot", *p)])

    assert seen == {ref: 2 if part.symbol == PAIR else 1 for ref, part in placed.items()}, set(placed) ^ set(seen)
    text("Only for KiCad's own check: these nets get their power from outside", 318 * HALF, 184 * HALF, 1.4, "flags", italic=True)
    for i, net in enumerate(FLAGS):
        at, end = ((324 + i * 23) * HALF, 192 * HALF), ((324 + i * 23) * HALF, 194 * HALF)
        put("power:PWR_FLAG", f"#FLG{i + 1:02}", "PWR_FLAG", at)
        body.append(["wire", ["pts", ["xy", *at], ["xy", *end]], ["stroke", ["width", 0], ["type", "default"]], uid("wire", "flag", net)])
        ground(end) if net == "GND" else label(net, end, "right")

    sheet = ["kicad_sch", ["version", 20250610], ["generator", T("make_schematic")], ["generator_version", T("10.0")], ["uuid", T(ROOT)], ["paper", T("User"), PAGE[0] * HALF, PAGE[1] * HALF],
             ["title_block", ["title", T("Bob the Duck: power board")], ["date", T(DATE)], ["rev", T(VERSION)], ["comment", 1, T("Not built or tested yet. Made by make_schematic.py: change design.py or drawing.py")]],
             ["lib_symbols", *used.values()], *body, ["sheet_instances", ["path", T("/"), ["page", T("1")]]], ["embedded_fonts", "no"]]
    (HERE / f"{NAME}.kicad_sch").write_text(dumps(sheet) + "\n", encoding="utf8", newline="\n")
    ours = ["kicad_symbol_lib", ["version", 20241209], ["generator", T("make_schematic")], ["generator_version", T("9.0")], *[box_symbol(n) for n in SYMBOLS], pair_symbol(folder)]
    (HERE / f"{NAME}.kicad_sym").write_text(dumps(ours) + "\n", encoding="utf8", newline="\n")
    for kind, ending in (("sym", "kicad_sym"), ("fp", "pretty")):
        table = [f"{kind}_lib_table", ["version", 7], ["lib", ["name", T(NAME)], ["type", T("KiCad")], ["uri", T(f"${{KIPRJMOD}}/{NAME}.{ending}")], ["options", T("")], ["descr", T("Our own shapes")]]]
        (HERE / f"{kind}-lib-table").write_text(dumps(table) + "\n", encoding="utf8", newline="\n")
    print(len(seen), "parts drawn")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
