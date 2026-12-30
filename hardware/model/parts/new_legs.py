"""Our own legs, drawn in hardware/body/frame: hips.py, thighs.py, legs.py and feet.py. In robot coordinates."""

import sys
from functools import lru_cache, partial
from pathlib import Path

import numpy as np

from core import Body, Part, Shape
from parts import plastics

FRAME = Path(__file__).parents[2] / "body" / "frame"
DESIGN = FRAME.parent / "design"
STOCK = Path(__file__).parents[3] / "training" / "open_duck"
SOURCES = (*(FRAME / f"{name}.py" for name in ("outline", "hips", "thighs", "legs", "feet")), DESIGN / "design.py", DESIGN / "frame_spec.py")

WHITE, BLACK = "#e6e5e0", "#17181a"  # the design's two filaments
NYLON, ASA, TPU, SOFT_TPU = ((name, plastics.WEIGHT[name]) for name in (plastics.NYLON, plastics.ASA, plastics.TPU, plastics.SOFT_TPU))  # and grams per cubic centimeter

# name: what to call it, what it is for, plastic, color, cubic centimeters. test_new_legs.py keeps the last one honest.
PARTS = {
    "hip_bracket": ("Hip bracket", "Joins the servo that leans the leg to the one that swings it.", NYLON, BLACK, 57.6),
    "hip_lower": ("Lower hip block", "Holds the leg in the hip bearing, and the lower end of the servo that leans it.", NYLON, BLACK, 10.3),
    "thigh_outer_plate": ("Outer thigh plate", "Takes the leg's force from the hip swing servo, and carries the thigh cover.", NYLON, BLACK, 14.7),
    "thigh_inner_plate": ("Inner thigh plate", "Joins the hip to the knee servo on the inside.", NYLON, BLACK, 13.6),
    "thigh_spacer": ("Thigh spacer", "Keeps the two thigh plates apart.", NYLON, BLACK, 8.0),
    "shin_plate": ("Outer shin plate", "Joins the knee to the ankle servo on the outside, and guides the ankle's cable.", NYLON, BLACK, 10.8),
    "shin_inner_plate": ("Inner shin plate", "Takes the knee's force to the ankle servo.", NYLON, BLACK, 14.3),
    "shin_spacer": ("Shin spacer", "Keeps the two shin plates apart. Its length fits the leg to the servo's horns.", NYLON, BLACK, 8.4),
    "shin_guard": ("Shin guard", "The white armor of the lower leg. It also covers the ankle's cable.", ASA, WHITE, 3.8),
    "foot_plate": ("Foot plate", "The stiff base of the foot.", NYLON, BLACK, 24.5),
    "foot_outer_arm": ("Outer foot arm", "Joins the foot to the ankle servo's free horn.", NYLON, BLACK, 8.5),
    "foot_inner_arm": ("Inner foot arm", "Takes the ankle's force to the foot.", NYLON, BLACK, 11.7),
    "foot_shell": ("Foot cover", "The white top of the foot. It carries nothing.", ASA, WHITE, 13.2),
    "toe_cap": ("Toe cap", "The soft black tip of the foot.", SOFT_TPU, BLACK, 4.1),
    "sole": ("Sole", "Soft ribs that give way by 3 to 4 mm when the foot lands.", SOFT_TPU, BLACK, 5.9),
    "ankle_cap": ("Ankle cap", "Covers the ankle servo's plugs, and the cable where it turns up to the shin.", ASA, BLACK, 3.7),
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
    import hips
    import legs
    import thighs

    return hips.parts() | thighs.parts() | legs.parts() | feet.parts()


def _bodies(id: str) -> list[Body]:
    _, _, plastic, color, _ = PARTS[id.split("_", 1)[1]]
    return [Body(id, _drawn()[id], color, "rubber" if "TPU" in plastic[0] else "plastic")]


def part(side: str, name: str) -> Part:
    words, purpose, (plastic, density), _, volume = PARTS[name]
    return Part(
        f"new_{side}_{name}", f"{side.capitalize()} {words.lower()}", "printed", "shell" if plastic != NYLON[0] else "frame", purpose, partial(_bodies, f"{side}_{name}"),
        Shape("maker file", tolerance=0.2, note="Our own design, so this is the exact shape. Prints come out about 0.2 mm off."),
        plastics.cover(f"new_{side}_{name}") if plastic == ASA[0] else round(volume * density, 1), plastic,
    )  # fmt: skip


def soft_pad() -> Part:
    """Where a joint's travel ends: a thigh plate rests on this, so that plastic never meets plastic. Two pegs hold it in the plate."""

    def drawn() -> list[Body]:
        _drawn()
        import legs

        return [Body("soft_pad", legs.knee_pad(), BLACK, "rubber")]

    plastic, density = TPU
    note = "Our own design, so this is the exact shape."
    return Part("soft_pad", "Soft stop", "printed", "frame", "Softens the blow when a joint reaches the end of its travel.", drawn, Shape("maker file", tolerance=0.2, note=note), round(0.18 * density, 1), plastic)
