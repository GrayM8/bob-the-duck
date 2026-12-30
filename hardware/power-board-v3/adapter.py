# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib==3.10.8"]
# ///
"""Draws adapter.png: the solder bridge on the bought servo adapter, and where its two cables to the board go.

    uv run adapter.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch

BOARD, INK, PIN, CAP, RED, SOLDER, LINE = "#24272d", "#22252b", "#d9dce0", "#f2c230", "#e2463f", "#aeb4bb", "#4f8fe8"
PINS = {"TX": (29.6, 28.6), "RX": (33.0, 28.6), "GND": (36.4, 28.6)}  # the maker's names, seen from above
ROWS = {"A": 18.6, "middle": 15.4, "B": 12.2}
COLUMNS = 31.6, 34.8


def draw(ax, below):
    """The adapter, 42 x 33 mm, from above or turned over."""
    side = (lambda x: 42 - x) if below else (lambda x: x)
    ax.set(xlim=(-1, 58), ylim=(-7, 41), aspect="equal")
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0, 0), 42, 33, boxstyle="round,pad=0,rounding_size=2", fc=BOARD, ec=INK))
    for x, y in ((2.8, 2.8), (39.2, 2.8), (2.8, 30.2), (39.2, 30.2)):
        ax.add_patch(Circle((x, y), 1.5, fc="white", ec="none"))
    for x in (6, 17):
        ax.add_patch(FancyBboxPatch((side(x) - (9 if below else 0), 27), 9, 4.5, boxstyle="square,pad=0", fc="none" if below else "#efe9d9", ec="#efe9d9", ls=":" if below else "-"))
    ax.text(side(16), 24.4, "sockets for servo cables", color="white", fontsize=7, ha="center")
    ax.add_patch(FancyBboxPatch((side(31.5) - 4.5, -0.8), 9, 6, boxstyle="square,pad=0", fc="none" if below else "#c3c7cc", ec="#c3c7cc", ls=":" if below else "-"))
    ax.text(side(31.5), 2.2, "USB", color="white" if below else INK, fontsize=7.5, ha="center", va="center")
    if not below:
        for x in COLUMNS:
            ax.add_patch(FancyBboxPatch((x - 1.15, ROWS["B"] - 1.2), 2.3, 5.6, boxstyle="round,pad=0,rounding_size=0.4", fc=CAP, ec="none"))
    for name, (x, y) in PINS.items():
        ax.add_patch(Circle((side(x), y), 0.8, fc=PIN, ec="none"))
        ax.text(side(x), y - 2.4, name, color="white", fontsize=7, ha="center", va="center")
    for name, y in ROWS.items():
        for x in COLUMNS:
            ax.add_patch(Circle((side(x), y), 0.8, fc=PIN, ec="none", zorder=3))
        if name != "middle":
            ax.text(side(28.6), y, name, color="white", fontsize=8.5, ha="center", va="center", weight="bold")


def main():
    fig, (top, under) = plt.subplots(1, 2, figsize=(11, 4.6))
    fig.subplots_adjust(0, 0, 1, 0.93, 0.02)
    draw(top, False), draw(under, True)
    top.set_title("1. From above: find the pin", fontsize=11, weight="bold", loc="left", x=0.02)
    under.set_title("2. Turned over: join it with the pin next to it", fontsize=11, weight="bold", loc="left", x=0.02)
    arrow = {"arrowstyle": "-|>", "color": RED, "lw": 1.6}
    x = COLUMNS[0]
    top.plot([PINS["TX"][0], 27.2, 27.2, x], [PINS["TX"][1], PINS["TX"][1], ROWS["A"], ROWS["A"]], color=RED, lw=1.6, ls="--", zorder=4)
    top.text(43, 20.5, "The meter beeps between\nTX and ONE of the two\npins in row A.\nHere it's the left one,\nyours may be the right.", fontsize=8.2, va="center")
    top.text(43, 10.5, "The yellow caps\nstay on row B.", fontsize=8.2, va="center")
    top.annotate("", (36.3, 11.5), (42.6, 10.5), arrowprops={**arrow, "color": LINE, "lw": 1.4})
    top.text(21, 36.6, "J12's cable goes onto TX (red) and GND (black)", fontsize=8.2, ha="center")
    top.annotate("", (PINS["TX"][0], 29.8), (26, 35.8), arrowprops={**arrow, "color": LINE, "lw": 1.4}), top.annotate("", (PINS["GND"][0], 29.8), (32, 35.8), arrowprops={**arrow, "color": LINE, "lw": 1.4})
    top.text(21, -4.4, "Without the bridge TX is cut off from the USB chip,\nand the servos never get power.", fontsize=8.2, ha="center", va="center")
    x = 42 - COLUMNS[0]
    under.plot([x, x], [ROWS["A"], ROWS["middle"]], color=SOLDER, lw=11, solid_capstyle="round", zorder=5)
    under.annotate("a drop of solder,\nbest over a bit of\ncut-off wire: that\npin in row A and\nthe middle pin", (x + 1, 17), (43.5, 17), fontsize=8.2, va="center", arrowprops=arrow)
    under.text(21, -4.4, "Left and right are swapped here. Check with the meter: TX now beeps\nwith the middle pin, and not with the pins of the other column.", fontsize=8.2, ha="center", va="center")
    fig.savefig(Path(__file__).parent / "adapter.png", dpi=130, metadata={"Software": None})


if __name__ == "__main__":
    main()
