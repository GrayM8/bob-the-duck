"""Writes the three pad patterns KiCad doesn't have into power-board.pretty/.

TI_RGE0024M         TI drawing 4223975/B, land pattern: https://www.ti.com/lit/ds/symlink/tps25982.pdf
Keystone_3564_pair  Keystone catalog M65 page 42, "mounting detail for two clips"
Battery_lead        two 18 AWG wires, each through a hole of its own first so a tug never reaches the solder
"""

import uuid
from pathlib import Path

from sexp import Text as T
from sexp import dumps

HERE = Path(__file__).parent / "power-board.pretty"
SPACE = uuid.UUID("0b0f3a52-0a55-4f0b-9a0e-1f9f6f1b7a10")


class Pattern:
    def __init__(self, name, text, kind="smd"):
        self.name, self.items = name, []
        self.head = [["descr", T(text)], ["attr", kind]]

    def uid(self):
        return ["uuid", T(uuid.uuid5(SPACE, f"{self.name}{len(self.items)}"))]

    def label(self, kind, text, x, y, layer, size=1.0):
        self.items.append(["property", T(kind), T(text), ["at", x, y, 0], ["layer", T(layer)], self.uid(), ["effects", ["font", ["size", size, size], ["thickness", 0.15]]]])

    def text(self, text, x, y, layer="F.SilkS", size=1.0):
        self.items.append(["fp_text", "user", T(text), ["at", x, y, 0], ["layer", T(layer)], self.uid(), ["effects", ["font", ["size", size, size], ["thickness", 0.15]]]])

    def pad(self, number, x, y, w, h, shape="rect", drill=None, layers=("F.Cu", "F.Mask", "F.Paste"), kind=None, extra=()):
        kind = kind or ("thru_hole" if drill else "smd")
        self.items.append(["pad", T(number), kind, shape, ["at", x, y], ["size", w, h], *([["drill", drill]] if drill else []), ["layers", *map(T, layers)], *extra, self.uid()])

    def box(self, x0, y0, x1, y1, layer, width=0.1):
        self.items.append(["fp_rect", ["start", x0, y0], ["end", x1, y1], ["stroke", ["width", width], ["type", "solid"]], ["fill", "no"], ["layer", T(layer)], self.uid()])

    def line(self, x0, y0, x1, y1, layer="F.SilkS", width=0.12):
        self.items.append(["fp_line", ["start", x0, y0], ["end", x1, y1], ["stroke", ["width", width], ["type", "solid"]], ["layer", T(layer)], self.uid()])

    def save(self):
        HERE.mkdir(exist_ok=True)
        text = ["footprint", T(self.name), ["version", 20241229], ["generator", T("make_footprints")], ["generator_version", T("9.0")], ["layer", T("F.Cu")], *self.head, *self.items]
        (HERE / f"{self.name}.kicad_mod").write_text(dumps(text) + "\n", encoding="utf8", newline="\n")


THROUGH = ("*.Cu", "*.Mask")
SMALL = ["roundrect_rratio", 0.2]


def efuse():
    p = Pattern("TI_RGE0024M", "TI RGE0024M, 24-pin QFN 4 x 4 mm with two pads underneath: 25 is IN, 26 is ground")
    p.label("Reference", "REF**", 0, -3.2, "F.SilkS")
    p.label("Value", "TI_RGE0024M", 0, 3.4, "F.Fab")
    near = 3.825 / 2
    for i in range(6):
        along = -1.25 + 0.5 * i
        p.pad(str(1 + i), -near, along, 0.575, 0.24, "roundrect", extra=[SMALL])
        p.pad(str(7 + i), along, near, 0.24, 0.575, "roundrect", extra=[SMALL])
        p.pad(str(13 + i), near, -along, 0.575, 0.24, "roundrect", extra=[SMALL])
        p.pad(str(19 + i), -along, -near, 0.24, 0.575, "roundrect", extra=[SMALL])
    for number, y, tall, rows in (("25", -0.625, 1.45, (-1.0, -0.25)), ("26", 0.925, 0.85, (0.925,))):
        p.pad(number, 0, y, 2.7, tall, layers=("F.Cu", "F.Mask"))
        p.pad(number, 0, y, 2.7, tall, layers=("B.Cu",))
        for x in (-1.05, -0.35, 0.35, 1.05):
            for vy in rows:
                p.pad(number, x, vy, 0.5, 0.5, "circle", 0.25, ("*.Cu",))
        for x in (-0.9, 0, 0.9):  # solder paste in windows between the holes
            p.pad("", x * 0.78, y, 0.55, tall - 0.25, layers=("F.Paste",))
    p.box(-2, -2, 2, 2, "F.Fab")
    p.line(-2, -1, -1, -2, "F.Fab", 0.1)
    p.box(-2.5, -2.5, 2.5, 2.5, "F.CrtYd", 0.05)
    for x, y in ((1, 1), (1, -1), (-1, 1)):
        p.line(2.15 * x, 2.15 * y, 1.6 * x, 2.15 * y)
        p.line(2.15 * x, 2.15 * y, 2.15 * x, 1.6 * y)
    p.line(-2.45, -1.6, -2.45, -1.0, width=0.2)
    p.save()


def fuse():
    p = Pattern("Keystone_3564_pair", "Two Keystone 3564 clips for one MINI blade fuse, lying along x. The fuse's blades pass through the two bare holes and end 3.9 mm below the board", "through_hole")
    p.label("Reference", "REF**", 0, -1.1, "F.SilkS")
    p.label("Value", "Keystone_3564_pair", 0, 6, "F.Fab")
    for number, x in (("1", -4.1), ("2", 4.1)):
        for y in (-3.45, 3.45):
            p.pad(number, x, y, 3.6, 3.2, "roundrect", 2.4, THROUGH, extra=[["roundrect_rratio", 0.25]])
        p.pad("", x, 0, 3.1, 3.1, "circle", 3.1, THROUGH, "np_thru_hole")
        p.box(x - 3, -3.1, x + 3, 3.1, "F.Fab")
    p.box(-5.45, -1.9, 5.45, 1.9, "F.Fab")
    p.box(-7.25, -5.35, 7.25, 5.35, "F.CrtYd", 0.05)
    p.text("10 A", 0, 0.7, size=1.0)
    p.save()


def lead():
    p = Pattern("Battery_lead", "Two 18 AWG wires. Push each up through its bare hole, then down into its pad, and solder", "through_hole")
    p.label("Reference", "REF**", 0, -6.6, "F.Fab")
    p.label("Value", "Battery_lead", 0, 3, "F.Fab")
    for number, x, sign in (("1", -3, "+"), ("2", 3, "-")):
        p.pad(number, x, -3.9, 3.8, 3.8, "roundrect" if number == "1" else "circle", 1.7, THROUGH, extra=[["roundrect_rratio", 0.15]] if number == "1" else [])
        p.pad("", x, 0, 2.8, 2.8, "circle", 2.8, THROUGH, "np_thru_hole")
        p.text(sign, 0.9 if x < 0 else -0.9, -3.9 if x < 0 else -2.2, size=1.3)
        p.line(x - 1.15, -2.0, x - 1.15, -1.0, "F.Fab")
        p.line(x + 1.15, -2.0, x + 1.15, -1.0, "F.Fab")
    p.box(-5.1, -6.0, 5.1, 1.7, "F.CrtYd", 0.05)
    p.save()


if __name__ == "__main__":
    efuse(), fuse(), lead()
