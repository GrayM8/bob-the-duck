# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib==3.10.8"]
# ///
"""Draws adapter.png: how the bought servo adapter is joined to the head and to the power board.

    uv run adapter.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch

BOARD, INK, PIN, CAP = "#24272d", "#22252b", "#d9dce0", "#f2c230"
SENDS, HEARS, GROUND = "#e2463f", "#4f8fe8", "#2f9e5b"  # only for this picture. Which colors the real wires get isn't settled
PINS = {"TX": (29.6, 28.6, SENDS), "RX": (33.0, 28.6, HEARS), "GND": (36.4, 28.6, GROUND)}  # the maker's names, seen from above
ROWS = {"A": 18.6, "middle": 15.4, "B": 12.2}
COLUMNS = 31.6, 34.8


def main():
    fig, ax = plt.subplots(figsize=(10, 5.67))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(-28, 76), ylim=(-2.5, 56.5), aspect="equal")
    ax.axis("off")

    def note(x, y, text, **look):
        ax.text(x, y, text, **{"fontsize": 9.5, "va": "center", "color": INK, "linespacing": 1.25} | look)

    def plate(x, y, wide, tall, text):
        ax.add_patch(FancyBboxPatch((x, y), wide, tall, boxstyle="round,pad=0,rounding_size=1", fc="#f4efe2", ec=INK, zorder=4))
        note(x + wide / 2, y + tall / 2, text, ha="center", zorder=5)

    # the adapter, 42 x 33 mm, from above
    ax.add_patch(FancyBboxPatch((0, 0), 42, 33, boxstyle="round,pad=0,rounding_size=2", fc=BOARD, ec=INK))
    for x, y in ((2.8, 2.8), (39.2, 2.8), (2.8, 30.2), (39.2, 30.2)):
        ax.add_patch(Circle((x, y), 1.5, fc="white", ec="none"))
    for x in (6, 17):
        ax.add_patch(FancyBboxPatch((x, 27), 9, 4.5, boxstyle="square,pad=0", fc="#efe9d9", ec="#efe9d9"))
    ax.add_patch(FancyBboxPatch((27, -0.8), 9, 6, boxstyle="square,pad=0", fc="#c3c7cc", ec="#c3c7cc"))
    note(31.5, 2.2, "USB", ha="center", fontsize=8.5)
    note(14, 14, "Servo adapter", color="white", ha="center", fontsize=12, weight="bold")
    for x in COLUMNS:
        ax.add_patch(FancyBboxPatch((x - 1.15, ROWS["middle"] - 1.2), 2.3, 5.6, boxstyle="round,pad=0,rounding_size=0.4", fc=CAP, ec="none"))
        for y in ROWS.values():
            ax.add_patch(Circle((x, y), 0.8, fc=PIN, ec="none", zorder=3))
    for name in "AB":
        note(28.4, ROWS[name], name, color="white", ha="center", weight="bold")
    note(45, 16, "Both yellow caps on A.\nOn B it only listens to USB,\nand the servos stay silent.")
    note(45, 2.2, "Empty in the robot. For the bench only.")

    # its wires
    plate(48, 47, 26, 8, "Guard board in the head, on\nthe Pi's pins 32, 33 and 34")
    plate(-27, 41, 21, 6, "Power board: TX, J12")
    plate(-27, 27.5, 21, 6, "Power board:\nADAPTER, J9")
    for (name, (x, y, color)), up in zip(PINS.items(), (53.2, 51.0, 48.8)):
        ax.add_patch(Circle((x, y), 0.8, fc=PIN, ec="none", zorder=6))
        note(x, y - 2.5, name, color="white", ha="center", fontsize=8.5)
        ax.plot([x, x, 48], [y, up, up], color=color, lw=2.2, solid_joinstyle="round", zorder=5)
    for name, y in (("TX", 45), ("GND", 42.8)):
        x, _, color = PINS[name]
        ax.plot([-6, x], [y, y], color=color, lw=2.2, zorder=4.5)
        ax.add_patch(Circle((x, y), 0.9, fc=color, ec=INK, lw=0.8, zorder=7))
    ax.plot([-6, -3, -3, 10.5, 10.5], [30.5, 30.5, 36, 36, 29.5], color="#8a8f98", lw=6, solid_joinstyle="round", zorder=2.5)
    note(39.5, 38.8, "Two joints, close to the plug:\nsolder each and cover it\nwith shrink tube.", fontsize=9)
    ax.annotate("", (PINS["GND"][0] + 1, 42.6), (39.3, 40.4), arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1})
    note(-27, 23.5, "Four-pin plug there, servo plug here.\nClose the second socket: empty plug.", fontsize=9)
    note(57, 44.2, "32 sends, to TX.  33 hears, from RX.  34 is ground.", fontsize=9, ha="center")
    fig.savefig(Path(__file__).parent / "adapter.png", dpi=140, metadata={"Software": None})


if __name__ == "__main__":
    main()
