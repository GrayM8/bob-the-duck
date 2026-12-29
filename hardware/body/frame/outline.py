"""Small helpers to draw frame parts: outlines with rounded corners, plates, boxes and rods.

The legs are drawn in the leg's own frame: u forward and w up from the knee's axis, t out of the plate.
"""

import math

from build123d import Axis, Box, Curve, Cylinder, Line, Plane, Pos, Rot, ThreePointArc, chamfer, extrude, make_face, mirror


def rounded(corners):
    """A closed outline from corner points (a, b, radius). A radius that doesn't fit its corner is cut down."""
    n, rounds, edges = len(corners), [], []
    for i, (x, y, radius) in enumerate(corners):
        ways = []
        for a, b, _ in (corners[i - 1], corners[(i + 1) % n]):
            far = math.hypot(a - x, b - y)
            ways.append(((a - x) / far, (b - y) / far, far))
        (ax, ay, a_far), (bx, by, b_far) = ways
        half = math.acos(max(-1, min(1, ax * bx + ay * by))) / 2
        if radius < 0.01 or half > math.pi / 2 - 1e-3:
            rounds.append(((x, y), None, (x, y)))
            continue
        back = min(radius / math.tan(half), 0.49 * a_far, 0.49 * b_far)
        radius, middle = back * math.tan(half), math.hypot(ax + bx, ay + by)
        mx, my, reach = (ax + bx) / middle, (ay + by) / middle, radius / math.sin(half) - radius
        rounds.append(((x + ax * back, y + ay * back), (x + mx * reach, y + my * reach), (x + bx * back, y + by * back)))
    for i, (start, middle, end) in enumerate(rounds):
        if middle:
            edges.append(ThreePointArc(start, middle, end))
        after = rounds[(i + 1) % n][0]
        if math.dist(end, after) > 1e-4:
            edges.append(Line(end, after))
    return make_face(Curve() + edges)


def arc(radius, start, end, step=12):
    """Points on a circle round the origin, in degrees from straight up, turning forward. For an outline's corners."""
    count = max(1, round(abs(end - start) / step))
    angles = [math.radians(start + (end - start) * i / count) for i in range(count + 1)]
    return [(radius * math.sin(a), radius * math.cos(a), radius) for a in angles]


def plate(corners, t0, t1, edge=0.0):
    """A flat plate with this outline (u, w, radius), from t0 to t1. edge: chamfer round its t1 side."""
    face = Plane((0, t0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * rounded(corners)
    solid = extrude(face, amount=t1 - t0, dir=(0, 1, 0))
    return chamfer(solid.faces().sort_by(Axis.Y)[-1].outer_wire().edges(), edge) if edge else solid


def box(u0, u1, t0, t1, w0, w1):
    return Pos((u0 + u1) / 2, (t0 + t1) / 2, (w0 + w1) / 2) * Box(u1 - u0, t1 - t0, w1 - w0)


def rod(u, w, d, t0, t1):
    """A round bar along t."""
    return Pos(u, (t0 + t1) / 2, w) * Rot(90, 0, 0) * Cylinder(d / 2, t1 - t0)


def both(draw):
    """The same thing on both sides of the middle: draw(1) and draw(-1)."""
    return draw(1) + draw(-1)


def flipped(solid):
    """Mirrored from the robot's right to its left, or the other way."""
    return mirror(solid, about=Plane.XZ)


def wedge(u0, u1, corners):
    """A bar along u with the cross-section (t, w), such as a sloped root behind a wall."""
    return extrude(Plane((u0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * rounded([(*corner, 0) for corner in corners]), amount=u1 - u0, dir=(1, 0, 0))
