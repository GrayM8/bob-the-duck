# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.4.1", "scipy==1.17.0", "matplotlib==3.10.8", "shapely==2.1.2"]
# ///
"""Follows the strong currents through the board's real copper: volts lost, and how hot it gets.

    uv run heat.py          after make_board.py. Prints the numbers and draws _out/heat.png
    uv run heat.py 2        the same with copper twice as thick

The board is cut into 0.25 mm squares on all four layers. Copper: 1 ounce (35 um) outside, half of that inside, the
usual thickness of a cheap board, at 60 degrees C.
Still air inside the body carries 8 W per square meter and degree from each face on the careful side, 13 more likely.
"""

import json
import sys
from pathlib import Path

import numpy as np
import shapely
from matplotlib.path import Path as Path2D
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu

OUT = Path(__file__).parent / "_out"
H = 0.25  # mm
LAYERS = "FGPB"
OUNCES = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
COPPER = {name: 0.035 * OUNCES * share for name, share in zip(LAYERS, (1, 0.5, 0.5, 1))}  # mm
GAPS = [0.21, 1.07, 0.21]  # mm of glass fiber board between the layers
RHO = 1.72e-5 * 1.16  # ohm mm at 60 degrees C
AIR = 8e-6, 13e-6  # W per mm2 and degree, each face: careful, and more likely
PLATE = 0.020  # mm of copper in the holes
HOLDS = 15  # joules for one degree: about 7 g of board, 13 g of parts and plugs

# Amps into (+) and out of (-) each net, by pad. 10 A from the battery: 2 for the head, 8 for the servos
SPLIT = {"J3": 2.5, "J4": 1.2, "J5": 2.5, "J6": 1.2, "J7": 0.6}
FUSES = {"J3": "F4", "J4": "F5", "J5": "F6", "J6": "F7", "J7": "F8"}
STEADY = {
    "VBAT": {("J1", "1"): 10, ("F1", "1"): -10},
    "VF": {("F1", "2"): 10, ("Q1", "5"): -10},
    "VQ": {("Q1", "123"): 10, ("R2", "1"): -10},
    "VP": {("R2", "2"): 10, ("U1", "IN"): -8, ("U2", "IN"): -2},
    "VS": {("U1", "OUT"): 8, **{(FUSES[j], "1"): -a for j, a in SPLIT.items()}},
    **{f"V_{j}": {(FUSES[j], "2"): a, (j, "2"): -a} for j, a in SPLIT.items()},
    "VHEAD": {("U2", "OUT"): 2, ("J2", "12"): -2},
    "GND": {("J1", "2"): -10, ("J2", "34"): 2, **{(j, "1"): a for j, a in SPLIT.items()}},
}
CHARGING = {"CHG_IN": {("J8", "1"): 2.2, ("U3", "12"): -2.2}, "VP": {("U3", "1516"): 2.2, ("R2", "2"): -2.2}, "GND": {("J8", "4"): -2.2, ("J1", "2"): 2.2}}
PINS = {"IN": ("1", "2", "3", "16", "25"), "OUT": tuple(map(str, range(17, 25))), "123": ("1", "2", "3"), "12": ("1", "2"), "34": ("3", "4"), "1516": ("15", "16")}
# Watts in the parts themselves, hot. Fuse 7.5 milliohm plus its clips, Q1 2.5, R2 2, U1 3.8, the small fuses 25 milliohm
PARTS_STEADY = {"F1": 0.95, "Q1": 0.25, "R2": 0.20, "U1": 0.25, "U2": 0.03, "J3": 0.06, "J5": 0.06, "F4": 0.16, "F5": 0.04, "F6": 0.16, "F7": 0.04}
PARTS_CHARGING = {"U3": 1.1, "F1": 0.04, "R2": 0.01, "Q1": 0.01}


class Board:
    def __init__(self):
        self.data = json.loads((OUT / "copper.json").read_text())
        w, h = self.data["size"]
        self.nx, self.ny = round(w / H), round(h / H)
        self.x, self.y = np.meshgrid((np.arange(self.nx) + 0.5) * H, (np.arange(self.ny) + 0.5) * H, indexing="ij")

    def inside(self, shape):
        return shapely.contains_xy(shape, self.x, self.y)

    def copper(self, net):
        """Squares with this net's copper: layer, x, y."""
        found = {name: [] for name in LAYERS}
        filled = np.zeros((4, *self.x.shape), bool)
        for f in self.data["fills"]:
            if f["net"] == net or net is None:
                filled[LAYERS.index(f["layer"])] |= Path2D(f["ring"]).contains_points(np.c_[self.x.ravel(), self.y.ravel()]).reshape(self.x.shape)
        for t in self.data["wires"]:
            if t["net"] == net or net is None:
                found[t["layer"]].append(shapely.LineString(t["ends"]).buffer(max(t["width"] / 2, 0.19)))
        for p in self.data["pads"]:
            if p["net"] == net or net is None:
                for name in p["layers"]:
                    found[name].append(shapely.Polygon(p["ring"]))
        for k, name in enumerate(LAYERS):
            if found[name]:
                filled[k] |= self.inside(shapely.union_all(found[name]))
        return filled

    def pad(self, part, pins):
        """Squares of some pads on every layer they are on. A hole that carries the current counts as its rim."""
        out = np.zeros((4, self.nx, self.ny), bool)
        for p in self.data["pads"]:
            if p["part"] == part and p["pin"] in pins:
                spots = self.inside(shapely.Polygon(p["ring"]))
                for name in p["layers"]:
                    out[LAYERS.index(name)] |= spots
        return out

    def holes(self, net=None):
        for v in self.data["vias"]:
            if net in (None, v["net"]):
                yield v["at"], v["drill"]
        for p in self.data["pads"]:
            if p["drill"] and p["net"] and net in (None, p["net"]):
                yield p["at"], p["drill"]


def links(mask, across, up):
    """Pairs of touching squares with their conductance. mask: layer, x, y. across: per layer. up: between layers, or None"""
    n = np.arange(mask.size).reshape(mask.shape)
    out = []
    for axis in (1, 2):
        a, b = np.moveaxis(n, axis, 1)[:, :-1], np.moveaxis(n, axis, 1)[:, 1:]
        ok = np.moveaxis(mask, axis, 1)
        ok = ok[:, :-1] & ok[:, 1:]
        g = np.broadcast_to(np.asarray(across)[:, None, None], ok.shape) if np.ndim(across) == 1 else np.minimum(np.moveaxis(across, axis, 1)[:, :-1], np.moveaxis(across, axis, 1)[:, 1:])
        out.append((a[ok], b[ok], g[ok]))
    if up is not None:
        for k, g in enumerate(up):
            ok = mask[k] & mask[k + 1]
            out.append((n[k][ok], n[k + 1][ok], np.full(ok.sum(), g)))
    return out


def matrix(pairs, size, extra=None):
    i, j, g = (np.concatenate([p[k] for p in pairs]) for k in range(3))
    m = coo_matrix((np.concatenate([-g, -g, g, g]), (np.concatenate([i, j, i, j]), np.concatenate([j, i, i, j]))), shape=(size, size))
    if extra is not None:
        m = m + coo_matrix((extra, (np.arange(size), np.arange(size))), shape=(size, size))
    return csr_matrix(m)


def barrel(board, net, unit):
    """Holes as links between layers. unit: conductance of 1 mm2 copper over 1 mm."""
    n = np.arange(4 * board.nx * board.ny).reshape(4, board.nx, board.ny)
    a, b, g = [], [], []
    for (x, y), drill in board.holes(net):
        i, j = min(int(x / H), board.nx - 1), min(int(y / H), board.ny - 1)
        r = max(1, round(drill / 2 / H + 0.5))
        rim = [(i + di, j + dj) for di in range(-r, r + 1) for dj in range(-r, r + 1) if max(abs(di), abs(dj)) == r and 0 <= i + di < board.nx and 0 <= j + dj < board.ny] if drill > 0.4 else [(i, j)]
        for k, gap in enumerate(GAPS):
            for c in rim:
                a.append(n[(k, *c)]), b.append(n[(k + 1, *c)]), g.append(unit * np.pi * drill * PLATE / gap / len(rim))
    return np.array(a), np.array(b), np.array(g)


def flow(board, net, amps):
    """Volts everywhere on one net, and the watts lost in each square."""
    mask = board.copper(net)
    size = mask.size
    sheet = [COPPER[name] / RHO for name in LAYERS]
    pairs = links(mask, np.array(sheet), None)
    up = barrel(board, net, 1 / RHO)
    pairs.append(up)
    mask.ravel()[np.concatenate(up[:2])] = True  # a hole's wall also passes layers without this net's copper
    joined = connected_components(matrix(pairs, size))[1].reshape(mask.shape)
    main = np.bincount(joined[mask]).argmax()  # leaves out squares that only touch the rest between the lines of the grid
    mask &= joined == main
    source = np.zeros(size)
    for (part, pins), amp in amps.items():
        spots = board.pad(part, PINS.get(pins, (pins,))) & mask
        assert spots.any(), (net, part, pins)
        source[spots.ravel()] += amp / spots.sum()
    leak = np.where(mask.ravel(), 1e-9, 1.0)
    pairs = [tuple(v[mask.ravel()[a]] for v in (a, b, g)) for a, b, g in pairs]
    volts = splu(matrix(pairs, size, leak).tocsc()).solve(source)
    watts = np.zeros(size)
    for a, b, g in pairs:
        w = g * (volts[a] - volts[b]) ** 2 / 2
        np.add.at(watts, a, w), np.add.at(watts, b, w)
    ends = {key: float(volts[(board.pad(key[0], PINS.get(key[1], (key[1],))) & mask).ravel()].mean()) for key in amps}
    return volts, watts, ends, mask


def warmth(board, watts, parts, carried):
    """Degrees above the air for every square."""
    metal = board.copper(None)
    everywhere = np.ones_like(metal)
    glass = 0.6e-3 * 1.6 / 4  # W per degree across one square: the glass fiber between the copper
    across = np.stack([np.where(metal[k], 0.39 * COPPER[name], 0) + glass for k, name in enumerate(LAYERS)])
    pairs = links(everywhere, across, [0.3e-3 * H * H / gap for gap in GAPS])
    pairs.append(barrel(board, None, 0.39))
    heat = watts.copy()
    for part, w in parts.items():
        spots = np.zeros_like(metal)
        for p in board.data["pads"]:
            if p["part"] == part:
                spots |= board.pad(part, (p["pin"],))
        heat[spots.ravel()] += w / spots.sum()
    air = np.zeros_like(metal, float)
    air[0] += carried * H * H
    air[3] += carried * H * H
    return splu(matrix(pairs, metal.size, air.ravel()).tocsc()).solve(heat).reshape(metal.shape)


def report(board, name, currents, parts):
    total, drops = np.zeros(4 * board.nx * board.ny), {}
    for net, amps in currents.items():
        _, watts, ends, _ = flow(board, net, amps)
        total += watts
        start = max(ends.values())
        drops[net] = ", ".join(f"{part} {1000 * abs(v - start):.0f}" for (part, _), v in ends.items() if abs(v - start) > 1e-4), watts.sum(), watts.max() / H**2
    print(name)
    for net, (text, watts, densest) in drops.items():
        print(f"  {net:7} {watts:.2f} W, millivolts lost on the way to: {text}")
    warm, likely = (warmth(board, total, parts, carried) for carried in AIR)
    all_watts = total.sum() + sum(parts.values())
    print(f"  copper {total.sum():.2f} W + parts {sum(parts.values()):.2f} W: hottest spot {likely.max():.0f} to {warm.max():.0f} degrees above the air, but only {all_watts * 60 / HOLDS:.0f} after one minute")
    for part in parts:
        spots = board.pad(part, {p["pin"] for p in board.data["pads"] if p["part"] == part})
        print(f"    {part}: +{warm[spots].max():.0f}", end="")
    print()
    return total, warm


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    board = Board()
    lost, warm = report(board, "10 A without a break", STEADY, PARTS_STEADY)
    # 25 A for 0.1 s, before U1 cuts: too short for the heat to spread, so each square keeps what it makes
    grams = np.stack([np.full((board.nx, board.ny), H * H * COPPER[name] * 8.96e-3) for name in LAYERS]).ravel()
    jump = lost * 2.5**2 * 0.1 / (grams * 0.385)
    print(f"25 A for 0.1 s: the hottest square of copper gains {np.quantile(jump[jump > 0], 0.9999):.0f} degrees")
    for amps in (3, 5, 7):
        print(f"{amps} A without a break: the hottest spot is about {warm.max() * AIR[0] / AIR[1] * (amps / 10) ** 2:.0f} to {warm.max() * (amps / 10) ** 2:.0f} degrees above the air")
    _, charge = report(board, "Charging at 2.2 A, robot off", CHARGING, PARTS_CHARGING)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), layout="constrained")
    for axis, t, name in ((axes[0], warm, "10 A without a break"), (axes[1], charge, "Charging at 2.2 A")):
        shown = axis.imshow(t[0].T, extent=(0, board.nx * H, board.ny * H, 0), cmap="inferno")
        axis.set_title(f"{name}: degrees C above the air")
        fig.colorbar(shown, ax=axis)
    fig.savefig(OUT / "heat.png", dpi=110)


if __name__ == "__main__":
    main()
