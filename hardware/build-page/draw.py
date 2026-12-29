"""Redraws the robot on the build page from the 3D model, seen from the front and from its left.

    cd hardware/model
    uv run ../build-page/draw.py            # writes the two views into index.html

Every part of the model is drawn as its outline, crouching a little, in the same scale and place as
before. So the wires and numbers in the page's script still line up unless parts moved. If they
did, move those too. NUMBERS says which number in the page's list each part belongs to.
"""

import sys
from fnmatch import fnmatch
from pathlib import Path

import manifold3d
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "model"))
import check  # noqa: E402
import joints  # noqa: E402
import shapes  # noqa: E402
from cut import VIEWS  # noqa: E402
from robot import robot  # noqa: E402

sys.path.insert(0, str(joints.TRAINING))
from sim import HOME  # noqa: E402

PAGE = HERE / "index.html"
SCALE = 1.7  # page units for one mm
MIDDLE = {"front": 260, "side": 230.6}  # where the base point is on the page, from the left
BASE = 578  # and from the top
DETAIL = 0.15  # mm an outline may be off

# The number in the page's list, and how the page's style sheet draws it. The first match counts.
NUMBERS = {
    "*_antenna_servo": (1, "pt sv"),
    "*_antenna": (1, "shell dk"),
    "*_antenna_hub": (1, "shell dk"),
    "computer": (2, "pt"),
    "regulator": (3, "pt"),
    "camera": (4, "pt"),
    "depth_sensor": (4, "pt"),
    "*_microphone": (5, "pt"),
    "*_eye": (6, "pt clear"),
    "*_eye_glass": (6, "pt clear"),
    "speaker*": (7, "pt"),
    "neck_pitch_servo": (8, "pt sv"),
    "head_*_servo": (8, "pt sv"),
    "*_bearing": (9, "pt"),
    "servo_adapter": (10, "pt"),
    "motion_sensor": (11, "pt"),
    "battery": (12, "pt"),
    "charging_jack": (13, "pt"),
    "jack_nut": (13, "pt"),
    "power_switch": (14, "pt"),
    "right_*_servo": (15, "pt sv"),
    "left_*_servo": (16, "pt sv"),
    "*_sole": (17, "pt sole"),
}
SHELL = 18
# On the page but not in the model yet: the battery's plug and fuse, and the foot switches.
STILL_BY_HAND = {
    "front": """<rect class="pt" data-c="14" x="246" y="536" width="28" height="14" rx="3"/>
<rect class="pt open" data-c="17" x="373.6" y="819" width="28" height="9" rx="2"/>
<rect class="pt open" data-c="17" x="118.4" y="819" width="28" height="9" rx="2"/>""",
    "side": """<rect class="pt" data-c="14" x="456" y="536" width="22" height="16" rx="3"/>
<rect class="pt open" data-c="17" x="233" y="817.1" width="25.7" height="9.1" rx="2"/>
<rect class="pt open" data-c="17" x="307.1" y="816" width="25.7" height="9.1" rx="2"/>""",
}


def shell_look(item, color: str) -> str:
    bright = sum(int(color[i : i + 2], 16) for i in (1, 3, 5)) / 3 > 128
    look = "shell" if bright else "shell pad" if item.id.startswith("head_pad") else "shell dk"
    return look + (" th" if item.area.endswith("leg") else "")


def outline(solid: check.Solid, view: str, move, simple: bool) -> tuple[str, float]:
    """What the part covers on the page, as an SVG path without its holes, and how big that is.
    A simple one goes straight around all its plugs and pins."""
    turn, shift = move
    flats = []
    for points, faces in solid.pieces:
        points = ((points @ turn.T + shift) @ VIEWS[view].T).astype(np.float32)
        piece = manifold3d.Manifold(manifold3d.Mesh(points, faces.astype(np.uint32)))
        flats.append(piece.project())
    flat = manifold3d.CrossSection.batch_boolean(flats, manifold3d.OpType.Add)
    flat = (flat.hull() if simple else flat).simplify(DETAIL)
    path = ""
    for ring in flat.to_polygons():
        x, y = np.array(ring).T
        if np.sum(x * np.roll(y, -1) - y * np.roll(x, -1)) / 2 < 1:  # a hole, or next to nothing
            continue
        x, y = MIDDLE[view] + SCALE * x, BASE - SCALE * y
        path += "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in zip(x, y, strict=True)) + "Z"
    return path.replace(".0 ", " ").replace(".0L", "L").replace(".0Z", "Z"), flat.area()


def drawn(view: str, solids: list[check.Solid]) -> str:
    toward = VIEWS[view][2]
    moves = joints.pose({joint: float(np.degrees(angle)) for joint, angle in HOME.items()})
    shells, parts = [], []
    for solid in solids:
        item = solid.item
        if view == "side" and item.id.startswith("right_") and item.on != "head":
            continue  # hidden behind the left one
        known = next((value for name, value in NUMBERS.items() if fnmatch(item.id, name)), None)
        if known is None and item.part.layer != "shell":
            continue  # frame, screws and horns would only clutter it
        number, look = known or (SHELL, shell_look(item, shapes.build(item.part).bodies[0].color))
        shell = look.startswith("shell")
        path, area = outline(solid, view, moves[item.on], simple=not shell)
        line = f'<path class="{look}" data-c="{number}" d="{path}"/>'
        if shell:
            shells.append(((solid.corners @ toward).max(), line))  # the farthest from you first
        else:
            parts.append((-area, line))  # small ones on top, so you can still tap them
    lines = [line for _, line in sorted(shells) + sorted(parts)]
    return "\n".join([*lines, STILL_BY_HAND[view]])


def main():
    items = [item for item in robot().items if item.part.kind != "wire"]
    solids = [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in items]
    page = PAGE.read_text(encoding="utf-8")
    start, end = page.index('<g id="vf">'), page.index('<g id="wires">')
    front, side = (drawn(view, solids).replace("\n", "\n        ") for view in ("front", "side"))
    drawing = f"""<g id="vf">
        {front}
      </g>
      <g id="vs" hidden>
        {side}
      </g>
      """
    PAGE.write_text(page[:start] + drawing + page[end:], encoding="utf-8", newline="\n")
    print(f"Redrew {PAGE}: {len(drawing) / 1000:.0f} kB of drawing")


if __name__ == "__main__":
    main()
