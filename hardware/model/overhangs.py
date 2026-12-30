"""Finds what hangs in the air while a part is printed: what needs support, what is a bridge, and what starts on nothing.

    uv run overhangs.py head_hood                        a printed part of the robot, by its id
    uv run overhangs.py mine.step --up 0,0,-1            or a STEP file, and which way is up on the printer
    uv run overhangs.py mine.step --ways                 tries every flat side of it, the best way up first

It looks at each layer of 0.2 mm and at the one below. A slope up to about 60 degrees from upright prints by itself, and so
does a bridge up to 20 mm that ends on plastic at both sides. The rest needs support.
"""

import argparse
from dataclasses import dataclass, field

import numpy as np

from layers import HEIGHT, ROUND, Flat, Layers, groups, load, middle, outline

STEEP = HEIGHT * np.tan(np.radians(50))  # mm a layer may stand out over the one below without a second look
LIP = 1.0  # mm that may stand out freely
BRIDGE = 20.0  # mm, as in FRAME.md: under 5 they come out clean, up to 20 they pass
LEAST = 3.0  # mm2 that hang, before it is worth a word
SMALL = 25.0  # mm2. Less than that sags a little, but needs no support. What starts on nothing needs it from 5 mm2 on
WAYS = np.array([(np.cos(a), np.sin(a)) for a in np.arange(12) * np.pi / 12])


@dataclass
class Hang:
    kind: str  # "hangs", "slope" or "starts in the air"
    area: float  # mm2
    at: np.ndarray  # in robot coordinates
    above_bed: float  # mm
    far: float  # mm from the plastic that could hold it

    @property
    def needs_support(self) -> bool:
        if self.kind == "starts in the air":
            return self.area >= 5
        return self.area >= (0.75 * SMALL if 5 < self.far < 99 else SMALL)

    def __str__(self):
        far = f", {self.far:.1f} mm out" if 0 < self.far < 99 else ""
        return f"{self.kind}: {self.area:.0f} mm2{far}, at {self.at.round(1).tolist()}, {self.above_bed:.1f} mm above the bed"


@dataclass
class Overhangs:
    hangs: list[Hang] = field(default_factory=list)  # the largest first
    bridge: float = 0.0  # the longest one, mm
    bridge_at: np.ndarray | None = None
    on_bed: float = 0.0  # mm2 of the first layer
    support: float = 0.0  # cm3 that the supports fill, before they are made hollow

    @property
    def area(self) -> float:
        """mm2 that need support."""
        return sum(hang.area for hang in self.hangs if hang.needs_support)


def inside(points: np.ndarray, rings: list[np.ndarray]) -> np.ndarray:
    """Which points lie in a shape of outer rings and holes."""
    found = np.zeros(len(points), bool)
    for ring in rings:
        a, b = ring, np.roll(ring, -1, 0)
        y = points[:, 1:2]
        crosses = (a[:, 1] > y) != (b[:, 1] > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            x = a[:, 0] + (y - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
        found ^= ((points[:, :1] < x) & crosses).sum(1) % 2 == 1
    return found


def spread(piece: Flat, most: int = 60) -> np.ndarray:
    """Points spread over a piece of a layer."""
    x0, y0, x1, y1 = piece.bounds()
    step = max(0.15, (piece.area() / most) ** 0.5)
    rings = piece.to_polygons()
    for _ in range(4):
        x, y = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
        points = np.c_[x.ravel(), y.ravel()]
        points = points[inside(points, rings)]
        if len(points) >= 6:
            break
        step /= 2
    return points


def held(piece: Flat, layer: Flat) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For points of a piece that has nothing below: how far it is to plastic that is held, and the shortest bridge over the point."""
    points = spread(piece)
    if not len(points):
        return points, np.zeros(0), np.zeros(0)
    rings, whole = piece.to_polygons(), layer.to_polygons()
    a = np.vstack(rings)
    b = np.vstack([np.roll(ring, -1, 0) for ring in rings])
    ends = []
    for way in np.r_[WAYS, -WAYS]:
        edge = b - a
        cross = way[0] * edge[:, 1] - way[1] * edge[:, 0]
        off = a[None] - points[:, None]
        with np.errstate(divide="ignore", invalid="ignore"):
            far = (off[..., 0] * edge[:, 1] - off[..., 1] * edge[:, 0]) / cross
            along = (off[..., 0] * way[1] - off[..., 1] * way[0]) / cross
        far = np.where((far > 1e-9) & (along >= 0) & (along <= 1), far, np.inf).min(1)
        there = points + way * np.where(np.isfinite(far), far + 0.05, 0)[:, None]
        ends.append(np.where(np.isfinite(far) & inside(there, whole), far, np.inf))
    ends = np.array(ends)
    return points, ends.min(0), (ends[: len(WAYS)] + ends[len(WAYS) :]).min(0)


def overhangs(lying: Layers) -> Overhangs:
    found, bad, lips = Overhangs(on_bed=lying.cuts[0].area()), [], []
    loose: dict[int, Flat] = {}
    hanging: dict[int, Flat] = {}
    for i in range(1, len(lying.cuts)):
        cut, below = lying.cuts[i], lying.cuts[i - 1]
        new = cut - below.offset(STEEP, ROUND, 2, 24)
        if new.area() < 0.1:
            continue
        for whole in cut.decompose():
            if whole.area() >= 0.2 and (whole ^ below).area() < 1e-3:
                bad.append((i, whole, "starts in the air", whole.area(), 0.0, middle(whole)))
                loose[i] = loose.get(i, Flat()) + whole
        for piece in new.decompose():
            if piece.area() < 0.3 or (i in loose and (piece ^ loose[i]).area() > 0.5 * piece.area()):
                continue
            points, near, span = held(piece, cut)
            wide = 2 * piece.area() / outline(piece)
            if not len(points):
                continue
            free = (near > LIP) & (span > BRIDGE)
            crossed = (near > LIP) & ~free
            if crossed.any() and span[crossed].max() > found.bridge:
                k = np.flatnonzero(crossed)[span[crossed].argmax()]
                found.bridge, found.bridge_at = float(span[k]), lying.on_robot([*points[k], i * HEIGHT])
            if free.mean() * piece.area() > 0.5 and wide > 0.2:
                k = np.where(free, np.where(np.isfinite(near), near, 99), 0).argmax()
                bad.append((i, piece, "hangs", free.mean() * piece.area(), float(min(near[k], 99)), points[k]))
            elif not crossed.any() and wide > 0.12 and np.median(span) > 5:  # flatter than 62 degrees
                lips.append((i, piece, "slope", piece.area() * (1 + STEEP / wide), wide + STEEP, middle(piece)))
    for rows, joined in ((bad, 1.0), (lips, 0.6)):
        for group in groups([(row[0], row[1]) for row in rows], joined):
            rows_in = [rows[k] for k in group]
            area = float(sum(row[3] for row in rows_in))
            largest = max(rows_in, key=lambda row: row[3])
            if rows is lips:
                widest: dict[int, float] = {}
                for row in rows_in:
                    widest[row[0]] = max(widest.get(row[0], 0), row[4])
                run = sum(widest.values())
                if run < 2.5 or area < 15:
                    continue
                far = run
            else:
                far = max(row[4] for row in rows_in)
            if area >= (0.2 if any(row[2] == "starts in the air" for row in rows_in) else LEAST):
                kind = "starts in the air" if any(row[2] == "starts in the air" for row in rows_in) else largest[2]
                hang = Hang(kind, area, lying.on_robot([*largest[5], largest[0] * HEIGHT]), largest[0] * HEIGHT, far)
                found.hangs.append(hang)
                for row in rows_in if hang.needs_support else ():
                    hanging[row[0]] = hanging.get(row[0], Flat()) + row[1]
    found.hangs.sort(key=lambda hang: -hang.area)
    if hanging:
        stands = Flat()
        for i in range(max(hanging), -1, -1):
            stands = stands - lying.cuts[i]
            found.support += stands.area() * HEIGHT / 1000
            if i in hanging:
                stands = stands + hanging[i]
    return found


def flat_sides(solid, most: int = 12) -> list[np.ndarray]:
    """The ways up that put a flat side of the part, or of what is wrapped round it, on the bed."""
    hull = solid.hull().to_mesh()
    points, faces = hull.vert_properties[:, :3], hull.tri_verts
    normal = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    size = np.linalg.norm(normal, axis=1) / 2
    ways, areas = [], []
    for k in np.argsort(-size):
        way = -normal[k] / (2 * size[k] + 1e-12)
        same = [n for n, other in enumerate(ways) if way @ other > 0.9995]
        if same:
            areas[same[0]] += size[k]
        else:
            ways.append(way)
            areas.append(size[k])
    return [ways[k] for k in np.argsort(-np.array(areas))[:most]]


def main():
    parser = argparse.ArgumentParser(description="Finds what hangs in the air while a part is printed.")
    parser.add_argument("parts", nargs="+", help="ids of printed parts, or STEP files")
    parser.add_argument("--up", type=lambda text: tuple(float(x) for x in text.split(",")), help="which way is up on the printer, in robot coordinates")
    parser.add_argument("--ways", action="store_true", help="try every flat side")
    a = parser.parse_args()
    for name in a.parts:
        solid, up = load(name)
        ways = flat_sides(solid) if a.ways else [a.up or up or (0, 0, 1)]
        rows = []
        for way in ways:
            lying = Layers(solid, way)
            rows.append((overhangs(lying), way, lying.size))
        for found, way, size in sorted(rows, key=lambda row: row[0].area + row[0].support * 100):
            words = f"{found.area:.0f} mm2 need support ({found.support:.1f} cm3)" if found.area else "needs no support"
            print(f"{name}, up {np.round(way, 2).tolist()}: {words}, longest bridge {found.bridge:.0f} mm, stands on {found.on_bed:.0f} mm2, {size[2]:.0f} mm tall", flush=True)
            for hang in found.hangs[:3] if a.ways else found.hangs:
                print(f"  {hang}")


if __name__ == "__main__":
    main()
