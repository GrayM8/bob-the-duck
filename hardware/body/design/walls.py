# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.6.0", "scipy==1.18.1", "trimesh==5.2.6"]
# ///
"""How thick are the walls of the printed parts? The thinnest come first.

    uv run walls.py                      # every part of the shell and frame
    uv run walls.py head_hood pan_rear   # only these

From 900 random points on each part's surface it goes straight in until it comes out again.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import trimesh

BODY = Path(__file__).parent.parent
THIN, WEAK = 1.2, 1.6  # mm: three and four lines of a 0.4 mm nozzle


def thickness(part: trimesh.Trimesh, points: int = 900) -> np.ndarray:
    """mm of plastic straight below random points on the surface."""
    return spots(part, points)[:, 3]


def spots(part: trimesh.Trimesh, points: int = 900) -> np.ndarray:
    """Random points on the surface, and the mm of plastic straight below each: x, y, z, mm."""
    at, faces = trimesh.sample.sample_surface(part, points, seed=0)
    inward = -part.face_normals[faces]
    corner = part.triangles[:, 0]
    one, two = part.triangles[:, 1] - corner, part.triangles[:, 2] - corner
    found = []
    for start, way in zip(at, inward, strict=True):  # Möller-Trumbore, against every triangle
        across = np.cross(way, two)
        size = np.einsum("ij,ij->i", one, across)
        size = np.where(np.abs(size) < 1e-9, np.nan, size)  # seen from its edge
        off = start - corner
        u = np.einsum("ij,ij->i", off, across) / size
        around = np.cross(off, one)
        v = around @ way / size
        deep = np.einsum("ij,ij->i", two, around) / size
        hits = deep[(u >= 0) & (v >= 0) & (u + v <= 1) & (deep > 0.05)]
        if len(hits):
            found.append([*start, hits.min()])
    return np.array(found)


def measure(file: Path) -> tuple:
    part = trimesh.load(file, process=False, force="mesh")
    walls = thickness(part)
    return (file.stem, *np.percentile(walls, [5, 50]), (walls < THIN).mean(), (walls < WEAK).mean())


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("parts", nargs="*", help="names of files in shell/ and frame/")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    files = {file.stem: file for kind in ("shell", "frame") for file in (BODY / kind).glob("*.obj")}
    if unknown := set(args.parts) - set(files):
        parser.error(f"no such part: {', '.join(unknown)}")
    chosen = [files[name] for name in args.parts or files]
    with ProcessPoolExecutor(args.jobs) as pool:
        results = sorted(pool.map(measure, chosen), key=lambda row: -row[4])
    print(f"{'':20} thinnest 5%  middle   under {THIN} mm  under {WEAK} mm")
    for name, low, middle, thin, weak in results:
        print(f"{name:20} {low:8.1f} mm {middle:4.1f} mm {thin:12.0%} {weak:13.0%}")


if __name__ == "__main__":
    main()
