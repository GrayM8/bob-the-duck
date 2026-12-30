"""What the simulation has to know about our robot, worked out from the model: weight, size and place of the
electronics, what every moving section weighs with all its screws and wires, and the shapes of what we print.

    uv run simulation.py             lists where training/our_robot.toml or training/printed/ say something else
    uv run simulation.py --write     writes it in there

Only the part of the file below MARK is written from here. The servo's numbers above it stay as they are.
Shapes that hardware/body/shell/ already has as they are today aren't written a second time.
"""

import json
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

import numpy as np

import check
import head_wires
import shapes
import wiring
from core import Robot

TOML = Path(__file__).parents[2] / "training" / "our_robot.toml"
PRINTED = TOML.parent / "printed"  # one .obj for each, in mm, placed as on the robot standing straight-legged
MARK = "# --- Written by `uv run simulation.py --write` in hardware/model. Change it there. ---\n"

# The names in our_robot.toml, and the items that make up each. Screws, inserts and the parts the
# published robot already has (servo board, motion sensor, antenna servos) are left out there.
PARTS = {
    "battery": ["battery"],
    "charging jack": ["charging_jack", "jack_washer", "jack_nut"],
    "power button": ["button_board", "button_switch", "button_light"],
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
}
CLOSE = {"grams": 0.5, "size": 1.0, "at": 1.0}  # differences up to this don't matter to the simulation
SMALL = 15  # mm. Soft pads and washers are smaller than this, and the simulation does without them
SOLES = "left_sole", "right_sole"  # training/sole.py has these
OFF, OFF_VOLUME = 1.0, 0.05  # mm that a printed part's outline may be off in the simulation, and how much of its volume
PLUGS, SERVO_WIRE = 1.0, 0.016  # g, and g per mm: a servo cable made to length, from three 22 AWG silicone wires and two plugs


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


def sections(model: Robot) -> dict[str, dict]:
    """What each moving section weighs, and its middle, under the names the simulator has for them.
    The power board's wires are in a stand-in, body_wiring."""
    import kit

    grams, sums = defaultdict(float), defaultdict(lambda: np.zeros(3))
    for item in model.items:
        corners = shapes.put(item, shapes.build(item.part).corners)
        grams[item.on] += item.part.grams
        sums[item.on] += item.part.grams * (corners.min(0) + corners.max(0)) / 2
    items, in_a_stand_in = {item.id: item for item in model.items}, {wire.id for wire in wiring.wires()}
    in_the_head = {wire.id for wire in head_wires.wires()}
    for wire in model.wires:
        if not wire.part and wire.id in in_a_stand_in or "its own" in wire.gauge:  # weighed with the part it hangs on
            continue
        points = check.way_points(wire, items)
        long = wire.long or check.length(np.array([point for _, point in points]))
        weighs = wire.part.grams if wire.part else head_wires.grams(wire, long) if wire.id in in_the_head else PLUGS + SERVO_WIRE * long
        for section, point in points:
            grams[section] += weighs / len(points)
            sums[section] += weighs / len(points) * point
    return {
        link: {
            "name": section.replace("_", " "),
            "grams": round(grams[section], 1),
            "at": [round(float(v), 1) + 0.0 for v in sums[section] / grams[section]],
        }
        for section, link in kit.BODIES.items()
    }


def printed(model: Robot) -> dict[str, tuple[dict, np.ndarray, np.ndarray]]:
    """What we print and hardware/body/shell/ doesn't have as it is today: what our_robot.toml says of it, its points and its triangles."""
    import kit

    body = kit.HERE.parent
    shell = {name: body / part["file"] for name, part in tomllib.loads((body / "body.toml").read_text(encoding="utf-8"))["part"].items() if part["file"].startswith("shell/")}
    found = {}
    for item in model.items:
        if item.part.kind != "printed" or item.id in SOLES:
            continue
        points, sides, count, bodies = [], [], 0, shapes.build(item.part).bodies
        for piece in bodies:
            points.append(shapes.put(item, piece.corners))
            sides.append(np.asarray(piece.sides) + count)
            count += len(piece.corners)
        points, sides = np.vstack(points), np.vstack(sides)
        if np.ptp(points, axis=0).max() <= SMALL or (item.id in shell and not changed(points, sides, shell[item.id])):
            continue
        about = {"name": item.id, "on": kit.BODIES[item.on], "grams": round(item.part.grams, 1), "layer": item.part.layer, "color": bodies[0].color}
        found[item.id] = about, points, sides
    return found


def as_obj(points: np.ndarray, sides: np.ndarray) -> str:
    rows = ["v {:.2f} {:.2f} {:.2f}".format(*(point + 0.0)) for point in points.round(2)] + ["f {} {} {}".format(*(side + 1)) for side in sides]
    return "\n".join(["# Written by `uv run simulation.py --write` in hardware/model", *rows]) + "\n"


def from_obj(file: Path) -> tuple[np.ndarray, np.ndarray]:
    rows = [line.split() for line in file.read_text(encoding="utf-8").splitlines()]
    return np.array([row[1:] for row in rows if row[:1] == ["v"]], float), np.array([[spot.partition("/")[0] for spot in row[1:]] for row in rows if row[:1] == ["f"]], int) - 1


def changed(points: np.ndarray, sides: np.ndarray, file: Path) -> str:
    """How a part differs from its file, or nothing if that is too little to matter."""
    corners, triangles = from_obj(file)
    off = max(np.abs(corners.min(0) - points.min(0)).max(), np.abs(corners.max(0) - points.max(0)).max())
    more = shapes.volume(corners, triangles) / shapes.volume(points, sides) - 1
    return f"its outline is up to {off:.1f} mm off in the simulation, and its volume {more:+.1%}" if off > OFF or abs(more) > OFF_VOLUME else ""


def other_shapes(ours: dict, theirs: list[dict], folder: Path = PRINTED) -> list[str]:
    """One line for each printed part that is different in the simulation, or isn't there."""
    said, lines = {part["name"]: part for part in theirs}, []
    for name, (about, points, sides) in ours.items():
        old, file = said.pop(name, None), folder / f"{name}.obj"
        if old is None or not file.exists():
            lines.append(f"{name}: missing in the simulation")
        elif old["on"] != about["on"]:
            lines.append(f"{name}: on {about['on']} in the model, on {old['on']} in our_robot.toml")
        elif why := changed(points, sides, file):
            lines.append(f"{name}: {why}")
    return lines + [f"{name}: not needed any more" for name in said]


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


def heavier(ours: dict[str, dict], theirs: dict[str, dict]) -> list[str]:
    """One line for each section that weighs something else, or has its middle elsewhere."""
    lines = []
    for link, section in ours.items():
        old = theirs.get(link, {"grams": 0, "at": [0, 0, 0]})
        if any(np.abs(np.subtract(section[what], old[what])).max() > CLOSE[what] for what in ("grams", "at")):
            lines.append(
                f"{section['name']}: {section['grams']} g around {section['at']} in the model, "
                f"{old['grams']} g around {old['at']} in our_robot.toml"
            )
    return lines


def written(model: Robot) -> str:
    lines = [MARK]
    for part in parts(model):
        lines += ["[[part]]", *(f"{key} = {json.dumps(value)}" for key, value in part.items()), ""]
    for about, _, _ in printed(model).values():
        lines += ["[[printed]]", *(f"{key} = {json.dumps(value)}" for key, value in about.items()), ""]
    for link, section in sections(model).items():
        lines += [f"[section.{link}]", *(f"{key} = {json.dumps(value)}" for key, value in section.items()), ""]
    return "\n".join(lines)


def main():
    from robot import robot

    model, text = robot(), TOML.read_text(encoding="utf-8")
    said = tomllib.loads(text)
    lines = differences(parts(model), said["part"]) + heavier(sections(model), said.get("section", {})) + other_shapes(printed(model), said.get("printed", []))
    print("\n".join(lines) or "The model and the simulation agree.")
    if "--write" in sys.argv:
        TOML.write_text(text.split(MARK)[0] + written(model), encoding="utf-8", newline="\n")
        PRINTED.mkdir(exist_ok=True)
        now = printed(model)
        for file in PRINTED.glob("*.obj"):
            if file.stem not in now:
                file.unlink()
        new = {line.partition(":")[0] for line in other_shapes(now, said.get("printed", []))} & now.keys()
        for name in new:  # the others stay as they are, so that git only sees real changes
            (PRINTED / f"{name}.obj").write_text(as_obj(*now[name][1:]), encoding="utf-8", newline="\n")
        print(f"written into {TOML}, and {len(new)} shapes into {PRINTED}")


if __name__ == "__main__":
    main()
