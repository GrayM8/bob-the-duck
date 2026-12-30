"""Simple solids for the trunk parts, in robot coordinates: millimeters, x forward, y to the robot's left, z up."""
import math, os, sys
from pathlib import Path
from build123d import *
from nanocct.BRepClass3d import BRepClass3d_SolidClassifier
from nanocct.gp import gp_Pnt
from nanocct.TopAbs import TopAbs_State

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


def inner_edges(solid, least=2.5):
    """Edges where two faces meet in an inner corner, longest first. least: skip shorter ones."""
    look, found = BRepClass3d_SolidClassifier(solid.wrapped), []
    for edge in solid.edges():
        if edge.length < least:
            continue
        middle, along = edge @ .5, edge % .5
        side = along.cross(Vector(0, 0, 1) if abs(along.Z) < .9 else Vector(1, 0, 0)).normalized()
        up = along.cross(side)
        plastic = 0
        for i in range(24):   # look round the edge: more than half plastic means an inner corner
            turn = i * math.pi / 12 + .01
            look.Perform(gp_Pnt(*(middle + (side * math.cos(turn) + up * math.sin(turn)) * .06)), 1e-7)
            plastic += look.State() == TopAbs_State.TopAbs_IN
        if plastic > 14:
            found.append(edge)
    return sorted(found, key=lambda e: -e.length)


def round_inside(shape, radius, places, tries=(1, .75, .5), always=False):
    """Round the straight inner corners whose middle lies in one of the places (x0, x1, y0, y1, z0, z1): with this radius, or a smaller
    one where it doesn't fit. Prints the ones it can't round. always: also when SHARP leaves out the others. Round holes and seats stay sharp, so heads and bearings sit flat."""
    solid = max(shape.solids(), key=lambda s: s.volume)
    if "SHARP" in os.environ and not always:   # for strength runs: far fewer elements, and a little on the safe side
        return solid
    left, done = [], 0
    inside = lambda p: any(a <= p.X <= b and c <= p.Y <= d and e <= p.Z <= f for a, b, c, d, e, f in places)
    todo = [e @ .5 for e in inner_edges(solid) if e.geom_type == GeomType.LINE and inside(e @ .5)]
    for spot in todo:
        near = [e for e in solid.edges() if e.distance_to(spot) < 1e-4]
        if not near:
            continue   # rounded together with a neighbor
        for share in tries:
            try:
                new = solid.fillet(radius * share, near[:1])
                if new.is_valid and len(new.solids()) == 1 and .9 < new.volume / solid.volume < 1.1:
                    solid, done = new.solids()[0], done + 1
                    break
            except Exception:   # this radius doesn't fit
                pass
        else:
            left.append(spot)
    print(f"rounded {done} inner corners" + (f", but not the ones at {[tuple(round(v) for v in p) for p in left]}" if left else ""))
    return solid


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
