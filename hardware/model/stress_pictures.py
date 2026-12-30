# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Close-ups of the weakest places of a printed part, from outside and cut open, with what pulls there.

    uv run stress_pictures.py left_hip_bracket                 the six weakest places in normal use
    uv run stress_pictures.py left_hip_bracket --case fall     only in falls
    uv run stress_pictures.py nod_link --at 12,-7,140          this place instead

The part has to be solved already: `strength.py PART --shape mine.step --keep` or `judge_frame.py --keep PART` leaves it in _out/solved.
--solved takes another file, also one of quick_strength.py's in _out/quick.

Look here before you make a part thicker. A weak place often lies beside the one its coordinates make you think of.
Colors: the share of what the part may bear there, dark red is all of it. Upper row: from outside, or with the part cut
open 2 mm in front of the place if nothing else shows it. Lower row: a cut through the place, along the way the plastic is
pulled, with the surface on top. Magenta: the place itself. Printed below: how hard and which way it is pulled, and by what.
"""

import argparse
import pickle
from collections import defaultdict
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from loads import CASES, on_part

HERE = Path(__file__).parent
NORMAL = [name for name, case in CASES.items() if case.normal]
SIDE = 520  # pixels of each picture


def open_solved(file: Path) -> S.Part:
    """A part that strength.py or quick_strength.py has solved."""
    if not file.exists():
        raise SystemExit(f"{file.name} isn't solved, or not kept. First run `uv run judge_frame.py --same-loads --keep {file.stem}`.")
    with open(file, "rb") as f:
        body = pickle.load(f)
        return pickle.load(f) if isinstance(body, str) else body  # strength.py puts a key before it


def pushes(body: S.Part, part, case: str) -> np.ndarray:
    """What every screw and face pushes on the part with, for each load of a case."""
    if body.mix is not None:  # from quick_strength.py: solved for whole moments
        return np.eye(len(body.moments.cases), dtype=np.float32)[[i for i, name in enumerate(body.moments.cases) if name == case]]
    found, on = [], None
    for load in on_part(part.loads, case):
        held = body.hold(load, on)
        on = held["on"]
        found.append(held["f"])
    return np.array(found)


class Places:
    """Everywhere that counts: the corners of the mesh 1 mm and more beside the screws, and the points where that millimeter ends."""

    def __init__(self, body: S.Part):
        body.elsewhere(np.zeros((1, len(body.P))))  # finds out where the millimeter ends
        (near, far), t = body.rim[0].T, body.rim[1]
        away = np.flatnonzero(body.away())
        self.near, self.far, self.t = np.r_[away, near], np.r_[away, far], np.r_[np.zeros(len(away)), t]
        self.at = self.of(body.P)

    def of(self, values: np.ndarray) -> np.ndarray:
        """Values at the corners of the mesh (the first axis), at these places."""
        t = self.t.reshape(-1, *[1] * (values.ndim - 1))
        return values[self.near] * (1 - t) + values[self.far] * t

    def weakest(self, share: np.ndarray, count: int, apart: float = 5.0) -> list[int]:
        """The places with the largest share, none closer to another than `apart` mm."""
        share, found = share.copy(), []
        while len(found) < count and share.max() > 0:
            found.append(int(share.argmax()))
            share[np.linalg.norm(self.at - self.at[found[-1]], axis=1) < apart] = 0
        return found


def shares(body: S.Part, F: np.ndarray, case: str, often: float) -> np.ndarray:
    """How much of what it may bear in this case is used: loads x corners of the mesh."""
    return np.maximum(*body.use(F, often if CASES[case].often else 1.0)) * CASES[case].needs


def tension(body: S.Part, places: Places, k: int, f: np.ndarray) -> np.ndarray:
    """The stress at one place as a 3x3 table in the robot's axes, MPa."""
    near, far, t = places.near[k], places.far[k], places.t[k]
    x, y, z, yz, xz, xy = (body.S[near] * (1 - t) + body.S[far] * t) @ f.astype(np.float32)
    axes = S.layer_axes(body.how.up)
    return axes.T @ np.array([[x, xy, xz], [xy, y, yz], [xz, yz, z]], float) @ axes


def main_way(stress: np.ndarray) -> tuple[float, np.ndarray]:
    size, ways = np.linalg.eigh(stress)
    k = int(np.argmax(np.abs(size)))
    return float(size[k]), ways[:, k] * np.sign(ways[np.argmax(np.abs(ways[:, k])), k])


def pulled_by(body: S.Part, places: Places, k: int, f: np.ndarray, way: np.ndarray) -> list[tuple[float, str]]:
    """Which screws and faces make the stress along `way`, as shares of it, the largest first."""
    if body.mix is not None:
        return []
    found = defaultdict(float)
    for touch in {(p.owner, p.feature) for p in body.patches}:
        alone = np.where([(p.owner, p.feature) == touch for p in body.patches], f, 0)
        kind = type(body.holds[touch[0]][touch[1]]).__name__.lower()
        found[f"{touch[0]} {touch[1] + 1} ({kind})"] = float(way @ tension(body, places, k, alone) @ way)
    whole = sum(found.values())
    return sorted(((v / whole, name) for name, v in found.items()), reverse=True)


def seen_from(surface, at: np.ndarray, out: np.ndarray) -> np.ndarray | None:
    """A direction from which nothing hides the place, as straight above the surface as there is, but a little aslant."""
    n = 200
    z = 1 - (2 * np.arange(n) + 1) / n
    turn = np.pi * (1 + 5**0.5) * np.arange(n)
    ways = np.c_[np.sqrt(1 - z**2) * np.cos(turn), np.sqrt(1 - z**2) * np.sin(turn), z]
    side = S.unit(np.cross(out, (0, 0, 1) if abs(out[2]) < 0.9 else (1, 0, 0)))
    wish = S.unit(out + 0.35 * side + 0.35 * np.cross(side, out))
    for way in ways[np.argsort(-ways @ wish)]:
        if way @ out < 0.15:
            return None
        if not len(surface.ray_trace(at + 0.6 * way, at + 400 * way)[0]):
            return way
    return None


def picture(body: S.Part, spots: list[dict], path: Path, wide: float) -> Path:
    """spots: at, share (at every corner of the mesh), way (it is pulled) and words for each."""
    import pyvista as pv
    from PIL import Image, ImageDraw, ImageFont

    pv.global_theme.allow_empty_mesh = True
    corners = body.P[body.tris]
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    surface = pv.PolyData(body.P, np.c_[np.full(len(body.tris), 3), body.tris].ravel())
    solid = pv.UnstructuredGrid(np.c_[np.full(len(body.T), 4), body.T].ravel(), np.full(len(body.T), pv.CellType.TETRA), body.P)
    edges = surface.extract_feature_edges(25, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
    p = pv.Plotter(off_screen=True, shape=(2, len(spots)), window_size=(SIDE * len(spots), 2 * SIDE), border=False)
    words = []
    look = dict(scalars="share of what is allowed", clim=(0, 1), cmap="turbo", scalar_bar_args=dict(color="black"))
    for i, spot in enumerate(spots):
        at = np.asarray(spot["at"], float)
        out = normal[np.linalg.norm(corners.mean(1) - at, axis=1) < 3].sum(0)
        out = S.unit(out if np.linalg.norm(out) > 1e-9 else at - body.P.mean(0))
        along = S.unit(spot["way"])
        across = np.cross(along, out)  # what one looks along in the cut
        across = S.unit(across if np.linalg.norm(across) > 0.2 else np.cross(out, np.eye(3)[np.argmin(abs(out))]))
        clear = seen_from(surface, at, out)
        for row, (shape, way, up, start) in enumerate((
            (surface, out if clear is None else clear, (0, 0, 1), 78 if clear is None else 1),
            (solid, across, out, 1),
        )):
            shape = shape.copy()
            shape["share of what is allowed"] = spot["share"]
            p.subplot(row, i)
            p.set_background("white")
            p.add_mesh(shape.slice(normal=across, origin=at) if row else shape, show_scalar_bar=row == i == 0, lighting=not row, **look)
            if not row:
                p.add_mesh(edges, color="black", line_width=1.5)
            p.add_mesh(pv.Sphere(radius=0.3, center=at), color="magenta", lighting=False)
            p.enable_parallel_projection()
            p.camera.focal_point, p.camera.position = at, at + 80 * way
            p.camera.up = up if abs(np.dot(up, way)) < 0.95 else (1, 0, 0)
            p.camera.parallel_scale = wide / 2
            p.camera.clipping_range = (start, 600)
        words.append(spot["words"] + ("\ncut open in front of it" if clear is None else ""))
    shot = Image.fromarray(p.screenshot(return_img=True))
    p.close()
    page = Image.new("RGB", (shot.width, shot.height + 100), "white")
    page.paste(shot, (0, 100))
    pen, letters = ImageDraw.Draw(page), ImageFont.load_default(24)
    for i, text in enumerate(words):
        pen.text((i * SIDE + 12, 8), f"{i + 1}. {text}", fill="black", font=letters)
        pen.line((i * SIDE, 0, i * SIDE, page.height), fill="black", width=2)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path)
    return path


def show(name: str, body: S.Part, material: str, path: Path, cases=NORMAL, at=None, count: int = 6, wide: float = 20) -> Path:
    """Prints the weakest places and draws them. at: a place to look at instead."""
    from frame_parts import ALL

    part, places = ALL[name], Places(body)
    often = S.as_judged(body, part, material)
    F = {case: pushes(body, part, case) for case in cases}
    used = {case: shares(body, F[case], case, often) for case in cases}
    share = np.max([places.of(u.max(0)) for u in used.values()], axis=0)
    ks = places.weakest(share, count) if at is None else [int(np.linalg.norm(places.at - at, axis=1).argmin())]
    spots = []
    for k in ks:
        here = {case: used[case][:, places.near[k]] * (1 - places.t[k]) + used[case][:, places.far[k]] * places.t[k] for case in cases}
        case = max(here, key=lambda c: here[c].max())
        f = F[case][here[case].argmax()]
        size, way = main_way(tension(body, places, k, f))
        margin, where = CASES[case].needs / here[case].max(), places.at[k].round(1).tolist()
        spots.append(dict(at=places.at[k], share=used[case].max(0), way=way, words=f"{case}: {margin:.2f} of {CASES[case].needs}\n{where}"))
        layers = abs(way @ S.unit(body.how.up))
        print(f"{len(spots)}. {case} {margin:.2f} of {CASES[case].needs} at {where}: {'pulled' if size > 0 else 'squashed'} with {abs(size):.0f} MPa along {way.round(1).tolist()}, "
              f"{'across the layers' if layers > 0.8 else 'in the layers' if layers < 0.3 else 'aslant to the layers'}", flush=True)
        by = pulled_by(body, places, k, f, way)
        if by:
            print("   by " + ", ".join(f"{who} {much:.0%}" for much, who in by[:4]), flush=True)
    return picture(body, spots, path, wide)


def main():
    from judge_frame import PARTS

    parser = argparse.ArgumentParser(description="Close-ups of the weakest places of a printed part.")
    parser.add_argument("part", help="its name in frame_parts.py")
    parser.add_argument("--solved", type=Path, help="the solved part, _out/solved/PART.pkl if not given")
    parser.add_argument("--case", choices=CASES, action="append", help="only this case. Can be given several times")
    parser.add_argument("--at", help="x,y,z of a place to look at instead of the weakest ones")
    parser.add_argument("--places", type=int, default=6, help="how many, 6 if not given")
    parser.add_argument("--wide", type=float, default=20, help="mm that each picture shows, 20 if not given")
    parser.add_argument("--material", help="the plastic, the one from judge_frame.py if not given")
    parser.add_argument("--out", type=Path, help="the picture, _out/strength/PART-close.png if not given")
    a = parser.parse_args()
    body = open_solved(a.solved or HERE / "_out" / "solved" / f"{a.part}.pkl")
    at = np.array([float(x) for x in a.at.split(",")]) if a.at else None
    material = a.material or PARTS.get(a.part, ("ASA",))[0]
    print("picture:", show(a.part, body, material, a.out or HERE / "_out" / "strength" / f"{a.part}-close.png", a.case or NORMAL, at, a.places, a.wide))


if __name__ == "__main__":
    main()
