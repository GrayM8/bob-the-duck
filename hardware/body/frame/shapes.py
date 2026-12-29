"""Simple solids for the trunk parts, in robot coordinates: millimeters, x forward, y to the robot's left, z up."""
import math, sys
from pathlib import Path
from build123d import *

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent / "design"), str(HERE.parents[1] / "model")]
import design_rules as rules
import frame_spec as spec

OUT = HERE / "_out"
VIEW = {"top": (Plane.XY, (0, 0, 1)), "side": (Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)), (0, 1, 0)), "front": (Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)), (1, 0, 0))}


def box(x0, x1, y0, y1, z0, z1):
    (x0, x1), (y0, y1), (z0, z1) = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def outline(points):
    """A closed outline. A point (a, b, r) gets a corner of radius r."""
    face = make_face(Polyline(*[p[:2] for p in points], close=True))
    for p in points:
        if len(p) > 2 and p[2]:
            face = fillet([v for v in face.vertices() if abs(v.X - p[0]) < 1e-6 and abs(v.Y - p[1]) < 1e-6], p[2])
    return face


def prism(view, points, lo, hi):
    """An outline seen from the top (x, y), the side (x, z) or the front (y, z), from lo to hi along the way you look."""
    plane, way = VIEW[view]
    face = points if isinstance(points, (Face, Sketch)) else outline(points)
    return Pos(*(lo * k for k in way)) * extrude(plane * face, amount=hi - lo, dir=way)


def rod(d, a, b):
    """A cylinder between two points."""
    a, b = Vector(*a), Vector(*b)
    return extrude(Plane(origin=a, z_dir=b - a) * Circle(d / 2), amount=(b - a).length)


def lying(d, a, b, up):
    """A hole that lies on its side while it prints: rod with a 45 degree roof toward `up`."""
    a, b, up = Vector(*a), Vector(*b), Vector(*up)
    plane = Plane(origin=a, x_dir=up.cross(b - a), z_dir=b - a)
    r, top = d / 2, max(d / 2 * math.sqrt(2) - .75, d / 2 + .1)
    side, flat = r / math.sqrt(2), r * math.sqrt(2) - top
    roof = make_face(Polyline((0, 0), (side, side), (flat, top), (-flat, top), (-side, side), close=True))
    sign = 1 if plane.y_dir.dot(up) > 0 else -1
    return extrude(plane * (Circle(r) + (roof if sign > 0 else mirror(roof, about=Plane.XZ))), amount=(b - a).length)


def both(shape):
    """The shape and its mirror image on the robot's other side."""
    return shape + mirror(shape, about=Plane.XZ)


def save(name, shape):
    """Write one closed solid to _out/<name>.step."""
    solids = sorted(shape.solids(), key=lambda s: -s.volume)
    assert len(solids) == 1, f"{name} is {len(solids)} pieces: {[round(s.volume) for s in solids]}"
    OUT.mkdir(exist_ok=True)
    export_step(solids[0], str(OUT / f"{name}.step"))
    b = solids[0].bounding_box()
    print(f"{name}: {solids[0].volume / 1000:.1f} cm3, {b.size.X:.1f} x {b.size.Y:.1f} x {b.size.Z:.1f} mm, valid {solids[0].is_valid}")
    return solids[0]
