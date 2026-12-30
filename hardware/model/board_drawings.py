"""Draws how to solder the head's two little boards: head_board.png and pin_guard.png. Each shows the front with its
parts, the bare wires, and what goes where.

    uv run board_drawings.py

Everything comes from the BOARD in parts/head_board.py and parts/pin_guard.py, which a test checks against the circuit.
test_board_drawings.py fails when one of the two pictures is older than what this draws.
"""

import hashlib
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from parts import head_board, pin_guard

plt.rcParams["font.family"] = ["Segoe UI", "Arial", "DejaVu Sans"]
INK, SOFT, PAPER, GREEN = "#22252b", "#666c77", "#fbfaf7", "#dcebe0"
LINES = ("#f08a1d", "#26282c", "#d3302b", "#c65ad0", "#8a4fc4", "#2f6fd0", "#b0762a", "#7d8a2e", "#2c9a63")


class Drawing:
    """One board on one page. In mm of the board, times `big`."""

    def __init__(self, board, size, view, big=1.0):
        self.board, self.big = board, big
        self.color = dict(zip(board.joined, LINES))
        self.fig = plt.figure(figsize=size, dpi=130, facecolor=PAPER)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set(xlim=view[:2], ylim=view[2:], aspect="equal")
        self.ax.axis("off")

    def at(self, hole, middle=0.0, flip=1):
        x, y = self.board.spot(*hole)
        return middle + flip * x * self.big, y * self.big

    def text(self, x, y, words, size=10.5, **more):
        self.ax.text(x, y, words, **{"fontsize": size, "color": INK, "va": "center", "zorder": 9, **more})

    def sheet(self, middle, flip, title):
        """The bare board. flip: -1 seen from the back."""
        b, big = self.board, self.big
        wide, high = (v * big for v in b.size)
        self.ax.add_patch(FancyBboxPatch((middle - wide / 2, -high / 2), wide, high, boxstyle="round,pad=0,rounding_size=0.8", fc=GREEN, ec=INK, lw=1.4))
        for column in range(1, b.columns + 1):
            for row in range(1, b.rows + 1):
                self.ax.add_patch(Circle(self.at((column, row), middle, flip), 0.5 * big, fc="white", ec="#a9bdb0", lw=0.7))
            self.text(self.at((column, 1), middle, flip)[0], -high / 2 - 1.1, column, 8.5, ha="center", color=SOFT)
        for row in range(1, b.rows + 1):
            self.text(middle - wide / 2 - 1.2, self.at((1, row))[1], row, 8.5, ha="center", color=SOFT)
        for x, y in b.screws:
            self.ax.add_patch(Circle((middle + flip * x * big, y * big), 1.1 * big, fc="white", ec=INK, lw=1.2))
        self.text(middle, high / 2 + 6.6, title, 16, ha="center", weight="bold")

    def part(self, name, outline, text="", ring=False, stripe=None, legs=None, round_=False, size=8.6):
        """outline: x and y from the middle of its legs, how wide and how high. legs: only these are drawn as wires."""
        piece, big = next(p for p in self.board.pieces if p.name == name), self.big
        spots = np.array([self.at(hole) for hole in piece.legs.values()])
        x, y = spots.mean(0)
        dx, dy, wide, high = (v * big for v in outline)
        for a, b in spots:
            self.ax.plot([a, x + dx if legs is None else x + legs * big], [b, y + dy if legs is None else b], color=SOFT, lw=2.4, zorder=1.5)
        style = dict(fc="white", ec=INK, lw=1.5, zorder=2)
        self.ax.add_patch(Circle((x, y), wide / 2, **style) if round_ else Rectangle((x + dx - wide / 2, y + dy - high / 2), wide, high, **style))
        if ring:  # at the side of the ringed end
            way = np.array(self.at(piece.legs["ringed end"])) - (x, y)
            way = way / np.linalg.norm(way) * (max(wide, high) / 2 - 0.9 * big)
            across = np.array([wide, 0.8 * big] if abs(way[1]) > abs(way[0]) else [0.8 * big, high])
            self.ax.add_patch(Rectangle((x + dx, y + dy) + way - across / 2, *across, fc=INK, ec="none", zorder=3))
        if stripe:
            self.ax.add_patch(Rectangle((x - 1.6, y + stripe), 3.2, 1.9, fc="#c3c8ce", ec="none", zorder=3))
        self.text(x + dx, y + dy, name + (f"\n{text}" if text else ""), size if text else 9.5, ha="center", weight="bold", linespacing=1.15, zorder=6)
        for hole in piece.legs.values():
            self.ax.add_patch(Circle(self.at(hole), 0.62 * big, fc=self.color[self.board.net(hole)], ec=INK, lw=0.8, zorder=7))

    def wire(self, name, to, side, words=None):
        """A wire that leaves the board, named outside it."""
        hole, color = self.at(self.board.wires[name]), self.color[self.board.net(self.board.wires[name])]
        self.ax.plot([hole[0], to[0]], [hole[1], to[1]], color=color, lw=1.8, zorder=8, alpha=0.85)
        self.ax.add_patch(Circle(hole, 0.75 * self.big, fc=color, ec="white", lw=1.4, zorder=9))
        up = (0.9 if to[1] > 0 else -0.9) if side == "center" else 0
        self.text(to[0] + {"left": 0.6, "right": -0.6, "center": 0}[side], to[1] + up, words or name, ha=side)

    def bare_wires(self, middle, flip, title):
        """What is joined with what. flip: -1 on the back."""
        self.sheet(middle, flip, title)
        for name, lines in self.board.joined.items():
            for line in lines:
                self.ax.plot(*np.array([self.at(hole, middle, flip) for hole in line]).T, color=self.color[name], lw=6, solid_capstyle="round", solid_joinstyle="round", zorder=3)
        for hole in [*self.board.wires.values(), *self.board.legs().values()]:
            self.ax.add_patch(Circle(self.at(hole, middle, flip), 0.55 * self.big, fc="white", ec=self.color[self.board.net(hole)], lw=1.6, zorder=4))

    def legend(self, x, y, rows=3, step=13.6):
        for k, (name, color) in enumerate(self.color.items()):
            a, b = x + step * (k // rows), y - 2.6 * (k % rows)
            self.ax.plot([a, a + 2.6], [b, b], color=color, lw=6, solid_capstyle="round")
            self.text(a + 4, b, name)

    def what_goes_where(self, x, y):
        self.text(x, y, "What goes where", 13, weight="bold")
        for k, piece in enumerate(self.board.pieces):
            legs = ", ".join(f"{leg} {column}/{row}" for leg, (column, row) in piece.legs.items())
            self.text(x, y - 2.5 - 1.95 * k, piece.name, weight="bold")
            self.text(x + 2.9, y - 2.5 - 1.95 * k, f"{piece.buy}. Holes: {legs}.")

    def mark(self) -> str:
        """A short code for all the picture says and shows. It changes when anything in it does."""
        said = [f"{t.get_text()} {(np.round(t.get_position(), 1) + 0.0).tolist()}" for t in self.ax.texts]
        lines = [f"{line.get_color()} {(np.round(line.get_xydata().astype(float), 1) + 0.0).tolist()}" for line in self.ax.lines]
        shapes = [f"{type(p).__name__} {(np.round(p.get_window_extent().bounds, 0) + 0.0).tolist()}" for p in self.ax.patches]
        return hashlib.md5("\n".join(said + lines + shapes).encode()).hexdigest()


def draw_head_board() -> Drawing:
    d = Drawing(head_board.BOARD, (16.8, 9.6), (-33, 97, -41, 25))
    d.sheet(0, 1, "Front: the parts and the wires that leave")
    d.part("F1", (0, 0, 7.4, 3.0), "RUEF110")
    d.part("C1", (0, 0, 8.0, 8.0), "470 uF\nstripe: minus", stripe=-3.6, round_=True)
    d.part("D1", (0, 0, 2.7, 5.2), ring=True)
    d.part("D2", (0, 0, 2.7, 5.2), ring=True)
    d.part("R1", (0, 0, 10, 3.9), "5.6 ohm, 2 W")
    d.part("Q1", (-11.4, 0, 15.7, 10.6), "IRLB8721\nmetal side down", legs=-3.6)
    d.part("R2", (0, 0, 2.4, 6.3))
    d.part("J1", (0, -0.5, 5.9, 4.5))
    for column, sign in ((12, "-"), (13, "+")):
        d.text(d.at((column, 2))[0], d.at((column, 2))[1] - 1.7, sign, 11, ha="center", weight="bold")
    right = ("left eye ground", "right eye ground", "left eye 5 V", "right eye 5 V", "right eye data", "left eye data", "eyes' data in")
    for k, name in enumerate(right):
        d.wire(name, (22.6, 8.4 - 2.75 * k), "left", name.replace(" eye ", " eye: "))
    d.wire("5 V in", (-5.7, 18.4), "center")
    d.wire("ground in", (1.6, 18.4), "center")
    d.wire("antennas 5 V", (-19.5, 18.4), "center", "to antennas: 5 V")
    d.wire("antennas ground", (-13.5, 16.4), "right", "ground")
    d.wire("lamp switch in", (d.at((9, 1))[0], -18.6), "center", "lamp's switch, from pin 12")
    d.bare_wires(74, -1, "Back, turned over sideways: bare wires")
    d.legend(54, -19.6)
    d.what_goes_where(-31.5, -22.5)
    d.text(54, -28.5, "Saw a hole board of 4 x 6 cm through the middle, across its long side.\n"
           "A hole is column / row. Row 1 is next to the two screw holes.\n"
           "Solder the flat parts first, then the tall ones, the wires last.\n"
           "Keep R1 1.5 mm off the board: it gets hot. Leave the holes under Q1 empty,\n"
           "and put no bare wire on the front.\n"
           "J1's pins are 2 mm apart, the holes 2.5: spread them a little.\n"
           "Before you plug it in, measure: no contact between 5 V and ground.", va="top", linespacing=1.45)  # fmt: skip
    return d


def draw_pin_guard() -> Drawing:
    b = pin_guard.BOARD
    d = Drawing(b, (16.8, 8.4), (-49, 116, -47.5, 35), big=1.8)
    d.sheet(0, 1, "Front: the parts, and the wires from the neck")
    for n in range(17, 35):  # the computer's pins under it
        x, y = d.at(pin_guard.pin(n))
        if pin_guard.pin(n) not in b.legs().values():
            d.ax.add_patch(Circle((x, y), 0.62 * d.big, fc="#c3c8ce", ec=SOFT, lw=0.8, zorder=1.6))
            d.text(x, y, n, 7.5, ha="center", color=SOFT, zorder=1.7)
    for name, words in (("R1", "470 ohm"), ("R2", "1 k")):
        d.part(name, (0, 0, 6.3, 2.2), words)
    d.part("R3", (0, 0, 2.2, 5.0), "100\nohm")
    d.part("D1", (0, 0, 1.8, 4.2), ring=True)
    x, y = d.at((6, 4))  # the standing one, seen from above
    d.ax.plot([x, d.at((7, 4))[0]], [y, y], color=SOFT, lw=2.4, zorder=6.5)
    d.text((x + d.at((7, 4))[0]) / 2, y + 4.9, "D2, ring up", 9.5, ha="center", weight="bold")
    for name in ("D2", "J1"):
        for leg, hole in next(p for p in b.pieces if p.name == name).legs.items():
            x, y = d.at(hole)
            d.ax.add_patch(Circle((x, y), 0.62 * d.big, fc=d.color[b.net(hole)], ec=INK, lw=0.8, zorder=7))
            if name == "J1":
                d.text(x, y, leg.removeprefix("pin "), 8.5, ha="center", color="white", weight="bold")
    d.ax.add_patch(Circle(d.at((6, 4)), 0.95 * d.big, fc="none", ec=INK, lw=1.8, zorder=6.8))
    d.wire("RX from the neck", (-35, 7), "right")
    d.wire("ground from the neck", (-35, -1.2), "right", "ground")
    d.wire("TX from the neck", (-35, -8), "right")
    d.bare_wires(78, 1, "Front too, before the parts go on: bare wires")
    d.legend(47.5, -14.6, rows=2, step=24)
    d.what_goes_where(-47.5, -15.5)
    d.text(47.5, -21.0, "It is a strip of the other half of the head board's hole board: 13 x 4 holes.\n"
           "The numbers in the circles are the computer's pins. The gray ones stay free.\n"
           "1. Solder the bare wires onto the front.\n"
           "2. Push the socket in from the back, solder its legs on the front and cut them to 1 mm.\n"
           "3. Put on the resistors and diodes, 1.5 mm above the board, and solder them on the back.\n"
           "The holes are metal inside, so front and back are joined. If yours aren't, solder both sides.\n"
           "The ring of both diodes must be on 3.3 V. Check it before the neck's wires go on:\n"
           "meter on diode mode, red tip in hole 32 of the socket, black tip in hole 17: 0.2 to 0.3 V.\n"
           "The same with hole 33. With the tips swapped it must show nothing.", va="top", linespacing=1.45)  # fmt: skip
    return d


HERE = Path(__file__).parent
DRAWINGS = {HERE / "head_board.png": draw_head_board, HERE / "pin_guard.png": draw_pin_guard}


def main():
    for path, draw in DRAWINGS.items():
        page = draw()
        page.fig.savefig(path, facecolor=PAPER, metadata={"Mark": page.mark()})
        print(path)


if __name__ == "__main__":
    main()
