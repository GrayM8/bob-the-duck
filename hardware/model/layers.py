"""A part as the printer lays it down, layer by layer. thin_walls.py, overhangs.py and printing.py look at it this way.

    from layers import Layers
    lying = Layers(solid, up=(0, 0, -1))      a manifold3d solid, and which way is up on the printer
    lying.cuts[12]                            what the 13th layer covers, as a manifold3d.CrossSection
    lying.on_robot(points)                    back to the robot's coordinates
"""

import sys
from pathlib import Path

import manifold3d
import numpy as np

HEIGHT = 0.2  # mm, one layer
NOZZLE = 0.4  # mm
ROUND = manifold3d.JoinType.Round
Flat = manifold3d.CrossSection


def turn_up(up) -> np.ndarray:
    """The turn that points `up` straight up. Straight directions stay as they are, only turned by quarters."""
    z = np.asarray(up, float)
    z = z / np.linalg.norm(z)
    x = np.eye(3)[np.argmin(np.abs(z))]
    x = x - (x @ z) * z
    x = x / np.linalg.norm(x)
    return np.array([x, np.cross(z, x), z])


def solid_of(points: np.ndarray, faces: np.ndarray) -> manifold3d.Manifold:
    solid = manifold3d.Manifold(manifold3d.Mesh(np.asarray(points, np.float32), np.asarray(faces, np.uint32)))
    assert solid.status() == manifold3d.Error.NoError, f"that isn't a closed shape: {solid.status()}"
    return solid


def load(name: str) -> tuple[manifold3d.Manifold, tuple | None]:
    """A printed part of the robot by its id, or a STEP file. With the way up that printing.py has for it, if it has one."""
    if Path(name).suffix.lower() in (".step", ".stp"):
        from build123d import import_step

        from shapes import mesh_of

        mesh = mesh_of(Path(name).stem, import_step(name))
        return solid_of(mesh.corners, mesh.sides), None
    import check
    import shapes
    from printing import way_up
    from robot import robot

    item = next((i for i in robot().items if i.id == name and i.part.kind == "printed"), None)
    if item is None:
        sys.exit(f"{name}? That is neither a STEP file nor a printed part of the robot")
    return check.Solid(item.id, shapes.build(item.part).bodies, item).whole, way_up(item)


class Layers:
    def __init__(self, solid: manifold3d.Manifold, up):
        self.turn = turn_up(up)
        turned = solid.transform(np.c_[self.turn, np.zeros(3)])
        low = np.array(turned.bounding_box()[:3])
        self.shift = -low
        self.solid = turned.translate(tuple(self.shift))
        self.size = np.array(self.solid.bounding_box()[3:])
        self.cuts = [self.solid.slice((i + 0.5) * HEIGHT) for i in range(max(1, round(self.size[2] / HEIGHT)))]

    def on_robot(self, points) -> np.ndarray:
        return (np.asarray(points, float) - self.shift) @ self.turn

    def below(self, i: int) -> Flat:
        return self.cuts[i - 1] if i else Flat()


def opened(flat: Flat, wide: float) -> Flat:
    """What is left of a layer when a round pen of this width draws it and can't go over its edge."""
    return flat.offset(-wide / 2, ROUND, 2, 24).offset(wide / 2, ROUND, 2, 24)


def outline(flat: Flat) -> float:
    """How long its edge is, mm."""
    return float(sum(np.linalg.norm(ring - np.roll(ring, 1, 0), axis=1).sum() for ring in flat.to_polygons()))


def middle(flat: Flat) -> np.ndarray:
    """The corner of its edge that lies nearest to its middle, so that it is a point of the piece also when that is bent."""
    x0, y0, x1, y1 = flat.bounds()
    corners = np.vstack(flat.to_polygons())
    return corners[np.linalg.norm(corners - [(x0 + x1) / 2, (y0 + y1) / 2], axis=1).argmin()]


def groups(pieces: list[tuple[int, Flat]], near: float = 0.6) -> list[list[int]]:
    """Which of the pieces (layer, shape) hang together over the layers: those that touch or nearly touch, at most two layers apart."""
    parent = list(range(len(pieces)))

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    order = sorted(range(len(pieces)), key=lambda k: pieces[k][0])
    boxes = np.array([pieces[k][1].bounds() for k in range(len(pieces))]).reshape(-1, 4)
    for n, a in enumerate(order):
        for b in order[n + 1 :]:
            if pieces[b][0] - pieces[a][0] > 2:
                break
            if (boxes[a][:2] - near < boxes[b][2:]).all() and (boxes[b][:2] - near < boxes[a][2:]).all() and root(a) != root(b):
                if (pieces[a][1].offset(near, ROUND, 2, 12) ^ pieces[b][1]).area() > 0:
                    parent[root(a)] = root(b)
    found: dict[int, list[int]] = {}
    for k in range(len(pieces)):
        found.setdefault(root(k), []).append(k)
    return list(found.values())
