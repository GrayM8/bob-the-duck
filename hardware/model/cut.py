"""Draws a true-to-scale cut through the robot. Where parts overlap it is bright pink.

    uv run cut.py side 0                    # the whole robot, cut down the middle, seen from its left
    uv run cut.py side 7.5 --around camera  # only what is near the camera
    uv run cut.py top 200 --around head_hood --room 5
    uv run cut.py front 60 --pose head_roll=20 head_yaw=30

`side` cuts at a y, `top` at a z and `front` at an x, in mm from the robot's base point. Joint
angles are in degrees. Opens in any browser; point at a part there to read its name.
"""

import argparse
from html import escape

import manifold3d
import numpy as np

import check
import joints
import shapes
from robot import robot

# For each view: right on the page, up on the page, and toward the viewer.
VIEWS = {
    "side": np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]]),
    "top": np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]),
    "front": np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]]),
}
LETTERS = 0.55  # how wide a letter is, in times its height


def slices(solid: check.Solid, view: np.ndarray, at: float, move=check.STILL) -> list:
    """Where the cut goes through each piece of a part, as (piece, flat shape)."""
    turn, shift = move
    found = []
    for piece, (points, faces) in zip(shapes.build(solid.item.part).bodies, solid.pieces, strict=True):
        points = (points @ turn.T + shift) @ view.T
        if not points[:, 2].min() < at < points[:, 2].max():
            continue
        shape = manifold3d.Manifold(manifold3d.Mesh(points.astype(np.float32), faces.astype(np.uint32)))
        if shape.status() != manifold3d.Error.NoError:
            print(f"left out the {piece.name} of {solid.id}: not a closed shape")
            continue
        flat = shape.slice(at)
        if flat.area() > 0.01:
            found.append((piece, flat))
    return found


def outline(flat) -> str:
    """A flat shape as an SVG path, with up on the page as up."""
    rings = ("L".join(f"{x:.2f} {-y:.2f}" for x, y in ring) for ring in flat.simplify(0.001).to_polygons())
    return "".join(f"M{ring}Z" for ring in rings)


def draw(solids: list[check.Solid], view: np.ndarray, at: float, moves: dict, window=None) -> str:
    """The cut as SVG. The window is the low and high corner on the page, in mm; all of it if left out."""
    cuts = {solid: slices(solid, view, at, moves.get(solid.item.on, check.STILL)) for solid in solids}
    if window is None:
        bounds = np.array([flat.bounds() for cut in cuts.values() for _, flat in cut])
        if not len(bounds):
            raise SystemExit("There is nothing at that place.")
        window = bounds.min(0)[:2] - 5, bounds.max(0)[2:] + 5
    (left, low), (right, high) = window
    page = manifold3d.CrossSection.square((right - left, high - low)).translate((left, low))
    size = max(right - left, high - low)
    parts, whole = [], {}
    for solid, cut in cuts.items():
        cut = [(piece, flat ^ page) for piece, flat in cut]
        cut = [(piece, flat) for piece, flat in cut if flat.area() > 0.01]
        for piece, flat in cut:
            parts.append(
                f'<path d="{outline(flat)}" fill="{piece.color}"><title>{escape(solid.item.part.name)}: {escape(piece.name)}</title></path>'
            )
        if cut:
            whole[solid] = manifold3d.CrossSection.batch_boolean([flat for _, flat in cut], manifold3d.OpType.Add)

    pink, letters = [], size / 90
    todo = list(whole)
    for i, a in enumerate(todo):
        for b in todo[i + 1 :]:
            if check.allowed(a.item, b.item):
                continue
            both = whole[a] ^ whole[b]
            # Shaved by a hair, so parts that only touch don't count.
            if both.offset(-check.TOUCH / 2, manifold3d.JoinType.Miter).area() > 0.05:
                names = f"{a.item.part.name} and {b.item.part.name}"
                print(f"{names} overlap by {both.area():.1f} square mm in this cut  [{a.id}, {b.id}]")
                pink.append(f'<path d="{outline(both)}"><title>{escape(names)} overlap</title></path>')

    labels = []
    for solid, flat in sorted(whole.items(), key=lambda entry: -entry[1].area()):
        biggest = max(flat.decompose(), key=lambda lump: lump.area())
        x0, y0, x1, y1 = biggest.bounds()
        name, middle = solid.item.part.name, ((x0 + x1) / 2, (y0 + y1) / 2)
        wide = len(name) * LETTERS * letters / 2 + letters / 2
        spot = manifold3d.CrossSection.square((2 * wide, 1.6 * letters), True).translate(middle)
        if (biggest ^ spot).area() > 0.98 * spot.area():  # only where the name fits inside the part
            labels.append(f'<text x="{middle[0]:.2f}" y="{-middle[1] + letters / 3:.2f}">{escape(name)}</text>')

    bar = 10 if size < 200 else 50
    x, y = left + 0.03 * size, -low - 0.03 * size
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.1f} {-high:.1f} {right - left:.1f} {high - low:.1f}" width="1200">',
            f'<rect x="{left:.1f}" y="{-high:.1f}" width="100%" height="100%" fill="#f7f5f0"/>',
            f'<g stroke="#8f95a1" stroke-width="{size / 1500:.3f}" fill-rule="evenodd">',
            *parts,
            f'</g><g fill="#ff1fc7" stroke="#ff1fc7" stroke-width="{size / 500:.3f}" fill-rule="evenodd">',
            *pink,
            f'</g><g font-family="sans-serif" font-size="{letters:.2f}" text-anchor="middle" fill="#ffffff" stroke="#23262d" stroke-width="{letters / 5:.2f}" paint-order="stroke">',
            *labels,
            f'<text x="{x + bar / 2:.1f}" y="{y - letters:.1f}">{bar} mm</text></g>',
            f'<path d="M{x:.1f} {y:.1f}h{bar}" stroke="#23262d" stroke-width="{size / 300:.2f}"/>',
            "</svg>",
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("view", choices=VIEWS)
    parser.add_argument("at", type=float, help="where to cut, in mm")
    parser.add_argument("--around", metavar="PART", help="the id of a part in robot.py, to look at only that spot")
    parser.add_argument("--room", type=float, default=25, help="mm to show around that part")
    parser.add_argument("--pose", nargs="+", default=[], metavar="JOINT=DEGREES")
    args = parser.parse_args()

    solids = {i.id: check.Solid(i.id, shapes.build(i.part).bodies, i) for i in robot().items if i.part.kind != "wire"}
    if args.around and args.around not in solids:
        parser.error(f"no part called {args.around} in robot.py")
    angles = {name: float(angle) for name, _, angle in (each.partition("=") for each in args.pose)}
    known = {body["joint"]["name"] for body in joints.bodies() if body["joint"]}
    if unknown := set(angles) - known:
        parser.error(f"no joint called {', '.join(unknown)}. There are: {', '.join(sorted(known))}")
    moves, view = joints.pose(angles), VIEWS[args.view]

    window = None
    if args.around:
        turn, shift = moves[solids[args.around].item.on]
        corners = (solids[args.around].corners @ turn.T + shift) @ view.T
        window = corners.min(0)[:2] - args.room, corners.max(0)[:2] + args.room
    picture = draw(list(solids.values()), view, args.at, moves, window)
    near = f"-{args.around}" if args.around else ""
    file = shapes.OUT / f"cut-{args.view}-{args.at:g}{near}.svg"
    file.write_text(picture, encoding="utf-8")
    print(f"Saved {file}")


if __name__ == "__main__":
    main()
