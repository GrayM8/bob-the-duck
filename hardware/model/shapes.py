"""Turns parts into triangles, and keeps them in _out/cache so only the first run is slow.

A part's cache is thrown away when the file that defines it changes, or a file it builds on: any
hardware/model file it imports, and whatever its module lists in SOURCES.
"""

import hashlib
import pickle
import sys
from dataclasses import dataclass, field
from functools import lru_cache, partial
from pathlib import Path
from types import ModuleType

import numpy as np

from core import Item, Part, turned

HERE = Path(__file__).parent
OUT = HERE / "_out"
CACHE = OUT / "cache"
ACCURACY = 0.05  # mm between the triangles and the true shape
ANGLE = 0.3  # radians a round face may turn from one triangle to the next
CREASE = np.cos(np.radians(30))  # edges sharper than this stay sharp


@dataclass
class Mesh:
    """Triangles to look at (points, normals, faces) and the same shape sewn shut (corners, sides)."""

    name: str
    color: str
    finish: str
    points: np.ndarray
    normals: np.ndarray
    faces: np.ndarray
    corners: np.ndarray
    sides: np.ndarray
    closed: bool
    volume: float  # cubic mm


@dataclass
class Built:
    """A part's shapes, in its own frame."""

    bodies: list[Mesh]
    rooms: list[Mesh] = field(default_factory=list)

    @property
    def corners(self) -> np.ndarray:
        return np.vstack([body.corners for body in self.bodies])


# ---------------------------------------------------------------- triangles


def sew(points: np.ndarray, faces: np.ndarray, near: float = 1e-3):
    """Joins points that lie on each other and drops triangles that vanish."""
    # Our sizes are round numbers, so without the 0.1373 some points lie just between two steps, and the last digit,
    # which isn't the same on every computer, would pull points apart that belong together.
    _, first, same = np.unique(np.round(points / near + 0.1373), axis=0, return_index=True, return_inverse=True)
    faces = same.reshape(-1)[faces]
    flat = (faces[:, 0] == faces[:, 1]) | (faces[:, 1] == faces[:, 2]) | (faces[:, 0] == faces[:, 2])
    return points[first], faces[~flat]


def is_closed(faces: np.ndarray) -> bool:
    """Every edge is used once in each direction, so the shape has no holes."""
    edges = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    there = np.sort(edges[:, 0] * (faces.max() + 1) + edges[:, 1])
    back = np.sort(edges[:, 1] * (faces.max() + 1) + edges[:, 0])
    return bool((there == back).all())


def volume(points: np.ndarray, faces: np.ndarray) -> float:
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def smooth(points: np.ndarray, faces: np.ndarray):
    """Normals for bare triangles: round where neighbors nearly line up, sharp at real edges."""
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    area = np.cross(b - a, c - a)
    size = np.linalg.norm(area, axis=1)
    flat = area / np.maximum(size, 1e-12)[:, None]

    # Every corner of a triangle meets every other triangle that shares its point.
    corner = faces.reshape(-1)
    owner = np.repeat(np.arange(len(faces)), 3)
    order = np.argsort(corner, kind="stable")
    count = np.bincount(corner, minlength=len(points))
    start = np.concatenate([[0], np.cumsum(count)[:-1]])
    many = count[corner]
    mine = np.repeat(np.arange(len(corner)), many)
    step = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)
    other = owner[order[np.repeat(start[corner], many) + step]]
    near = np.einsum("ij,ij->i", flat[owner[mine]], flat[other]) > CREASE
    total = np.zeros((len(corner), 3))
    np.add.at(total, mine[near], area[other[near]])
    normals = total / np.maximum(np.linalg.norm(total, axis=1), 1e-12)[:, None]

    key = np.column_stack([corner, np.round(normals * 200)])
    _, first, same = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return points[corner[first]], normals[first], same.reshape(-1, 3)


def from_cad(shape):
    """Triangles of a build123d shape, with the true surface's normals so round parts look round."""
    from nanocct.BRep import BRep_Tool
    from nanocct.BRepMesh import BRepMesh_IncrementalMesh
    from nanocct.BRepTools import BRepTools
    from nanocct.StdPrs import StdPrs_ToolTriangulatedShape
    from nanocct.TopAbs import TopAbs_Orientation
    from nanocct.TopLoc import TopLoc_Location

    BRepTools.Clean_s(shape.wrapped)
    BRepMesh_IncrementalMesh(shape.wrapped, ACCURACY, False, ANGLE, False)
    points, normals, faces, count = [], [], [], 0
    for face in shape.faces():
        where = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face.wrapped, where)
        if mesh is None:
            continue
        StdPrs_ToolTriangulatedShape.ComputeNormals_s(face.wrapped, mesh)
        p, n = np.array(mesh.InternalNodes(), float), np.array(mesh.InternalNormals(), float)
        f = np.array(mesh.InternalTriangles(), int) - 1
        move = where.Transformation()
        turn = np.array([[move.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)])
        p = p @ turn.T + [move.Value(r, 4) for r in (1, 2, 3)]
        n = n @ turn.T
        if face.wrapped.Orientation() == TopAbs_Orientation.TopAbs_REVERSED:
            f, n = f[:, [0, 2, 1]], -n
        points.append(p)
        normals.append(n)
        faces.append(f + count)
        count += len(p)
    return np.vstack(points), np.vstack(normals), np.vstack(faces)


def mesh_of(name: str, solid, color: str = "", finish: str = "plastic") -> Mesh:
    if isinstance(solid, tuple):
        corners, sides = sew(np.asarray(solid[0], float), np.asarray(solid[1], int))
        points, normals, faces = smooth(corners, sides)
    else:
        points, normals, faces = from_cad(solid)
        corners, sides = sew(points, faces)
    return Mesh(
        name,
        color,
        finish,
        points.astype(np.float32),
        normals.astype(np.float32),
        faces.astype(np.int32),
        corners,
        sides,
        is_closed(sides),
        volume(corners, sides),
    )


# ---------------------------------------------------------------- the cache


@lru_cache
def sources(module: str) -> bytes:
    """A mark of the files a module is made from: itself, our own modules it uses, and its SOURCES."""
    files, todo = set(), [module]
    while todo:
        found = sys.modules.get(todo.pop())
        file = Path(getattr(found, "__file__", None) or "")
        if file in files or HERE not in file.parents or ".venv" in file.parts or file.name in ("core.py", "shapes.py"):
            continue
        files.update((file, *getattr(found, "SOURCES", ())))
        for value in vars(found).values():
            todo.append(value.__name__ if isinstance(value, ModuleType) else getattr(value, "__module__", None))
    text = b"".join(file.read_bytes() for file in (Path(__file__), *sorted(files)))
    return hashlib.md5(text.replace(b"\r\n", b"\n")).digest()


@lru_cache
def fingerprint(part: Part) -> str:
    make = part.bodies.func if isinstance(part.bodies, partial) else part.bodies
    return hashlib.md5(f"{part.id} {ACCURACY} {ANGLE}".encode() + sources(make.__module__)).hexdigest()[:16]


_built: dict[str, Built] = {}


def build(part: Part) -> Built:
    """The part's triangles, from the cache when nothing changed."""
    mark = fingerprint(part)
    if mark not in _built:
        file = CACHE / f"{part.id}-{mark}.pkl"
        if not file.exists():
            built = Built(
                [mesh_of(b.name, b.solid, b.color, b.finish) for b in part.bodies()],
                [mesh_of(r.name, r.solid) for r in part.rooms()],
            )
            CACHE.mkdir(parents=True, exist_ok=True)
            for old in CACHE.glob(f"{part.id}-{'?' * 16}.*"):
                old.unlink()
            file.write_bytes(pickle.dumps(built))
        _built[mark] = pickle.loads(file.read_bytes())
    return _built[mark]


# ---------------------------------------------------------------- solids for CAD programs


def solid_from(points: np.ndarray, faces: np.ndarray):
    """A solid from bare triangles, with the triangles of each flat side joined into one face."""
    from build123d import Compound, Solid
    from nanocct.BRepBuilderAPI import (
        BRepBuilderAPI_MakeFace,
        BRepBuilderAPI_MakePolygon,
        BRepBuilderAPI_MakeSolid,
        BRepBuilderAPI_Sewing,
    )
    from nanocct.gp import gp_Pnt

    sewing = BRepBuilderAPI_Sewing(1e-3)
    corners = [gp_Pnt(*map(float, point)) for point in points]
    for a, b, c in faces:
        outline = BRepBuilderAPI_MakePolygon(corners[a], corners[b], corners[c], True).Wire()
        sewing.Add(BRepBuilderAPI_MakeFace(outline, True).Face())
    sewing.Perform()
    shells = Compound(sewing.SewedShape()).shells()
    solids = [Solid(BRepBuilderAPI_MakeSolid(shell.wrapped).Solid()).clean() for shell in shells]
    return solids[0] if len(solids) == 1 else Compound(children=solids)


def cad(part: Part) -> list:
    """The part's true shapes, one per visible piece, from the cache when nothing changed."""
    from build123d import export_brep, import_brep

    mark = fingerprint(part)
    names = [body.name for body in build(part).bodies]
    files = [CACHE / f"{part.id}-{mark}.{i}.brep" for i in range(len(names))]
    if not all(file.exists() for file in files):
        for body, file in zip(part.bodies(), files):
            solid = solid_from(*sew(*body.solid)) if isinstance(body.solid, tuple) else body.solid
            export_brep(solid, file)
    return [import_brep(file) for file in files]


def put(item: Item, points: np.ndarray) -> np.ndarray:
    """Points of a part's own frame, moved to where the item sits in the robot at rest."""
    return points @ turned(item.turn).T + item.at
