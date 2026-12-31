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
ANTENNA_TURN = 60  # degrees forward and back. The rods would reach the side of the head at 66 forward: robot/servo_settings.toml has the same limit for the servos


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
        if joint.name in ANTENNA:
            low, high = -ANTENNA_TURN, ANTENNA_TURN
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
    robot = TRAINING.parent / "robot"
    files = (
        *(Path(__file__), TRAINING / "sim.py", TRAINING / "open_duck" / "robot_motors.xml", DESIGN / "kit.py"),
        *(robot / "mind.py", robot / "joints.toml"),
    )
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


def head_may(neck, nod, tilt) -> bool:
    """The poses the robot's software keeps its head in, in degrees; it may turn as far as it likes. Leaning back is above 0.
    The same rule as keep_head() in training/sim.py, explained in hardware/body/README.md."""
    return -(55 - 2 * abs(tilt)) <= neck + nod <= 30 - abs(tilt) / 2 and abs(nod) + abs(tilt) <= 60


def may(angles: dict[str, float]) -> bool:
    """Whether the software lets the head into this pose. If it doesn't say how far the neck leans or the head nods,
    it only has to be possible with some angle."""
    ends = {body["joint"]["name"]: (body["joint"]["min"], body["joint"]["max"]) for body in bodies() if body["joint"]}
    necks, nods = ([angles[name]] if name in angles else np.linspace(*ends[name], 12) for name in ("neck_pitch", "head_pitch"))
    return any(head_may(neck, nod, angles.get("head_roll", 0)) for neck in necks for nod in nods)


def reined_in(angles: dict[str, float]) -> dict[str, float]:
    """The nearest pose the software lets the legs into, by its own rules: rein_in() in training/sim.py. Joints that
    aren't named count as straight, and stay unnamed."""
    sys.path.append(str(TRAINING))
    import sim

    held = np.degrees(sim.rein_in(np.radians([angles.get(name, 0.0) for name in sim.JOINTS])))
    return angles | {name: round(float(angle), 2) for name, angle in zip(sim.JOINTS, held) if name in angles}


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
