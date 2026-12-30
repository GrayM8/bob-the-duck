"""One picture of any parts and wires of the robot, from any side, with parts left out or half clear.

    uv run picture.py behind.png --hide "head_*" --from 200 20
    uv run picture.py neck.png --no-covers --show "neck_*" "head_yoke*" "nod_cheek" "wire_tray" --from 180 8
    uv run picture.py tail.png --sections trunk --clear trunk_tail pan_rear --around power_board --from 140 35
    uv run picture.py nod.png --sections neck_lower neck_upper --pose neck_pitch=-20 head_pitch=15 --wires "*neck*"

--from is where you look from, in degrees: around him from the front toward his left, then up. Names are ids from
robot.py, with * for anything. --bright gives every part a light color, or black parts can't be told apart. A wire is drawn when one of its ends is on a part that shows; --wires picks from those,
and --wires none leaves them all out. For a studio photo use ../body/pictures/photo.py, for a look around the viewer.
"""

import argparse
from fnmatch import fnmatchcase

import numpy as np
import pyvista as pv

import check
import joints
import shapes
from robot import robot
from wire_check import strands
from wire_shape import STEPS, curve, places


BRIGHT = ["#d98a4a", "#7ea6c9", "#8dbb7f", "#c9b14a", "#b9a3cc", "#cf8fa3", "#6fb3a8", "#a8a29a"]


def fits(name: str, patterns: list[str]) -> bool:
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def surface(points: np.ndarray, faces: np.ndarray) -> pv.PolyData:
    return pv.PolyData(points, np.c_[np.full(len(faces), 3), faces].ravel())


def tubes(wire, items, pose, moved) -> list[pv.PolyData]:
    """Every round wire of a cable, as it lies at these joint angles."""
    line = curve(check.path(wire, items, pose, moved))
    turned, middle, _ = places(line, [(number * STEPS, side) for number, side in check.thin_sides(wire, items, moved)])
    thick, sides = strands(wire)
    return [pv.lines_from_points(np.vstack([line[:1], middle + side * turned[:, :, 0], line[-1:]])).tube(radius=thick / 2, n_sides=14) for side in sides]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", help="where the picture goes, such as neck.png")
    parser.add_argument("--show", nargs="+", default=["*"], metavar="PART", help="only these parts")
    parser.add_argument("--hide", nargs="+", default=[], metavar="PART")
    parser.add_argument("--clear", nargs="+", default=[], metavar="PART", help="draw these half clear")
    parser.add_argument("--bright", action="store_true", help="a light color for every part instead of its own")
    parser.add_argument("--no-covers", action="store_true", help="leave out all covers")
    parser.add_argument("--sections", nargs="+", metavar="SECTION", help="only parts of these: trunk, head, left_shin...")
    parser.add_argument("--wires", nargs="+", default=["*"], metavar="WIRE", help="only these wires, or none")
    parser.add_argument("--from", nargs=2, type=float, default=(35, 15), metavar=("AROUND", "UP"), dest="side")
    parser.add_argument("--around", metavar="PART", help="look at this part, and near it only")
    parser.add_argument("--wide", type=float, metavar="MM", help="how much fits in the picture, from top to bottom")
    parser.add_argument("--pose", nargs="+", default=[], metavar="JOINT=DEGREES")
    parser.add_argument("--size", nargs=2, type=int, default=(1500, 1200), metavar=("ACROSS", "DOWN"))
    args = parser.parse_args()

    model = robot()
    items = {item.id: item for item in model.items}
    pose = {name: float(angle) for name, _, angle in (each.partition("=") for each in args.pose)}
    known = {body["joint"]["name"] for body in joints.bodies() if body["joint"]}
    if unknown := set(pose) - known:
        parser.error(f"no joint called {', '.join(unknown)}. There are: {', '.join(sorted(known))}")
    if args.around and args.around not in items:
        parser.error(f"no part called {args.around} in robot.py")
    moved = joints.pose(pose)

    def points(item, corners):
        turn, shift = moved[item.on]
        return shapes.put(item, corners) @ turn.T + shift

    shown = [
        item for item in model.items
        if item.part.kind != "wire" and fits(item.id, args.show) and not fits(item.id, args.hide)
        and not (args.no_covers and item.part.layer == "shell") and item.on in (args.sections or [item.on])
    ]  # fmt: skip
    if not shown:
        parser.error("no part is left to show")

    plot = pv.Plotter(off_screen=True, window_size=args.size)
    plot.set_background("white")
    seen = []
    big = [item.id for item in shown if item.part.kind != "screw"]
    for item in shown:
        for body in shapes.build(item.part).bodies:
            seen.append(points(item, body.corners))
            mesh = surface(seen[-1], body.sides)
            plot.add_mesh(mesh, color=BRIGHT[big.index(item.id) % len(BRIGHT)] if args.bright and item.id in big else body.color, opacity=0.2 if fits(item.id, args.clear) else 1, ambient=0.25, diffuse=0.8, specular=0.15)
            edges = mesh.extract_feature_edges(30, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
            if edges.n_points:
                plot.add_mesh(edges, color="black", line_width=1, opacity=0.35 if fits(item.id, args.clear) else 1)
    ids = {item.id for item in shown}
    wires = [wire for wire in model.wires if fits(wire.id, args.wires) and ids & {end.partition(".")[0] for end in (wire.start, wire.end)}]
    for wire in wires:
        for tube in tubes(wire, items, pose, moved):
            plot.add_mesh(tube, color=wire.color, ambient=0.3)

    near = np.vstack([points(items[args.around], body.corners) for body in shapes.build(items[args.around].part).bodies]) if args.around else np.vstack(seen)
    middle, size = (near.min(0) + near.max(0)) / 2, np.linalg.norm(np.ptp(near, 0))
    around, up = np.radians(args.side)
    away = np.array([np.cos(up) * np.cos(around), np.cos(up) * np.sin(around), np.sin(up)])
    plot.camera_position = [middle + away * 2000, middle, (0, 0, 1) if abs(args.side[1]) < 80 else (np.cos(around), np.sin(around), 0) if args.side[1] < 0 else (-np.cos(around), -np.sin(around), 0)]
    plot.camera.parallel_projection = True
    plot.camera.parallel_scale = (args.wide or size * (1.6 if args.around else 1.0)) / 2
    plot.enable_anti_aliasing("ssaa")
    plot.screenshot(args.file)
    print(f"{args.file}: {len(shown)} parts and {len(wires)} wires, {plot.camera.parallel_scale * 2:.0f} mm from top to bottom")


if __name__ == "__main__":
    main()
