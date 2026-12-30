# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "build123d==0.15.0", "manifold3d>=3.3,<4", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
#     "pillow==13.0.0", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1", "trimesh==5.2.6",
# ]
# ///
"""The head's five printed parts for head_falls.py, which runs this by itself: each part's shape, and how they are screwed together.

Face and carrier count as one part: four screws hold them flat against each other. The caps on the corners, the antennas and
everything bought are left out, so they don't help to carry.
"""

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "_out" / "head_falls"
sys.path.insert(0, str(HERE.parent / "body" / "design"))
import new_head as head  # noqa: E402

from build123d import Cylinder, Pos, Rot, export_step  # noqa: E402

NAMES = dict(hood="head_hood", back="head_cowl", tray="head_tray", deck="head_deck", front="head_face")
WASHER = 800.0  # N/mm, how much a soft washer gives under one screw


def screws() -> list[dict]:
    """name, over: the part under the screw's head, under: the part with the insert, out: from under to over,
    at: where the screw comes out of `over`, insert: the insert's face, soft: is there a washer between them?"""
    found = []

    def add(name, over, under, at, insert, out, soft=False, seat=2.85):
        found.append(dict(name=name, over=over, under=under, at=list(map(float, at)), insert=list(map(float, insert)), out=list(map(float, out)), soft=soft, seat=seat))

    up, soft = np.array([0, 0, 1.0]), head.SOFT
    for k, (x, y) in enumerate(head.ROOF_SCREWS):
        z = head.roof(x) - 2.6
        add(f"roof {k}", "hood", "deck", (x, y, z), (x, y, z - soft), up, True)
    for side, s in head.SIDES:
        out = head.side_out(s)
        x, z = head.SIDE_SCREWS[0]
        wall = np.array([x, s * head.half_width(x), z])
        add(f"side {side}", "hood", "tray", wall - 2.6 * out, wall - (2.6 + soft) * out, out, True)
        x, z = head.BACK_SCREW
        wall = np.array([x, s * head.half_width(x), z])
        add(f"rear {side}", "back", "tray", wall - (head.STEP + 2.4) * out, wall - (head.STEP + 2.7) * out, out)
    for x, y in head.LOW_SCREWS:
        add(f"low {'left' if y > 0 else 'right'}", "tray", "hood", (x, y, head.LOW_SOFT), (x, y, head.LOW_SOFT + soft), -up, True)
    for x, y in head.FEET:
        add(f"foot {'left' if y > 0 else 'right'}", "tray", "front", (x, y, 183.25), (x, y, 183.3), -up, seat=2.75)
    # what the head hangs on: the holder of the tilt servo and the bearing holder
    for k, (x, y) in enumerate(head.MOUNT_EARS):
        add(f"deck {k}", None, "deck", (x, y, head.EAR_TOP), (x, y, head.EAR_TOP), -up)
    for k, (x, y) in enumerate(head.BEARING_SCREWS):
        z = head.BEARING_TOP + soft
        add(f"bearing {k}", "back", None, (x, y, z), (x, y, z - soft), up, True, 2.75)
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = head.build()
    shapes = {name: parts[drawn][0] for name, drawn in NAMES.items()}
    plugs = [Pos((head.CARRIER + head.SKIN) / 2, y, z) * Rot(0, 90, 0) * Cylinder(4.2, 0.6) for y, z in head.FACE_SCREWS + head.EDGE_SCREWS]
    shapes["front"] = head.fuse(shapes["front"], parts["face_carrier"][0], *plugs)
    up = {name: [float(v) for v in np.asarray(head.PRINT_UP["face_carrier" if name == "front" else drawn], float)] for name, drawn in NAMES.items()}
    for name, shape in shapes.items():
        solid = max(shape.solids(), key=lambda s: s.volume)
        export_step(solid, str(OUT / f"{name}.step"))
        v, f = solid.tessellate(0.03)
        np.savez(OUT / f"{name}.npz", v=np.array([tuple(p) for p in v]), f=np.array(f))
    (OUT / "screws.json").write_text(json.dumps(dict(screws=screws(), up=up, washer=WASHER), indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
