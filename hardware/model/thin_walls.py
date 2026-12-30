"""Finds walls and edges of a printed part that are thinner than the printer can draw, and skins of one or two layers.

    uv run thin_walls.py neck_right_plate                 a printed part of the robot, by its id
    uv run thin_walls.py mine.step --up 0,0,1             or a STEP file, and which way is up on the printer
    uv run thin_walls.py mine.step --under 0.9            everything under two lines, not only under one (0.4 mm)

It cuts the part into layers of 0.2 mm, as a slicer does, and looks for what a round pen of that width can't draw without
going over the edge. So it also finds a wall that thins out to nothing, like a knife. The tip of an ordinary corner doesn't
count: only an edge sharper than about 25 degrees does.
"""

import argparse
from dataclasses import dataclass

import numpy as np

from layers import HEIGHT, NOZZLE, Layers, groups, load, middle, opened, outline

LEAST = 0.6  # mm2: a thin spot smaller than this is only a little less plastic on some edge


@dataclass
class Thin:
    wide: float  # mm, on average
    long: float  # mm, the longest in one layer
    area: float  # mm2 of wall
    at: np.ndarray  # its middle, in robot coordinates
    above_bed: tuple[float, float]  # mm, from and to
    kind: str  # "wall": joins two thicker places, so a hole stays there. "edge": thins out like a knife. "loose": nothing thicker beside it. "skin": flat and low

    def __str__(self):
        low, high = self.above_bed
        return f"{self.kind} {self.wide:.2f} mm thin, {self.long:.1f} mm long, {self.area:.1f} mm2, at {self.at.round(1).tolist()}, {low:.1f} to {high:.1f} mm above the bed"


def thin_walls(lying: Layers, under: float = NOZZLE, least: float = LEAST) -> list[Thin]:
    """The largest first."""
    pieces, sizes, kinds = [], [], []
    for i, cut in enumerate(lying.cuts):
        thick = opened(cut, under)
        for piece in (cut - thick.offset(0.01)).decompose():
            around = outline(piece)
            if around / 2 > 2.5 * under:  # longer than the tip of an ordinary corner
                pieces.append((i, piece))
                sizes.append((2 * piece.area() / around, around / 2))
                kinds.append(("loose", "edge", "wall")[min(2, len([one for one in (piece.offset(0.05) ^ thick).decompose() if one.area() > 1e-4]))])
    found = []
    for group in groups(pieces):
        mine = [kinds[k] for k in group]
        found.append(spot(lying, [pieces[k] for k in group], [sizes[k] for k in group], max(("wall", "loose", "edge"), key=mine.count)))
    tall = lambda one: one.above_bed[1] - one.above_bed[0] > 1.4 * under  # a lower one is the last bit of a ridge, and only that is lost
    return sorted((one for one in found if one.area >= least and tall(one)), key=lambda one: -one.area)


def spot(lying: Layers, pieces, sizes, kind: str) -> Thin:
    long = np.array([size[1] for size in sizes])
    wide = np.array([size[0] for size in sizes])
    at = np.array([[*middle(piece), (i + 0.5) * HEIGHT] for i, piece in pieces])
    layers = [i for i, _ in pieces]
    k = int(long.argmax())
    return Thin(float((wide * long).sum() / long.sum()), float(long[k]), float(long.sum() * HEIGHT), lying.on_robot(at[k]), (min(layers) * HEIGHT, (max(layers) + 1) * HEIGHT), kind)


def thin_skins(lying: Layers, least: float = 3.0) -> list[Thin]:
    """Flat places only one or two layers thick with nothing above or below them."""
    found, cuts = [], lying.cuts
    for i, cut in enumerate(cuts):
        for thick in (1, 2):
            if i + thick > len(cuts):
                continue
            region = cut - lying.below(i)  # what begins in this layer
            for k in range(1, thick):
                region = region ^ cuts[i + k]
            if i + thick < len(cuts):
                region = region - cuts[i + thick]
            for piece in opened(region, 1.0).decompose() if not region.is_empty() else []:
                if piece.area() >= least:
                    at = lying.on_robot([*middle(piece), (i + thick / 2) * HEIGHT])
                    found.append(Thin(thick * HEIGHT, outline(piece) / 2, piece.area(), at, (i * HEIGHT, (i + thick) * HEIGHT), "skin"))
    return sorted(found, key=lambda one: -one.area)


def main():
    parser = argparse.ArgumentParser(description="Finds walls and edges that are too thin to print.")
    parser.add_argument("parts", nargs="+", help="ids of printed parts, or STEP files")
    parser.add_argument("--up", type=lambda text: tuple(float(x) for x in text.split(",")), help="which way is up on the printer, in robot coordinates")
    parser.add_argument("--under", type=float, default=NOZZLE, help=f"mm, {NOZZLE} if not given")
    a = parser.parse_args()
    for name in a.parts:
        solid, up = load(name)
        lying = Layers(solid, a.up or up or (0, 0, 1))
        found = thin_walls(lying, a.under) + thin_skins(lying)
        print(f"{name}: " + (f"{len(found)} thin places" if found else f"nothing under {a.under} mm"))
        for one in found:
            print(f"  {one}")


if __name__ == "__main__":
    main()
