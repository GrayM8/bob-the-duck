"""A label for each end of every cable: where that end goes, and where the other one is.

    cd hardware/model && uv run ../build-page/labels.py     writes cable_labels.pdf, to print at actual size

All five servo sockets of the power board are alike, and so are the two of each servo. The program can't notice two cables
that are swapped, so every cable gets its labels before it goes in. The build sheet shows the same list, to write them by hand.
The names come from connections.py and the sockets from the 3D model.
"""

import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model"))

import numpy as np  # noqa: E402

import connections  # noqa: E402
import wiring  # noqa: E402
from core import turned  # noqa: E402
from parts import power_board  # noqa: E402

SHEET = HERE / "cable_labels.pdf"
BOARD = {name: ref for ref, name in power_board.SERVOS.items()} | {name: ref for ref, (name, *_) in power_board.SMALL.items()} | {"battery plus": "J1", "battery minus": "J1", "neck ground": "J10"}
PLUGS = {"6 pins": "J8", "4 pins": "J2"}  # the power board's two locking plugs, for the tail and for the head
SAY = {"serial": "TX and GND", "servo 1": "servo socket", "power plus": "plus", "power minus": "minus", "usb 5 V": "5 V", "usb GND": "GND", "out 1": "VOUT, hole 1", "out 2": "VOUT, hole 2",
       "ground_out 1": "GND, hole 1", "ground_out 2": "GND, hole 2", "in": "VIN", "ground_in": "GND, input side", "wires": ""}  # fmt: skip


@dataclass(frozen=True)
class Label:
    number: int
    cable: str
    ends: tuple[str, str]


def side_of(item, port) -> str:
    """Which of a servo's two sockets, as seen on the robot standing upright: "rear socket"."""
    other = next(one for one in item.part.ports if one.name != port.name and one.plug == port.plug)
    way = turned(item.turn) @ (np.array(port.at) - np.array(other.at))
    k = int(abs(way).argmax())
    return (("rear", "front"), ("right", "left"), ("lower", "upper"))[k][int(way[k] > 0)] + " socket"


def place(end: str, name: str, places: dict) -> str:
    """Where one end goes: "J4, left knee", or "Left knee servo, rear socket"."""
    id, _, port_name = end.partition(".")
    item = places[id]
    port = next(one for one in item.part.ports if one.name == port_name)
    if id == "power_board":
        if port_name in BOARD:
            return f"{BOARD[port_name]}, {port_name}"
        ref = next(ref for pins, ref in PLUGS.items() if port.plug.endswith(pins))
        return f"{ref}, pin{'s' if len(port.pins) > 1 else ''} {' and '.join(port.pins)}"
    if item.part.id == "sts3215":
        return f"{name}, {side_of(item, port)}"
    if id == "button_board":
        return f"{name}'s board, {port.pins[0]}"
    if name.endswith("split"):
        return f"{name}, {'5 V' if id == 'split_5v' else 'ground'} clip"
    if name.startswith("Blank plug"):
        return name
    if name.startswith("Computer's pins"):  # of its first 14 pins, two carry 5 V and two of the ground ones are used
        return "Computer, pins 2 and 4 (5 V)" if port.pins[0] == "5 V" else "Computer, pins 6 and 14 (GND)"
    said = SAY.get(port_name, port_name)
    return f"{name}, {said}" if said else name


def wires() -> list[str]:
    """The wires of the 3D model in the order of the labels."""
    return [id for one in connections.ALL for id in one.wires]


def labels(robot=None) -> list[Label]:
    """Every cable that the 3D model holds, in the order of the list of connections."""
    if robot is None:
        from robot import robot as make

        robot = make()
    places, wires, found = {item.id: item for item in wiring.fit_into(robot.items)}, {wire.id: wire for wire in robot.wires}, []
    for one in connections.ALL:
        names = [re.sub(r", (after|first|second) .*", "", name) for name in (one.start, one.end)]
        for wire in (wires[id] for id in one.wires):
            ends = [wire.start, wire.end]
            turned_round = "Power board" in names and ends[names.index("Power board")].partition(".")[0] != "power_board"
            found.append(Label(len(found) + 1, wire.name, tuple(place(end, name, places) for end, name in zip(ends, reversed(names) if turned_round else names))))
    return found


def mark(some: list[Label]) -> str:
    return hashlib.sha256(repr(some).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- the sheet to print
MM = 1 / 25.4
PAPER = 215.9, 279.4  # mm, US Letter
HALF, ROUND, TALL = 40, 13, 9  # mm: each half of a label, what goes round the cable between them, and its height
LEFT, TOP, GAP = 13, 27, 4


def draw(some: list[Label], file: Path = SHEET):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    rows = int((PAPER[1] - TOP - 12) // TALL)
    with PdfPages(file, metadata={"Title": "Cable labels for Bob the Duck", "Keywords": mark(some), "CreationDate": None, "Creator": None, "Producer": None}) as pdf:
        for start in range(0, len(some), rows):
            fig = Figure(figsize=(PAPER[0] * MM, PAPER[1] * MM), dpi=600)  # fine enough to measure small letters
            ax = fig.add_axes((0, 0, 1, 1), xlim=(0, PAPER[0]), ylim=(PAPER[1], 0))
            ax.axis("off")
            pen = FigureCanvasAgg(fig).get_renderer()  # only to measure the words
            ax.text(LEFT, 11, "Cable labels for Bob the Duck", size=13, weight="bold", va="center")
            ax.text(PAPER[0] - LEFT, 11, "J1 to J12 are on the power board. Right and left are his own.", size=6.8, va="center", ha="right")
            ax.text(LEFT, 17, "Print at actual size (100 %). Cut along the lines, fold the empty middle round the cable, glue the halves together or put clear tape over them.", size=6.8, va="center")
            ax.text(LEFT, 21.5, "Each row is one cable, with a label for each of its ends. The big line says where this end goes, the small one where the other end is.", size=6.8, va="center")
            for k, one in enumerate(some[start : start + rows]):
                y = TOP + k * TALL
                for side in (0, 1):
                    x = LEFT + side * (2 * HALF + ROUND + GAP)
                    ax.plot([x, x + 2 * HALF + ROUND, x + 2 * HALF + ROUND, x, x], [y, y, y + TALL, y + TALL, y], color="black", lw=0.4)
                    for edge in (x + HALF, x + HALF + ROUND):
                        ax.plot([edge, edge], [y, y + TALL], color="#999999", lw=0.3, ls=(0, (3, 3)))
                    for half in (x, x + HALF + ROUND):
                        ax.text(half + 1.2, y + TALL / 2, str(one.number), size=9, weight="bold", va="center")
                        for words, down, size, weight in ((one.ends[side], 0.36, 7.2, "bold"), (f"other end: {one.ends[1 - side]}", 0.75, 5.4, "normal")):
                            line = ax.text(half + 7.4, y + TALL * down, words, size=size, weight=weight, va="center")
                            wide = line.get_window_extent(pen).width / fig.dpi / MM
                            line.set_size(size * min(1, (HALF - 8.4) / wide))
            pdf.savefig(fig)


def main():
    some = labels()
    draw(some)
    for one in some:
        print(f"{one.number:3} {one.cable:38} {one.ends[0]:40} {one.ends[1]}")
    print(SHEET)


if __name__ == "__main__":
    main()
