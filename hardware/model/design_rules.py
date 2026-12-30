"""The holes, gaps and walls every printed part uses, and ready-made shapes for them.

All sizes are as drawn, in millimeters, for a 0.4 mm nozzle and ASA. Printed holes come out 0.1 to 0.35 mm
smaller, and that is already in the numbers: leave the slicer's hole compensation at 0. Plastic also shrinks
as it cools: set that once in the slicer, from the fit-test print, and never in a drawing.

WHY says where each number comes from and which ones our own fit-test print (fit_test.py) must confirm.
The numbers need nothing but Python. Only the shapes load build123d. Every shape is a cutter to subtract,
except boss and snap_hook: its mouth is at the origin, z points out of the part, and it runs down into it.
For a hole that lies on its side while printing, `up` is the way up on the printer.

No threadlocker such as Loctite 243 on ASA, ABS or PC: its maker warns that it can crack plastics like these.
https://datasheets.tdx.henkel.com/LOCTITE-243-SG-en_GL.pdf
"""

import math
from dataclasses import dataclass

SHRINKS = (0.1, 0.35)  # how much smaller a printed hole comes out than drawn: least, most


# ---------------------------------------------------------------- screws
@dataclass(frozen=True)
class Head:
    d: float
    h: float
    key: float  # hex key across flats


THREAD = {"M2": 2.0, "M2.5": 2.5, "M3": 3.0, "M4": 4.0}
SOCKET = {"M2": Head(3.8, 2.0, 1.5), "M2.5": Head(4.5, 2.5, 2.0), "M3": Head(5.5, 3.0, 2.5), "M4": Head(7.0, 4.0, 3.0)}
BUTTON = {"M3": Head(5.7, 1.65, 2.0), "M4": Head(7.6, 2.2, 2.5)}  # the standard starts at M3
FLAT = {"M2": Head(4.7, 1.35, 1.3), "M2.5": Head(5.88, 1.69, 1.5), "M3": Head(6.72, 1.86, 2.0), "M4": Head(8.96, 2.48, 2.5)}  # widest the cone can be
NUT = {"M2": (4.0, 1.6), "M2.5": (5.0, 2.0), "M3": (5.5, 2.4), "M4": (7.0, 3.2)}  # across flats, tall

CLEARANCE = {"M2": 2.5, "M2.5": 3.0, "M3": 3.4, "M4": 4.5}  # the screw drops through
PILOT = {"M2": 1.8, "M2.5": 2.2, "M3": 2.7, "M4": 3.55}  # a machine screw cuts its own thread; hole upright on the printer
PILOT_SIDEWAYS = {"M2": 2.1, "M2.5": 2.5, "M3": 2.9, "M4": 3.75}  # the same, round hole lying on its side
PILOT_TAPPING = {"M2": 1.75, "M2.5": 2.1, "M3": 2.5}  # self-tapping screws for plastic, hole upright
PILOT_TAPPING_SIDEWAYS = {"M2": 2.0, "M2.5": 2.35, "M3": 2.95}
BITE = 2.0  # least thread in plastic, times the screw's size
PILOT_WALL = {"M2": 1.2, "M2.5": 1.4, "M3": 1.6, "M4": 2.0}  # least plastic round a pilot hole
HEAD_ROOM = 0.6  # added to a head's width, for the head and the driver
NUT_ROOM = 0.2  # added across the flats, so a nut slides in and can't turn


# ---------------------------------------------------------------- heat-set inserts (ruthex)
@dataclass(frozen=True)
class Insert:
    d: float  # outside
    length: float
    hole: float  # as drawn
    wall: float  # least plastic round the hole

    @property
    def deep(self):
        return self.length + 1  # room for the plastic it pushes ahead


INSERT = {"M2": Insert(3.6, 4.0, 3.4, 1.3), "M2.5": Insert(4.6, 5.7, 4.2, 1.6), "M3": Insert(4.6, 5.7, 4.2, 1.6), "M4": Insert(6.3, 8.1, 5.8, 2.1)}


# ---------------------------------------------------------------- gaps, each side
PRESS = 0.0  # pushed together with force, stays put
SNUG = 0.15  # goes in by hand and doesn't rattle: a servo in its pocket, a lid
SLIDE = 0.2  # slides
FREE = 0.3  # moves without touching, such as a hinge
TURNING = 0.5  # least room beside anything a joint moves


# ---------------------------------------------------------------- walls and overhangs
WALL = 1.6  # thinnest wall that carries load: 4 lines
WALL_THIN = 0.9  # thinnest wall at all: 2 lines
OVERHANG = 45  # steepest slope from upright that prints without support
BRIDGE = 5.0  # longest flat ceiling between two walls that stays clean
TEXT = (5.0, 0.6)  # raised numbers: least height of the letters, how far they stand out


# ---------------------------------------------------------------- bearings
@dataclass(frozen=True)
class Bearing:
    inside: float
    outside: float
    wide: float
    opening: float  # hole behind the seat: wide enough to clear the inner ring, narrow enough to hold the outer one
    shaft: float  # least width of the shaft's shoulder

    @property
    def bore(self):
        return self.outside + BEARING_ROOM

    @property
    def pin(self):
        return self.inside - BEARING_ROOM


BEARING_ROOM = 0.15  # across, not each side: goes in by hand, then a rim or screw holds it
BEARING = {"6804ZZ": Bearing(20, 32, 7, 26, 22), "6704ZZ": Bearing(20, 27, 4, 25, 21.4)}  # hips, head


# ---------------------------------------------------------------- cables
CABLE_ROOM = 0.5  # added across a cable's width in a channel
BEND_STILL, BEND_MOVING = 6, 10  # least inside bend radius, times the cable's width


# ---------------------------------------------------------------- plastics
@dataclass(frozen=True)
class Plastic:
    """Strains are fractions: 0.02 is 2% stretch. Upright means the arm stands up on the printer, so bending pulls its layers apart."""

    once: float  # most stretch in a snap that closes once
    upright: float  # how much of the strength is left when it is printed upright
    stiff: float  # MPa along the layers
    softens: float  # degrees C, under light load

    def strain(self, often=True, upright=False):
        return self.once * (0.6 if often else 1) * (self.upright if upright else 1)


PLASTIC = {
    "ASA": Plastic(0.023, 0.29, 2450, 100),
    "PETG": Plastic(0.035, 0.46, 2780, 71),
    "PLA": Plastic(0.020, 0.55, 2580, 57),  # never on the frame or near a servo: too soft when warm
    "PA-CF": Plastic(0.016, 0.5, 3860, 194),
}


def snap_reach(length, thick, plastic="ASA", often=True, upright=False, taper=True):
    """How far a snap arm's tip can bend. taper: the arm thins evenly to half its thickness at the tip, which gives 60% more."""
    return (1.09 if taper else 0.67) * PLASTIC[plastic].strain(often, upright) * length**2 / thick


def snap_length(catch, thick, plastic="ASA", often=True, upright=False, taper=True):
    """The shortest arm that can bend out of the way of a catch this deep."""
    return math.sqrt(catch / snap_reach(1, thick, plastic, often, upright, taper))


def snap_force(length, thick, wide, bend, plastic="ASA", taper=True):
    """Newtons to bend the tip that far. A little high, because plastic gives more the further it bends."""
    strain = bend * thick / length**2 / (1.09 if taper else 0.67)
    return wide * thick**2 / 6 * PLASTIC[plastic].stiff * strain / length


def corner(thick):
    """Least radius where a loaded wall this thick meets another. Below it the stress climbs fast."""
    return max(0.6 * thick, 0.4)


def boss_width(size, into="insert", least=False):
    """Outside width of a round post for a screw. least: the thinnest that may be used, where there is no room."""
    if into == "insert":
        i = INSERT[size]
        return round(i.hole + 2 * i.wall, 2) if least else 2 * i.d
    return round(PILOT[size] + 2 * PILOT_WALL[size], 2) if least else 2.5 * THREAD[size]


# ---------------------------------------------------------------- where the numbers come from
@dataclass(frozen=True)
class Why:
    text: str
    links: tuple = ()
    confirm: bool = False  # True: our own fit-test print has the last word


FASTEN, JAKE = "https://fasten.it/norms/norm/", "https://www.3djake.com/ruthex/threaded-insert-m25-70-pieces"
FORUM = "https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352"
PRUSA = "https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135"
FLORIDA = "https://makerspace.uflib.ufl.edu/services/3dprocess/recommended-software-for-3d-printing/designing-for-3d-printing-tolerances-on-the-mk4-and-xl/"
SNAPS = "https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf"
QIDI = "https://qidi3d.com/blogs/guides/heat-set-inserts-3d-prints"
HUBS = "https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/"
PRESSFIT = "https://scidar.kg.ac.rs/bitstream/123456789/21571/1/M33_MVM%20Petrovic.pdf"

WHY = {
    "SHRINKS": Why("Holes print small, by an amount that depends on the plastic. The range is common experience, not a test of ASA.", (QIDI, "https://wiki.bambulab.com/en/software/bambu-studio/xy-hole-contour-compensation"), True),
    "THREAD": Why("The screw's name."),
    "SOCKET": Why("ISO 4762.", (FASTEN + "din_en_iso_4762",)),
    "BUTTON": Why("ISO 7380-1.", (FASTEN + "din_en_iso_7380-1",)),
    "FLAT": Why("ISO 10642.", (FASTEN + "din_en_iso_10642",)),
    "NUT": Why("ISO 4032, largest sizes.", (FASTEN + "din_en_iso_4032",)),
    "CLEARANCE": Why("ISO 273, medium. M2 and M2.5 get 0.1 more, because small holes lose as much as big ones: all still pass their screw when printed 0.35 small.", ("https://law.resource.org/pub/in/bis/S01/is.1821.1987.pdf",), True),
    "PILOT": Why("Rounded from the PLA and PETG figures of one guide that gives no test method. No figures for ASA were found. M3 agrees with a pull-out test at 2.7.", (FORUM,), True),
    "PILOT_SIDEWAYS": Why("As PILOT.", (FORUM,), True),
    "PILOT_TAPPING": Why("As PILOT.", (FORUM,), True),
    "PILOT_TAPPING_SIDEWAYS": Why("As PILOT.", (FORUM,), True),
    "BITE": Why("Our choice, the same as the frame's 5 mm for M2.5.", (), True),
    "PILOT_WALL": Why("Our choice, the same as the frame's. ASA splits between layers easily, so give more where there is room.", (), True),
    "HEAD_ROOM": Why("Our choice, the same as the frame's 6.1 for M3."),
    "NUT_ROOM": Why("Our choice.", (), True),
    "INSERT": Why("Outside, length and wall from the maker's table in a shop. Hole: the maker's hole (4.0 for M3) plus 0.2, because holes print small; one M3 trial found 4.2 best.", (JAKE, "https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten", QIDI), True),
    "PRESS": Why("Holes print small enough to grip.", (PRESSFIT,), True),
    "SNUG": Why("Snug is 0.15 to 0.2 on Prusa printers.", (FLORIDA,), True),
    "SLIDE": Why("Sliding is 0.2 to 0.25 on Prusa printers. The page doesn't say if that is each side.", (FLORIDA,), True),
    "FREE": Why("At least 0.3 for moving parts.", (PRUSA,), True),
    "TURNING": Why("Our choice, the same as the frame's."),
    "WALL": Why("Four lines overlap to about 1.7; Prusa's table says 1.8. Use 2 or more where there is room.", (PRUSA,)),
    "WALL_THIN": Why("Two lines.", (PRUSA,)),
    "OVERHANG": Why("45 to 60 degrees print cleanly. The low end is safe on any printer.", (PRUSA,)),
    "BRIDGE": Why("Below 5 mm a bridge hardly sags.", (HUBS,)),
    "TEXT": Why("Our choice.", (), True),
    "BEARING": Why("Sizes and shoulders from NSK (6804ZZ, read in a search result only) and Schaeffler (61704, the same size as a 6704ZZ): shoulder hole at most 30 and 25.6, shaft shoulder at least 22 and 21.4. The openings are the frame's 26 and 25.", ("https://www.nsk.com/engineering/6804zzp6-apn.html", "https://medias-at.schaeffler.com/en/p/350104")),
    "BEARING_ROOM": Why("Drawn at the bearing's own size, a PETG seat needed about 590 N to press in.", (PRESSFIT,), True),
    "CABLE_ROOM": Why("Our choice."),
    "BEND_STILL": Why("6 to 8 times for fixed cables. The cable's own data sheet wins.", ("https://www.l-com.com/resources/blog/proper-bending-radius-flex-life-continuous-motion-applications",)),
    "BEND_MOVING": Why("10 to 12 times for robots. The cable's own data sheet wins.", ("https://www.l-com.com/resources/blog/proper-bending-radius-flex-life-continuous-motion-applications",)),
    "PLASTIC": Why("Stretch: 70% of the stretch where the plastic yields (ASA 3.3% molded, Prusa's PETG 5.1% and PLA 2.9% printed; the PLA figure was read in a search result only), or half of it for carbon-filled (Prusa's PA11, 3.3%); 60% of that if used often. Upright share: hook tests, and the maker's figures for PA-CF. Stiffness and heat: Bambu's data sheets for ASA, PETG Basic, PLA Basic and PAHT-CF.",
                   (SNAPS, "https://cdn.shopify.com/s/files/1/1745/6181/files/PETG_TechSheet_ENG.pdf", "https://www.ineos-styrolution.com/Product/Luran-S_LURAN-S-757G_SKU400700190186_lang_zh_CN.html"), True),
}


# ---------------------------------------------------------------- shapes
def hole(d, deep, up=None):
    """A plain hole. Lying on its side it gets a 45 degree roof, cut off flat just above the circle, so it prints without support."""
    import build123d as b

    round_part = b.Pos(0, 0, -deep / 2) * b.Cylinder(d / 2, deep)
    if up is None:
        return round_part
    r = d / 2
    top = max(r * math.sqrt(2) - 0.75, r + 0.1)  # the flat roof is at most 1.5 wide, or barely above the circle
    side, flat = r / math.sqrt(2), r * math.sqrt(2) - top
    roof = b.make_face(b.Polyline((0, 0), (side, side), (flat, top), (-flat, top), (-side, side), (0, 0)))
    turn = math.degrees(math.atan2(up[1], up[0])) - 90
    return round_part + b.Rot(0, 0, turn) * b.extrude(roof, amount=-deep)


def cone(d, d_deep, deep):
    """A chamfer or countersink: d wide at the mouth, d_deep at the bottom."""
    import build123d as b

    return b.Pos(0, 0, -deep / 2) * b.Cone(d_deep / 2, d / 2, deep)


def screw_hole(size, deep, head="socket", sunk=None, up=None):
    """A hole a screw drops through. The mouth is where the head's top ends up; sunk: how deep the head's seat lies (its own height if not given)."""
    if head is None:
        return hole(CLEARANCE[size], deep, up)
    if head == "flat":
        h, c = FLAT[size], CLEARANCE[size]
        return hole(c, deep, up) + cone(h.d + 0.2, c, (h.d + 0.2 - c) / 2)
    h = {"socket": SOCKET, "button": BUTTON}[head][size]
    return hole(CLEARANCE[size], deep, up) + hole(h.d + HEAD_ROOM, h.h if sunk is None else sunk, up)


def pilot_hole(size, deep=None, up=None, tapping=False):
    """A hole a screw cuts its own thread in, with a small chamfer to start it. Deep enough for the least bite plus 1 mm if not given."""
    table = (PILOT_TAPPING if tapping else PILOT) if up is None else (PILOT_TAPPING_SIDEWAYS if tapping else PILOT_SIDEWAYS)
    d = table[size]
    return hole(d, deep or BITE * THREAD[size] + 1, up) + cone(THREAD[size] + 0.4, d, (THREAD[size] + 0.4 - d) / 2)


def insert_pocket(size, deep=None, up=None):
    """A pocket for a heat-set insert, with a chamfer that guides it in and takes the plastic it pushes up."""
    i = INSERT[size]
    return hole(i.hole, deep or i.deep, up) + cone(i.hole + 1, i.hole, 0.5)


def nut_pocket(size, deep=None, slot=0.0):
    """A six-sided pocket for a nut. slot: how far it runs sideways (+x) so the nut can slide in from an edge."""
    import build123d as b

    flats, tall = NUT[size]
    flats, deep = flats + NUT_ROOM, deep or tall + NUT_ROOM
    pocket = b.extrude(b.RegularPolygon(flats / 2, 6, major_radius=False, rotation=30), amount=-deep)
    return pocket + b.Pos(slot / 2, 0, -deep / 2) * b.Box(slot, flats, deep) if slot else pocket


def boss(size, tall, into="insert", wide=None):
    """A post standing on z = 0 with its hole in the top and a rounded foot."""
    import build123d as b

    wide = wide or boss_width(size, into)
    foot = min(corner(wide / 4), tall / 3)
    post = b.Pos(0, 0, tall / 2) * b.Cylinder(wide / 2, tall)
    outline = b.Polyline((wide / 2, 0), (wide / 2 + foot, 0)) + b.RadiusArc((wide / 2 + foot, 0), (wide / 2, foot), foot) + b.Line((wide / 2, foot), (wide / 2, 0))
    post += b.revolve(b.Plane.XZ * b.make_face(outline), b.Axis.Z)
    cut = insert_pocket(size) if into == "insert" else pilot_hole(size)
    return post - b.Pos(0, 0, tall) * cut


def bearing_seat(name, deep=None, through=20, up=None):
    """A bearing's seat with a small chamfer to start it, and the hole behind it. deep: how much of the bearing sits inside."""
    import build123d as b

    k = BEARING[name]
    deep = deep or k.wide
    return hole(k.bore, deep, up) + b.Pos(0, 0, -deep) * hole(k.opening, through, up) + cone(k.bore + 0.8, k.bore, 0.4)


def snap_hook(length, thick, wide, catch):
    """A tapered snap arm standing on z = 0, with its hook toward +x, a 30 degree lead-in and a rounded root. Print it lying down."""
    import build123d as b

    lead = catch / math.tan(math.radians(30))
    r = corner(thick)
    side = b.make_face(b.Polyline((0, 0), (thick, 0), (thick, length), (thick + catch, length), (thick, length + lead), (thick / 2, length + lead), (thick / 2, length), (0, 0)))
    root = b.make_face(b.Polyline((thick + r, 0), (thick, 0), (thick, r)) + b.RadiusArc((thick, r), (thick + r, 0), -r))
    return b.Pos(0, wide / 2, 0) * b.extrude(b.Plane.XZ * (side + root), amount=wide)


def cable_channel(d, length, cables=1):
    """An open groove along x with a round bottom, for round cables lying side by side."""
    import build123d as b

    wide, deep = d * cables + CABLE_ROOM, d + CABLE_ROOM
    groove = b.Pos(0, 0, -deep / 2) * b.Box(length, wide, deep)
    low = groove.edges().filter_by(b.Axis.X).group_by(b.Axis.Z)[0]
    return b.fillet(low, min(d / 2, wide / 2 - 0.05))
