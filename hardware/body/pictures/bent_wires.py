"""The wires for a studio photo, bent as they lie at these joint angles. Run by scene.py in hardware/model, which knows the wires.

    cd ../../model && uv run ../body/pictures/bent_wires.py out.npz left_hip_pitch=-70 left_knee=60     # degrees
"""

import sys
from pathlib import Path

import numpy as np

MODEL = Path(__file__).parents[2] / "model"
sys.path.insert(0, str(MODEL))


def main():
    import joints
    from picture import tubes
    from robot import robot

    out, pose = sys.argv[1], {name: float(angle) for name, angle in (word.split("=") for word in sys.argv[2:])}
    plan, moved, found = robot(), joints.pose(pose), {}
    items = {item.id: item for item in plan.items}
    for wire in plan.wires:
        for number, tube in enumerate(tubes(wire, items, pose, moved)):
            mesh = tube.triangulate()
            found[f"{wire.id} {number} {wire.color} points"] = np.asarray(mesh.points, np.float32)
            found[f"{wire.id} {number} {wire.color} faces"] = mesh.faces.reshape(-1, 4)[:, 1:]
    np.savez_compressed(out, **found)


if __name__ == "__main__":
    main()
