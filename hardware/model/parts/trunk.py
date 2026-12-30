"""Our own trunk frame: hip carrier, front deck with its neck plate, back cage, battery cradle and battery bar. And the links in the neck.

hardware/body/frame/ draws them, in robot coordinates. Rounding their corners takes minutes, so the finished shapes are
kept in its _out folder and drawn again only when a file there changes.
"""

import sys
from functools import cache, partial
from importlib import import_module
from pathlib import Path

from core import Body, Part, Shape

FRAME = Path(__file__).parents[2] / "body" / "frame"
SOURCES = tuple(sorted(FRAME / f"{name}.py" for name in ("trunk_shapes", "trunk_bottom", "trunk_top_front", "trunk_top_back", "battery_cradle", "neck_links", "adapter_holder")))  # shapes.py draws the parts again when one of these changes
NYLON, ASA = "PA612-CF", "ASA"
WEIGHT = {NYLON: 1.03, ASA: 1.07}  # g/cm3
COLOR = {NYLON: "#2a2c30", ASA: "#17181a"}
DRAWN = {  # part: file that draws it, function
    "trunk_bottom": ("trunk_bottom", "build"),
    "trunk_top_front": ("trunk_top_front", "build"),
    "neck_plate": ("trunk_top_front", "neck_plate"),
    "adapter_holder": ("adapter_holder", "holder"),
    "trunk_top_back": ("trunk_top_back", "build"),
    "battery_cradle": ("battery_cradle", "cradle"),
    "battery_bar": ("battery_cradle", "bar"),
    **{name: ("neck_links", name) for name in ("neck_head_link", "nod_cheek", "head_neck_link", "head_yoke", "wire_tray")},
}


@cache
def shape(name: str):
    """The finished solid."""
    from build123d import import_step

    file, function = DRAWN[name]
    step = FRAME / "_out" / f"{name}.step"
    if not step.exists() or step.stat().st_mtime < max((FRAME / f"{f}.py").stat().st_mtime for f in ("trunk_shapes", "trunk_top_back", file)):
        sys.path.append(str(FRAME))
        import_module("trunk_shapes").save(name, getattr(import_module(file), function)())
    return import_step(str(step)).solids()[0]


def _printed(id: str, name: str, purpose: str, material: str, cm3: float) -> Part:
    return Part(
        id=id, name=name, kind="printed", layer="frame", purpose=purpose,
        bodies=partial(lambda: [Body(id, shape(id), COLOR[material], "plastic")]),
        shape=Shape("maker file", tolerance=0.2, note="Our own design, so this is the exact shape. Prints come out about 0.2 mm off."),
        grams=round(cm3 * WEIGHT[material], 1), material=material,
    )  # fmt: skip


# The volumes are checked in test_new_frame.py. The weight is for a solid print: every wall here is filled up by its loops.
PARTS = {
    "trunk_bottom": _printed("trunk_bottom", "Hip carrier", "The bottom of the body's frame. It holds the two bearings the legs hang from.", NYLON, 45.0),
    "trunk_top_front": _printed("trunk_top_front", "Front deck", "The front half of the body's frame. It holds the neck servo and both hip turn servos.", NYLON, 65.2),
    "neck_plate": _printed("neck_plate", "Neck plate", "Closes the neck servo's pocket in front. It takes the servo's push forward.", NYLON, 6.2),
    "adapter_holder": _printed("adapter_holder", "Servo board's holder", "Carries the servo board upright in front of the neck plate, and keeps its bare metal away from the carbon in that plate.", ASA, 3.1),
    "trunk_top_back": _printed("trunk_top_back", "Back cage", "The back half of the body's frame. It carries the battery cradle, the motion sensor and the power board, and shields the board from below.", ASA, 37.0),
    "battery_cradle": _printed("battery_cradle", "Battery cradle", "Holds the battery, the charging jack and the power switch, so the tail comes off without wires.", ASA, 48.4),
    "battery_bar": _printed("battery_bar", "Battery bar", "A fork that goes across behind the battery, past its wires, and keeps it in.", NYLON, 6.3),
    "neck_head_link": _printed("neck_head_link", "Nod and turn link", "Joins the servo that nods the head to the one that turns it. The whole head hangs on its post.", NYLON, 34.7),
    "nod_cheek": _printed("nod_cheek", "Nod cheek", "The right side of the nod and turn link. Take it off to get at the nod servo.", NYLON, 4.0),
    "head_neck_link": _printed("head_neck_link", "Turn and tilt link", "Joins the servo that turns the head to the one that tilts it.", NYLON, 15.9),
    "head_yoke": _printed("head_yoke", "Head yoke", "Goes round the post of the nod and turn link and holds the back of the head in its bearing.", NYLON, 19.1),
    "wire_tray": _printed("wire_tray", "Wire tray", "The head's wires lie in it in a flat loop that rolls along as the head turns.", ASA, 6.6),
}
