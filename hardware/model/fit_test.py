"""One small print for each of the two hard plastics. It shows which holes and gaps fit on our printer. FIT_TEST.md says how to read it.

    uv run python fit_test.py    writes fit_test_nylon and fit_test_asa into _out/, as .step and .stl

It holds only what a big part would be spoiled by: holes for inserts and small screws, upright and lying, a pocket whose screw hole is
closed by a skin, the seats of the bearings and the pocket of a servo. Every size is a step below, at, and above the number in use, so
the print tells the right number at once if the one in use is wrong. Print it as it lies, with our settings for solid parts, no supports.
"""

from pathlib import Path

import build123d as b

import design_rules as r
from layers import HEIGHT

OUT = Path(__file__).parent / "_out"
FLOOR = 0.6  # the thin strip that joins the posts: 3 layers
LENGTH = 100.0  # the strip's exact length: measure it to find how much the plastic shrinks
CELL = 14.2  # from one post to the next
SERVO = 24.72  # across an STS3215's case, from its drawing
BEARING_STEP = 1.6  # how deep each of the three widths of a bearing's seat is


def near(d, *steps):
    return [round(d + s, 2) for s in steps]


INSERTS = near(r.INSERT["M3"].hole, -0.1, 0, 0.1)
SCREWS = {"nylon": near(r.PILOT_TAPPING["M2"], -0.1, 0, 0.1), "asa": near(r.PILOT["M2"], -0.1, 0, 0.1)}  # the small screws of the servos cut their thread into it
LYING = {"nylon": 2.0, "asa": 2.1}  # the same, lying on its side
SEATS = {"nylon": "6804ZZ", "asa": "6704ZZ"}  # hips, head
HEAD_POCKET = 6.4  # for the head of an M3 screw
POCKETS = near(r.SNUG, 0.05, 0, -0.05)  # room on each side of the servo, from the open end in


def bores(plastic):
    return near(r.BEARING[SEATS[plastic]].bore, 0.15, 0, -0.15)  # from the top down


PINS = near(19.95, -0.15, 0, 0.15)  # the hip bearings turn on such a pin. Thinnest at the top


def label(text, x, y, z):
    """Raised numbers, a little sunk so they hold."""
    letters = b.Text(text, font_size=r.TEXT[0] / 0.716, font="Arial", font_style=b.FontStyle.BOLD)  # digits are 0.716 of the font size
    return b.Pos(x, y, z - 0.1) * b.extrude(letters, amount=r.TEXT[1] + 0.1)


def name(d):
    return f"{d:.1f}"[d < 1:] if round(d, 1) == d else f"{d:.2f}"[1:]  # .1 for a gap, 4.2 for a hole, .75 for one of 1.75: there's no room for more


def box(x, y, z, at=(0, 0, 0)):
    return b.Pos(at[0], at[1], at[2] + z / 2) * b.Box(x, y, z)


def tube(outside, tall, inside=0.0, at=0.0):
    solid = b.Pos(0, 0, at + tall / 2) * b.Cylinder(outside / 2, tall)
    return solid - b.Pos(0, 0, at + tall / 2) * b.Cylinder(inside / 2, tall + 1) if inside else solid


def insert_post(d):
    """One post standing on z = 0 and what is cut from it, both drawn with the hole's middle at the origin."""
    i = r.INSERT["M3"]
    return tube(d + 2 * i.wall, i.deep + 1), b.Pos(0, 0, i.deep + 1) * (r.hole(d, i.deep) + r.cone(d + 1, d, 0.5))


def screw_post(d):
    tall = r.BITE * r.THREAD["M2"] + 1
    return tube(d + 2 * r.PILOT_WALL["M2"], tall), b.Pos(0, 0, tall) * r.hole(d, tall - FLOOR)


def head_pocket():
    """As under the head of many a frame screw: a pocket that is open to the bed, and above it the screw's hole, closed by a skin of one layer."""
    return tube(HEAD_POCKET + 4.8, 4), tube(HEAD_POCKET, 2.0 + 1, at=-1) + tube(r.CLEARANCE["M3"], 4, at=2.0 + HEIGHT)


def strip(plastic):
    """The posts in one row, joined by a thin floor of an exact length."""
    solid, cuts, words = box(LENGTH, 15, FLOOR, (0, 1, 0)), [], []
    posts = [(insert_post(d), name(d)) for d in INSERTS] + [(screw_post(d), name(d)) for d in SCREWS[plastic]] + [(head_pocket(), "S")]
    for k, ((add, cut), word) in enumerate(posts):
        x = (k - (len(posts) - 1) / 2) * CELL
        solid += b.Pos(x, 3.5, 0) * add
        cuts.append(b.Pos(x, 3.5, 0) * cut)
        words.append(label(word, x, -3.8, FLOOR))
    return solid - cuts + words


def sideways(plastic):
    """A block with an insert's hole and a small screw's, lying on their side. The roof lets them print without support."""
    insert, d = r.INSERT["M3"], LYING[plastic]
    deep, tall = insert.deep + 1, insert.hole + 2 * insert.wall + 0.8
    solid = box(14, deep, tall)
    for x, wide, far in ((-2.9, insert.hole, insert.deep), (4.1, d, deep + 1)):
        solid -= b.Pos(x, -deep / 2, tall / 2 - 0.4) * b.Rot(90, 0, 0) * (r.hole(wide, far, (0, 1)) + (r.cone(wide + 1, wide, 0.5) if wide > 3 else b.Part()))
    return solid


def bearing_ring(plastic):
    """Three seats on top of each other, widest at the top. The bearing stops at the first one that holds it."""
    widths, step = bores(plastic), BEARING_STEP
    solid = tube(widths[0] + 4, step * 3)
    for i, d in enumerate(widths):
        solid -= tube(d, step + (0.02 if i else 1), at=step * (2 - i))
    return solid


def bearing_pin():
    """The same for the bearing's hole: three widths, thinnest at the top."""
    step = BEARING_STEP
    return sum((tube(d, step, at=step * (2 - i)) for i, d in enumerate(PINS[1:], 1)), tube(PINS[0], step, at=step * 2)) - tube(PINS[0] - 2 * r.WALL, 20, at=-1)


def servo_pocket():
    """A channel for a servo's narrow way across. It gets tighter toward the far end."""
    step, tall = 5.0, 4.0
    out = SERVO + 2 * max(POCKETS) + 5  # walls 2.5 thick, so they don't bend out of the way
    solid = box(out, step * 3, tall) + box(12, step * 3, FLOOR, (out / 2 + 5, 0, 0))
    for i, gap in enumerate(POCKETS):
        y = (i - 1) * step
        solid -= box(SERVO + 2 * gap, step + 0.02, tall, (0, y, FLOOR))
        if i != 1:
            solid += label(name(gap), out / 2 + 6, y, FLOOR)
    return solid - box(SERVO - 6, step * 3 - 6, 5, (0, 0, -1))


def pieces(plastic):
    """Every piece where it lies on the printer."""
    found = {"strip": strip(plastic), "sideways": b.Pos(-42, 17, 0) * sideways(plastic)}
    if plastic == "asa":
        return found | {"ring": b.Pos(0, 29, 0) * bearing_ring(plastic)}
    return found | {"ring": b.Pos(-12, 32, 0) * bearing_ring(plastic), "pin": b.Pos(-12, 32, 0) * bearing_pin(), "servo": b.Pos(26, 20, 0) * servo_pocket()}


def main():
    OUT.mkdir(exist_ok=True)
    for plastic, heavy in (("nylon", 1.0), ("asa", 1.05)):
        parts = pieces(plastic)
        whole = b.Compound(children=list(parts.values()))
        b.export_stl(whole, str(OUT / f"fit_test_{plastic}.stl"), tolerance=0.02, angular_tolerance=0.2)
        b.export_step(whole, str(OUT / f"fit_test_{plastic}.step"))
        print(f"fit_test_{plastic}: {sum(p.volume for p in parts.values()) * heavy / 1000:.1f} g. In {OUT}")


if __name__ == "__main__":
    main()
