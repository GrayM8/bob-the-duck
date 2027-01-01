"""Which screws can be seen from outside, so that those get the right color.

    uv run seen_screws.py                       every screw, nut and washer, by part number
    uv run seen_screws.py "screw_m3x6_*"        only these

It draws him in 7 poses from 90 sides each, with every screw in a color of its own, and counts what shows. "20 mm2, in 245 of 630"
means that up to 20 square mm of it can be seen at once, and that it shows in 245 of the 630 pictures. The head of an M3 screw
has about 25. Wires aren't drawn, so a screw behind a wire counts as seen. Needs a minute or two.
"""

import argparse
from collections import defaultdict
from fnmatch import fnmatchcase

import numpy as np
import pyvista as pv

import joints
import shapes
from robot import robot

SIZE = 2400  # pixels, each way
SMALL = 1.5  # square mm: less than that isn't worth a word
SMALL_PARTS = ("screw", "nut", "washer")


def poses() -> dict[str, dict[str, float]]:
    """Standing, and far enough from it that other places open up. In degrees."""
    ends = {body["joint"]["name"]: body["joint"] for body in joints.bodies() if body["joint"]}
    stand = {name: joint.get("stand", 0) for name, joint in ends.items()}
    other = {
        "standing": {},
        "looks up": {"head_pitch": ends["head_pitch"]["min"]},
        "looks down": {"head_pitch": ends["head_pitch"]["max"]},
        "neck forward, turned": {"neck_pitch": ends["neck_pitch"]["max"], "head_yaw": 70},
        "turned, tilted": {"head_yaw": -70, "head_roll": ends["head_roll"]["max"]},
        "a step": {"left_hip_pitch": -40, "left_knee": 50, "right_hip_pitch": 10, "right_knee": 10},
        "crouching": {"left_hip_pitch": -60, "right_hip_pitch": -60, "left_knee": 80, "right_knee": 80},
    }
    return {name: joints.reined_in({**stand, **angles}) for name, angles in other.items()}


def sides(ups=(-25, -5, 15, 40, 70), step=20) -> list[tuple[int, int]]:
    """Where to look from: degrees up, and degrees round him from the front."""
    return [(up, around) for up in ups for around in range(0, 360, step)]


def shown(meshes: list, looks: list[tuple[int, int]], size: int = SIZE):
    """How many square mm of each number can be seen from each side. `meshes` are corners, triangles and a number, 0 for what only hides."""
    plot = pv.Plotter(off_screen=True, window_size=(size, size))
    plot.set_background("black")
    plot.disable_anti_aliasing()
    for corners, triangles, number in meshes:
        plot.add_mesh(pv.PolyData.from_regular_faces(corners, triangles), color=(number % 256, number // 256, 255 if number else 0), lighting=False)
    every = np.vstack([corners for corners, _, _ in meshes])
    middle, half = (every.min(0) + every.max(0)) / 2, np.linalg.norm(np.ptp(every, axis=0)) / 2
    try:
        for up, around in looks:
            u, a = np.radians((up, around))
            way = np.array([np.cos(u) * np.cos(a), np.cos(u) * np.sin(a), np.sin(u)])
            plot.camera_position = [middle + 4 * half * way, middle, (0, 0, 1)]
            plot.camera.parallel_projection, plot.camera.parallel_scale = True, half
            plot.renderer.ResetCameraClippingRange()
            plot.render()  # without this, every picture after the first is the first one again
            pixels = plot.screenshot(return_img=True).reshape(-1, 3).astype(int)
            pixels = pixels[pixels[:, 2] == 255]
            numbers, count = np.unique(pixels[:, 0] + 256 * pixels[:, 1], return_counts=True)
            yield {int(n): float(c * (2 * half / size) ** 2) for n, c in zip(numbers, count)}
    finally:
        plot.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="*", default=["*"], help="part numbers, * allowed")
    args = parser.parse_args()
    items = [item for item in robot().items if item.part.kind != "wire"]
    wanted = [item for item in items if item.part.kind in SMALL_PARTS and any(fnmatchcase(item.part.id, name) for name in args.parts)]
    if not wanted:
        parser.error("no screw, nut or washer has such a part number")
    number = {item.id: k + 1 for k, item in enumerate(wanted)}
    best, often, looks = defaultdict(lambda: (0.0, "")), defaultdict(int), sides()
    for pose, angles in poses().items():
        moved, meshes = joints.pose(angles), []
        for item in items:
            turn, shift = moved[item.on]
            for body in shapes.build(item.part).bodies:
                meshes.append((shapes.put(item, body.corners) @ turn.T + shift, body.sides, number.get(item.id, 0)))
        for (up, around), areas in zip(looks, shown(meshes, looks)):
            for n, area in areas.items():
                if n <= len(wanted) and area > SMALL:
                    name = wanted[n - 1].id
                    often[name] += 1
                    best[name] = max(best[name], (area, f"{pose}, from {around} degrees round and {up} up"))
    kinds = defaultdict(list)
    for item in wanted:
        kinds[item.part.id].append(item.id)
    for kind, names in sorted(kinds.items()):
        print(f"{kind}: {sum(name in often for name in names)} of {len(names)} can be seen")
        for name in sorted((name for name in names if name in often), key=often.get, reverse=True):
            print(f"   {name:38} {best[name][0]:3.0f} mm2, in {often[name]:3} of {len(looks) * len(poses())}, best {best[name][1]}")


if __name__ == "__main__":
    main()
