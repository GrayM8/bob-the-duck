"""Draws the 3D shapes of board v3 that neither KiCad nor the shelved board has, into power-board-v3.3dshapes/.

    cd hardware/model && uv run python ../power-board-v3/make_shapes.py
"""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("shelved_shapes", HERE.parent / "power-board" / "make_shapes.py")
tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tools)
from build123d import Pos  # noqa: E402
from parts import power  # noqa: E402
from parts.motion import box, join, rod  # noqa: E402

COPPER, BROWN = "#c98a5a", "#7a4a2b"
LIFT = 2.5  # the module stands on the plastic of its pins


def module():
    """Pololu 2815 on two rows of pins and four bare copper wires."""
    place = Pos(0, -11.43, LIFT + power.SWITCH_BOARD[2])
    out = [(place * body.solid, body.color) for body in power.power_switch().bodies()]
    rows = [(s * 8.89, 6.35 - 2.54 * i) for s in (-1, 1) for i in range(6)]
    top = LIFT + power.SWITCH_BOARD[2] + 1.0
    out.append((join([box(x - 1.25, x + 1.25, y - 1.27, y + 1.27, 0, LIFT) for x, y in rows]), tools.BLACK))
    out.append((join([box(x - 0.32, x + 0.32, y - 0.32, y + 0.32, -tools.THICK - 1.5, top) for x, y in rows]), tools.STEEL))
    out.append((join([rod(x, 9.14, 1.0, -tools.THICK - 1.5, top) for x in (-7.5, -2.5, 2.5, 7.5)]), COPPER))
    return out


def wires():
    """The battery's two wires, lying on the board under a cable tie, on their way out over the back edge."""
    d = power.WIRE_18
    out = [(box(x - d / 2, x + d / 2, -12, 0.6, 0.2, 0.2 + d), color) for x, color in ((-2.35, tools.RED), (2.35, tools.BLACK))]
    out.append((join([rod(x, 0, 1.2, -tools.THICK - 1.2, 0.4) for x in (-2.35, 2.35)]), tools.STEEL))
    out.append((box(-4.9, 4.9, -7.25, -4.75, 0.2 + d, 1.4 + d) + box(-4.9, -3.6, -7.25, -4.75, -tools.THICK - 1.0, 0.3 + d) + box(3.6, 4.9, -7.25, -4.75, -tools.THICK - 1.0, 0.3 + d), tools.BLACK))
    return out


def diode():
    """DO-35, upright, its other wire bent over to the second hole, 3.81 away."""
    glass = rod(0, 0, 1.9, 0.6, 4.5)
    wire = join([rod(0, 0, 0.5, -tools.THICK - 1.5, 5.6), rod(3.81, 0, 0.5, -tools.THICK - 1.5, 5.6), box(-0.25, 4.06, -0.25, 0.25, 5.1, 5.6)])
    return (glass - rod(0, 0, 0.5, 0, 9), "#b5552f"), (wire, tools.STEEL)


def fuse():
    (body, _), blades = tools.fuse()
    return (body, BROWN), blades


if __name__ == "__main__":
    tools.save({"Pololu_2815": module(), "Battery_wires": wires(), "MINI_fuse_7.5A": fuse(), "D_DO-35_upright": diode()}, HERE / "power-board-v3.3dshapes")
