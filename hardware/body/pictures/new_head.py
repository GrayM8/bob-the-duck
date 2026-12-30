# /// script
# requires-python = "==3.13.*"
# dependencies = ["bpy==5.3.1", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0", "pillow==13.0.0"]
# ///
"""Photos of the new head, saved in _out/new_head/. Build it first with ../design/new_head.py.

    uv run new_head.py                      # the whole robot, the head and its details, and one sheet
    uv run new_head.py --shots head corner  # only these
    uv run new_head.py --head today         # today's head, from the same angles
    uv run new_head.py --samples 40         # quicker and grainier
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

BUILT = OUT.parents[1] / "design" / "_out"
HEADS = {"today": "Today's head", "new_head": "New head"}
FINISHES.update(board=(0.55, 0, 0.4), satin=(0.3, 0, 0.45), glow=(0.3, 0, 0.4))

STAND = {"neck_pitch": 0.05, "head_pitch": -0.1}
LOOKING = {"neck_pitch": 0.15, "head_pitch": -0.24, "head_yaw": 0.3, "head_roll": 0.16}
SHOTS = {
    "front": (Shot(0, 5, (-0.02, 0, 0.25), 1.5, 82, (1200, 1500)), STAND),
    "three-quarter": (Shot(36, 9, (-0.01, 0, 0.25), 1.35, 78, (1400, 1500)), LOOKING),
    "side": (Shot(90, 5, (-0.03, 0, 0.25), 1.5, 82, (1200, 1500)), STAND),
    "head": (Shot(30, 10, (0.045, 0, 0.375), 0.85, 92, (1400, 1000), blur=11), STAND),
    "head-front": (Shot(0, 3, (0.045, 0, 0.375), 0.85, 92, (1400, 1000), blur=11), STAND),
    "head-above": (Shot(24, 34, (0.035, 0, 0.375), 0.85, 88, (1400, 1000), blur=11), STAND),
    "head-back": (Shot(215, 24, (-0.0, 0, 0.375), 0.85, 88, (1400, 1000), blur=11), STAND),
    "head-side": (Shot(90, 3, (0.0, 0, 0.385), 0.85, 88, (1400, 800), blur=11), {}),
    "corner": (Shot(30, 10, (0.075, 0.062, 0.388), 0.85, 205, (1400, 1180), blur=16), STAND),
    "corner-straight": (Shot(90, 45, (0.045, 0.086, 0.395), 0.85, 190, (1400, 1000), blur=16), {}),
}


# --- The eyes


def glass():
    """A screen that is switched off: smooth black glass, with a soft light patch of the room along its upper edge."""
    name = "blank eye"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    look = bpy.data.materials.new(name)
    nodes, links = look.node_tree.nodes, look.node_tree.links
    face = nodes["Principled BSDF"]
    face.inputs["Base Color"].default_value = linear("#050506")
    face.inputs["Roughness"].default_value = 0.04
    face.inputs["Specular IOR Level"].default_value = 0.6
    where = nodes.new("ShaderNodeUVMap")
    turn = nodes.new("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value[2] = math.radians(24)
    split = nodes.new("ShaderNodeSeparateXYZ")
    fade = nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHERSTEP"
    fade.inputs["From Min"].default_value, fade.inputs["From Max"].default_value = 0.35, 1.25
    fade.inputs["To Max"].default_value = 0.065
    links.new(where.outputs["UV"], turn.inputs["Vector"])
    links.new(turn.outputs["Vector"], split.inputs["Vector"])
    links.new(split.outputs["Y"], fade.inputs["Value"])
    links.new(fade.outputs["Result"], face.inputs["Emission Strength"])
    face.inputs["Emission Color"].default_value = (0.86, 0.92, 1, 1)
    return look


def eye(middle, radius: float):
    """The round front of an eye screen, in mm."""
    around = np.linspace(0, 2 * np.pi, 128, endpoint=False)
    points = [(middle[0], middle[1] + radius * math.cos(a), middle[2] + radius * math.sin(a)) for a in around]
    thing = add("eye", (np.array(points) / 1000).tolist(), [tuple(range(128))], glass())
    uv = thing.data.uv_layers.new(name="UVMap")
    for loop, a in zip(uv.data, around):
        loop.uv = 0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)
    return thing


# --- The robot with a new head


def dress(robot: Robot, name: str):
    """Take today's head off and put the new one on. Its bought parts come from the same models."""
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
        blank = eye((94.85, side * 51, 207.5), 16.9) if name == "today" else eye((107.83, side * 58, 208.5), 18.15)
        robot.parts.append((blank, "head", Matrix()))


FRAME = ("head_bearing", "head_servo_mount", "head_roll")  # what stays of the head


def smooth(thing):
    """Round faces look round, edges stay sharp."""
    thing.data.shade_smooth()
    thing.data.set_sharp_from_angle(angle=math.radians(32))


def shoot(model, name: str, shot_name: str, samples: int, out: Path):
    shot, pose = SHOTS[shot_name]
    start(samples, shot.size)
    robot = Robot(model)
    dress(robot, name)
    robot.stand(model, **pose)
    sheet, rig = backdrop(), lights()
    sheet.rotation_euler[2] = math.radians(shot.around)
    rig.rotation_euler[2] = math.radians(shot.around - 35)
    look_from(camera(shot.lens, shot.blur), shot.around, shot.up, shot.target, shot.away)
    path = out / f"{name}-{shot_name}.jpg"
    render(path)
    return path


def sheet(out: Path, heads=("today", "new_head"), rows=("head", "head-front", "three-quarter")):
    """Both heads side by side, at the same angle and in the same light."""
    from PIL import Image, ImageDraw, ImageFont

    wide, edge, title = 1300, 24, 86
    pictures = [[Image.open(out / f"{name}-{row}.jpg") for name in heads] for row in rows]
    tall = [wide * row[0].height // row[0].width for row in pictures]
    page = Image.new("RGB", (len(heads) * (wide + edge) + edge, title + sum(tall) + edge * len(rows)), "#f2f0ec")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(46)
    top = title
    for row, height in zip(pictures, tall):
        for i, picture in enumerate(row):
            page.paste(picture.resize((wide, height), Image.LANCZOS), (edge + i * (wide + edge), top))
        top += height + edge
    for i, name in enumerate(heads):
        draw.text((edge + i * (wide + edge) + 6, 18), HEADS[name], font=font, fill="#222222")
    page.save(out / "sheet.jpg", quality=93)
    return out / "sheet.jpg"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--head", choices=HEADS, default="new_head")
    parser.add_argument("--shots", nargs="+", choices=SHOTS)
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--out", type=Path, default=OUT / "new_head")
    args = parser.parse_args()
    model = sim.build_model(sim.our_robot())
    out = args.out.resolve()
    scene.export_model = cache(scene.export_model)  # once is enough
    for shot in args.shots or SHOTS:
        print(shoot(model, args.head, shot, args.samples, out), flush=True)
    if not args.shots and args.head == "new_head":
        for shot in ("head", "head-front", "three-quarter"):
            shoot(model, "today", shot, args.samples, out)
        print(sheet(out))


if __name__ == "__main__":
    main()
