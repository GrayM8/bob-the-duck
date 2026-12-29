"""One small print that shows which holes and gaps fit on our printer, in our plastic. FIT_TEST.md says how to read it.

    uv run python fit_test.py    writes fit_test.stl and fit_test.step into _out/

Every size here is a step below, at, and above the number in design_rules.py, so the print always tests the
numbers in use. Print it as it lies, in the plastic the robot will use: 0.4 mm nozzle, 0.2 mm layers, 3 walls,
hole compensation 0, shrinkage 100%, no supports.
"""

from pathlib import Path

import build123d as b

import design_rules as r

OUT = Path(__file__).parent / "_out"
FLOOR = 0.6  # the thin plate that joins the posts: 3 layers
LENGTH = 100.0  # the plate's exact length: measure it to find how much the plastic shrinks
CELL = 13.2  # from one post to the next
SERVO = 24.72  # across an STS3215's case, from its drawing
TAB = (4.0, 10.0, 9.0)  # the loose tab for the slots


def near(d, *steps):
    return [round(d + s, 2) for s in steps]


ROWS = {  # letter: (what it tests, screw size, sizes drawn)
    "A": [("clearance", "M3", near(r.CLEARANCE["M3"], -0.1, 0, 0.1)), ("clearance", "M2.5", near(r.CLEARANCE["M2.5"], -0.1, 0)), ("clearance", "M2", near(r.CLEARANCE["M2"], -0.1, 0))],
    "B": [("pilot", "M3", near(r.PILOT["M3"], -0.1, 0, 0.1)), ("pilot", "M2.5", near(r.PILOT["M2.5"], -0.1, 0, 0.1)), ("pilot", "M2", near(r.PILOT["M2"], 0))],
    "C": [("insert", "M3", near(r.INSERT["M3"].hole, -0.2, -0.1, 0, 0.1)), ("nut", "M3", near(r.NUT["M3"][0] + r.NUT_ROOM, -0.1, 0, 0.1))],
    "D": [("slot", "", [0.1, r.SNUG, r.SLIDE, r.FREE])],
}
SIDEWAYS = [("clearance", r.CLEARANCE["M3"]), ("insert", r.INSERT["M3"].hole), ("pilot", 2.3), ("pilot", r.PILOT_SIDEWAYS["M2.5"])]
BORES = near(r.BEARING["6804ZZ"].bore, 0.15, 0, -0.15)  # from the top down
PINS = near(r.BEARING["6804ZZ"].pin, -0.15, 0, 0.15)
POCKETS = near(r.SNUG, 0.05, 0, -0.05)  # room on each side of the servo, from the open end in
CATCH, ARM = 1.0, 1.6  # the snap's hook and its thickness at the root


def label(text, x, y, z):
    """Raised numbers, a little sunk so they hold."""
    letters = b.Text(text, font_size=r.TEXT[0] / 0.716, font="Arial", font_style=b.FontStyle.BOLD)  # digits are 0.716 of the font size
    return b.Pos(x, y, z - 0.1) * b.extrude(letters, amount=r.TEXT[1] + 0.1)


def name(d):
    return f"{d:g}"[1:] if d < 1 else f"{d:.1f}"  # .15 for a gap, 3.0 for a hole


def box(x, y, z, at=(0, 0, 0)):
    return b.Pos(at[0], at[1], at[2] + z / 2) * b.Box(x, y, z)


def post(kind, size, d):
    """One post standing on z = 0 and what is cut from it, both drawn with the hole's middle at the origin."""
    if kind == "slot":
        long, wide = TAB[1] + 2 * d, TAB[0] + 2 * d
        return box(long + 2 * r.WALL, wide + 2 * r.WALL, 4), box(long, wide, 9, (0, 0, -2))
    if kind == "nut":
        tall = r.NUT[size][1] + 0.6
        flats = b.Pos(0, 0, FLOOR) * b.extrude(b.RegularPolygon(d / 2, 6, major_radius=False, rotation=30), amount=9)
        return b.Pos(0, 0, tall / 2) * b.Cylinder(d / 2 + 2, tall), flats
    if kind == "insert":
        i = r.INSERT[size]
        tall = i.deep + 1
        cut = r.hole(d, i.deep) + r.cone(d + 1, d, 0.5)
        return b.Pos(0, 0, tall / 2) * b.Cylinder(d / 2 + i.wall, tall), b.Pos(0, 0, tall) * cut
    if kind == "pilot":
        tall = r.BITE * r.THREAD[size] + 1
        cut = r.hole(d, tall + 1) + r.cone(r.THREAD[size] + 0.4, d, (r.THREAD[size] + 0.4 - d) / 2)
        return b.Pos(0, 0, tall / 2) * b.Cylinder(d / 2 + r.PILOT_WALL[size], tall), b.Pos(0, 0, tall) * cut
    return b.Pos(0, 0, 1.5) * b.Cylinder(d / 2 + 2, 3), b.Pos(0, 0, 3) * r.hole(d, 4)


def plate():
    """The flat plate: rows A to D from the back to the front."""
    heights = {"A": 16.5, "B": 16.5, "C": 17.5, "D": 16.5}
    deep = sum(heights.values())
    solid, cuts, words = box(LENGTH, deep, FLOOR), [], []
    top = deep / 2
    for letter, groups in ROWS.items():
        middle = top - heights[letter] / 2
        words.append(label(letter, -LENGTH / 2 + 4, middle, FLOOR))
        x = -LENGTH / 2 + 14.5
        for kind, size, sizes in groups:
            for d in sizes:
                wide = 16.5 if kind == "slot" else CELL
                x += (wide - CELL) / 2 if kind == "slot" else 0
                add, cut = post(kind, size, d)
                solid += b.Pos(x, middle + 3.1, 0) * add
                cuts.append(b.Pos(x, middle + 3.1, 0) * cut)
                words.append(label(name(d), x, middle - 5, FLOOR))
                x += (wide + CELL) / 2 if kind == "slot" else CELL
        top -= heights[letter]
    return solid - cuts + words


def sideways():
    """A block with holes lying on their side, each with the roof that lets it print without support."""
    pitch, deep, tall = 11, 8.2, 8.5
    solid = box(pitch * len(SIDEWAYS) + 1, deep, tall)
    for i, (kind, d) in enumerate(SIDEWAYS):
        x = (i - (len(SIDEWAYS) - 1) / 2) * pitch
        cut = r.hole(d, r.INSERT["M3"].deep if kind == "insert" else deep + 1, (0, 1))
        if kind == "insert":
            cut += r.cone(d + 1, d, 0.5)
        solid -= b.Pos(x, -deep / 2, tall / 2 - 0.5) * b.Rot(90, 0, 0) * cut
        solid += label(name(d), x, 0, tall)
    return solid


def bearing_ring():
    """Three seats on top of each other, widest at the top. The bearing stops at the first one that holds it."""
    step = 2
    solid = b.Pos(0, 0, step * 1.5) * b.Cylinder(BORES[0] / 2 + 2, step * 3) + box(19, 8, FLOOR, (24.5, 0, 0)) + label("32", 27.5, 0, FLOOR)
    for i, d in enumerate(BORES):
        solid -= b.Pos(0, 0, step * (2.5 - i)) * b.Cylinder(d / 2, step + (0.02 if i else 0.04))
    return solid


def bearing_pin():
    """The same for the bearing's hole: three widths, thinnest at the top."""
    step = 2
    solid = b.Pos(0, 0, FLOOR / 2) * b.Cylinder(PINS[-1] / 2, FLOOR)
    for i, d in enumerate(PINS):
        solid += b.Pos(0, 0, step * (2.5 - i)) * b.Cylinder(d / 2, step)
    return solid - b.Pos(0, 0, FLOOR + 5) * b.Cylinder(PINS[0] / 2 - r.WALL, 10) + label("20", 0, 0, FLOOR)


def servo_pocket():
    """A channel for a servo's narrow way across. It gets tighter toward the far end."""
    step, tall = 6.5, 5
    out = SERVO + 2 * max(POCKETS) + 5  # walls 2.5 thick, so they don't bend out of the way
    solid = box(out, step * 3, tall) + box(12, step * 3, FLOOR, (out / 2 + 5, 0, 0))
    for i, gap in enumerate(POCKETS):
        y = (i - 1) * step
        solid -= box(SERVO + 2 * gap, step + 0.02, tall, (0, y, FLOOR))
        solid += label(name(gap), out / 2 + 6, y, FLOOR)
    return solid


def snap_pair():
    """A clip with two snap arms and the frame it clicks into, both lying flat so the layers run along the arms."""
    long = r.snap_length(CATCH, ARM) + 0.5
    across, deep = 14.0, 3.0
    hook = b.Rot(0, 0, 0) * b.Pos(0, deep / 2, 0) * r.snap_hook(long, ARM, deep, CATCH)  # stands along z, thick along x
    lay = b.Rot(90, 0, 0)  # z now points to -y, the arm's width points up
    right = b.Pos(across / 2 - ARM, 0, 0) * lay * hook
    right = b.Pos(0, 0, -right.bounding_box().min.Z) * right
    clip = right + b.mirror(right, b.Plane.YZ) + box(across + 6, 7, deep, (0, 3.5, 0)) + label("S", 0, 3.5, deep)
    gap = across + 2 * r.SLIDE
    frame = box(gap + 8, long - 0.3, 1) + box(gap + 8, long - 0.3, deep + 1.2) - box(gap, long, deep + 2, (0, 0, 1))
    return clip, frame


def pieces():
    """Every piece where it lies on the printer."""
    clip, frame = snap_pair()
    return {
        "plate": plate(), "sideways": b.Pos(-26, 44, 0) * sideways(), "tab": b.Pos(3.5, 44, 0) * box(*TAB[1::-1], TAB[2]),
        "ring": b.Pos(-30, 70, 0) * bearing_ring(), "pin": b.Pos(-30, 70, 0) * bearing_pin(),
        "servo": b.Pos(27, 52.5, 0) * servo_pocket(), "clip": b.Pos(15, 84, 0) * clip, "frame": b.Pos(41, 78, 0) * frame,
    }


def minutes(parts):
    """A rough printing time for a fast modern printer, not a slicer's: all solid at 6 cubic mm a second, 6 seconds extra a layer, 6 minutes to warm up."""
    solid = sum(p.volume for p in parts.values())
    layers = max(p.bounding_box().max.Z for p in parts.values()) / 0.2
    return (solid / 6 + layers * 6) / 60 + 6


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    parts = pieces()
    whole = b.Compound(children=list(parts.values()))
    b.export_stl(whole, str(OUT / "fit_test.stl"), tolerance=0.02, angular_tolerance=0.2)
    b.export_step(whole, str(OUT / "fit_test.step"))
    grams = sum(p.volume for p in parts.values()) * 1.05 / 1000
    print(f"{grams:.0f} g of ASA if solid, about {minutes(parts):.0f} minutes. In {OUT}")
