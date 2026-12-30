"""Writes the pad patterns KiCad doesn't have into power-board-v3.pretty/. Uses the shelved board's tools.

Battery_wires  two 18 AWG wires that come in over the back edge and lie under a cable tie
Pololu_2815    Pololu drawing 0J1104. Top view, slider at the bottom. Two rows of pins and four bare copper wires
TO-220_lying   KiCad's, with bare copper under the metal tab
Ground_wire    a 22 AWG wire: down through its bare hole, up into its pad. Ground_hole is the same without the bare hole
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "power-board"))
import make_footprints as tools  # noqa: E402, the shelved board's file of the same name

tools.HERE = HERE / "power-board-v3.pretty"
Pattern, THROUGH = tools.Pattern, tools.THROUGH


def names(p, y_ref, y_value):
    p.label("Reference", "REF**", 0, y_ref, "F.SilkS")
    p.label("Value", p.name, 0, y_value, "F.Fab")
    p.text("${REFERENCE}", 0, 0, "F.Fab")


def battery():
    p = Pattern("Battery_wires", "Two 18 AWG wires, lying on the board under a cable tie", "through_hole")
    names(p, -3.6, 9)
    for number, x, sign in (("1", -2.35, "+"), ("2", 2.35, "-")):
        p.pad(number, x, 0, 3.6, 4.4, "roundrect" if number == "1" else "oval", 1.7, THROUGH, extra=[["roundrect_rratio", 0.15]] if number == "1" else [])
        p.text(sign, x * 2.1, -1.6, size=1.4)
        for side in (-1.15, 1.15):
            p.line(x + side, 2.6, x + side, 9.4)
    for x in (-4.1, 4.1):  # the cable tie goes round both wires
        p.pad("", x, 6.0, 2.8, 2.8, "circle", 2.8, THROUGH, "np_thru_hole")
    p.box(-5.55, -2.4, 5.55, 9.0, "F.CrtYd", 0.05)
    p.save()


def module():
    p = Pattern("Pololu_2815", "Pololu 2815 or 2814, 1.5 to 3 mm above the board on two rows of pins and four copper wires", "through_hole")
    names(p, -12.4, 12.4)
    for number, x in (("1", -7.5), ("2", -2.5), ("3", 2.5), ("4", 7.5)):
        p.pad(number, x, -9.14, 3.6, 3.6, "roundrect" if number == "1" else "circle", 1.5, THROUGH, extra=[["roundrect_rratio", 0.15]] if number == "1" else [])
    for side, first in ((-1, 5), (1, 11)):
        for i in range(6):
            p.pad(str(first + i), side * 8.89, -6.35 + 2.54 * i, 1.7, 1.7, "circle", 1.0, THROUGH)
    p.box(-10.16, -11.43, 10.16, 11.43, "F.SilkS", 0.15)
    p.box(-3.3, 8.2, 3.3, 10.8, "F.SilkS", 0.15)
    p.text("SLIDER: OFF", 0, 6.9, size=1.0)
    p.box(-10.3, -11.55, 10.3, 12.2, "F.CrtYd", 0.05)
    p.save()


def lying():
    p = Pattern("TO-220_lying", "TO-220 on its back, held by a nylon screw, with bare copper under its tab", "through_hole")
    names(p, 2.9, -21)
    for number, x in (("1", 0), ("2", 2.54), ("3", 5.08)):
        p.pad(number, x, 0, 1.9, 2.4, "rect" if number == "1" else "oval", 1.2, THROUGH)
    p.pad("", 2.54, -16.66, 3.4, 3.4, "circle", 3.4, THROUGH, "np_thru_hole")
    p.pad("2", 2.54, -9.4, 9.6, 8.6, layers=("F.Cu", "F.Mask"))
    p.box(-2.46, -19.46, 7.54, -4.4, "F.SilkS", 0.15)
    for x in (0, 2.54, 5.08):
        p.line(x, -4.4, x, -1.6)
    p.box(-2.7, -19.7, 7.8, 1.5, "F.CrtYd", 0.05)
    p.save()


def ground(name, bare):
    p = Pattern(name, "A 22 AWG ground wire" + (", through its bare hole first" if bare else ""), "through_hole")
    names(p, -2.4, 5)
    p.pad("1", 0, 0, 2.6, 2.6, "circle", 1.2, THROUGH)
    if bare:
        p.pad("", 0, 3.4, 2.0, 2.0, "circle", 2.0, THROUGH, "np_thru_hole")
    p.box(-1.5, -1.5, 1.5, 4.6 if bare else 1.5, "F.CrtYd", 0.05)
    p.save()


if __name__ == "__main__":
    battery(), module(), lying(), ground("Ground_wire", True), ground("Ground_hole", False)
