# /// script
# requires-python = "==3.13.*"
# dependencies = ["bpy==5.3.1", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0", "pillow==13.0.0"]
# ///
"""Photos of the faces to choose from, saved in _out/faces/. Build them first with ../design/faces.py.

    uv run faces.py                    # every face from the front, three quarters and the side, and one sheet
    uv run faces.py duck --shots head  # only this face, only this picture
    uv run faces.py --samples 40       # quicker and grainier
    uv run faces.py calm --off         # with the eyes switched off
"""

import argparse
import math
import pickle
from functools import cache
from pathlib import Path

import bpy
import numpy as np
import scene
from photo import Shot
from mathutils import Matrix
from scene import FINISHES, OUT, Robot, add, backdrop, camera, lights, linear, look_from, material, render, sim, start

BUILT = OUT.parents[1] / "design" / "_out" / "faces"
NAMES = {"today": "Today's head", "calm": "1  Calm", "visor": "2  Visor", "duck": "3  Duck"}
FINISHES.update(board=(0.55, 0, 0.4), satin=(0.3, 0, 0.45), glow=(0.3, 0, 0.4))

STAND = {"neck_pitch": 0.05, "head_pitch": -0.1}
LOOKING = {"neck_pitch": 0.15, "head_pitch": -0.24, "head_yaw": 0.3, "head_roll": 0.16}
SHOTS = {
    "front": (Shot(0, 5, (-0.02, 0, 0.25), 1.5, 82, (1200, 1500)), STAND),
    "three-quarter": (Shot(36, 9, (-0.01, 0, 0.25), 1.35, 78, (1400, 1500)), LOOKING),
    "side": (Shot(90, 5, (-0.03, 0, 0.25), 1.5, 82, (1200, 1500)), STAND),
    "head": (Shot(30, 10, (0.045, 0, 0.375), 0.85, 92, (1400, 1000), blur=11), STAND),
    "head-front": (Shot(0, 3, (0.045, 0, 0.375), 0.85, 92, (1400, 1000), blur=11), STAND),
    "head-back": (Shot(215, 24, (-0.0, 0, 0.375), 0.85, 88, (1400, 1000), blur=11), STAND),
}


# --- The eyes


def eye_picture(side: int, size=466):
    """What an eye screen shows: a big black pupil, an iris lit from below, and two glints. Looks a little inward."""
    y, x = np.mgrid[1 : -1 : size * 1j, -1 : 1 : size * 1j]
    middle = 0.05 * side
    r = np.hypot(x - middle, y)

    def soft(distance, edge, width):
        return np.clip((edge - distance) / width + 0.5, 0, 1)

    iris = soft(r, 0.80, 0.03) - soft(r, 0.60, 0.10)
    glow = iris * (0.02 + 0.8 * np.clip(0.5 - 0.62 * y / 0.78, 0, 1) ** 2.4)
    for right, up, wide, strength in ((-0.21, 0.25, 0.16, 1.0), (0.2, -0.12, 0.06, 0.5)):
        glow = np.maximum(glow, strength * soft(np.hypot(x - middle - right, y - up), wide, 0.03))
    pixels = np.ones((size, size, 4), np.float32)
    pixels[..., :3] = glow[..., None] * np.array([1.0, 0.92, 0.80])
    return pixels[::-1]


def eye(middle, side: int, on: bool):
    """The round screen itself: black glass that glows where the picture is."""
    around = np.linspace(0, 2 * np.pi, 128, endpoint=False)
    points = [(middle[0], middle[1] + 16.87 * math.cos(a), middle[2] + 16.87 * math.sin(a)) for a in around]
    look = material("#050506", "glass").copy()
    if on:
        nodes, links = look.node_tree.nodes, look.node_tree.links
        image = bpy.data.images.new(f"eye {side}", 466, 466, float_buffer=True)
        image.colorspace_settings.name = "Non-Color"
        image.pixels.foreach_set(eye_picture(side).ravel())
        picture = nodes.new("ShaderNodeTexImage")
        picture.image = image
        links.new(picture.outputs["Color"], nodes["Principled BSDF"].inputs["Emission Color"])
        nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.2
    thing = add(f"eye {side}", (np.array(points) / 1000).tolist(), [tuple(range(128))], look)
    uv = thing.data.uv_layers.new(name="uv")
    for loop, a in zip(uv.data, around):
        loop.uv = 0.5 - 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)
    return thing


# --- The robot with a new head


def dress(robot: Robot, name: str, on=True):
    """Take today's head off and put this face's head on. Its bought parts come from the same models."""
    if name != "today":
        for part in list(robot.parts):
            if part[1].endswith("_antenna") or part[1] == "head" and not part[0].name.startswith(FRAME):
                bpy.data.objects.remove(part[0])
                robot.parts.remove(part)
        for part, piece in pickle.load(open(BUILT / f"{name}.pkl", "rb")).items():
            if part.endswith("lit circle"):
                continue
            finish = piece["finish"] if piece["finish"] in FINISHES else "plastic"
            thing = add(part, (piece["v"] / 1000).tolist(), piece["f"].tolist(), material(piece["color"], finish))
            smooth(thing)
            robot.parts.append((thing, piece["body"], Matrix()))
    for side in (1, -1):
        middle = (94.85, side * 51, 207.5) if name == "today" else (102.23, side * 58, 208.5)
        robot.parts.append((eye(middle, side, on), "head", Matrix()))


FRAME = ("head_bearing", "head_servo_mount", "head_roll")  # what stays of the head


def smooth(thing):
    """Round faces look round, edges stay sharp."""
    thing.data.shade_smooth()
    thing.data.set_sharp_from_angle(angle=math.radians(32))


def shoot(model, name: str, shot_name: str, samples: int, out: Path, on=True):
    shot, pose = SHOTS[shot_name]
    start(samples, shot.size)
    robot = Robot(model)
    dress(robot, name, on)
    robot.stand(model, **pose)
    sheet, rig = backdrop(), lights()
    sheet.rotation_euler[2] = math.radians(shot.around)
    rig.rotation_euler[2] = math.radians(shot.around - 35)
    look_from(camera(shot.lens, shot.blur), shot.around, shot.up, shot.target, shot.away)
    path = out / f"{name}-{shot_name}{'' if on else '-off'}.jpg"
    render(path)
    return path


def sheet(out: Path, names, rows=("head", "head-front", "three-quarter")):
    """All faces side by side, at the same angle and in the same light."""
    from PIL import Image, ImageDraw, ImageFont

    wide, edge, title = 900, 24, 86
    pictures = [[Image.open(out / f"{name}-{row}.jpg") for name in names] for row in rows]
    tall = [wide * row[0].height // row[0].width for row in pictures]
    page = Image.new("RGB", (len(names) * (wide + edge) + edge, title + sum(tall) + edge * len(rows)), "#f2f0ec")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(46)
    top = title
    for row, height in zip(pictures, tall):
        for i, picture in enumerate(row):
            page.paste(picture.resize((wide, height), Image.LANCZOS), (edge + i * (wide + edge), top))
        top += height + edge
    for i, name in enumerate(names):
        draw.text((edge + i * (wide + edge) + 6, 18), NAMES[name], font=font, fill="#222222")
    page.save(out / "sheet.jpg", quality=93)
    return out / "sheet.jpg"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("faces", nargs="*", metavar="face", help=", ".join(NAMES))
    parser.add_argument("--shots", nargs="+", choices=SHOTS)
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--off", action="store_true", help="eyes switched off")
    parser.add_argument("--out", type=Path, default=OUT / "faces")
    args = parser.parse_args()
    model = sim.build_model(sim.our_robot())
    out = args.out.resolve()
    scene.export_model = cache(scene.export_model)  # once is enough
    for name in args.faces or NAMES:
        for shot in args.shots or [s for s in SHOTS if name != "today" or s in ("head", "head-front", "three-quarter")]:
            print(shoot(model, name, shot, args.samples, out, not args.off), flush=True)
    if not args.faces and not args.shots:
        print(sheet(out, list(NAMES)))


if __name__ == "__main__":
    main()
