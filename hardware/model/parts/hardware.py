"""Small hardware: screws, nuts, washers, inserts, bearings, magnets, standoffs, plugs, ribbons and sleeves.

Each function takes sizes and gives a Part. How each one sits:
- Screws: the origin is where the head rests (countersunk: its flat top), z points out of the head.
- Nuts, washers, bearings, magnets, standoffs: standing on z = 0. Inserts: their top is at z = 0.
- Plugs: the origin is level with the mouth of the socket when the plug is all the way in, z points back
  along the wires, x runs along the row of pins.
Threads are plain cylinders. The XT30 battery plug is in power.py.
"""

from dataclasses import replace
from functools import cache, partial

import build123d as b

import design_rules as rules
from core import Body, Part, Port, Shape

BLACK_STEEL, STEEL, BRASS, GOLD = "#2f3033", "#b9bcc0", "#c9a44c", "#d8b64a"
WHITE, BLACK, BLUE = "#ece9df", "#1d1e20", "#2f6fc4"
DENSITY = {STEEL: 7.85, BLACK_STEEL: 7.85, BRASS: 8.5, GOLD: 8.5}  # g/cm3; every plastic counts as 1.2


def _rod(d, z0, z1, at=(0, 0)):
    return b.Pos(*at, (z0 + z1) / 2) * b.Cylinder(d / 2, z1 - z0)


def _box(x, y, z0, z1, at=(0, 0)):
    return b.Pos(*at, (z0 + z1) / 2) * b.Box(x, y, z1 - z0)


def _hex(flats, z0, z1):
    return b.Pos(0, 0, z0) * b.extrude(b.RegularPolygon(flats / 2, 6, major_radius=False), amount=z1 - z0)


def _slab(wide, thick, z0, z1):
    """Rounded ends, such as a USB-C plug."""
    return b.Pos(0, 0, z0) * b.extrude(b.SlotOverall(wide, thick), amount=z1 - z0)


def _ring(outside, inside, z0, z1):
    return _rod(outside, z0, z1) - _rod(inside, z0 - 1, z1 + 1)


def _part(id, name, layer, purpose, bodies, shape, material, kind="bought", ports=(), **more):
    grams = sum(x.solid.volume * DENSITY.get(x.color, 1.2) for x in bodies) / 1000
    return Part(id, name, kind, layer, purpose, lambda: bodies, shape, round(grams, 3), material, ports=ports, **more)


def _wires(z, plug, pins, out=(0, 0, 1), at=None):
    return (Port("wires", at or (0, 0, z), out, plug, tuple(pins)),)


# ---------------------------------------------------------------- screws, nuts, washers
KEY_DEPTH = {  # how deep the hex key goes in, at least
    "socket": {"M2": 1.0, "M2.5": 1.1, "M3": 1.3, "M4": 2.0},
    "button": {"M3": 1.04, "M4": 1.3},
    "flat": {"M2": 0.75, "M2.5": 1.0, "M3": 1.1, "M4": 1.4},
}
STANDARD = {"socket": "din_en_iso_4762", "button": "din_en_iso_7380-1", "flat": "din_en_iso_10642"}
HEAD_NAME = {"socket": "", "button": " round-head", "flat": " countersunk"}


def screw(size="M3", length=10, head="socket", color=STEEL):
    """A machine screw with a hex key head: socket, button or flat (countersunk). Countersunk lengths include the head."""
    return _screw(size, length, head, color)


@cache
def _screw(size, length, head, color):
    d = rules.THREAD[size]
    if head == "flat":
        h = rules.FLAT[size]
        actual = {"M2": 3.7, "M2.5": 4.8, "M3": 5.54, "M4": 7.53}[size]  # the sharp edge of the cone is cut off
        rim = (h.d - actual) / 2
        solid = _rod(actual, -rim, 0) + b.Pos(0, 0, -rim - (actual - d) / 4) * b.Cone(d / 2, actual / 2, (actual - d) / 2) + _rod(d, -length, -rim)
        top = 0
    else:
        h = {"socket": rules.SOCKET, "button": rules.BUTTON}[head][size]
        cap = _rod(h.d, 0, h.h)
        cap = b.fillet(cap.edges().group_by(b.Axis.Z)[-1], h.h * (0.75 if head == "button" else 0.1))
        solid, top = cap + _rod(d, -length, 0), h.h
    solid = b.chamfer(solid.edges().group_by(b.Axis.Z)[0], d * 0.12)
    solid -= _hex(h.key, top - KEY_DEPTH[head][size], top + 1)
    return _part(f"screw_{size.lower()}x{length}_{head}".replace(".", "_"), f"{size} x {length}{HEAD_NAME[head]} screw", "screw", "Holds parts together.",
                 [Body("screw", solid, color, "metal")], Shape("maker drawing", rules.FASTEN + STANDARD[head], 0.2, "From the standard's sizes. The thread is a plain cylinder."), "steel", kind="screw")


@cache
def servo_case_screw(length=6):
    """The small self-tapping screws that come with an STS3215 and go into its plastic case."""
    solid = b.fillet(_rod(3.7, 0, 1.9).edges().group_by(b.Axis.Z)[-1], 0.8) + _rod(2, -length + 1.2, 0) + b.Pos(0, 0, -length + 0.6) * b.Cone(0.2, 1, 1.2)
    solid -= _box(2.2, 0.5, 0.9, 3) + _box(0.5, 2.2, 0.9, 3)
    return _part(f"servo_case_screw_2x{length}", f"Servo case screw 2 x {length}", "screw", "Holds a part to a servo's plastic case.", [Body("screw", solid, STEEL, "metal")],
                 Shape("estimated", "", 0.4, "Feetech's data sheet doesn't draw this screw. 2 x 6 and the head's size are the frame spec's figures: measure one."), "steel", kind="screw")


@cache
def servo_horn_screw():
    """One of the nine machine screws that come with an STS3215. Its head is drawn as wide as it can be by the maker's photos, to
    see that it fits. It weighs what the standard's pan head, 5.6 wide, comes to with a real thread."""
    wide, tall = 6.0, 2.4
    solid = b.fillet(_rod(wide, 0, tall).edges().group_by(b.Axis.Z)[-1], 1.0) + _rod(3, -6, 0)
    solid = b.chamfer(solid.edges().group_by(b.Axis.Z)[0], 0.36) - _box(3.2, 0.6, tall - 1.4, tall + 1) - _box(0.6, 3.2, tall - 1.4, tall + 1)
    drawn = _part("screw_m3x6_pan", "Servo's own screw M3 x 6, pan head", "screw", "Holds a servo's horn, or a part to it.", [Body("screw", solid, STEEL, "metal")],
                  Shape("estimated", "", 0.4, "Feetech's data sheets only say M3 x 6. Their photos show a pan head about twice as wide as the thread, silver in one sheet and yellowish in the other. 2.4 tall is the standard's (ISO 7045). The cross is a guess, because builders of other robots with this servo use Phillips screwdrivers of size 0 and 1. Measure one."),
                  "steel", kind="screw")
    return replace(drawn, grams=0.6)


@cache
def nut(size="M3"):
    flats, tall = rules.NUT[size]
    solid = _hex(flats, 0, tall) - _rod(rules.THREAD[size], -1, tall + 1)
    return _part(f"nut_{size.lower()}".replace(".", "_"), f"{size} nut", "screw", "Holds a screw.", [Body("nut", solid, STEEL, "metal")], Shape("maker drawing", rules.FASTEN + "din_en_iso_4032", 0.2, "From the standard's largest sizes."), "steel", kind="screw")


WASHER = {"M2": (2.2, 5, 0.3), "M2.5": (2.7, 6, 0.5), "M3": (3.2, 7, 0.5), "M4": (4.3, 9, 0.8)}  # hole, outside, thick


@cache
def washer(size="M3"):
    hole, d, thick = WASHER[size]
    return _part(f"washer_{size.lower()}".replace(".", "_"), f"{size} washer", "screw", "Spreads a screw's pressure so its head doesn't sink into the plastic.",
                 [Body("washer", _ring(d, hole, 0, thick), STEEL, "metal")], Shape("maker drawing", rules.FASTEN + "din_en_iso_7089", 0.2, "From the standard."), "steel", kind="screw")


def _painted(bodies, color):
    return [replace(body, color=color) for body in bodies()]


@cache
def painted(part, color):
    """The same screw in STEEL or BLACK_STEEL."""
    if part.bodies()[0].color not in {STEEL, BLACK_STEEL} - {color}:
        return part  # in that color already, or a brass insert
    word = "steel" if color == STEEL else "black"
    return replace(part, id=f"{part.id}_{word}", name=f"{part.name}, {word}", bodies=partial(_painted, part.bodies, color))


@cache
def insert(size="M3"):
    """A ruthex heat-set insert: two knurled bands with a groove between them, and a smooth end that goes in first."""
    i = rules.INSERT[size]
    n, low = i.length, i.hole - 0.2
    solid = _rod(low, -n, 0) + _rod(i.d, -0.4 * n, 0) + _rod(i.d, -0.8 * n, -0.5 * n) - _rod(rules.THREAD[size], -n - 1, 1)
    return _part(f"insert_{size.lower()}".replace(".", "_"), f"{size} heat-set insert", "screw", "Gives a printed part a metal thread. Pushed in with a soldering iron.",
                 [Body("insert", solid, BRASS, "metal")], Shape("maker drawing", rules.JAKE, 0.2, "Outside and length from the maker's table. Where the grooves sit is guessed, and the knurls are left smooth."), "brass", maker=f"ruthex {size} x {i.length:g}")


# ---------------------------------------------------------------- bearings, magnets, standoffs
@cache
def bearing(name="6804ZZ", inside=None, outside=None, wide=None):
    """A shielded ball bearing. Give a name from design_rules.BEARING, or any name with its three sizes."""
    if inside is None:
        k = rules.BEARING[name]
        inside, outside, wide = k.inside, k.outside, k.wide
    band = outside - inside
    inner, outer = inside + 0.33 * band, outside - 0.28 * band
    rings = [Body("inner ring", _ring(inner, inside, 0, wide), STEEL, "metal"), Body("outer ring", _ring(outside, outer, 0, wide), STEEL, "metal")]
    shields = Body("shields", _ring(outer, inner, 0.3, wide - 0.3), "#8f9499", "metal")
    return _part(f"bearing_{name.lower()}", f"{name} bearing", "frame", "Lets a joint turn freely while it carries the side load.", [*rings, shields],
                 Shape("maker drawing", rules.WHY["BEARING"].links[0], 0.05, "Outside, hole and width are the standard size. The rings' edges and the shields are guessed, and it is solid inside, so the weight is a little high."), "steel")


@cache
def magnet(d=6, thick=2):
    return _part(f"magnet_{d:g}x{thick:g}".replace(".", "_"), f"Magnet {d:g} x {thick:g}", "frame", "Holds a cover without screws.", [Body("magnet", _rod(d, 0, thick), STEEL, "metal")],
                 Shape("placeholder", "", 0.1, "No magnet is chosen yet. Real ones vary by about 0.1."), "neodymium, nickel plated")


STANDOFF = {"M2": 4.0, "M2.5": 5.0, "M3": 5.5}  # across flats


@cache
def standoff(size="M2.5", length=10, stud=0):
    """A six-sided brass spacer, threaded all through. stud: length of the threaded pin below it, if it has one."""
    d = rules.THREAD[size]
    solid = _hex(STANDOFF[size], 0, length)
    solid = solid - _rod(d, length / 2, length + 1) + _rod(d, -stud, 0) if stud else solid - _rod(d, -1, length + 1)
    known = size == "M2.5"
    return _part((f"standoff_{size.lower()}x{length:g}" + (f"_stud{stud:g}" if stud else "")).replace(".", "_"), f"{size} x {length:g} spacer", "screw", "Holds a board at a distance.", [Body("spacer", solid, BRASS, "metal")],
                 Shape("maker drawing" if known else "estimated", "https://uk.rs-online.com/web/p/standoffs/1613669" if known else "", 0.2, "Width from a shop's table for a Harwin part." if known else "The width across the flats is a guess."), "brass", kind="screw")


# ---------------------------------------------------------------- plugs with wires
JST = {  # pitch, housing width beyond the pins, length, thickness, how much stays outside the socket, thickest wire
    "SH": (1.0, 4.0, 5.0, 2.8, 2.05, 0.8),
    "GH": (1.25, 2.5, 5.7, 4.15, 3.25, 1.0),
    "PH": (2.0, 3.8, 6.85, 4.5, 2.0, 1.5),
    "EH": (2.5, 4.5, 6.5, 3.8, 2.1, 1.9),
    "XH": (2.5, 4.8, 7.75, 5.7, 2.8, 1.9),
}


def _housing(name, wide, thick, z0, z1, pins, pitch, wire, slot, middle=0.0, color=WHITE):
    """A block with a hole at the back and a metal contact in a slot at the front for each pin."""
    block = _box(wide, thick, z0, z1)
    block = b.fillet(block.edges().filter_by(b.Axis.Z), 0.3)
    contacts = []
    for i in range(pins):
        x = (i - (pins - 1) / 2) * pitch
        block -= _rod(min(wire + 0.2, pitch * 0.85), z1 - 2, z1 + 1, (x, middle)) + _box(slot, slot, z0 - 1, z0 + 2.5, (x, middle))
        contacts.append(_ring(slot * 0.95, slot * 0.6, z0 + 0.5, z0 + 2.5).moved(b.Pos(x, middle)))
    return [Body(name, block, color), Body("contacts", b.Compound(children=contacts), GOLD, "metal")]


@cache
def jst(family="SH", pins=4, names=()):
    """A JST plug with its wires leaving at the back: SH, GH, PH, EH or XH. names: what each pin carries."""
    pitch, extra, length, thick, out, wire = JST[family]
    wide = pitch * (pins - 1) + extra
    z0, z1 = out - length, out
    ears = {"SH": 1.0, "GH": 0.0, "PH": 0.0, "EH": 0.0, "XH": 0.0}[family]  # side tabs near the back
    bodies = _housing("housing", wide - 2 * ears, thick, z0, z1, pins, pitch, wire, pitch * 0.55)
    if ears:
        bodies[0] = Body("housing", bodies[0].solid + _box(wide, thick * 0.6, z1 - 1.5, z1 - 0.3) - _box(wide - 2 * ears - 1, thick * 0.6 + 1, z1 - 1.5, z1 - 0.3) + (_box(wide - 2 * ears - 0.2, thick, z1 - 1.5, z1 - 0.3) & bodies[0].solid), WHITE)
    return _part(f"jst_{family.lower()}_{pins}", f"JST {family} plug, {pins} pins", "wire", "Plugs a cable into a board.", bodies,
                 Shape("maker drawing", f"https://www.jst-mfg.com/product/pdf/eng/e{family}.pdf", 0.2, "Outside and pin spacing from the drawing. How far it goes in comes from its upright socket. Latches, tabs and slots are simplified."), "nylon", maker=f"JST {family}, {pins} pins", ports=_wires(z1, f"{pins} crimped wires", names))


@cache
def molex_5264(pins=3, names=()):
    """The plug on Feetech servo cables (Molex 5264, 2.5 mm spacing)."""
    wide = 2.5 * (pins - 1) + 3.3
    bodies = _housing("housing", wide, 3.3, -8, 0, pins, 2.5, 1.7, 1.4, 0.65)
    block = bodies[0].solid + (_box(wide, 3.9, -3.8, 0, (0, -0.3)) - _box(wide - 0.4, 3.3 - 0.4, -9, 1)) + (_box(wide + 1.6, 4.7, -0.8, 0, (0, 0.1)) - _box(wide - 0.4, 2.9, -9, 1))
    for side in (-1, 1):
        block += _box(0.3, 0.9, -6.5, -4.8, (side * (wide / 2 + 0.15), 0)) + _box(1.4, 1.8, 0, 1, (side * (wide / 2 + 0.1), -0.6))
    bodies[0] = Body("housing", block, WHITE)
    return _part(f"molex_5264_{pins}", f"Servo plug, {pins} pins", "wire", "Joins the servos in a chain: power and data.", bodies,
                 Shape("maker drawing", "https://www.rcscomponents.kiev.ua/datasheets/mx5264-n.pdf", 0.3, "Shown with its flange against the socket. The drawing doesn't say how far it goes in."), "nylon", maker=f"Molex 50-37-50{pins}3", ports=_wires(0, f"{pins} crimped wires", names or (("data", "power", "GND") if pins == 3 else ())))


@cache
def dupont(pins=1, rows=1, names=()):
    """A black 2.54 mm plug that slides over bare pins, single or in strips."""
    p = 2.54
    block, contacts = _box(p * pins, p * rows, 0, 14), []
    for r in range(rows):
        for i in range(pins):
            at = ((i - (pins - 1) / 2) * p, (r - (rows - 1) / 2) * p)
            block -= _rod(1.9, 7, 15, at) + _box(1.0, 1.0, -1, 7.5, at)
            if r in (0, rows - 1):
                block -= _box(1.4, 1.0, 3.9, 6.4, (at[0], at[1] + (1 if r else -1) * p / 2))
            contacts.append(_ring(0.98, 0.7, 0.4, 7).moved(b.Pos(*at)))
    return _part(f"dupont_{pins}x{rows}", f"Pin plug, {pins * rows} pins", "wire", "Slides over bare pins. Has no latch, so it can shake loose.", [Body("housing", block, BLACK), Body("contacts", b.Compound(children=contacts), GOLD, "metal")],
                 Shape("maker drawing", "https://www.pololu.com/product/1900", 0.3, "Outside and the window's start from Pololu's drawing. The inside is simplified."), "nylon", ports=_wires(14, f"{pins * rows} crimped wires", names))


@cache
def usb_c_plug(angle="straight", long=25, cable=4.5):
    """A USB-C plug. angle: straight, "flat" (the cable leaves toward the plug's flat side, +y) or "side" (toward its narrow side, +x)."""
    shell = _slab(8.25, 2.40, -6.65, 0) - _slab(7.0, 1.3, -7.65, -0.6)
    tongue = _box(6.4, 0.7, -6.0, -0.6)
    if angle == "straight":
        body = b.fillet(_slab(12.35, 6.5, 0, long).edges().group_by(b.Axis.Z)[-1], 1.0) + _rod(cable + 1.5, long, long + 9)
        end, out = (0, 0, long + 9), (0, 0, 1)
        shape = Shape("estimated", "https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/138/USB-Type_2D00_C-Specification-Release-1.3.pdf", 1.5, f"Shell from the USB standard. 12.35 x 6.5 is the largest grip it allows; most are smaller. The grip's length ({long:g}) is a guess: measure the real cable.")
    else:
        body = _box(12.55, 7.8, 0, 20) + _box(12.55, 9.9, 12.1, 20, (0, 4.85))
        body = b.fillet(body.edges().filter_by(b.Axis.X).group_by(b.Axis.Z)[-1], 1.5)
        body += b.Pos(0, 9.8, 16.05) * b.Rot(-90, 0, 0) * _rod(cable + 1.5, 0, 8.8)
        end, out = (0, 18.6, 16.05), (0, 1, 0)
        if angle == "side":  # the same grip turned a quarter: its narrow side now lies along the plug's wide side
            body = _box(13.0, 7.8, 0, 20) + _box(8, 7.8, 12.1, 20, (8, 0)) + b.Pos(11.9, 0, 16.05) * b.Rot(0, 90, 0) * _rod(cable + 1.5, 0, 8.8)
            end, out = (20.7, 0, 16.05), (1, 0, 0)
        shape = Shape("maker drawing" if angle == "flat" else "estimated", "https://newnex.com/images/U4S2C92C92-010.pdf", 0.5 if angle == "flat" else 2.0, "One maker's cable; others differ by several mm, so choose the cable and then change this." + ("" if angle == "flat" else " That maker draws the other bend: this one is a guess from the same sizes."))
    return _part(f"usb_c_plug_{angle}", "USB-C plug" + ("" if angle == "straight" else ", right angle"), "wire", "Carries USB data and 5 V.", [Body("shell", shell, STEEL, "metal"), Body("tongue", tongue, BLACK), Body("grip", body, BLACK, "rubber")],
                 shape, "plastic", ports=(Port("wires", end, out, f"cable {cable:g} mm"),))


# ---------------------------------------------------------------- ribbons, ferrules, sleeves
RIBBON = {1.0: (6.3, 5.0, 0.7), 0.5: (5.5, 4.4, 0.3)}  # by pin spacing: stiff end, bare contacts, contact width


@cache
def ribbon(length=200, start=22, end=22, start_pitch=0.5, end_pitch=0.5, same_side=True):
    """A flat camera cable lying along x, contacts up at the start. Bend it with a Wire in robot.py; this is the cable as it lies on a table."""
    ends = [(start + 1) * start_pitch, (end + 1) * end_pitch]
    wide = max(ends)
    core = b.Pos(0, 0, 0.0685) * b.Box(length - 24, wide, 0.137)
    stiff, metal = [], []
    for side, w, n, pitch, up in ((-1, ends[0], start, start_pitch, True), (1, ends[1], end, end_pitch, same_side)):
        support, bare, line = RIBBON[pitch]
        core += b.Pos(side * (length / 2 - 6.25), 0, 0.0685) * b.Box(12.5, w, 0.137)
        z = -0.086 if up else 0.137 + 0.086
        stiff.append(b.Pos(side * (length / 2 - support / 2), 0, z) * b.Box(support, w, 0.172))
        metal += [b.Pos(side * (length / 2 - bare / 2), (i - (n - 1) / 2) * pitch, 0.137 + 0.0135 if up else -0.0135) * b.Box(bare, line, 0.027) for i in range(n)]
    name = f"{start}-pin" if start == end else f"{start} to {end}-pin"
    return _part(f"ribbon_{start}_{end}_{length:g}", f"Camera ribbon, {name}", "wire", "Carries the camera's picture to the computer.",
                 [Body("ribbon", core, "#e9e9ea"), Body("stiff ends", b.Compound(children=stiff), BLUE), Body("contacts", b.Compound(children=metal), GOLD, "metal")],
                 Shape("maker drawing", "https://pip-assets.raspberrypi.com/categories/903-flexible-printed-circuit-fpc-cable-for-display-and-camera/documents/RP-008145-DS-1-mini-display-cable-200mm-reference-drawing.pdf", 0.2, "Widths, contacts and thickness from Raspberry Pi's drawing of its 15 to 22-pin cable. Other pin counts follow the same pattern."), "plastic film",
                 ports=(Port("start", (-length / 2, 0, 0), (1, 0, 0), f"{start}-pin ribbon, {start_pitch:g} mm"), Port("end", (length / 2, 0, 0), (-1, 0, 0), f"{end}-pin ribbon, {end_pitch:g} mm")))


FERRULE = {"18 AWG": (1.2, 2.8, "#8f9499"), "17 AWG": (1.4, 3.0, "#b3261e"), "16 AWG": (1.7, 3.5, "#1d1e20")}  # hole, collar outside, collar color


@cache
def ferrule(gauge="18 AWG"):
    """A metal sleeve crimped on a stranded wire's end for a screw terminal. The metal part goes in, down from z = 0."""
    hole, collar, color = FERRULE[gauge]
    metal = _ring(hole + 0.3, hole, -8, 1)
    sleeve = b.Pos(0, 0, 3) * b.Cone(hole / 2 + 0.35, collar / 2, 6) - _rod(collar - 0.6, 2, 7) - _rod(hole + 0.3, -1, 3)
    return _part(f"ferrule_{gauge.split()[0]}", f"Wire end sleeve, {gauge}", "wire", "Keeps a stranded wire together in a screw terminal.", [Body("sleeve", metal, STEEL, "metal"), Body("collar", sleeve, color)],
                 Shape("maker drawing", "https://assets.phoenixcontact.com/file/c1512ff8-7d5d-4b55-9cb4-b5ea6c3d762d/media/original", 0.4, "Hole, collar and lengths from makers' tables, read in search results only. The metal's thickness is a guess, and collar colors differ between makers."), "copper, tinned", ports=_wires(6, gauge, ()))


@cache
def heat_shrink(d=3.0, length=15, wall=0.6, color=BLACK):
    """A shrunk tube round a joint in a wire, along z. d: what it is shrunk onto."""
    return _part(f"heat_shrink_{d:g}x{length:g}".replace(".", "_"), "Heat-shrink sleeve", "wire", "Insulates a solder joint.", [Body("sleeve", _ring(d + 2 * wall, d, 0, length), color, "rubber")],
                 Shape("estimated", "", 0.3, "Walls run from about 0.5 to 0.7 after shrinking, depending on the maker."), "polyolefin")


@cache
def braided_sleeve(d=6.0, length=100, color=BLACK):
    """A woven sleeve round a bundle of wires, along z. d: outside. It stretches to about twice its narrowest size."""
    return _part(f"braided_sleeve_{d:g}x{length:g}".replace(".", "_"), "Braided sleeve", "wire", "Keeps loose wires together and stops them rubbing.", [Body("sleeve", _ring(d, d - 1, 0, length), color)],
                 Shape("placeholder", "", 0.5, "No sleeve is chosen yet. The 0.5 wall is a guess, and it is drawn smooth."), "polyester")


def everything():
    """One of each, for the tests and for a picture of them all."""
    return [
        *[screw(s, 10, h) for h, t in (("socket", rules.SOCKET), ("button", rules.BUTTON), ("flat", rules.FLAT)) for s in t], servo_case_screw(), servo_horn_screw(),
        *[f(s) for f in (nut, washer, insert) for s in rules.THREAD], bearing(), bearing("6704ZZ"), bearing("608ZZ", 8, 22, 7), magnet(), *[standoff(s) for s in STANDOFF], standoff("M2.5", 10, 6),
        *[jst(f, n) for f in JST for n in (2, 4)], molex_5264(), dupont(1), dupont(4), dupont(5, 2), *[usb_c_plug(a) for a in ("straight", "flat", "side")],
        ribbon(100), ribbon(200, 15, 22, 1.0, 0.5), *[ferrule(g) for g in FERRULE], heat_shrink(), braided_sleeve(),
    ]
