"""Our own lower legs and feet, drawn in hardware/body/frame/legs.py and feet.py. In robot coordinates."""

import sys
from functools import lru_cache, partial
from pathlib import Path

import numpy as np

from core import Body, Part, Shape

FRAME = Path(__file__).parents[2] / "body" / "frame"
DESIGN = FRAME.parent / "design"
STOCK = Path(__file__).parents[3] / "training" / "open_duck"
SOURCES = (*(FRAME / f"{name}.py" for name in ("outline", "legs", "feet")), DESIGN / "design.py", DESIGN / "frame_spec.py")

WHITE, BLACK = "#e6e5e0", "#17181a"  # the design's two filaments
NYLON, ASA, TPU, SOFT_TPU = ("carbon nylon (PA612-CF15)", 1.03), ("ASA", 1.07), ("TPU", 1.21), ("soft TPU (85A)", 1.2)  # and grams per cubic centimeter

# name: what to call it, what it is for, plastic, color, cubic centimeters. test_new_legs.py keeps the last one honest.
PARTS = {
    "shin_plate": ("Outer shin plate", "Joins the knee to the ankle servo on the outside, and guides the ankle's wires.", NYLON, BLACK, 10.8),
    "shin_inner_plate": ("Inner shin plate", "Takes the knee's force to the ankle servo.", NYLON, BLACK, 14.3),
    "shin_spacer": ("Shin spacer", "Keeps the two shin plates apart. Its length fits the leg to the servo's horns.", NYLON, BLACK, 8.4),
    "shin_guard": ("Shin guard", "The white armor of the lower leg. It also covers the ankle's wires.", ASA, WHITE, 3.9),
    "foot_plate": ("Foot plate", "The stiff base of the foot.", NYLON, BLACK, 24.5),
    "foot_outer_arm": ("Outer foot arm", "Joins the foot to the ankle servo's free horn.", NYLON, BLACK, 8.5),
    "foot_inner_arm": ("Inner foot arm", "Takes the ankle's force to the foot.", NYLON, BLACK, 11.7),
    "foot_shell": ("Foot cover", "The white top of the foot. It carries nothing.", ASA, WHITE, 13.2),
    "toe_cap": ("Toe cap", "The soft black tip of the foot.", TPU, BLACK, 4.1),
    "sole": ("Sole", "Soft ribs that give way by 3 to 4 mm when the foot lands.", SOFT_TPU, BLACK, 6.7),
    "ankle_cap": ("Ankle cap", "Covers the ankle servo's plugs, and the wires where they turn up to the shin.", ASA, BLACK, 3.7),
}  # fmt: skip


def mirror(solid):
    """The same shape on the robot's other side."""
    if isinstance(solid, tuple):
        points, faces = solid
        return points * [1, -1, 1], faces[:, ::-1]
    from build123d import Plane
    from build123d import mirror as flip

    return flip(solid, about=Plane.XZ)


@lru_cache
def _drawn() -> dict:
    sys.path.insert(0, str(FRAME))
    import feet
    import legs

    return legs.parts() | feet.parts()


def _bodies(id: str) -> list[Body]:
    _, _, plastic, color, _ = PARTS[id.split("_", 1)[1]]
    return [Body(id, _drawn()[id], color, "rubber" if "TPU" in plastic[0] else "plastic")]


def part(side: str, name: str) -> Part:
    words, purpose, (plastic, density), _, volume = PARTS[name]
    return Part(
        f"new_{side}_{name}", f"{side.capitalize()} {words.lower()}", "printed", "shell" if plastic != NYLON[0] else "frame", purpose, partial(_bodies, f"{side}_{name}"),
        Shape("maker file", tolerance=0.2, note="Our own design, so this is the exact shape. Prints come out about 0.2 mm off."), round(volume * density, 1), plastic,
    )  # fmt: skip


def _stock(file: str, at: tuple, side: str, color: str, finish: str) -> list[Body]:
    import trimesh

    mesh = trimesh.load(STOCK / f"{file}.stl")
    solid = np.array(mesh.vertices) * 1000 + at, np.array(mesh.faces)
    return [Body(file, mirror(solid) if side == "left" else solid, color, finish)]


def stock(side: str, name: str, file: str, at: tuple, words: str, purpose: str, grams: float, material="PLA", finish="plastic") -> Part:
    """A part of the published robot, `at` its place in the right leg. The left leg gets its mirror image."""
    note = "The published Open Duck Mini v2 part" + (", mirrored" if side == "left" else "") + ". Weight estimated from its volume."
    return Part(
        f"new_{side}_{name}", f"{side.capitalize()} {words.lower()}", "printed", "frame", purpose, partial(_stock, file, at, side, BLACK, finish),
        Shape("maker file", "https://github.com/apirrone/Open_Duck_Mini", 0.2, note), grams, material,
    )  # fmt: skip
