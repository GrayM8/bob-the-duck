# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.4.1", "scipy==1.17.0", "matplotlib==3.10.8", "shapely==2.1.2"]
# ///
"""Where is the wide copper narrow, how much current really runs through there, and does it hold?

    <kicad>/bin/python build_board.py --shapes      # first: writes the finished board's copper into _out/copper.json
    uv run narrow_copper.py                         # the ten narrow places that carry the most for their width
    uv run narrow_copper.py --all                   # every one
    uv run narrow_copper.py --cut                   # also: what if one of the ten were missing, such as from a flaw in the making
    uv run narrow_copper.py --neck 1.5 --grid 0.25  # mm: call everything narrower a neck. A coarser grid is quicker

KiCad's own check only sees whether pads are joined at all, and a hair of copper is enough for that. This shrinks the
copper until it comes apart, and then sends the real currents through it: walking, charging, all servos stuck, and a short
in each servo cable. It ends with an error if a place gets too hot. The volts and the heat of the whole board: drops.py.
"""

import argparse
import sys
from dataclasses import dataclass

import numpy as np
import shapely
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu
from shapely.ops import nearest_points

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--neck", type=float, default=1.0, metavar="MM")
parser.add_argument("--grid", type=float, default=0.125, metavar="MM")
parser.add_argument("--all", action="store_true")
parser.add_argument("--cut", action="store_true")
args = parser.parse_args()
sys.argv[1:] = []  # heat.py takes its first word for the copper's thickness
import drops  # noqa: E402
import heat  # noqa: E402

heat.H = H = args.grid
SHEET = {name: thick / heat.RHO for name, thick in heat.COPPER.items() if name in "FB"}  # 1/ohm of a square
SPOKES = 0.8  # mm round a pad that its thin spokes may bridge. They keep it easy to solder
STUCK = {j: 2.48 for j in drops.SPLIT}  # A for each servo cable with all 14 stuck, 5 s at most. From simulate.py
SHORT, BLOWS = 5.0, 0.002  # A2s that a 4 A fuse lets through in a hard short, twice what melts it, and in how many seconds
CARRIES, STORES, HOTTER = 0.39, 3.45e-3, 0.0034  # copper: W per mm and degree, J per mm3 and degree, more ohms per degree
SAID = {"7 A": "of 7 A", "charging": "while charging", "stuck": "with all servos stuck"}
WARM, HOT = 20, 300  # degrees more than the copper around it: for good, and for a moment. At about 300 the glass fiber board chars


def cases(net: str) -> dict[str, dict]:
    """Amps into (+) and out of (-) a net, by pad."""
    found = {"7 A": drops.STEADY.get(net), "charging": drops.CHARGING.get(net)}
    if net in drops.STEADY:
        ends = {"VBAT": lambda j: (("J1", "1"), ("F1", "1")), "VF": lambda j: (("F1", "2"), ("U1", "in")), "VQ": lambda j: (("U1", "out"), ("Q1", "3")),
                "VS": lambda j: (("Q1", "2"), (f"F{j[1]}", "1")), "GND": lambda j: ((j, "1"), ("J1", "2"))}.get(net, lambda j: ((f"F{j[1]}", "2"), (j, "2")))  # fmt: skip
        found["stuck"] = {}
        for j in [net[2:]] if net.startswith("V_") else drops.SPLIT:
            for (part, pin), amps in zip(ends(j), (STUCK[j], -STUCK[j])):
                found["stuck"][part, pin] = found["stuck"].get((part, pin), 0) + amps
            found[f"short {j}"] = dict(zip(ends(j), (1.0, -1.0)))
    return {name: amps for name, amps in found.items() if amps}


class Net:
    """One net's copper as small squares, joined to their neighbors and through the holes."""

    def __init__(self, board: heat.Board, name: str, without: np.ndarray | None = None):
        self.board, self.name, self.mask = board, name, board.copper(name)
        if without is not None:
            self.mask &= ~without
        through = heat.barrel(board, name, 1 / heat.RHO)
        pairs = [*heat.links(self.mask, np.array([heat.COPPER[layer] / heat.RHO for layer in heat.LAYERS]), None), through]
        self.mask.ravel()[np.concatenate(through[:2]).astype(int)] = True  # a hole's wall also passes the layers in between
        joined = connected_components(heat.matrix(pairs, self.mask.size))[1].reshape(self.mask.shape)
        self.mask &= joined == np.bincount(joined[self.mask]).argmax()  # without squares that only touch the rest between the lines of the grid
        self.number = np.cumsum(self.mask.ravel()) - 1
        inside = [self.mask.ravel()[a.astype(int)] for a, _, _ in pairs]
        pairs = [(self.number[a[ok].astype(int)], self.number[b[ok].astype(int)], g[ok]) for (a, b, g), ok in zip(pairs, inside)]
        size = int(self.mask.sum())
        self.solved = splu(heat.matrix(pairs, size, np.full(size, 1e-9)).tocsc())

    def pad(self, part: str, pin: str) -> np.ndarray:
        return self.board.pad(part, heat.PINS.get(pin, (pin,))) & self.mask

    def volts(self, amps: dict) -> np.ndarray:
        source = np.zeros(self.mask.shape)
        for (part, pin), amp in amps.items():
            spots = self.pad(part, pin)
            if not spots.any():
                raise ValueError(f"{part}.{pin} is cut off")
            source[spots] += amp / spots.sum()
        out = np.full(self.mask.shape, np.nan)
        out[self.mask] = self.solved.solve(source[self.mask])
        return out

    def lost(self, amps: dict, volts: np.ndarray) -> float:
        """The most volts between two pads."""
        ends = [volts[self.pad(*key)].mean() for key in amps]
        return max(ends) - min(ends)


def side_by_side(volts: np.ndarray, layer: str):
    """The amps between each square and the next one, along x and along y."""
    v = volts[heat.LAYERS.index(layer)]
    return np.nan_to_num((v[:-1] - v[1:]) * SHEET[layer]), np.nan_to_num((v[:, :-1] - v[:, 1:]) * SHEET[layer])


def moment(volts: np.ndarray, layer: str) -> np.ndarray:
    """Degrees that a short adds in every square until the fuse has opened. volts: from 1 A.
    Meanwhile heat flows on through the copper, but not out of it."""
    along, up = side_by_side(volts, layer)
    there = ~np.isnan(volts[heat.LAYERS.index(layer)])
    lost = np.zeros(there.shape)  # W in each square, at the amps of the short
    for amps, halves in ((along, (np.s_[:-1], np.s_[1:])), (up, (np.s_[:, :-1], np.s_[:, 1:]))):
        for half in halves:
            lost[half] += amps**2 / SHEET[layer] / 2 * SHORT / BLOWS
    warms = lost / (H * H * heat.COPPER[layer] * STORES)  # degrees per second
    spreads = CARRIES / STORES / H**2  # per second
    steps = int(np.ceil(BLOWS * spreads * 5))
    ok_x, ok_y, hot = there[:-1] & there[1:], there[:, :-1] & there[:, 1:], np.zeros(there.shape)
    for _ in range(steps):
        x, y = (hot[:-1] - hot[1:]) * ok_x * spreads, (hot[:, :-1] - hot[:, 1:]) * ok_y * spreads
        change = warms * (1 + HOTTER * hot)
        change[:-1] -= x
        change[1:] += x
        change[:, :-1] -= y
        change[:, 1:] += y
        hot = hot + change * BLOWS / steps
    return hot


@dataclass
class Neck:
    net: str
    layer: str
    at: tuple[float, float]
    wide: float
    amps: dict[str, float]
    warm: float  # degrees more than the copper 1 mm away, for good
    hot: float  # and for a moment
    worst: str

    def __str__(self):
        said = ", ".join(f"{amps:.1f} A {SAID[name]}" for name, amps in self.amps.items() if amps >= 0.05)
        return f"{self.net:5} {self.layer}  {self.wide:.2f} mm at ({self.at[0]:.1f}, {self.at[1]:.1f}): {said or 'next to nothing'}. +{self.warm:.0f} C for good, +{self.hot:.0f} C for a moment, {self.worst}"


def pieces(shape) -> list:
    return [one for one in getattr(shape, "geoms", [shape]) if one.area > 0.01]


def narrow(board: heat.Board, net: str, layer: str) -> list[tuple]:
    """Every place where this net's copper is narrower than --neck between two wider parts of it: where, how wide, and its two sides."""
    data = board.data
    copper = [shapely.Polygon(f["ring"]).buffer(0) for f in data["fills"] if (f["net"], f["layer"]) == (net, layer)]
    copper += [shapely.LineString(w["ends"]).buffer(w["width"] / 2) for w in data["wires"] if (w["net"], w["layer"]) == (net, layer)]
    copper += [shapely.Polygon(p["ring"]).buffer(SPOKES) for p in data["pads"] if p["net"] == net and layer in p["layers"]]
    found = []
    for whole in pieces(shapely.union_all(copper)):
        core = whole.buffer(-args.neck / 2).buffer(args.neck / 2 + 0.01)
        for thin in pieces(whole.difference(core)):
            round_it = thin.buffer(1.5 * args.neck)
            groups = [one for one in pieces(shapely.clip_by_rect(whole, *round_it.bounds).intersection(round_it)) if one.intersects(thin)][:1]
            if not groups or len(pieces(groups[0].buffer(-args.neck / 2))) < 2:
                continue  # it leads nowhere
            for wide in np.arange(0.02, args.neck, 0.02):  # shrink it by this much, step by step, and look which piece falls apart
                after = []
                for group in groups:
                    inside = [one for one in pieces(group.buffer(-0.01)) if not one.buffer(-(args.neck - wide) / 2).is_empty]
                    for a, b in zip(inside, inside[1:]):
                        p, q = nearest_points(a, b)
                        if p.distance(q) < 2 * args.neck and thin.distance(p) < 0.2:
                            found.append((((p.x + q.x) / 2, (p.y + q.y) / 2), wide, (a, b)))
                    after += inside
                groups = after
    kept = []
    for one in sorted(found, key=lambda one: one[1]):  # the same place can turn up in two thin pieces
        if all(np.hypot(one[0][0] - other[0][0], one[0][1] - other[0][1]) > 0.4 for other in kept):
            kept.append(one)
    return kept


def through(board: heat.Board, volts: np.ndarray, layer: str, at: tuple, sides: tuple) -> float:
    """The amps from one side of a neck to the other."""
    near = np.hypot(board.x - at[0], board.y - at[1]) < 1.5 * args.neck
    here = np.zeros(near.shape, int)  # 1 and 2: the squares that belong to either side
    points = shapely.points(board.x[near], board.y[near])
    here[near] = np.where(shapely.distance(sides[0], points) < shapely.distance(sides[1], points), 1, 2)
    x, y = side_by_side(volts, layer)
    over = lambda a, b: ((a == 1) & (b == 2)).astype(int) - ((a == 2) & (b == 1))  # noqa: E731
    return abs((x * over(here[:-1], here[1:])).sum() + (y * over(here[:, :-1], here[:, 1:])).sum())


def warmer(volts: float) -> float:
    """The most that copper can get warmer than its two ends when this many volts are lost in between, whatever its shape and however long it lasts."""
    return volts**2 / (8 * CARRIES * heat.RHO)


def look(board: heat.Board, name: str) -> tuple[list[Neck], dict[str, float]]:
    """All narrow places of a net with their amps, and the volts lost from one end of it to the other in each case."""
    net, necks, loads = Net(board, name), [], cases(name)
    volts = {case: net.volts(amps) for case, amps in loads.items()}
    for layer in SHEET:
        shorts = {case: moment(v, layer) for case, v in volts.items() if case.startswith("short")}
        for at, wide, sides in narrow(board, name, layer):
            far = np.hypot(board.x - at[0], board.y - at[1])
            here = net.mask[heat.LAYERS.index(layer)] & (far < 1)
            if not here.any():
                continue  # a loose bit of copper
            long = {case: v for case, v in volts.items() if case not in shorts}
            warm = {case: warmer(np.ptp(v[heat.LAYERS.index(layer)][here])) for case, v in long.items()}
            hot = {case: degrees[far < max(wide, 0.3)].max() for case, degrees in shorts.items()} | {"stuck": warm.pop("stuck", 0)}
            worst = max(hot, key=hot.get)
            necks.append(Neck(name, layer, at, wide, {case: through(board, v, layer, at, sides) for case, v in long.items()}, max(warm.values()), hot[worst], worst))
    return necks, {case: net.lost(loads[case], v) for case, v in volts.items() if case not in ("stuck", *shorts)}


def main():
    board, necks = heat.Board(), []
    print("Lost in the copper from end to end:")
    for name in dict.fromkeys([*drops.STEADY, *drops.CHARGING]):
        some, lost = look(board, name)
        necks += some
        print(f"  {name:7} " + ", ".join(f"{1000 * v:.0f} mV {'at 7 A' if case == '7 A' else SAID[case]}" for case, v in lost.items()), flush=True)
    necks.sort(key=lambda neck: -max([amps / neck.wide for case, amps in neck.amps.items() if case != "stuck"]))
    wrong = any(neck.warm > WARM or neck.hot > HOT for neck in necks)
    print(f"\n{len(necks)} places narrower than {args.neck:g} mm" + ("" if args.all else ". The ten that carry the most for their width") + ". Degrees more than the copper around them:")
    for neck in necks if args.all else necks[:10]:
        print(f"  {neck}")
    for what, how in (("for good", "warm"), ("for a moment", "hot")):
        print(f"The hottest {what}: {max(necks, key=lambda neck: getattr(neck, how))}")
    if args.cut:
        print("\nIf one of them were missing:")
        for neck in necks[:10]:
            gone = np.zeros((4, *board.x.shape), bool)
            gone[heat.LAYERS.index(neck.layer)] = np.hypot(board.x - neck.at[0], board.y - neck.at[1]) < neck.wide / 2 + 1.5 * H
            load = cases(neck.net)
            load = load.get("7 A") or load["charging"]
            place = f"  {neck.net:5} {neck.layer}  ({neck.at[0]:.1f}, {neck.at[1]:.1f}): "
            try:
                net = Net(board, neck.net, gone)
                print(f"{place}{1000 * net.lost(load, net.volts(load)):.0f} mV lost from end to end", flush=True)
            except ValueError as problem:
                print(f"{place}{problem}", flush=True)
    sys.exit(f"A narrow place gets too hot: more than {WARM} C for good, or {HOT} C for a moment." if wrong else None)


if __name__ == "__main__":
    main()
