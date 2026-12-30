"""The printed parts of our own shell, from hardware/body/design, already in robot coordinates. parts/trunk.py has our
own frame."""

import sys
import tomllib
from functools import lru_cache, partial
from pathlib import Path

from core import Body, Part, Shape
from parts.plastics import ASA, PLA, WEIGHT

BODY = Path(__file__).parents[2] / "body"
DESIGN = BODY / "design"
SOURCES = (DESIGN / "design.py", DESIGN / "kit.py", *sorted((DESIGN / "frame").glob("*.brep")))

WHITE, BLACK = "#e6e5e0", "#17181a"  # the design's two filaments

# Which function of design.py draws a part, by how its name starts.
DRAWN_BY = {
    ("trunk_", "pan_", "battery_latch", "neck_collar"): "trunk",
    ("neck_yoke",): "neck",
    ("left_",): "left_leg",
    ("right_",): "right_leg",
}

# What may stand in the room a part needs: the tail is off whenever somebody changes the fuse or one of these two plugs.
FINE_IN = {("power_board", room): ("trunk_tail",) for room in ("tail plug and its latch", "head plug and its latch", "fingers on the fuse")}
FINE_IN |= {("servo_adapter", "servo plug 2"): ("adapter_blank_plug",)}  # that is the plug
# The hip turn servos are plugged in with the neck upright. Bent forward by more than 30 degrees, its cover stands over the plugs, but doesn't touch them: test_hips.py
FINE_IN |= {("left_hip_yaw_servo", "plug a"): ("neck_yoke_left",), ("right_hip_yaw_servo", "plug b"): ("neck_yoke_right",)}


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
def _section(function: str) -> dict:
    drawn = {}
    space = _design()

    def keep(name, body, shape, color, finish="plastic"):
        drawn[name] = max(shape.solids(), key=lambda solid: solid.volume), color, finish

    space["put"] = keep
    space[function]()
    return drawn


def _drawn_by(name: str) -> str:
    return next(f for starts, f in DRAWN_BY.items() if name.startswith(starts))


def _ours(name: str) -> list[Body]:
    solid, color, finish = _section(_drawn_by(name))[name]
    return [Body(name, solid, color, finish)]


# What body.toml doesn't have, because the simulated robot still wears our first body. In grams of PLA, worked out as export.py does it
GRAMS = {"neck_yoke_left": 15.0, "neck_yoke_right": 15.0}


@lru_cache
def _weights() -> dict:
    return tomllib.loads((BODY / "body.toml").read_text(encoding="utf-8"))["part"]


def ours(id: str, name: str, purpose: str) -> Part:
    """A part from hardware/body/design. Its shape is already in robot coordinates."""
    return Part(
        id=id,
        name=name,
        kind="printed",
        layer="shell",
        purpose=purpose,
        bodies=partial(_ours, id),
        shape=Shape("maker file", tolerance=0.2, note="Our own design, so this is the exact shape. Prints come out about 0.2 mm off."),
        grams=round((GRAMS.get(id) or _weights()[id]["grams"]) * WEIGHT[ASA] / PLA, 1),
        material=ASA,
    )
