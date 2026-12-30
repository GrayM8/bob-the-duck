"""Draws the 3D shapes KiCad has no file for, as STEP files in power-board.3dshapes/. Simple, but true in size.

    cd hardware/model && uv run python ../power-board/make_shapes.py

Each shape sits on its pad pattern's origin: x like the pattern, y the other way up (KiCad's habit), z away from the board.
Colors and sizes match hardware/model/parts/power_board.py.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model"))
from build123d import Color, Compound, Pos, Rot, export_step  # noqa: E402
from parts import motion, power  # noqa: E402
from parts.motion import box, join, rod  # noqa: E402

OUT = HERE / "power-board.3dshapes"
BLACK, WHITE, STEEL, RED = "#1b1c1f", "#efe9d9", "#c3c7cc", "#d8231f"
THICK = 1.6  # the board


def lying_socket(columns):
    """Molex Micro-Fit 3.0, 43045: the plug goes in from +y. The mouth is 8.97 from the first row of pins."""
    x0, x1 = 1.5 * (columns - 1) - (3 * columns + 1.24) / 2, 1.5 * (columns - 1) + (3 * columns + 1.24) / 2
    shell = box(x0, x1, -1.04, 8.97, 0, 8.0) - box(x0 + 0.9, x1 - 0.9, 0.96, 10, 0.9, 7.1) + rod(1.5 * (columns - 1), 4.32, 2.9, -THICK - 0.8, 0.5)
    pins = []
    for row in range(2):
        for column in range(columns):
            x, y, z = 3 * column, -3 * row, 2.2 + 3 * row
            pins += [box(x - 0.32, x + 0.32, y - 0.32, 7.5, z, z + 0.64), box(x - 0.32, x + 0.32, y - 0.32, y + 0.32, -THICK - 1.5, z + 0.64)]
    return (shell, BLACK), (join(pins), STEEL)


def servo_socket():
    """Molex 5267, 22-03-5035, with pin 1 at the origin."""
    shell, pins = motion.servo_socket(legs=2.8)
    place = Pos(2.5, 0, motion.SOCKET_TALL) * Rot(0, 0, 180)
    return (place * shell, WHITE), (place * pins, STEEL)


def transistor():
    """SO-8 with a flat metal back, 5.15 x 6.15 x 1.1."""
    feet = [box(-3.05, -2.4, y - 0.2, y + 0.2, 0, 0.25) for y in (-1.905, -0.635, 0.635, 1.905)] + [box(2.4, 3.05, -2.1, 2.1, 0, 0.25)]
    return (box(-2.9, 2.9, -2.45, 2.45, 0.02, 1.1) - rod(-2.3, 1.9, 0.5, 1.0, 2), BLACK), (join(feet), STEEL)


def fuse():
    """The MINI blade fuse, standing on its holder, Keystone 3568."""
    body, blades = power.fuse().bodies()
    place = Pos(4.96, -1.7, 7.37)
    return (place * body.solid, RED), (place * blades.solid, STEEL)


def wires():
    """The battery's two wires: up through the bare hole, over, and down into the pad."""
    d, top = power.WIRE_18, 6.0
    out = []
    for x, color in ((-3, RED), (3, BLACK)):
        out.append((join([rod(x, 0, d, -THICK - 8, top), rod(x, 3.9, d, 0.3, top), box(x - d / 2, x + d / 2, 0, 3.9, top - d, top)]), color))
    return *out, (rod(-3, 3.9, 1.2, -THICK - 1.2, 0.3) + rod(3, 3.9, 1.2, -THICK - 1.2, 0.3), STEEL)


SHAPES = {"Molex_43045-0600": lying_socket(3), "Molex_43045-0400": lying_socket(2), "Molex_22-03-5035": servo_socket(), "SO-8_flat": transistor(), "MINI_fuse_10A": fuse(), "Battery_lead": wires()}


def save(shapes, folder):
    folder.mkdir(exist_ok=True)
    for name, bodies in shapes.items():
        solids = []
        for i, (solid, color) in enumerate(bodies):
            solid = Compound(solid.solids())
            solid.color, solid.label = Color(color), f"{name} {i + 1}"
            solids.append(solid)
        file = folder / f"{name}.step"
        export_step(Compound(label=name, children=solids), str(file))
        text = file.read_text(encoding="utf8")
        start, end = text.index("FILE_NAME("), text.index(";", text.index("FILE_NAME("))
        file.write_text(f"{text[:start]}FILE_NAME('{name}','',(''),(''),'','','')" + text[end:], encoding="utf8", newline="\n")  # no date and no computer in it
        print(file.name, file.stat().st_size // 1000, "kB")


if __name__ == "__main__":
    save(SHAPES, OUT)
