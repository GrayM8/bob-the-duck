"""The studio that photo.py and film.py share: the robot, its materials, the floor and the lights.

This is Blender as a Python package, so there is nothing else to install. The robot comes from
hardware/model, with every part that is modeled so far.
"""

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).parent
OUT = HERE / "_out"  # not in git
MODEL = HERE.parents[1] / "model"
sys.path[:0] = [str(HERE.parents[2] / "training"), str(MODEL)]
import sim  # noqa: E402
from parts.head_shell import EYE  # noqa: E402
from sim_shapes import Mover, straight  # noqa: E402

SAND, LINES, HAZE = "#cfc6b8", "#a79c8c", "#d3cabd"
FINISHES = {  # roughness, metal or not, shine
    "plastic": (0.42, 0, 0.4),
    "matte": (0.75, 0, 0.25),
    "metal": (0.32, 1, 0.5),
    "rubber": (0.85, 0, 0.2),
    "glass": (0.08, 0, 0.6),
    "board": (0.4, 0, 0.5),
    "glow": (0.3, 0, 0.5),
}


def start(samples: int, size: tuple[int, int]):
    """An empty scene, drawn by the graphics card if there is one that Blender can use."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    settings = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            settings.compute_device_type = kind
        except TypeError:  # not on this system
            continue
        settings.get_devices()
        cards = [device for device in settings.devices if device.type == kind]
        if cards:
            for device in settings.devices:
                device.use = device in cards
            scene.cycles.device = "GPU"
            scene.cycles.denoising_use_gpu = True  # seven times faster a picture
            break
    else:
        print("No graphics card found, so this will be slow. Fewer --samples help.")
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.25
    return scene


def linear(color: str) -> tuple:
    """A color like "#cfc6b8" the way Blender wants it."""
    parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts), 1)


def material(color: str, finish: str = "plastic"):
    name = f"{finish} {color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    new = bpy.data.materials.new(name)
    nodes, links = new.node_tree.nodes, new.node_tree.links
    look = nodes["Principled BSDF"]
    rough, metal, shine = FINISHES[finish]
    look.inputs["Base Color"].default_value = linear(color)
    look.inputs["Roughness"].default_value = rough
    look.inputs["Metallic"].default_value = metal
    look.inputs["Specular IOR Level"].default_value = shine
    if finish == "glow":
        look.inputs["Emission Color"].default_value = linear(color)
        look.inputs["Emission Strength"].default_value = 2.2
    edges = nodes.new("ShaderNodeBevel")  # edges catch the light, as on a real part
    edges.samples = 6
    edges.inputs["Radius"].default_value = 0.0006
    links.new(edges.outputs["Normal"], look.inputs["Normal"])
    if finish in ("plastic", "matte"):
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 60
        spread = nodes.new("ShaderNodeMapRange")
        spread.inputs["To Min"].default_value = rough - 0.07
        spread.inputs["To Max"].default_value = rough + 0.09
        links.new(noise.outputs["Fac"], spread.inputs["Value"])
        links.new(spread.outputs["Result"], look.inputs["Roughness"])
    return new


def blank_glass():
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


def add(name: str, points, faces, look) -> bpy.types.Object:
    """Something new in the scene, in m."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(look)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing


# --- The robot


def export_model() -> dict:
    """Have hardware/model write its newest files, and return its list of parts by id."""
    clean = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    subprocess.run(["uv", "run", "export.py"], cwd=MODEL, env=clean, check=True)
    about = json.loads((MODEL / "_out" / "robot.json").read_text(encoding="utf-8"))
    return {part["id"]: part for part in about["parts"]}


def blank_eye(x: float, y: float, z: float, radius=18.15) -> bpy.types.Object:
    """The front of an eye screen, blank until the eyes are designed. Places in mm."""
    around = np.linspace(0, 2 * np.pi, 128, endpoint=False)
    points = [(x / 1000, (y + radius * math.cos(a)) / 1000, (z + radius * math.sin(a)) / 1000) for a in around]
    thing = add("eye", points, [tuple(range(128))], blank_glass())
    for spot, a in zip(thing.data.uv_layers.new(name="UVMap").data, around, strict=True):
        spot.uv = 0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)
    return thing


class Robot:
    """Every part of the robot, to pose and look at. The wires only come in with stand(wires=True)."""

    def __init__(self, model):
        self.mover = Mover(model)
        self.parts = []  # (object, the link it is on, its place at rest)
        self.about = about = export_model()
        bpy.ops.import_scene.gltf(filepath=str(MODEL / "_out" / "robot.glb"))
        # The importer expects y up and turns everything, so this turns it back, from mm to m.
        upright = Matrix.Scale(0.001, 4) @ Matrix.Rotation(math.radians(-90), 4, "X")
        for thing in list(bpy.context.selected_objects):
            if about[thing.name]["kind"] == "wire":
                bpy.data.objects.remove(thing)
                continue
            for slot in thing.material_slots:
                finish, color = slot.material.name.split()[:2]
                slot.material = material(color[:7], finish)
            self.parts.append((thing, about[thing.name]["body"], upright @ thing.matrix_world))

        for side in (1, -1):
            self.parts.append((blank_eye(EYE[0] + 0.03, side * EYE[1], EYE[2]), "head", Matrix()))

    def copy(self) -> "Robot":
        """Another one of the same, to pose on its own."""
        twin = object.__new__(Robot)
        twin.mover, twin.about, twin.parts = self.mover, self.about, []
        for thing, link, rest in self.parts:
            new = thing.copy()
            bpy.context.scene.collection.objects.link(new)
            twin.parts.append((new, link, rest))
        return twin

    def __getitem__(self, name: str):
        return next(thing for thing, *_ in self.parts if thing.name == name)

    def take_covers_off(self):
        """Hide the covers, and the screws and washers that hold nothing else. The head's floor, the antennas and the feet stay."""
        stay = ("head_tray", "left_antenna", "right_antenna", "left_foot", "right_foot", "left_toe", "right_toe", "left_sole", "right_sole")
        gone = {name for name, part in self.about.items() if part["layer"] == "shell" and not name.startswith(stay)}
        small = {name for name, part in self.about.items() if part["layer"] == "screw" or "washer" in name}
        holds = {}
        for name in set(self.about) - small:
            for screw in self.about[name]["held_by"]:
                holds.setdefault(screw, set()).add(name)
        gone |= {screw for screw in small if holds.get(screw) and holds[screw] <= gone}
        gone |= {name for name in small if gone & set(self.about[name]["held_by"]) and not holds.get(name, set()) - gone}  # the washers go with them
        for thing, *_ in self.parts:
            thing.hide_render = thing.hide_render or thing.name in gone

    def pose(self, places: dict, aside=0.0, up=0.0):
        """Put every part where its link is: what Mover returns, moved to the left and up by m."""
        moves = {}
        for link, (turn, shift) in places.items():
            x, y, z = shift / 1000 + [0, aside, up]
            moves[link] = Matrix([[*turn[i], at] for i, at in enumerate((x, y, z))] + [[0, 0, 0, 1]])
        for thing, link, rest in self.parts:
            thing.matrix_world = moves[link] @ rest

    def stand(self, model, wires=False, **angles: float):
        """Pose it on the floor with these joint angles, in rad. wires: draw them too, bent for this pose."""
        angles = {**sim.STAND, **angles}
        places = self.mover(straight(model, **angles))
        if wires:
            self.add_wires({name: math.degrees(angle) for name, angle in angles.items()}, places)
        self.pose(places)
        corners = (thing.matrix_world @ Vector(c) for thing, *_ in self.parts for c in thing.bound_box)
        self.pose(places, up=-min(corner.z for corner in corners))

    def add_wires(self, degrees: dict[str, float], places: dict):
        """hardware/model/ knows how the wires lie, so it draws them, as the body sees them. They only fit this one pose."""
        clean = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
        file = OUT / "wires.npz"
        OUT.mkdir(exist_ok=True)
        subprocess.run(["uv", "run", str(HERE / "bent_wires.py"), str(file), *(f"{name}={angle:.2f}" for name, angle in degrees.items())], cwd=MODEL, env=clean, check=True)
        with np.load(file) as known:
            for name in known.files:
                if name.endswith(" points"):
                    wire, number, color, _ = name.split(" ")
                    thing = add(f"{wire} {number}", (known[name] / 1000).tolist(), known[name.replace(" points", " faces")].tolist(), material(color, "matte"))
                    thing.data.shade_smooth()
                    self.parts.append((thing, "trunk", Matrix()))


# --- Floor, lights and camera


def sky(color, strength: float):
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.node_tree.nodes["Background"].inputs[0].default_value = color
    world.node_tree.nodes["Background"].inputs[1].default_value = strength


def backdrop():
    """A sheet that sweeps up behind the robot, for photos. Turn it to face the camera."""
    sky((0.75, 0.82, 1, 1), 0.22)
    curve = [(-1 - 0.5 * math.sin(a), 0.5 - 0.5 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 40)]
    line = [(1.6, 0), *curve, (-1.5, 2.5)]
    points = [(x, y, z) for x, z in line for y in (-3, 3)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(line) - 1)]
    sheet = add("backdrop", points, faces, material(SAND, "matte"))
    sheet.data.shade_smooth()
    return sheet


def tiles(rig, near: float, far: float):
    """A wide floor with 10 cm tiles, so you can see how fast it walks. It fades out between
    these distances from the rig, in m."""
    sky(linear(HAZE), 0.55)
    look = bpy.data.materials.new("tiles")
    nodes, links = look.node_tree.nodes, look.node_tree.links
    floor = nodes["Principled BSDF"]
    floor.inputs["Roughness"].default_value = 0.55
    floor.inputs["Specular IOR Level"].default_value = 0.25
    bricks = nodes.new("ShaderNodeTexBrick")
    bricks.offset = 0
    for name, value in {
        "Scale": 1,
        "Brick Width": 0.1,
        "Row Height": 0.1,
        "Mortar Size": 0.0007,
        "Color1": linear(SAND),
        "Color2": linear(SAND),
        "Mortar": linear(LINES),
    }.items():
        bricks.inputs[name].default_value = value
    where = nodes.new("ShaderNodeNewGeometry")
    links.new(where.outputs["Position"], bricks.inputs["Vector"])
    links.new(bricks.outputs["Color"], floor.inputs["Base Color"])

    from_rig = nodes.new("ShaderNodeTexCoord")
    from_rig.object = rig
    length = nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    links.new(from_rig.outputs["Object"], length.inputs[0])
    fade = nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHSTEP"
    fade.inputs["From Min"].default_value = near
    fade.inputs["From Max"].default_value = far
    links.new(length.outputs["Value"], fade.inputs["Value"])
    haze = nodes.new("ShaderNodeEmission")
    haze.inputs["Color"].default_value = linear(HAZE)
    haze.inputs["Strength"].default_value = 0.55
    mix = nodes.new("ShaderNodeMixShader")
    links.new(fade.outputs["Result"], mix.inputs[0])
    links.new(floor.outputs[0], mix.inputs[1])
    links.new(haze.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["Material Output"].inputs["Surface"])
    corners = [(-12, -12, 0), (12, -12, 0), (12, 12, 0), (-12, 12, 0)]
    return add("floor", corners, [(0, 1, 2, 3)], look)


def aim(thing, at, target):
    thing.location = at
    away = Vector(target) - Vector(at)
    thing.rotation_euler = away.to_track_quat("-Z", "Y").to_euler()


def lights() -> bpy.types.Object:
    """Three soft lights on a rig, to move with the robot and turn with the camera."""
    collection = bpy.context.scene.collection.objects
    rig = bpy.data.objects.new("rig", None)
    collection.link(rig)
    for at, size, power, color in (
        ((0.9, 1.0, 1.25), 0.55, 25, (1, 0.93, 0.84)),
        ((1.0, -1.2, 0.65), 1.0, 8.5, (0.83, 0.91, 1)),
        ((-0.8, -0.6, 1.1), 0.4, 20, (1, 0.96, 0.9)),
    ):
        lamp = bpy.data.lights.new("light", "AREA")
        lamp.size, lamp.energy, lamp.color = size, power, color
        thing = bpy.data.objects.new("light", lamp)
        aim(thing, at, (0, 0, 0.24))
        thing.parent = rig
        collection.link(thing)
    return rig


def camera(lens: float, blur: float | None = None):
    """blur is the f-number: lower blurs more of what is not in focus."""
    view = bpy.data.cameras.new("camera")
    view.lens = lens
    view.dof.use_dof = blur is not None
    view.dof.aperture_fstop = blur or 5.6
    thing = bpy.data.objects.new("camera", view)
    bpy.context.scene.collection.objects.link(thing)
    bpy.context.scene.camera = thing
    return thing


def look_from(eye, around: float, up: float, target, away: float):
    """Point the camera at the target from this many degrees around and up, this many m away."""
    around, up = math.radians(around), math.radians(up)
    flat = math.cos(up)
    direction = Vector((flat * math.cos(around), flat * math.sin(around), math.sin(up)))
    aim(eye, Vector(target) + away * direction, target)
    eye.data.dof.focus_distance = away - 0.06


def render(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
