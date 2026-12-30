"""What the robot is made of, counted in the 3D model: weights by section, plastic and part, and every kind of screw.

    uv run made_of.py               # what each section weighs, and how much of each plastic is in him
    uv run made_of.py head          # one section by group: printed parts, electronics, screws, wires
    uv run made_of.py --printed     # every printed part with its plastic, color and weight
    uv run made_of.py --screws      # how many screws of each kind, and which ones
    uv run made_of.py --measure     # after a change to a frame or neck part: writes its new volume into parts/trunk.py

The table "The head in numbers" in ../body/README.md is `made_of.py head`, and the counts in FEWER_SCREWS.md are `--screws`.
"""

import argparse
import re
from collections import defaultdict
from pathlib import Path

import joints
import shapes
import simulation
from core import Item, Robot
from parts import trunk
from robot import robot

GROUPS = {"printed": "printed parts", "bought": "electronics and other bought parts", "wire": "wires, estimated", "screw": "screws and washers"}


def group(item: Item) -> str:
    """The servo that holds a section is listed with what it's held by: it's part of the joint, not of what's inside."""
    if item.on == "head" and item.part.kind != "screw" and (item.id.startswith("head_roll") or item.id in ("head_servo_mount", "head_bearing", "neck_blank_plug")):
        return "tilt servo, its holder and the bearing"
    if item.part.kind != "screw" and item.part.layer == "servo":
        return "servos, with their horns"
    return GROUPS[item.part.kind]


def sections(model: Robot):
    weights = {section["name"]: section["grams"] for section in simulation.sections(model).values()}
    for name, grams in weights.items():
        print(f"{grams:8.1f} g  {name}")
    print(f"{sum(weights.values()):8.1f} g  together, with all screws and wires\n")
    plastics = defaultdict(list)
    for item in model.items:
        if item.part.kind == "printed":
            plastics[item.part.material].append(item.part.grams)
    for name, grams in sorted(plastics.items(), key=lambda entry: -sum(entry[1])):
        print(f"{sum(grams):8.1f} g  {name}, {len(grams)} parts")


def one(model: Robot, section: str):
    groups = defaultdict(list)
    for item in model.items:
        if item.on == section:
            groups[group(item)].append(item)
    for name, items in groups.items():
        print(f"{sum(item.part.grams for item in items):7.1f} g  {name}")
        heavy = sorted(items, key=lambda item: -item.part.grams)
        shown = [f"{item.id} {item.part.grams:.1f}" for item in heavy if item.part.grams >= 1]
        light = len(items) - len(shown)
        print("           " + ", ".join(shown + [f"{light} lighter than 1 g"] * bool(light)))
    print(f"{sum(item.part.grams for items in groups.values() for item in items):7.1f} g  together. Wires that the model leads one by one count in the table of sections, not here")


def printed(model: Robot):
    parts, count = {}, defaultdict(int)
    for item in model.items:
        if item.part.kind == "printed":
            parts[item.part.id] = item.part
            count[item.part.id] += 1
    for part in sorted(parts.values(), key=lambda part: (part.material, -part.grams)):
        print(f"{part.grams:7.1f} g  {part.material:12} {shapes.build(part).bodies[0].color}  {part.id}" + f" x {count[part.id]}" * (count[part.id] > 1))


def screws(model: Robot):
    kinds = defaultdict(list)
    for item in model.items:
        if item.part.kind == "screw":
            kinds[item.part.name].append(item.id)
    for name, ids in sorted(kinds.items()):
        print(f"{len(ids):4}  {name}\n      {' '.join(ids)}")
    print(f"{sum(map(len, kinds.values())):4}  together, of {len(kinds)} kinds, washers included")


def measure():
    file = Path(trunk.__file__)
    text = file.read_text(encoding="utf-8")
    for name in trunk.PARTS:
        line = re.search(rf'("{name}": _printed\(.*, )([\d.]+)\),\n', text)
        volume = trunk.shape(name).volume / 1000
        new = f"{volume:.1f}" if volume >= 1 else f"{volume:.3g}"
        if abs(volume / float(line[2]) - 1) > 0.01:
            print(f"{name}: {line[2]} cm3 before, {new} now")
            text = text.replace(line[0], f"{line[1]}{new}),\n")
    file.write_text(text, encoding="utf-8", newline="\n")
    print(f"{file.name} has the volumes as drawn now. simulation.py --write brings them to the simulation.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    names = [body["id"] for body in joints.bodies()]
    parser.add_argument("section", nargs="?", choices=names, metavar="section", help=f"one of {', '.join(names)}")
    parser.add_argument("--printed", action="store_true")
    parser.add_argument("--screws", action="store_true")
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    if args.measure:
        return measure()
    model = robot()
    if args.section:
        one(model, args.section)
    if args.printed:
        printed(model)
    if args.screws:
        screws(model)
    if not (args.section or args.printed or args.screws):
        sections(model)


if __name__ == "__main__":
    main()
