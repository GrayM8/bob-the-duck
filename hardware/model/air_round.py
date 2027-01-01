"""How much air there is round one spot of a part, to everything else, over all poses: other parts, plugs and wires.

    uv run air_round.py left_hip_bracket -- -48 50 2                                   20 mm round that spot, in robot coordinates at rest
    uv run air_round.py left_hip_bracket --shape thicker.stl --size 30 -- -48 50 2     the same round a new shape of the part

Look here before you make a part thicker. It lists what comes closest to the part there, and draws slices into _out/air/ where
the colors say how far the next thing ever is, so you see where there is room left. check.py only names what is closer than
1 mm, and no wires. This looks at points all over the part's surface, 0.35 mm apart, so closest.py and wire_check.py have the last word.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
from vtkmodules.vtkCommonCore import vtkDoubleArray
from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance

import check
import joints
import shapes
import wire_check
from core import Item
from robot import robot

OUT = Path(__file__).parent / "_out" / "air"
REACH = 6.0  # mm: farther away doesn't matter
DENSE = 0.12  # square mm of surface for each point
STEP = 0.5  # mm from one looked-at point of a slice to the next
COLORS = {0: "#444444", 0.5: "#dd3333", 1: "#ff9900", 2: "#ffdd55", 3: "#99dd66", REACH: "#eeeeff"}  # up to so many mm


def surface(pieces: list) -> np.ndarray:
    """Points all over closed shapes, and their corners, because those mostly come closest."""
    whole = trimesh.util.concatenate([trimesh.Trimesh(corners, sides, process=False) for corners, sides in pieces])
    points, _ = trimesh.sample.sample_surface(whole, int(np.clip(whole.area / DENSE, 2000, 400_000)), seed=1)
    return np.vstack([points, whole.vertices])


class Body:
    """A closed shape that tells how far a point is from it. Inside, that's below 0."""

    def __init__(self, corners: np.ndarray, sides: np.ndarray):
        import pyvista

        self.low, self.high = corners.min(0), corners.max(0)
        self.far = vtkImplicitPolyDataDistance()
        self.far.SetInput(pyvista.PolyData.from_regular_faces(corners, sides))

    def __call__(self, points: np.ndarray) -> np.ndarray:
        found = vtkDoubleArray()
        self.far.FunctionValue(numpy_to_vtk(np.ascontiguousarray(points)), found)
        return vtk_to_numpy(found)


class Air:
    """What comes near some spots that move with one body, and how near."""

    def __init__(self, item: Item, spots: np.ndarray, only=None):
        """only: ids of parts and wires, if not all count."""
        self.item, self.spots = item, spots
        self.gap, self.who, self.names = np.full(len(spots), REACH), np.full(len(spots), -1), []
        plan = robot()
        for other in plan.items:
            if other.id != item.id and other.part.kind != "wire" and (only is None or other.id in only):
                self._part(other)
        self._wires(plan, [wire for wire in plan.wires if only is None or wire.id in only])

    def _count(self, name: str, which: np.ndarray, far: np.ndarray):
        """One thing in one place is so far from these spots."""
        closer = far < self.gap[which]
        if closer.any():
            if name not in self.names:
                self.names.append(name)
            self.gap[which[closer]], self.who[which[closer]] = far[closer], self.names.index(name)

    def _part(self, other: Item):
        joined = check.chain(self.item.on, other.on)
        if len(joined) > 2:
            return
        rooms = [(f"{other.id}, {room.name}", room) for room in check.kept(other) if "plug" in room.name]
        bodies = [(name, Body(*piece)) for name, mesh in [*((other.id, body) for body in shapes.build(other.part).bodies), *rooms] for piece in check.Solid(name, [mesh], other).pieces]
        for pose in check.poses(joined) if joined else [{}]:
            placed = joints.pose(pose, (self.item.on, other.on)) if joined else None
            turn, shift = check.between(placed[self.item.on], placed[other.on]) if joined else check.STILL
            seen = (self.spots - shift) @ turn  # the spots as the other part sees them
            for name, body in bodies:
                beside = np.linalg.norm(np.maximum(0, np.maximum(body.low - seen, seen - body.high)), axis=1)
                if (which := np.flatnonzero(beside < self.gap)).size:
                    self._count(name, which, body(seen[which]))

    def _wires(self, plan, wires: list):
        items, low, high = {item.id: item for item in plan.items}, self.spots.min(0) - REACH, self.spots.max(0) + REACH
        for pose in wire_check.poses(128) if wires else ():
            turn, shift = joints.pose(pose)[self.item.on]
            for wire, points, thick, _ in wire_check._laid(wires, items, pose):
                points = (points - shift) @ turn
                points = points[((points > low) & (points < high)).all(1)]
                if len(points) and self.item.id not in (wire.start.partition(".")[0], wire.end.partition(".")[0]):
                    self._count(wire.id, np.arange(len(self.spots)), cKDTree(points).query(self.spots)[0] - thick / 2)

    def closest(self) -> list[tuple[str, float, np.ndarray]]:
        """Each thing that comes near, with its smallest gap and the spot, the closest first."""
        found = []
        for k, name in enumerate(self.names):
            if (mine := np.flatnonzero(self.who == k)).size:
                spot = mine[self.gap[mine].argmin()]
                found.append((name, float(self.gap[spot]), self.spots[spot]))
        return sorted(found, key=lambda row: row[1])


def picture(item: Item, pieces: list, middle: np.ndarray, size: float, file: Path):
    """Nine slices, three along each axis."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    half, whole = size / 2, trimesh.util.concatenate([trimesh.Trimesh(*piece, process=False) for piece in pieces])
    line = np.arange(-half, half + STEP / 2, STEP)
    u, v = (grid.ravel() for grid in np.meshgrid(line, line))
    slices, spots = [(axis, offset) for axis in range(3) for offset in (-half / 2, 0, half / 2)], []
    for axis, offset in slices:
        flat = np.full((len(u), 3), offset)
        flat[:, [k for k in range(3) if k != axis]] = np.column_stack([u, v])
        spots.append(flat + middle)
    air = Air(item, np.vstack(spots)).gap.reshape(9, len(line), len(line))
    figure, axes = plt.subplots(3, 3, figsize=(17, 17))
    for (axis, offset), gap, drawn in zip(slices, air, axes.flat):
        a, b = (k for k in range(3) if k != axis)
        drawn.contourf(line + middle[a], line + middle[b], gap, levels=[-99, *COLORS], colors=list(COLORS.values()), extend="max")
        normal, at = np.eye(3)[axis], middle + offset * np.eye(3)[axis]
        for start, end in trimesh.intersections.mesh_plane(whole, normal, at + 1e-4):
            drawn.plot([start[a], end[a]], [start[b], end[b]], "k", lw=1.5)
        drawn.set(title=f"{'xyz'[axis]} = {at[axis]:.0f}", xlabel="xyz"[a], ylabel="xyz"[b], aspect="equal", xlim=line[[0, -1]] + middle[a], ylim=line[[0, -1]] + middle[b])
    figure.suptitle(f"{item.id}: mm of air to the next thing in any pose. Dark: taken, red: below 0.5, orange: below 1, yellow: below 2, green: below 3")
    figure.tight_layout(rect=(0, 0, 1, 0.97))
    file.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(file, dpi=70)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description="How much air there is round one spot of a part, over all poses.")
    parser.add_argument("part", help="its id in robot.py")
    parser.add_argument("at", nargs=3, type=float, help="the spot: x y z in mm, robot coordinates at rest")
    parser.add_argument("--size", type=float, default=20, help="mm, the edge of the box round it")
    parser.add_argument("--shape", type=Path, help="stl or obj of another shape of the part, in robot coordinates")
    a = parser.parse_args()
    items, middle = {item.id: item for item in robot().items}, np.array(a.at)
    if a.part not in items:
        sys.exit(f"{a.part}? Give an id from robot.py")
    item = items[a.part]
    if a.shape:
        shape = trimesh.load(a.shape, force="mesh")
        pieces = [(np.array(shape.vertices), np.array(shape.faces))]
    else:
        pieces = check.Solid(item.id, shapes.build(item.part).bodies, item).pieces
    points = surface(pieces)
    points = points[(abs(points - middle) < a.size / 2).all(1)]
    if not len(points):
        sys.exit(f"{a.part} has no surface within {a.size / 2:g} mm of there")
    for name, gap, spot in Air(item, points).closest():
        print(f"{gap:5.1f} mm  {name}, at {spot.round(1).tolist()}")
    file = OUT / f"{a.part}.png"
    picture(item, pieces, middle, a.size, file)
    print(f"slices: {file}")


if __name__ == "__main__":
    main()
