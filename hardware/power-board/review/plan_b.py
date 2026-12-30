# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib==3.10.8"]
# ///
"""Draws plan-b.png: the bought parts on one printed plate that can stand in for the power board.

    uv run plan_b.py

Seen from above, front of the robot at the top, 1:1 in millimeters from the plate's front left corner.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

plt.rcParams["font.family"] = ["Segoe UI", "Arial", "DejaVu Sans"]
INK, SOFT, RED, BLACK, YELLOW, GREEN = "#22252b", "#666c77", "#d3302b", "#26282c", "#e0b400", "#1d5c3f"
WIDE, DEEP, EDGE = 76, 40, 13  # the plate, and how far it reaches past the board's place on each side
HOLES = [(EDGE + x, y) for x in (3.5, 46.5) for y in (3.5, 36.5)]
SOCKETS = {"left hip": (52, 6), "left ankle": (52, 14.5), "neck": (52, 23), "right hip": (66, 6), "right ankle": (66, 14.5)}

fig, ax = plt.subplots(figsize=(15, 10.2), dpi=110, layout="constrained", facecolor="#fbfaf7")
ax.set(xlim=(-38, 112), ylim=(80, -22), aspect="equal")
ax.axis("off")


def box(x, y, w, h, fc, ec=INK, z=2, **more):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=1.3, zorder=z, **more))


def say(x, y, text, size=10, color=INK, ha="center", **more):
    ax.text(x, y, text, fontsize=size, color=color, ha=ha, va="center", zorder=9, **more)


def wire(color, *points, wide=3.2):
    ax.plot(*zip(*points), color=color, lw=wide, solid_joinstyle="round", solid_capstyle="round", zorder=6)


ax.add_patch(FancyBboxPatch((0, 0), WIDE, DEEP, boxstyle="round,pad=0,rounding_size=2", fc="#e9e2d2", ec=INK, lw=1.6, zorder=1))
for x, y in HOLES:
    ax.add_patch(Circle((x, y), 1.6, fc="white", ec=INK, lw=1.3, zorder=8, ls="--"))
# Waveshare's adapter, its plug side to the back
box(1, 2, 42, 33, "#2a2c31")
say(22, 14, "Waveshare\nBus Servo Adapter (A)\n42 x 33, on four 3 mm feet", 11, "white", weight="bold")
box(5, 27, 10, 8.5, "#111214"), box(17.5, 29, 8, 6, "#57b36a"), box(29, 30, 9, 5.5, "#b9bdc2")
say(33.5, 27.6, "USB-C", 9, "white"), say(21.5, 27, "power", 9, "white"), box(17, 4, 9.9, 4.9, "#efe9d9")
say(22, 6.5, "S V G", 8)
# the hand-soldered board
box(45, 1, 30, 38, "#c69a5b")
for name, (x, y) in SOCKETS.items():
    box(x - 4.95, y - 2.45, 9.9, 4.9, "#efe9d9", z=5)
    say(x, y, f"{name}", 8.6)
box(48, 29, 21, 9.6, "#3a4a7a", z=5), say(58.5, 33.8, "capacitor, lying\n1,000 uF 25 V", 9, "white")
box(70, 29, 3.5, 9.6, "#202124", z=5)
say(66, 23, "5 fuses 4 A\n5 resistors 330", 8.4)
# wires
wire(YELLOW, (22, 9.5), (22, 11), (44.5, 11), (44.5, 6), (46.5, 6), wide=2)
wire(RED, (21.2, 35), (21.2, 43), (47, 43), (47, 38)), wire(BLACK, (23.4, 35), (23.4, 41.4), (49, 41.4), (49, 38))
box(-34, 60, 24, 10, "#3f7fd1"), say(-22, 65, "Battery", 11, "white", weight="bold")
wire(RED, (-10, 63), (4, 63)), wire(RED, (20, 63), (34, 63)), wire(RED, (50, 63), (62, 63), (62, 38))
wire(BLACK, (-10, 67), (72, 67), (72, 38))
box(-5, 61, 4, 8, "#e0b83c", z=7), say(-3, 58.6, "XT30", 9)
box(4, 60, 16, 6, "#26272a", z=7), say(12, 63, "10 A fuse", 9, "white")
box(34, 59, 16, 8, "#1d5fa8", z=7), say(42, 63, "slide switch\nPololu 2815", 8.6, "white")
say(42, 56.4, "in the tail, now with 18 AWG wires in its big holes", 8.8, SOFT)
ax.add_patch(Circle((26, 74), 3, fc="#2a2b2e", zorder=7))
wire(RED, (26, 71), (26, 63), wide=2.2), wire(BLACK, (29, 74), (32, 74), (32, 67), wide=2.2)
say(26, 78.4, "charging jack: only the robot's own 12.6 V, 2 A charger", 9)
wire(RED, (75, 20), (84, 20)), wire(BLACK, (75, 23), (84, 23)), box(84, 17.5, 9, 8, "#3a3d44", z=7)
say(94.5, 21.5, "plug for the\nhead's cable", 9.5, ha="left")
wire("#2f6fd0", (33.5, 35.5), (33.5, 49), (-20, 49), wide=4), say(-22, 49, "USB to the\ncomputer", 9.5, ha="right")
# sizes
for (x0, y0), (x1, y1), text in (((HOLES[0][0], -5), (HOLES[2][0], -5), "43"), ((0, -9), (WIDE, -9), "76"), ((-5, 3.5), (-5, 36.5), "33"), ((-10, 0), (-10, DEEP), "40")):
    ax.annotate("", (x1, y1), (x0, y0), arrowprops={"arrowstyle": "<->", "color": SOFT})
    say((x0 + x1) / 2, (y0 + y1) / 2, text, 10, SOFT, bbox={"fc": "#fbfaf7", "ec": "none", "pad": 1.5})
say(-37, -18.5, "Plan B: bought parts on one printed plate, 3 mm thick", 17, weight="bold", ha="left")
say(-37, -13.6, "Seen from above, front of the robot at the top. The four dashed holes are the power board's own, so the same mount and the same servo cables fit.", 10.5, SOFT, ha="left")

if __name__ == "__main__":
    fig.savefig(Path(__file__).with_name("plan-b.png"), facecolor=fig.get_facecolor())
