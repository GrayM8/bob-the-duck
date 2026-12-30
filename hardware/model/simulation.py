"""What the simulation has to know about our electronics, worked out from the model: weight, size and place.

    uv run simulation.py     lists where training/our_robot.toml says something else

training/our_robot.toml is still written by hand, and still has the parts and the shape of our first head:
the simulated robot gets the new one together with a walk trained for its weight. Once the file is made from
here, this only guards it.
"""

import tomllib
from pathlib import Path

import numpy as np

import shapes
from core import Robot

TOML = Path(__file__).parents[2] / "training" / "our_robot.toml"

# The names in our_robot.toml, and the items that make up each. Screws, inserts and the parts the
# published robot already has (servo board, motion sensor, antenna servos) are left out there.
PARTS = {
    "battery": ["battery"],
    "charging jack": ["charging_jack", "jack_washer", "jack_nut"],
    "power switch": ["power_switch"],
    "body wiring": ["body_wiring"],
    "computer": ["computer"],
    "regulator": ["regulator"],
    "speaker": ["speaker"],
    "ears board": ["ears_board"],
    "microphone ring": ["microphone_ring"],
    "left eye screen": ["left_eye"],
    "right eye screen": ["right_eye"],
    "camera": ["camera"],
    "depth camera": ["depth_camera", "heat_plate"],
    "headlamp": ["headlamp", "reflector"],
    "head wiring": ["head_wiring"],
}
CLOSE = {"grams": 0.5, "size": 1.0, "at": 1.0}  # differences up to this don't matter to the simulation


def parts(model: Robot) -> list[dict]:
    """The [[part]] entries our_robot.toml should have."""
    items = {item.id: item for item in model.items}
    entries = []
    for name, ids in PARTS.items():
        found = [items[id] for id in ids if id in items]
        if not found:
            continue
        points = np.vstack([shapes.put(item, shapes.build(item.part).corners) for item in found])
        low, high = points.min(0), points.max(0)
        entries.append(
            {
                "name": name,
                "on": {"trunk": "body", "head": "head"}[found[0].on],
                "grams": round(sum(item.part.grams for item in found), 1),
                "size": [round(float(v), 1) for v in high - low],
                "at": [round(float(v), 1) + 0.0 for v in (low + high) / 2],
            }
        )
    return entries


def differences(ours: list[dict], theirs: list[dict]) -> list[str]:
    """One line for each thing the model and our_robot.toml disagree about."""
    said, lines = {part["name"]: part for part in theirs}, []
    for part in ours:
        old = said.pop(part["name"], None)
        if old is None:
            lines.append(f"{part['name']}: missing in our_robot.toml")
            continue
        if part["on"] != old["on"]:
            lines.append(f"{part['name']}: on the {part['on']} in the model, on the {old['on']} in our_robot.toml")
        for what, close in CLOSE.items():
            if np.abs(np.subtract(part[what], old[what])).max() > close:
                lines.append(f"{part['name']}: {what} is {part[what]} in the model, {old[what]} in our_robot.toml")
    return lines + [f"{name}: not in the model" for name in said]


def main():
    from robot import robot

    lines = differences(parts(robot()), tomllib.loads(TOML.read_text(encoding="utf-8"))["part"])
    print("\n".join(lines) or "The model and our_robot.toml agree.")


if __name__ == "__main__":
    main()
