"""The studio that photo.py and film.py share: the robot, its materials, the floor and the lights.

This is Blender as a Python package, so there is nothing else to install.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).parent
OUT = HERE / "_out"  # not in git
sys.path.insert(0, str(HERE.parents[2] / "training"))
import sim  # noqa: E402
from sim_shapes import Mover, robot_shapes, straight  # noqa: E402

SAND, LINES, HAZE = "#cfc6b8", "#a79c8c", "#d3cabd"
FINISHES = {  # roughness, metal or not, shine
    "plastic": (0.42, 0, 0.4),
    "matte": (0.75, 0, 0.25),
    "metal": (0.32, 1, 0.5),
    "rubber": (0.85, 0, 0.2),
    "glass": (0.08, 0, 0.6),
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


def add(name: str, points, faces, look) -> bpy.types.Object:
    """Something new in the scene, in m."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(look)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing


# --- The robot


def disc(middle, radius: float, thick: float) -> tuple[np.ndarray, list]:
    """A round pane facing forward."""
    around = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    ring = np.c_[np.zeros(96), radius * np.cos(around), radius * np.sin(around)]
    points = np.vstack([ring + middle, ring + middle + [thick, 0, 0]])
    sides = [(i, (i + 1) % 96, 96 + (i + 1) % 96, 96 + i) for i in range(96)]
    return points, [*sides, tuple(range(96)), tuple(range(96, 192))]


def finish_of(name: str) -> str:
    if "palonier" in name:  # the servos' round metal discs
        return "metal"
    return "rubber" if "foot_bottom" in name or "toe_cap" in name else "plastic"


class Robot:
    """Every visible part of our robot. The electronics are left out, apart from the eye
    screens and the parts named in `show`, because so far they are only boxes."""

    def __init__(self, model, show=()):
        self.mover = Mover(model)
        self.parts = []  # (object, the link it is on)
        for shape in robot_shapes(model):
            points, faces = shape.points, shape.triangles.tolist()
            color, finish = shape.color, finish_of(shape.name)
            if "eye screen" in shape.name:
                low, high = points.min(0), points.max(0)
                middle = [high[0] - 0.5, *(low + high)[1:] / 2]
                (points, faces), finish = disc(middle, 16.2, 1.3), "glass"
            elif shape.kind == "electronics" and shape.name not in show:
                continue
            look = material("#9a9a9e" if finish == "metal" else color, finish)
            thing = add(shape.name, (points / 1000).tolist(), faces, look)
            self.smooth(thing)
            self.parts.append((thing, shape.link))

    @staticmethod
    def smooth(thing):
        import bmesh

        mesh = bmesh.new()
        mesh.from_mesh(thing.data)
        bmesh.ops.remove_doubles(mesh, verts=mesh.verts, dist=2e-6)
        mesh.to_mesh(thing.data)
        mesh.free()
        thing.data.shade_smooth()
        thing.data.set_sharp_from_angle(angle=math.radians(32))

    def copy(self) -> "Robot":
        """Another one of the same, to pose on its own."""
        twin = object.__new__(Robot)
        twin.mover, twin.parts = self.mover, []
        for thing, link in self.parts:
            new = thing.copy()
            bpy.context.scene.collection.objects.link(new)
            twin.parts.append((new, link))
        return twin

    def __getitem__(self, name: str):
        return next(thing for thing, _ in self.parts if thing.name == name)

    def pose(self, places: dict, aside=0.0):
        """Put every part where its link is: what Mover returns, moved to the left by m."""
        for thing, link in self.parts:
            turn, shift = places[link]
            x, y, z = shift / 1000
            thing.matrix_world = Matrix(
                [[*turn[i], at] for i, at in enumerate((x, y + aside, z))] + [[0, 0, 0, 1]]
            )

    def stand(self, model, **angles: float):
        """Pose it on the floor with these joint angles, in rad."""
        places = self.mover(straight(model, **{**sim.STAND, **angles}))
        lowest = min(
            (np.array([corner[:] for corner in thing.bound_box]) @ turn.T + shift / 1000)[:, 2].min()
            for thing, link in self.parts
            for turn, shift in [places[link]]
        )
        self.pose({link: (turn, shift - [0, 0, lowest * 1000]) for link, (turn, shift) in places.items()})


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
