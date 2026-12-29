"""The printed parts: our own shell from hardware/body/design, and the frame parts of the published
Open Duck Mini v2 and two community mods. All of them are already in robot coordinates or in the
coordinates of their published file."""

import sys
import tomllib
from dataclasses import replace
from functools import lru_cache, partial
from pathlib import Path

import numpy as np

from core import Body, Part, Shape

BODY = Path(__file__).parents[2] / "body"
DESIGN = BODY / "design"
STOCK = Path(__file__).parents[3] / "training" / "open_duck"
SOURCES = (DESIGN / "design.py", DESIGN / "kit.py", *sorted((DESIGN / "frame").glob("*.brep")))
OPEN_DUCK = "https://github.com/apirrone/Open_Duck_Mini"

WHITE, BLACK = "#e6e5e0", "#17181a"  # the design's two filaments

# Which function of design.py draws a part, by how its name starts.
DRAWN_BY = {
    ("head_", "lens_", "sensor_", "antenna_"): "head",
    ("battery_cradle", "battery_bar", "trunk_top_back", "charging_jack", "switch_board"): "power",
    ("trunk_", "pan_", "battery_latch", "neck_collar"): "trunk",
    ("neck_yoke",): "neck",
    ("left_",): "left_leg",
    ("right_",): "right_leg",
}
MODS = {
    "bearing_mount": "Justin Andrews' park-style head mod",
    "trunk_top_back": "Jaime Machuca's mods, with four screw holes of ours",
    "trunk_top_front": "Jaime Machuca's mods",
    "trunk_bottom": "Jaime Machuca's mods",
    "left_shin_plate": "Jaime Machuca's mods",
    "right_shin_plate": "Jaime Machuca's mods",
}


@lru_cache
def _design() -> dict:
    """design.py's own functions, without the part at its end that starts the simulation."""
    sys.path.append(str(DESIGN))
    text = (DESIGN / "design.py").read_text(encoding="utf-8").split("\nSECTIONS = ")[0]
    space = {"__file__": str(DESIGN / "design.py"), "__name__": "design"}
    exec(compile(text, str(DESIGN / "design.py"), "exec"), space)
    if not Path("C:/Windows/Fonts/bahnschrift.ttf").exists():  # elsewhere the "02" gets a plain font
        text_shape = space["Text"]
        space["Text"] = lambda words, font_size, font_path: text_shape(words, font_size=font_size)
    return space


@lru_cache
def _section(function: str, new: bool = False) -> dict:
    drawn = {}
    space = _design()

    def keep(name, body, shape, color, finish="plastic"):
        drawn[name] = max(shape.solids(), key=lambda solid: solid.volume), color, finish

    space["put"] = keep
    space[function](*([True] if new else []))
    return drawn


def _drawn_by(name: str) -> str:
    return next(f for starts, f in DRAWN_BY.items() if name.startswith(starts))


def _ours(name: str, new: bool = False) -> list[Body]:
    if name in MODS and name != "trunk_top_back":
        solid, color, finish = _design()["kit"].solid(name), BLACK, "plastic"
    else:
        solid, color, finish = _section(_drawn_by(name), new)[name]
    return [Body(name, solid, color, finish)]


def _stock(file: str, color: str, finish: str) -> list[Body]:
    import trimesh

    mesh = trimesh.load(STOCK / f"{file}.stl")
    return [Body(file, (np.array(mesh.vertices) * 1000, np.array(mesh.faces)), color, finish)]


@lru_cache
def _weights() -> dict:
    return tomllib.loads((BODY / "body.toml").read_text(encoding="utf-8"))["part"]


def ours(id: str, name: str, purpose: str) -> Part:
    """A part from hardware/body/design. Its shape is already in robot coordinates."""
    by = MODS.get(id)
    return Part(
        id=id,
        name=name,
        kind="printed",
        layer="frame" if by or id in ("battery_cradle", "battery_bar") else "shell",
        purpose=purpose,
        bodies=partial(_ours, id),
        shape=Shape(
            "maker file",
            link=OPEN_DUCK if by else "",
            tolerance=0.2,
            note=f"From {by}." if by else "Our own design, so this is the exact shape. Prints come out about 0.2 mm off.",
        ),
        grams=_weights()[id]["grams"],
        material="TPU" if "toe_cap" in id else "PLA",
    )


def only_new(id: str, name: str, purpose: str, grams: float) -> Part:
    """A part that only the next version of the body has."""
    return replace(ours("neck_yoke", name, purpose), id=f"{id}_new", bodies=partial(_ours, id, True), grams=grams)


def next_version(part: Part) -> Part:
    """The same part as the next version of the body has it (design.py --new), or the part itself if nothing changes."""
    if part.id in MODS or part.id.endswith("_new") or getattr(part.bodies, "func", None) is not _ours or _drawn_by(part.id) not in ("trunk", "neck", "left_leg", "right_leg"):
        return part
    return replace(part, id=f"{part.id}_new", bodies=partial(_ours, part.id, True))


def stock(id: str, file: str, name: str, purpose: str, grams: float, material="PLA", color=BLACK, finish="plastic") -> Part:
    """A printed part of the published robot, in the coordinates of its own file."""
    return Part(
        id=id,
        name=name,
        kind="printed",
        layer="frame",
        purpose=purpose,
        bodies=partial(_stock, file, color, finish),
        shape=Shape("maker file", OPEN_DUCK, 0.2, "The published Open Duck Mini v2 part. Weight estimated from its volume."),
        grams=grams,
        material=material,
    )
