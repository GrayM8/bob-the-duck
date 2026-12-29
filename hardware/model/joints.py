"""The robot's joints: where each turns, about which axis and how far. From training/sim.py."""

import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[2]
TRAINING = ROOT / "training"
DESIGN = ROOT / "hardware" / "body" / "design"
SAVED = Path(__file__).parent / "_out" / "joints.json"

# Our antenna hubs turn straight about y. The published robot's antenna joints are tilted.
ANTENNA = {"left_antenna": ((-74.5, 76, 194.6), (0, -1, 0)), "right_antenna": ((-74.5, -76, 194.6), (0, 1, 0))}


def _measure() -> list[dict]:
    sys.path += [str(TRAINING), str(DESIGN)]
    import kit
    import mujoco
    import sim

    model = sim.build_model()
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(model, data)
    base = data.body("base").xpos
    short = {link: body for body, link in kit.BODIES.items()}
    bodies = []
    for body, link in kit.BODIES.items():
        parent = model.body(model.body_parentid[model.body(link).id]).name
        if body == "trunk":
            bodies.append({"id": body, "parent": None, "joint": None})
            continue
        joint = model.joint(model.body_jntadr[model.body(link).id])
        at, axis = (data.xanchor[joint.id] - base) * 1000, data.xaxis[joint.id]
        if joint.name in ANTENNA:
            at, axis = ANTENNA[joint.name]
        low, high = np.degrees(sim.LIMITS.get(joint.name, joint.range))
        bodies.append(
            {
                "id": body,
                "parent": short[parent],
                "joint": {
                    "name": joint.name,
                    "at": [round(float(v), 3) for v in at],
                    "axis": [round(float(v), 4) + 0.0 for v in axis],
                    "min": round(float(low), 1),
                    "max": round(float(high), 1),
                    "stand": round(float(np.degrees(sim.STAND.get(joint.name, 0))), 1) + 0.0,
                },
            }
        )
    return bodies


@lru_cache
def bodies() -> list[dict]:
    """Every moving body with its parent and joint, parents first."""
    files = (Path(__file__), TRAINING / "sim.py", TRAINING / "open_duck" / "robot_motors.xml", DESIGN / "kit.py")
    mark = hashlib.md5(b"".join(file.read_bytes() for file in files)).hexdigest()
    if SAVED.exists():
        saved = json.loads(SAVED.read_text())
        if saved["mark"] == mark:
            return saved["bodies"]
    found = _measure()
    done, ordered = {None}, []
    while len(ordered) < len(found):
        ready = [body for body in found if body["parent"] in done and body["id"] not in done]
        ordered += ready
        done.update(body["id"] for body in ready)
    SAVED.parent.mkdir(exist_ok=True)
    SAVED.write_text(json.dumps({"mark": mark, "bodies": ordered}))
    return ordered


def spin(axis, degrees: float) -> np.ndarray:
    """The 3x3 matrix that turns by an angle about an axis."""
    x, y, z = np.array(axis, float) / np.linalg.norm(axis)
    across = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    a = np.radians(degrees)
    return np.eye(3) + np.sin(a) * across + (1 - np.cos(a)) * across @ across


@lru_cache
def above(body: str) -> tuple[dict, ...]:
    """A body and everything it hangs from, topmost first."""
    entry = next(b for b in bodies() if b["id"] == body)
    return (*(above(entry["parent"]) if entry["parent"] else ()), entry)


def pose(angles: dict[str, float], only: tuple[str, ...] = ()) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """How each body moves from rest for these joint angles, in degrees: a point p goes to R p + t.
    With `only`, just for those bodies and what they hang from."""
    moved = {}
    for body in [b for one in only for b in above(one)] or bodies():
        if body["id"] in moved:
            continue
        joint = body["joint"]
        turn, shift = moved[body["parent"]] if joint else (np.eye(3), np.zeros(3))
        if joint and angles.get(joint["name"]):
            at, own = np.array(joint["at"]), spin(joint["axis"], angles[joint["name"]])
            turn, shift = turn @ own, turn @ (at - own @ at) + shift
        moved[body["id"]] = turn, shift
    return moved
