"""Battery, charging, switch, fuse, 5 V regulator, plugs and wire.

Each function returns one part in its own frame. Sizes come from the makers' drawings linked in `shape`;
the note says what the drawing leaves out.
"""

from math import atan2, degrees

from build123d import (
    Align, Axis, Box, Circle, Compound, Cylinder, FilletPolyline, Plane, Polyline, Pos, RegularPolygon, Rot, SlotOverall, Torus,
    chamfer, extrude, fillet, make_face, sweep,
)
from core import Body, Hole, Part, Port, Room, Shape

GREEN, BLACK, STEEL, GOLD, SILVER = "#1f6b3a", "#1b1c1f", "#b9bcc2", "#d8b04a", "#d5d7da"
RED, WIRE_BLACK, XT_YELLOW, TAN = "#c8201e", "#202124", "#e2a93b", "#a5866a"
MIN = Align.MIN, Align.MIN, Align.MIN


def bar(x0, x1, y0, y1, z0, z1):
    """A box from corner to corner."""
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def rod(r, a, b, hole=0.0):
    """A round bar or tube of radius r from point a to point b."""
    d = [q - p for p, q in zip(a, b)]
    length = sum(c * c for c in d) ** 0.5
    s = Cylinder(r, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
    if hole:
        s -= Cylinder(hole, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Plane(a, z_dir=d) * s


def group(*shapes):
    return Compound(children=[s for shape in shapes for s in shape.solids()])


def along_x(sketch, x0, x1):
    """Push a sketch drawn in (y, z) from x0 to x1."""
    return extrude(Plane((x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * sketch, amount=x1 - x0)


# ---------------------------------------------------------------- battery

PACK = 72, 58, 21  # length, width, height, at most
CELL = 18.5, 65.1  # across, long


def battery():
    """Origin: the middle. The cells lie along x and the wires leave toward -x."""
    length, width, height = PACK

    def bodies():
        wrap = along_x(SlotOverall(width, height), -length / 2, length / 2)
        wrap -= along_x(SlotOverall(width - 0.6, height - 0.6), -length / 2 + 0.3, length / 2 - 0.3)
        wrap -= along_x(SlotOverall(width - 9, height - 9), -length / 2 - 1, length / 2 + 1)
        cells = [rod(CELL[0] / 2, (length / 2 - 0.8 - CELL[1], y, 0), (length / 2 - 0.8, y, 0)) for y in (-18.6, 0, 18.6)]
        return [
            Body("wrap", wrap, "#1f5fae"),
            Body("cells", group(*cells), "#8cc63f"),
            Body("protection board", bar(-33.5, -31.9, -22, 22, -8.5, 8.5), GREEN, "board"),
            Body("plus wire", rod(0.85, (-33.5, 4, 0), (-length / 2 - 1, 4, 0)), RED, "rubber"),
            Body("minus wire", rod(0.85, (-33.5, -4, 0), (-length / 2 - 1, -4, 0)), WIRE_BLACK, "rubber"),
        ]

    return Part(
        "battery", "Battery pack", "bought", "electronics", "Runs the whole robot: three cells in a row, about 11 volts.",
        bodies,
        Shape("estimated", "https://liionwholesale.com/products/3s1p-3-7v-3500mah-18650-battery-with-wires-and-connector-lg-mj1-cell-inside", 3,
              "Drawn at 72 x 58 x 21, the largest size in our notes from the seller's page. The cells are to LG's datasheet. "
              "The board's place, the wrap's color, the side the wires leave from, their size (22 AWG) and length (about 80 mm) "
              "and the weight are guesses: measure the pack when it arrives."),
        155, maker="Liion Wholesale 3s1pmj1", price=26.99,
        link="https://liionwholesale.com/products/3s1p-3-7v-3500mah-18650-battery-with-wires-and-connector-lg-mj1-cell-inside",
        ports=(Port("plus", (-length / 2 - 1, 4, 0), (-1, 0, 0), "bare wire 22 AWG", ("+",)),
               Port("minus", (-length / 2 - 1, -4, 0), (-1, 0, 0), "bare wire 22 AWG", ("-",))),
    )


# ---------------------------------------------------------------- charging jack

JACK_THREAD, JACK_THREAD_LENGTH = 7.94, 5.7  # 5/16-32
JACK_NUT, JACK_WASHER = 2.1, 0.3  # thick
JACK_LINK = "https://www.sameskydevices.com/product/resource/pj-005a.pdf"
JACK_HOLE = 8.6  # in the printed plate: the thread can be 8.24, and holes print up to 0.35 small
JACK_PLATE = 2.4  # the plate's thickness there. Thread left over past the nut: 0.9, and 0.3 if thread and nut are both at their worst
JACK_EARS = 5.0, 11.0  # wide, tall: a pocket this shape, 0.2 larger all round, keeps the jack from turning
JACK_TAGS = {"plus": (4.0, 0), "minus": (0, -3.4), "switched": (-4.0, 0)}  # terminals 1, 2 and 3


def jack():
    """Origin: the middle of the flange's front face, which rests on the inside of the plate. x points into the robot."""

    def bodies():
        shell = rod(JACK_THREAD / 2, (-JACK_THREAD_LENGTH, 0, 0), (0, 0, 0)) + rod(5.3, (0, 0, 0), (2.7, 0, 0))
        shell += rod(JACK_EARS[1] / 2, (0, 0, 0), (2.7, 0, 0)) & bar(0, 2.7, -JACK_EARS[0] / 2, JACK_EARS[0] / 2, -6, 6)  # two ears make it 11.0 up and down
        inside = rod(5.7 / 2, (-JACK_THREAD_LENGTH, 0, 0), (3.8, 0, 0))
        plastic = rod(8.41 / 2, (2.7, 0, 0), (7.8, 0, 0)) - inside
        for z0, z1 in ((1.7, 3.5), (-3.2, -1.7)):
            plastic += bar(7.8, 10.4, -2.4, 2.4, z0, z1) & rod(8.41 / 2, (7, 0, 0), (11, 0, 0))
        pin = rod(1.0, (-3.9, 0, 0), (3.8, 0, 0)) - bar(-4, 3, -2, 2, -0.325, 0.325)
        tags = []
        for y, z in JACK_TAGS.values():
            tag = bar(7.8, 13.8, -1.4, 1.4, -0.15, 0.15) + Pos(13.8, 0, 0) * Cylinder(1.4, 0.3)
            slot = bar(12.0, 13.4, -0.6, 0.6, -1, 1) + Pos(12.0, 0, 0) * Cylinder(0.6, 2) + Pos(13.4, 0, 0) * Cylinder(0.6, 2)
            tags.append(Pos(0, y, z) * Rot(degrees(atan2(z, y)) + 90, 0, 0) * (tag - slot))
        return [
            Body("threaded shell", shell - inside, STEEL, "metal"),
            Body("plastic body", plastic, BLACK),
            Body("center pin", pin, SILVER, "metal"),
            Body("solder tags", group(*tags), SILVER, "metal"),
        ]

    return Part(
        "jack", "Charging jack", "bought", "electronics", "Where the charger plugs in.", bodies,
        Shape("maker drawing", JACK_LINK, 0.3,
              "The tags' distance from the middle (4.0, 3.4 for minus), the plastic posts and the two ears on the flange are scaled off the drawing. The weight is a guess."),
        5, maker="Same Sky PJ-005A", price=3.13,
        link="https://www.digikey.com/en/products/detail/same-sky-formerly-cui-devices/PJ-005A/165838",
        ports=(Port("charger", (-JACK_THREAD_LENGTH, 0, 0), (-1, 0, 0), "5.5 x 2.1 mm round plug, 9 mm deep", ("+ in the middle", "- outside")),
               *(Port(name, (12.7, y, z), (1, 0, 0), "solder tag 2.8 mm", (number,))
                 for (name, (y, z)), number in zip(JACK_TAGS.items(), ("1", "2", "3")))),
        rooms=lambda: [Room("charger plug", rod(7, (-JACK_THREAD_LENGTH - 40, 0, 0), (-JACK_THREAD_LENGTH - 0.5, 0, 0)))],
    )


def jack_washer():
    """Origin: the middle of the face that rests on the outside of the plate. It goes toward -x."""
    return Part(
        "jack_washer", "Charging jack washer", "bought", "screw", "Spreads the nut's pressure on the plate.",
        lambda: [Body("washer", rod(5.05, (-JACK_WASHER, 0, 0), (0, 0, 0), 4.05), STEEL, "metal")],
        Shape("maker drawing", JACK_LINK, 0.3), 0.1, maker="Comes with the PJ-005A",
    )


def jack_nut():
    """Origin: the middle of the face that meets the washer. It goes toward -x. 10 mm across its flats."""

    def bodies():
        nut = along_x(RegularPolygon(5, 6, major_radius=False) - Circle(JACK_THREAD / 2 + 0.02), -JACK_NUT, 0)
        return [Body("nut", nut & rod(5.6, (-JACK_NUT, 0, 0), (0, 0, 0)), STEEL, "metal")]

    return Part("jack_nut", "Charging jack nut", "bought", "screw", "Holds the charging jack in its plate.", bodies,
                Shape("maker drawing", JACK_LINK, 0.3, "Corners trimmed to 11.2 across, scaled off the drawing."), 0.5, maker="Comes with the PJ-005A, 5/16-32")


# ---------------------------------------------------------------- switch

SWITCH_BOARD = 20.32, 22.86, 1.57  # each edge can be 0.3 off
SWITCH_GROOVE = 21.0, 23.4, 2.0  # wide, deep, thick, in the printed holder: the largest board, plus 0.2 on each side to slide
SWITCH_LINK = "https://www.pololu.com/file/0J1407/big-mosfet-slide-switch-with-reverse-voltage-protection-dimensions.pdf"
SWITCH_SMALL = ("in", "in", "ground", "ground")  # the first four small holes on each side, counted from the big holes


def power_switch():
    """Origin: the middle of the edge the slider sticks out of, on the parts' side. y points into the board, z out of the parts."""
    width, depth, thick = SWITCH_BOARD
    big = {"in": -7.5, "ground_in": -2.5, "ground_out": 2.5, "out": 7.5}
    big_y = depth - 2.29
    small = [(s * 8.89, 5.08 + 2.54 * i) for s in (-1, 1) for i in range(6)] + [(x, 5.72) for x in (-2.54, 0, 2.54)]

    def bodies():
        board = bar(-width / 2, width / 2, 0, depth, -thick, 0)
        drill = [Pos(x, big_y, 0) * Cylinder(1.09, 9) for x in big.values()] + [Pos(x, y, 0) * Cylinder(0.51, 9) for x, y in small]
        pads = [bar(x - 1.75, x + 1.75, big_y - 1.7, big_y + 1.7, 0, 0.05) if "ground" in name else Pos(x, big_y, 0.025) * Cylinder(1.75, 0.05)
                for name, x in big.items()]
        pads += [Pos(x, y, 0.025) * Cylinder(0.85, 0.05) for x, y in small]
        chips, legs = [], []
        for x in (-3.68, 3.68):
            chips.append(bar(x - 3.37, x + 3.37, 10.0, 15.9, 0.05, 2.4))
            legs.append(bar(x - 2.73, x + 2.73, 15.9, 17.5, 0, 0.9))
            legs += [bar(x + a, x + a + 0.9, 7.2, 10.0, 0, 0.9) for a in (-2.73, 1.83)]
        return [
            Body("board", board - group(*drill), GREEN, "board"),
            Body("solder pads", group(*[p - group(*drill) for p in pads]), SILVER, "metal"),
            Body("switching transistors", group(*chips), BLACK),
            Body("transistor legs", group(*legs), SILVER, "metal"),
            Body("slide switch", bar(-3.35, 3.35, 0.6, 3.2, 0, 1.4), STEEL, "metal"),
            Body("slider", bar(0.1, 1.42, -0.92, 0.6, 0.1, 1.2), BLACK),
            Body("light", bar(4.95, 5.75, 1.1, 2.7, 0, 0.6), "#7ee04a", "glow"),
            Body("small parts", group(bar(-6.5, -4.7, 5.05, 6.4, 0, 1.1), bar(-8.1, -5.9, 1.5, 2.8, 0, 1.0),
                                      bar(4.85, 5.8, 4.1, 5.85, 0, 0.5), bar(6.25, 7.2, 4.1, 5.85, 0, 0.5)), "#2b2c30"),
        ]

    top = (0, 0, 1)
    ports = [Port(name, (x, big_y, -thick), (0, 0, -1), "solder hole 2.18 mm", (pin,))
             for (name, x), pin in zip(big.items(), ("VIN", "GND", "GND", "VOUT"))]
    ports += [Port(f"small_{'in' if s < 0 else 'out'}_{i + 1}", (s * 8.89, 17.78 - 2.54 * i, -thick), (0, 0, -1), "solder hole 1.02 mm",
                   (("VIN" if s < 0 else "VOUT") if i < 2 else "GND",)) for s in (-1, 1) for i in range(4)]
    return Part(
        "power_switch", "Power switch", "bought", "electronics", "Turns the robot on and off, and blocks a battery put on backward.", bodies,
        Shape("maker drawing", SWITCH_LINK, 0.3,
              "The slider's height and the small parts are scaled off the drawing. Its travel isn't given. Drawn switched on: toward the VOUT side."),
        2.7, maker="Pololu 2815", price=8.49, link="https://www.pololu.com/product/2815",
        ports=tuple(ports),
        holes=tuple(Hole((x, big_y, 0), top, 2.18, "wire up to 14 AWG, or M2") for x in big.values()),
        rooms=lambda: [Room("finger", bar(-6, 6, -12, -1, -5, 7)), Room("solder and wires", bar(-9.5, 9.5, 17, depth, -8, -thick))],
    )


# ---------------------------------------------------------------- 5 V regulator

REGULATOR_LINK = "https://www.pololu.com/product/4091/resources"


def regulator():
    """Origin: the middle of the board's top face. z points out of the coil, and the solder holes are along the -y edge."""
    half, thick = 12.7, 1.57
    screws = [(-10.55, -10.55), (10.55, -10.55), (10.55, 10.55)]
    names = ("out", "ground", "ground", "in", "vrp", "enable")  # left to right from above
    columns = [-6.35 + 2.54 * i for i in range(6)]

    def can(x, y, stripe):
        base = extrude(chamfer(Box(6.8, 6.8, 0.4).edges().filter_by(Axis.Z)[:2], 1.2).faces().sort_by(Axis.Z)[0], amount=-1.9)
        base = Pos(x, y, -base.bounding_box().min.Z) * base
        metal = Pos(x, y, 1.9) * Cylinder(3.15, 4.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        mark = Pos(x, y, 6.05) * (Cylinder(3.0, 0.1) & bar(1.2, 4, -4, 4, -1, 1))
        return base, metal - mark, (mark, stripe)

    def bodies():
        drill = [Pos(x, y, 0) * Cylinder(1.09, 9) for x, y in screws] + [Pos(x, y, 0) * Cylinder(0.51, 9) for x in columns for y in (-8.89, -11.43)]
        pads = [Pos(x, y, 0.025) * (Box(1.7, 1.7, 0.05) if name == "ground" else Cylinder(0.85, 0.05)) for x, name in zip(columns, names) for y in (-8.89, -11.43)]
        coil = bar(-11.75, -1.75, -6.15, 4.85, 0.2, 3.8)
        coil = fillet(coil.edges().filter_by(Axis.Z) + coil.faces().sort_by(Axis.Z)[-1].edges(), 0.6)
        cans = [can(1.0, 8.65, "#4aa7d8"), can(8.1, 4.2, BLACK)]
        ceramic = [bar(x, x + 1.85, 8.25, 11.7, 0, 1.6) for x in (-12.1, -9.95, -7.75, -5.6)]
        under = [bar(-2.55 + x, 0.95 + x, y, y + 1.8, -thick - 1.8, -thick) for x in (-1.9, 2.7) for y in (-4.2, -6.4)]
        under += [bar(-11.5, -8.05, y, y + 1.8, -thick - 1.8, -thick) for y in (-0.9, 1.4, 3.7)]
        return [
            Body("board", bar(-half, half, -half, half, -thick, 0) - group(*drill), GREEN, "board"),
            Body("solder pads", group(*[p - group(*drill) for p in pads]), GOLD, "metal"),
            Body("coil", coil, "#6b6f7a"),
            Body("coil feet", group(bar(-8.7, -4.7, -7.3, -6.15, 0, 0.6), bar(-8.7, -4.7, 4.85, 6.0, 0, 0.6)), SILVER, "metal"),
            Body("capacitor feet", group(*[c[0] for c in cans]), BLACK),
            Body("capacitor cans", group(*[c[1] for c in cans]), STEEL, "metal"),
            *[Body(f"capacitor mark {i + 1}", c[2][0], c[2][1]) for i, c in enumerate(cans)],
            Body("transistor", bar(2.7, 8.9, -7.35, -0.6, 0.05, 2.4), BLACK),
            Body("transistor legs", group(bar(1.4, 2.7, -6.7, -1.25, 0, 0.6), bar(8.9, 11.7, -6.7, -5.8, 0, 0.8), bar(8.9, 11.7, -2.1, -1.2, 0, 0.8)), SILVER, "metal"),
            Body("small capacitors", group(*ceramic, *under), TAN),
            Body("control chip", bar(-2.25, 2.75, 0.55, 5.55, -thick - 0.9, -thick), BLACK),
        ]

    pins = {"out": "VOUT", "ground": "GND", "in": "VIN"}
    ports, seen = [], set()
    for x, name in zip(columns, names):
        if name not in pins:
            continue
        name_ = name if name != "ground" else ("ground_in" if "ground_out" in seen else "ground_out")
        seen.add(name_)
        ports.append(Port(name_, (x, -10.16, -thick), (0, 0, -1), "two solder holes 1.02 mm, 2.54 apart", (pins[name],)))
    return Part(
        "regulator", "5 volt regulator", "bought", "electronics", "Turns battery power into 5 volts for the computer, eyes and sound.", bodies,
        Shape("maker drawing", REGULATOR_LINK, 0.3,
              "The heights of the coil (3.8), transistor (2.4) and small parts are scaled off the drawing. The tallest parts, 6.1 above and 1.8 below, are its own numbers."),
        7, maker="Pololu D36V50F5, 4091", price=44.95, link="https://www.pololu.com/product/4091",
        ports=tuple(ports), holes=tuple(Hole((x, y, 0), (0, 0, 1), 2.18, "M2 clearance") for x, y in screws),
        rooms=lambda: [Room("solder", bar(-7.5, 7.5, -half, -7.8, -thick - 3, -thick))],
    )


# ---------------------------------------------------------------- battery plug

XT30_LINK = "https://www.rotorama.com/assets/docs/b44c1efac18d74bc06d6cbcc02bbcd47/45426-1/manual-xt30u-en.pdf"
XT30_NOTE = ("Length, width and solder ends follow the maker's drawing of the joined pair (20.1 +-0.5 x 10.2 +-0.3). "
             "The thickness (5.2), the inside and the weight are guesses.")


def _xt30_outline(shrink=0.0):
    """The housing's end shape in (y, z): plus is the square end, minus the one with cut corners."""
    a, b, c, d = 5.1 - shrink, 2.6 - shrink, 1.55 - shrink * 0.4, max(0.6 - shrink * 0.4, 0.1)
    pts = [(a - d, -b), (a, -b + d), (a, b - d), (a - d, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b)]
    return make_face(Polyline(*pts, close=True))


def _xt30_cups(x0, x1):
    """The two solder ends, half cut away on their outer side."""
    end = 0.5 if x1 > x0 else -0.5
    cups = [rod(1.25, (x0, y, 0), (x0 + end, y, 0)) + (rod(1.25, (x0 + end, y, 0), (x1, y, 0), 0.85) & bar(min(x0, x1), max(x0, x1), *sorted((0, y)), -2, 2))
            for y in (2.5, -2.5)]
    return Body("solder ends", group(*cups), GOLD, "metal")


def xt30_female():
    """The battery's half, with hidden contacts. Both halves share one origin: put them in the same place and they are
    plugged together. x = 0 is where the housings meet. This half is on the -x side, with its wires toward -x."""

    def bodies():
        housing = along_x(_xt30_outline(), -3.45, 0) + along_x(_xt30_outline(0.95), 0, 8)
        housing -= group(*[rod(1.25, (-4, y, 0), (9, y, 0)) for y in (2.5, -2.5)])
        sockets = group(*[rod(1.25, (-3.45, y, 0), (7.6, y, 0), 1.0) for y in (2.5, -2.5)])
        return [Body("housing", housing, XT_YELLOW), Body("contacts", sockets, GOLD, "metal"), _xt30_cups(-3.45, -6.4)]

    return Part("xt30_female", "Battery plug, battery's half", "bought", "electronics", "Joins the battery to the robot. Pull it apart to be sure the power is off.",
                bodies, Shape("estimated", XT30_LINK, 0.5, XT30_NOTE), 1.4, maker="Amass XT30U-F", price=1.0,
                link="https://www.getfpv.com/amass-xt30-u-lipo-connector-set-5-pairs.html",
                ports=(Port("plus", (-6.4, 1.9, 0), (-1, 0, 0), "solder cup", ("+",)), Port("minus", (-6.4, -1.9, 0), (-1, 0, 0), "solder cup", ("-",)),
                       Port("plug", (0, 0, 0), (1, 0, 0), "XT30", ("+", "-"))))


def xt30_male():
    """The robot's half, with two pins inside a shell. Same origin as the other half; its wires go toward +x."""

    def bodies():
        housing = along_x(_xt30_outline(), 0, 10.73) - along_x(_xt30_outline(0.8), -1, 8.4)
        housing -= group(*[rod(1.0, (8, y, 0), (11, y, 0)) for y in (2.5, -2.5)])
        pins = group(*[rod(1.0, (0.8, y, 0), (10.73, y, 0)) - bar(0, 6, y - 0.15, y + 0.15, -2, 2) for y in (2.5, -2.5)])
        return [Body("housing", housing, XT_YELLOW), Body("pins", pins, GOLD, "metal"), _xt30_cups(10.73, 13.7)]

    return Part("xt30_male", "Battery plug, robot's half", "bought", "electronics", "Joins the battery to the robot. Pull it apart to be sure the power is off.",
                bodies, Shape("estimated", XT30_LINK, 0.5, XT30_NOTE), 1.4, maker="Amass XT30U-M", price=1.0,
                link="https://www.getfpv.com/amass-xt30-u-lipo-connector-set-5-pairs.html",
                ports=(Port("plus", (13.7, 1.9, 0), (1, 0, 0), "solder cup", ("+",)), Port("minus", (13.7, -1.9, 0), (1, 0, 0), "solder cup", ("-",)),
                       Port("plug", (0, 0, 0), (-1, 0, 0), "XT30", ("+", "-"))),
                rooms=lambda: [Room("other half on its way in", along_x(_xt30_outline(), -14, 0))])


# ---------------------------------------------------------------- fuse

def fuse():
    """Origin: the middle of the body's lower face, where the blades leave. The blades point toward -z."""

    def bodies():
        body = bar(-5.45, 5.45, -1.9, 1.9, 7.1, 8.8) + bar(-4.85, 4.85, -1.9, 1.9, 1.6, 7.1) + bar(-4.85, 4.85, -0.95, 0.95, 0, 1.6)
        blades = []
        for s in (-1, 1):
            tip = make_face(Polyline((-1.4, 0), (1.4, 0), (1.4, -4.9), (0.95, -7.5), (-0.95, -7.5), (-1.4, -4.9), close=True))
            blades.append(Pos(s * 4.05, 0.405, 0) * extrude(Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * tip, amount=0.81))
        return [Body("body", body, "#d8231f"), Body("blades", group(*blades), SILVER, "metal")]

    return Part("fuse", "Fuse, 10 amp", "bought", "electronics", "Melts and cuts the power if a wire is shorted.", bodies,
                Shape("maker drawing", "https://docs.rs-online.com/fc43/0900766b8002e90e.pdf", 0.2, "The steps in the plastic are scaled off the drawing. The weight is a guess."),
                0.7, maker="Littelfuse 0297010 (MINI, 10 A)", price=0.4, link="https://www.digikey.com/en/products/result?keywords=0297010.WXNV",
                ports=(Port("in", (-4.05, 0, -4), (0, 0, -1), "blade 2.8 mm"), Port("out", (4.05, 0, -4), (0, 0, -1), "blade 2.8 mm")))


FUSE_IN_HOLDER = (0, 0, 9.5)  # where the fuse's origin sits


def fuse_holder():
    """Origin: the middle, on the wires' center line. The wires run along x and the lid lifts off toward +z."""

    def bodies():
        block = bar(-10.5, 10.5, -5.5, 5.5, -5.5, 8)
        block = fillet(block.edges().filter_by(Axis.X), 1.5)
        neck = Pos(0, 0, 8) * extrude(SlotOverall(17, 8), amount=4.5)
        room = Pos(0, 0, 9.4) * extrude(SlotOverall(14, 5), amount=4) + bar(-5.6, -2.5, -0.6, 0.6, 1.5, 10) + bar(2.5, 5.6, -0.6, 0.6, 1.5, 10)
        grips = [rod(r, (s * a, 0, 0), (s * b, 0, 0)) for s in (-1, 1) for a, b, r in
                 ((10.5, 13, 3.4), (13, 14, 2.6), (14, 15.5, 3.2), (15.5, 16.5, 2.5), (16.5, 18, 3.0), (18, 19, 2.4), (19, 20.5, 2.8))]
        lid = Pos(0, 0, 8.2) * extrude(SlotOverall(20, 11), amount=12.3) - Pos(0, 0, 8.1) * extrude(SlotOverall(17.3, 8.3), amount=4.6)
        lid -= Pos(0, 0, 12) * extrude(SlotOverall(14, 5), amount=7)
        strap = bar(9.8, 14.5, -1.5, 1.5, 9.2, 10.4) + bar(13.3, 14.5, -1.5, 1.5, 2.8, 9.2)
        return [
            Body("holder", block + neck - room + group(*grips), "#26272a", "rubber"),
            Body("lid", lid + strap, "#2f3034", "rubber"),
            Body("wires", group(rod(1.1, (-26, 0, 0), (-20.5, 0, 0)), rod(1.1, (20.5, 0, 0), (26, 0, 0))), WIRE_BLACK, "rubber"),
        ]

    return Part("fuse_holder", "Fuse holder", "bought", "electronics", "Holds the fuse in the battery's plus wire, close to the plug.", bodies,
                Shape("estimated", "https://www.littelfuse.com/FHM", 4,
                      "No drawing found. Sized from a photo by its wire and its fuse: about 41 x 11 x 26 mm, could be 4 mm off. "
                      "From the datasheet: 18 AWG black wires, 3.7 in (94 mm) long. Only their first few mm are drawn here. The weight is a guess."),
                12, maker="Littelfuse 0FHM0003ZXJS", price=6.96,
                link="https://www.digikey.com/en/products/detail/littelfuse-commercial-vehicle-products/0FHM0003ZXJS/29571868",
                ports=(Port("in", (-26, 0, 0), (-1, 0, 0), "bare wire 18 AWG, 94 mm"), Port("out", (26, 0, 0), (1, 0, 0), "bare wire 18 AWG, 94 mm"),
                       Port("fuse", FUSE_IN_HOLDER, (0, 0, 1), "MINI blade fuse")),
                rooms=lambda: [Room("lid and fuse coming out", bar(-11, 15, -7, 7, 21, 40))])


# ---------------------------------------------------------------- small parts

def diode(span=12.7):
    """Origin: the middle of the body, which lies along x. Both legs are bent down (-z), `span` apart. The banded end is at +x."""
    half = span / 2

    def bodies():
        leg = []
        for s in (-1, 1):
            corner = (s * half, 0, 0)
            leg.append(rod(0.39, (s * 2.3, 0, 0), corner) + Pos(*corner) * Cylinder(0.39, 0.78) + rod(0.39, corner, (s * half, 0, -8)))
        shell = rod(1.18, (-2.32, 0, 0), (2.32, 0, 0))
        band = rod(1.2, (1.2, 0, 0), (1.8, 0, 0))
        return [Body("body", shell - band, BLACK), Body("band", band, SILVER), Body("legs", group(*leg), SILVER, "metal")]

    return Part("diode", "Eye diode", "bought", "electronics", "Lets current flow only one way, into an eye.", bodies,
                Shape("maker drawing", "https://www.diodes.com/assets/Datasheets/1N5817-1N5819.pdf", 0.55,
                      f"Body 4.06 to 5.21 long and 2.00 to 2.72 across, legs 0.71 to 0.864: drawn in the middle of each. Legs drawn bent {span:g} apart and cut to 8 mm, as we'd fit them."),
                0.3, maker="Diodes Incorporated 1N5817-T", price=0.39, link="https://www.digikey.com/en/products/detail/diodes-incorporated/1N5817-T/22052",
                ports=(Port("in", (-half, 0, -8), (0, 0, -1), "wire leg", ("anode",)), Port("out", (half, 0, -8), (0, 0, -1), "wire leg, banded end", ("cathode",))))


def _capacitor(length, color, print_color):
    """A round capacitor standing on its legs, 10 mm across. The stripe marks minus."""

    def bodies():
        can = rod(5, (0, 0, 0), (0, 0, length))
        can = fillet(can.edges().sort_by(Axis.Z)[-1], 0.8) - (rod(6, (0, 0, 1.8), (0, 0, 2.8)) - rod(4.7, (0, 0, 1), (0, 0, 3)))
        top = rod(3.9, (0, 0, length - 0.15), (0, 0, length + 0.01)) & bar(-9, 9, -9, 9, 0, length)
        stripe = rod(5.02, (0, 0, 3.2), (0, 0, length - 1), 4.9) & bar(-6, 0, -1.6, 1.6, 0, length)
        return [
            Body("sleeve", can - top - stripe, color), Body("top", top, STEEL, "metal"), Body("minus stripe", stripe, print_color),
            Body("legs", group(rod(0.3, (2.5, 0, -8), (2.5, 0, 0)), rod(0.3, (-2.5, 0, -6), (-2.5, 0, 0))), SILVER, "metal"),
        ]

    ports = (Port("plus", (2.5, 0, -6), (0, 0, -1), "wire leg 0.6 mm", ("+",)), Port("minus", (-2.5, 0, -6), (0, 0, -1), "wire leg 0.6 mm", ("-",)))
    return bodies, ports


def servo_capacitor():
    """The 25 volt one across the servos' battery power. Origin: the middle of its base, legs toward -z, plus at +x."""
    bodies, ports = _capacitor(20, "#23252b", "#c9a64e")
    return Part("servo_capacitor", "Servo power capacitor", "bought", "electronics", "Smooths the servos' power when they start, stop and brake.", bodies,
                Shape("maker drawing", "https://industrial.panasonic.com/cdbs/www-data/pdf/RDF0000/ABA0000C1259.pdf", 1,
                      "Case 10 x 20, legs 0.6 thick and 5.0 apart. Colors, groove and weight are guesses. Legs drawn cut to 6 and 8 mm."),
                2.6, maker="Panasonic EEU-FR1E102, 1000 uF 25 V", ports=ports)


def antenna_capacitor():
    """The 16 volt one across the antenna servos' 5 volts. Origin: the middle of its base, legs toward -z, plus at +x."""
    bodies, ports = _capacitor(16, "#c9a64e", BLACK)
    return Part("antenna_capacitor", "Antenna power capacitor", "bought", "electronics", "Smooths the 5 volts when the antenna servos move.", bodies,
                Shape("maker drawing", "https://www.nichicon.co.jp/english/series_items/catalog_pdf/e-ufw.pdf", 1.5,
                      "Case 10 (0.5 more at most) x 16 +-1.5, legs 0.6 thick and 5.0 apart. Groove and weight are guesses. Legs drawn cut to 6 and 8 mm."),
                2.2, maker="Nichicon UFW1C102MPD, 1000 uF 16 V", price=0.63, link="https://www.digikey.com/en/products/detail/nichicon/UFW1C102MPD/1964110",
                ports=ports)


# ---------------------------------------------------------------- charger

def _plug_bodies():
    """The charger's round plug, tip toward +x, with x = 0 at the front of its handle."""
    metal = rod(2.75, (0, 0, 0), (9.5, 0, 0), 1.05)
    handle = rod(4.6, (-14, 0, 0), (0, 0, 0)) + rod(3.6, (-25, 0, 0), (-14, 0, 0))
    return [Body("plug", metal, SILVER, "metal"), Body("handle", handle, BLACK, "rubber")]


def charger_plug():
    """Origin: the front of the handle, in the middle. The metal end points toward +x."""
    return Part("charger_plug", "Charger's plug", "bought", "electronics", "Goes into the charging jack on the robot's back.", _plug_bodies,
                Shape("estimated", "https://www.waveshare.com/product/accessories/psu-12.6v2a-5.5-2.1-eu.htm", 2,
                      "5.5 x 2.1 mm is the maker's number. The metal's length (9.5) and the handle (9.2 across, 25 long) are guessed from a photo."),
                6, maker="Part of the Waveshare charger", ports=(Port("plug", (9.5, 0, 0), (1, 0, 0), "5.5 x 2.1 mm round plug", ("+ in the middle", "- outside")),))


def charger():
    """Not on the robot. Origin: the middle of the case. The wall plug points toward +z and the cable leaves toward -y."""

    def bodies():
        w, h, d = 43.2, 71.2, 29.0
        case = fillet(Box(w, h, d).edges(), 2.5)
        seam = Box(w + 1, h + 1, 1) - Box(w - 0.8, h - 0.8, 2)
        label = bar(-18, 18, -32, -9.2, d / 2 - 0.2, d / 2)
        relief = group(*[rod(r, (0, -h / 2 - a, 0), (0, -h / 2 - b, 0)) for a, b, r in ((0, 2, 6), (2, 4, 4), (4, 5, 3.2), (5, 7, 3.8), (7, 8, 3), (8, 10, 3.6), (10, 12, 3))])
        blades = [bar(x - 0.75, x + 0.75, 14 - 3.2, 14 + 3.2, d / 2 + 5.7, d / 2 + 5.7 + 16) for x in (-6.35, 6.35)]
        path = FilletPolyline((0, -h / 2 - 12, 0), (0, -h / 2 - 45, 0), (55, -h / 2 - 45, 0), (55, 45, 0), radius=18)
        cable = sweep(Plane(path @ 0, z_dir=path % 0) * Circle(2), path)
        end, way = path @ 1, path % 1
        put = Pos(*(end + way * 25)) * Rot(0, 0, degrees(atan2(way.Y, way.X)))
        return [
            Body("case", case - seam - label, BLACK), Body("label", label, "#3a3c42"),
            Body("wall plug plate", rod(19.6, (0, 14, d / 2), (0, 14, d / 2 + 5.7)), "#202125"),
            Body("wall plug blades", group(*blades), SILVER, "metal"), Body("cable grip", relief, BLACK, "rubber"),
            Body("cable", cable, BLACK, "rubber"), *[Body(b.name, put * b.solid, b.color, b.finish) for b in _plug_bodies()],
        ]

    return Part("charger", "Charger", "bought", "electronics", "Charges the battery through the jack on the robot's back. It stays on the desk.", bodies,
                Shape("maker drawing", "https://www.waveshare.com/product/accessories/psu-12.6v2a-5.5-2.1-eu.htm", 0.3,
                      "The case and the 5.7 mm plug plate are the maker's numbers. The US blades, the cable and the round plug are guessed from photos, and so is the weight. "
                      "The real cable is 1.5 m long; only a short piece is drawn."),
                130, maker="Waveshare PSU-12.6V2A-5.5-2.1, US plug", price=6.99, link="https://www.waveshare.com/product/accessories/psu-12.6v2a-5.5-2.1-eu.htm",
                ports=(Port("wall", (0, 14, 29 / 2 + 5.7), (0, 0, 1), "US wall plug"),))


# ---------------------------------------------------------------- wire

WIRE_18 = 2.3  # outside diameter of 18 AWG silicone wire


def wire_18awg():
    """A coil of one red and one black meter, as it arrives. Origin: the middle of the coil, which lies flat."""

    def bodies():
        def coil(z):
            return group(*[Pos(0, 0, z) * Torus(26 + 2.4 * i, WIRE_18 / 2) for i in range(2)])
        return [Body("red", coil(-1.2), RED, "rubber"), Body("black", coil(1.2), WIRE_BLACK, "rubber")]

    return Part("wire_18awg", "Thick power wire, 1 m of red and black", "bought", "wire", "Carries battery power around the robot.", bodies,
                Shape("estimated", "https://www.getfpv.com/silicone-wire-18awg-1mtr.html", 0.3, "The outside diameter (2.3) is typical for this wire, not the seller's number. The coil's shape is only for looks. The weight is a guess."),
                24, maker="18 AWG silicone wire", price=2.49, link="https://www.getfpv.com/silicone-wire-18awg-1mtr.html")


ALL = (battery, jack, jack_washer, jack_nut, power_switch, regulator, xt30_female, xt30_male, fuse, fuse_holder, diode,
       servo_capacitor, antenna_capacitor, charger_plug, charger, wire_18awg)
