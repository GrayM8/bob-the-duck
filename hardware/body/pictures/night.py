# /// script
# requires-python = "==3.13.*"
# dependencies = ["bpy==5.3.1", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0", "pillow==13.0.0"]
# ///
"""What the robot's camera sees in a dark home, with and without the headlamp. Saved in _out/night/.

    uv run night.py                  # all pictures, about a minute for each lamp and view
    uv run night.py lamp walking     # only these
    uv run night.py --samples 60     # slower and cleaner

The light is in real units, so a picture shows how dark or bright it would really be: Blender works
out the light in cd/m2, and develop() turns that into the camera's picture, noise included.
Everything that is a guess says so. It draws on the processor and leaves the graphics card alone.
Furniture and surfaces: polyhaven.com (CC0). Person: MakeHuman (CC0). Shoes: Shopify (CC BY 4.0).
"""

import argparse
import json
import math
import urllib.request
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import bpy  # isort: skip  (first, since bmesh comes with it)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

from scene import OUT as PICTURES
from scene import add, aim, linear

OUT = PICTURES / "night"
FILES = OUT / "files"  # what was downloaded
SIZE = 1280, 720
THREADS = 6

# --- Where the lamp and the camera are, in m: hardware/model/parts/head_shell.py on standing legs
HIGH = 0.177 + 0.1956  # floor to base in training/sim.py, and base to camera
EYE = (0.111, 0.014, HIGH)  # front of the lens
LAMP = (0.1087, -0.014, HIGH)  # front of the reflector


# --- The lamp


def led(rail=4.97, ohms=5.6):
    """Current in A and light in lm of an Adafruit 518 when it is warm.

    Voltage: 3.0 V at 200 mA (Adafruit) and 3.2 V at 350 mA (datasheet, typical), 2 mV less per
    degree (usual for a white LED). Light: 90 lm at 350 mA and 25 degrees (datasheet, typical).
    Guesses: the chip gets 70 degrees warm, and loses 0.2% of its light per degree."""
    warmer = 70 - 25
    slope = 0.2 / 0.15
    amps = (rail - (3.0 - 0.2 * slope) + 0.002 * warmer) / (ohms + slope)
    return amps, 90 * (amps / 0.35) ** 0.9 * (1 - 0.002 * warmer)


@dataclass(frozen=True)
class Beam:
    """The light's shape: a bright middle that is at half after `wide` / 2 and `tall` / 2 degrees,
    and `spill`, the share of the light that goes all around it, up to `edge` degrees. Or, if it is
    known, `measured`: degrees from the middle, and cd for each lumen of the LED."""

    wide: float
    tall: float
    kept: float  # share of the LED's light that gets out of the lens
    spill: float
    edge: float = 80
    measured: tuple = ()

    def shape(self, x, y, z):
        """How bright in this direction, z being straight ahead. The middle and the spill apart."""
        across, up = np.degrees(np.arctan2(x, z)), np.degrees(np.arctan2(y, z))
        off = np.degrees(np.arccos(np.clip(z, -1, 1)))
        middle = np.exp2(-((2 * across / self.wide) ** 2) - (2 * up / self.tall) ** 2) * (z > 0)
        return middle, np.clip(z, 0, 1) * np.clip((self.edge + 5 - off) / 10, 0, 1)

    @cache  # noqa: B019, there are only a few lamps
    def candela(self, lumens: float):
        """The strength of the middle and of the spill, in cd, for this much light from the LED."""
        z = (np.arange(4000) + 0.5) / 4000
        turn = np.linspace(0, 2 * np.pi, 180, endpoint=False)[:, None]
        flat = np.sqrt(1 - z**2)
        middle, spill = (2 * np.pi * part.mean() for part in self.shape(flat * np.cos(turn), flat * np.sin(turn), z))
        out = lumens * self.kept
        return out * (1 - self.spill) / middle, out * self.spill / spill

    def toward(self, x, y, z, lumens: float):
        """The strength in this direction, in cd."""
        if self.measured:
            return lumens * np.interp(np.degrees(np.arccos(np.clip(z, -1, 1))), *np.transpose(self.measured), right=0)
        parts = zip(self.candela(lumens), self.shape(x, y, z))
        return sum(strength * part for strength, part in parts)


# Carclo's own measurement of the 10170 on a Luxeon Rebel ES (10170-Luxeon-Rebel-ES-white.ies on their site), with
# 89.3% of the light getting out. Rays through the reflector from its drawing say that our LED gives about the same,
# with the reflector's base level with the light's source, about 2.3 mm above the star.
CONE = ((0, 0.535), (5, 0.509), (10, 0.512), (15, 0.516), (20, 0.553), (25, 0.621), (30, 0.697), (33, 0.719), (35, 0.576), (37, 0.317), (39, 0.207), (41, 0.122), (43, 0.053), (46, 0.024), (50, 0.02), (60, 0.018), (80, 0.015), (88, 0))
BEAMS = {  # the lenses: Carclo's measurements on a Seoul P4, an LED of the same shape
    "bare": Beam(140, 140, 0.92, 0, 85),  # only a clear window in front of it
    "10170 reflector": Beam(76, 76, 0.893, 0, measured=CONE),
    "10003/25 wide": Beam(41.4, 41.4, 0.88, 0.05),
    "10003/L25 oval": Beam(44.1, 15.3, 0.825, 0.05),
    "10193 narrow": Beam(18.2, 18.2, 0.852, 0.10),
}
PICK = "10170 reflector"  # the owner's choice: reaches further than no lens, and a cone looks good


def headlamp(beam: Beam, lumens: float, at=LAMP, down=0.0):
    """The lamp as a small glowing disc in the face. `down` tips it toward the floor, in degrees."""
    light = bpy.data.lights.new("headlamp", "POINT")
    light.energy = 4 * math.pi  # so the strength below is in cd
    light.shadow_soft_size = 0.009
    light.color = tint(6000)
    light.use_nodes = True
    nodes, links = light.node_tree.nodes, light.node_tree.links

    def math_(what, a, b=None, c=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = what
        for socket, value in zip(node.inputs, (a, b, c)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            elif value is not None:
                links.new(value, socket)
        return node.outputs[0]

    where = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(where.outputs["Normal"], split.inputs[0])
    x, y, back = split.outputs
    z = math_("MULTIPLY", back, -1)
    ratio = [math_("DIVIDE", math_("ARCTAN2", side, z), math.radians(size / 2)) for side, size in ((x, beam.wide), (y, beam.tall))]
    total = math_("ADD", math_("MULTIPLY", ratio[0], ratio[0]), math_("MULTIPLY", ratio[1], ratio[1]))
    middle = math_("MULTIPLY", math_("POWER", 0.5, total), math_("GREATER_THAN", z, 0))
    off = math_("DEGREES", math_("ARCCOSINE", z))
    fade = math_("MINIMUM", math_("MAXIMUM", math_("DIVIDE", math_("SUBTRACT", beam.edge + 5, off), 10), 0), 1)
    spill = math_("MULTIPLY", math_("MAXIMUM", z, 0), fade)
    bright, faint = beam.candela(lumens)
    strength = math_("ADD", math_("MULTIPLY", middle, bright), math_("MULTIPLY", spill, faint))
    if beam.measured:
        curve = nodes.new("ShaderNodeFloatCurve")
        line = curve.mapping.curves[0]
        most = max(value for _, value in beam.measured)
        places = [(angle / 90, value / most) for angle, value in beam.measured] + [(1, 0)]
        for point, place in zip(line.points, (places[0], places[-1])):
            point.location = place
        for place in places[1:-1]:
            line.points.new(*place)
        for point in line.points:
            point.handle_type = "VECTOR"
        curve.mapping.update()
        links.new(math_("DIVIDE", off, 90), curve.inputs["Value"])
        strength = math_("MULTIPLY", curve.outputs["Value"], math_("MULTIPLY", math_("GREATER_THAN", z, 0), most * lumens))
    links.new(strength, nodes["Emission"].inputs["Strength"])
    thing = bpy.data.objects.new("headlamp", light)
    bpy.context.scene.collection.objects.link(thing)
    aim(thing, at, Vector(at) + Vector((1, 0, -math.tan(math.radians(down)))))
    return thing


def tint(kelvin: float):
    """The color of white light, as red, green and blue that add up to a brightness of 1."""
    t = kelvin / 1000
    x = -0.2661239 / t**3 - 0.2343589 / t**2 + 0.8776956 / t + 0.17991 if t < 4 else -3.0258469 / t**3 + 2.1070379 / t**2 + 0.2226347 / t + 0.24039
    y = -0.9549476 * x**3 - 1.37418593 * x**2 + 2.09137015 * x - 0.16748867 if t < 4 else 3.081758 * x**3 - 5.8733867 * x**2 + 3.75112997 * x - 0.37001483
    xyz = np.array([x / y, 1, (1 - x - y) / y])
    rgb = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]]) @ xyz
    return tuple(np.clip(rgb, 0, None) / (np.clip(rgb, 0, None) @ LUMA))


LUMA = np.array([0.2126, 0.7152, 0.0722])

# --- The camera: Sony IMX708 behind a lens that sees 102 x 67 degrees at f/2.2
# Published by Raspberry Pi for the same sensor and lens, and measured on real ones: the noise, how dark
# the corners get, the color matrix, the brightness curve and the rules for exposure.
TUNING = "https://raw.githubusercontent.com/raspberrypi/libcamera/main/src/ipa/rpi/pisp/data/imx708_wide.json"
PIXELS = 4608 * 2592 / (SIZE[0] * SIZE[1])  # of the sensor in each pixel of the video: 13
FULL = 61440 / 2.856**2  # electrons a pixel holds: from the published noise slope
LENS = math.pi * 0.9 / (4 * 2.2**2)  # lux on the sensor for each cd/m2 in front. 0.9: light lost in the glass, a guess
CAUGHT = 5800  # electrons per lux second in a green pixel. From the published brightness test, if its scene was 30%
# bright on average. That is a guess, so the real camera may see half as well or twice as well.
READ = 1.6  # electrons of noise from reading out a pixel at high gain. Not published: a guess from sensors like it
SHUTTER, GAIN, EXTRA = 1 / 30, 16, 4  # longest exposure while driving, and the most gain the software uses


def tuning(name: str) -> dict:
    found = json.loads(fetch(TUNING, "imx708_wide.json").read_text())
    return next(part[f"rpi.{name}"] for part in found["algorithms"] if f"rpi.{name}" in part)


def blur(picture, size: float):
    """Soften by this many pixels."""
    reach = max(1, round(3 * size))
    weights = np.exp(-0.5 * (np.arange(-reach, reach + 1) / size) ** 2)
    for axis in (0, 1):
        padded = np.pad(picture, [(reach, reach) if a == axis else (0, 0) for a in range(picture.ndim)], "edge")
        picture = np.apply_along_axis(np.convolve, axis, padded, weights / weights.sum(), "valid")
    return picture


def calm(luma, noise, reach=2):
    """Average each pixel with its neighbors that are as bright, within the noise."""
    padded = np.pad(luma, reach, "edge")
    total, weights = np.zeros_like(luma), np.zeros_like(luma)
    tall, wide = luma.shape
    for i in range(2 * reach + 1):
        for j in range(2 * reach + 1):
            other = padded[i : i + tall, j : j + wide]
            weight = np.exp(-0.5 * ((other - luma) / (2 * noise + 1e-9)) ** 2)
            total, weights = total + weight * other, weights + weight
    return total / weights


def develop(light, kelvin=6000, better=1.0, seed=1, notes=None):
    """The camera's picture of this scene. light: cd/m2 as linear red, green and blue. kelvin: the
    color of the lamps, which the camera corrects most of, but not all (85%, a guess). better: how
    much more light it catches than we think."""
    random = np.random.default_rng(seed)
    tall, wide = light.shape[:2]
    # The lens lets less light through to the corners, and the software makes up for it
    shade = np.array(tuning("alsc")["luminance_lut"]).reshape(32, 32)
    rows, columns = np.linspace(0, 31, tall), np.linspace(0, 31, wide)
    shade = np.array([np.interp(columns, np.arange(32), row) for row in shade])
    shade = np.array([np.interp(rows, np.arange(32), column) for column in shade.T]).T[..., None]

    matrix = np.array(next(m["ccm"] for m in tuning("ccm")["ccms"] if m["ct"] > 5500)).reshape(3, 3)
    curve = tuning("awb")["ct_curve"]
    points = np.array(curve).reshape(-1, 3)
    white = np.array([np.interp(5900, points[:, 0], points[:, 1]), 1, np.interp(5900, points[:, 0], points[:, 2])])
    to_raw = np.linalg.inv(matrix).T
    raw = np.clip(light @ to_raw, 0, None) * white  # what a red, a green and a blue pixel get
    lamp = np.array(tint(kelvin)) @ to_raw
    white = white * (lamp / lamp[1]) ** 0.85
    rate = raw * LENS * CAUGHT * better / shade  # electrons a second in each

    def exposure(gain_time):  # how bright the picture is, from 0 to 1
        return np.clip(rate / white * shade * gain_time / FULL, 0, 1) @ LUMA

    # The published exposure rule: 16% bright on average, and more if its brightest 2% stays under 50%
    low, high = 1e-7, SHUTTER * GAIN * EXTRA
    around = np.hypot(*np.meshgrid(np.linspace(-1, 1, wide), np.linspace(-1, 1, tall)))
    weight = np.clip(1.3 - around, 0.2, 1)
    for _ in range(40):
        middle = math.sqrt(low * high)
        now = exposure(middle)
        dark = np.average(now, weights=weight) < 0.16 or np.quantile(now, 0.98) < 0.5
        low, high = (middle, high) if dark else (low, middle)
    needed = low
    seconds = min(SHUTTER, needed)
    gain = min(GAIN, max(1, needed / seconds))
    digital = max(1, min(EXTRA, needed / seconds / gain))

    count = PIXELS * np.array([0.25, 0.5, 0.25])  # pixels of each color
    caught = np.minimum(random.poisson(rate * seconds * count) / count, FULL / gain)
    caught = caught + random.normal(0, READ, caught.shape) / np.sqrt(count)
    bright = blur(caught / white * shade * gain * digital / FULL, 0.55)  # and a lens that is not perfectly sharp

    # Take the grain out of the color, and a little out of the brightness, as the Pi does
    noise = np.sqrt(rate * seconds * count + READ**2 * count) / count / white * shade * gain * digital / FULL * 0.55
    luma = bright @ LUMA
    color = bright - luma[..., None]
    color = blur(blur(color, 2.5), 2.5)
    luma = calm(luma, np.sqrt((noise**2) @ LUMA**2))
    bright = (luma[..., None] + color) @ matrix.T
    steps = np.array(tuning("contrast")["gamma_curve"]).reshape(-1, 2) / 65535
    if notes is not None:
        notes.update(ms=seconds * 1000, gain=gain, digital=digital)
    return (np.interp(np.clip(bright, 0, 1), steps[:, 0], steps[:, 1]) * 255 + 0.5).astype(np.uint8)


def camera(at=EYE, down=0.0):
    """Sees 102 x 67 degrees, with the slight bulge that takes: measured on the published numbers."""
    view = bpy.data.cameras.new("camera")
    view.type = "PANO"
    view.panorama_type = "FISHEYE_LENS_POLYNOMIAL"
    view.sensor_fit = "HORIZONTAL"
    view.sensor_width = 4608 * 0.0014
    view.fisheye_fov = math.radians(170)
    from_middle = np.linspace(0, 3.75, 200)  # mm on the sensor
    tan = np.linspace(0, 2, 4000)
    angle = np.arctan(np.interp(from_middle, 2.75 * tan * (1 - 0.0325 * tan**2), tan))
    powers = np.linalg.lstsq(np.stack([from_middle**n for n in range(1, 5)], 1), angle, rcond=None)[0]
    for i, value in enumerate((0, *powers)):
        setattr(view, f"fisheye_polynomial_k{i}", -float(value))  # Blender counts them the other way
    view.clip_start = 0.001
    thing = bpy.data.objects.new("camera", view)
    bpy.context.scene.collection.objects.link(thing)
    bpy.context.scene.camera = thing
    aim(thing, at, Vector(at) + Vector((1, 0, -math.tan(math.radians(down)))))
    return thing


# --- Things from the web


def fetch(url: str, name: str) -> Path:
    path = FILES / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(url, headers={"User-Agent": "night-render/1.0"})
        path.write_bytes(urllib.request.urlopen(request, timeout=120).read())
    return path


def listing(name: str) -> dict:
    return json.loads(fetch(f"https://api.polyhaven.com/files/{name}", f"{name}/files.json").read_text())


def bring(path: Path) -> list:
    """Import a glTF file, and return its shapes with their places worked in."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [thing for thing in bpy.data.objects if thing not in before]
    bpy.context.view_layer.update()
    shapes = [thing for thing in new if thing.type == "MESH"]
    for thing in shapes:
        place = thing.matrix_world.copy()
        thing.parent = None
        thing.matrix_world = place
    for thing in new:
        if thing not in shapes:
            bpy.data.objects.remove(thing)
    return shapes


def furniture(name: str, x: float, y: float, turn: float):
    """A piece of furniture from Poly Haven, on the floor."""
    about = listing(name)["gltf"]["1k"]["gltf"]
    path = fetch(about["url"], f"{name}/{name}.gltf")
    for part, where in about["include"].items():
        fetch(where["url"], f"{name}/{part}")
    return place(bring(path), x, y, turn)


def place(things, x, y, turn, scale=1.0, mirror=False):
    bpy.context.view_layer.update()
    low = min((thing.matrix_world @ Vector(c)).z for thing in things for c in thing.bound_box)
    move = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Diagonal((scale, -scale if mirror else scale, scale, 1)) @ Matrix.Translation((0, 0, -low))
    for thing in things:
        thing.matrix_world = move @ thing.matrix_world
    return things


# --- What things are made of


def plain(name: str, color: str, rough=0.6, shine=0.5, metal=0.0, grain=0.0):
    look = bpy.data.materials.new(name)
    face = look.node_tree.nodes["Principled BSDF"]
    face.inputs["Base Color"].default_value = linear(color)
    face.inputs["Roughness"].default_value = rough
    face.inputs["Specular IOR Level"].default_value = shine
    face.inputs["Metallic"].default_value = metal
    if grain:
        nodes, links = look.node_tree.nodes, look.node_tree.links
        noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        where = nodes.new("ShaderNodeNewGeometry")
        noise.inputs["Scale"].default_value = 160
        bump.inputs["Distance"].default_value = grain
        links.new(where.outputs["Position"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], face.inputs["Normal"])
    return look


def surface(name: str, size: float, tone=(1, 1, 1), depth=0.002, rough=None, turn=0.0):
    """A photographed surface from Poly Haven, `size` m wide, wrapped around things from all sides."""
    key = f"{name} {tone} {turn}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    look = bpy.data.materials.new(key)
    nodes, links = look.node_tree.nodes, look.node_tree.links
    face = nodes["Principled BSDF"]
    where, fit = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeMapping")
    fit.inputs["Scale"].default_value = (1 / size,) * 3
    fit.inputs["Rotation"].default_value[2] = math.radians(turn)
    links.new(where.outputs["Position"], fit.inputs["Vector"])
    about = listing(name)

    def picture(kind, color):
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(fetch(about[kind]["2k"]["jpg"]["url"], f"{name}/{kind}.jpg")), check_existing=True)
        node.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        node.projection, node.projection_blend = "BOX", 0.15
        links.new(fit.outputs[0], node.inputs["Vector"])
        return node.outputs["Color"]

    mix = nodes.new("ShaderNodeVectorMath")
    mix.operation = "MULTIPLY"
    mix.inputs[1].default_value = tone
    links.new(picture("Diffuse", True), mix.inputs[0])
    links.new(mix.outputs[0], face.inputs["Base Color"])
    if rough is None:
        links.new(picture("Rough", False), face.inputs["Roughness"])
    else:
        face.inputs["Roughness"].default_value = rough
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = depth
    links.new(picture("Displacement", False), bump.inputs["Height"])
    links.new(bump.outputs["Normal"], face.inputs["Normal"])
    return look


def box(name, x, y, z, look, round_=0.0):
    """A box from and to these places, with rounded edges."""
    points = [(a, b, c) for a in x for b in y for c in z]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    thing = add(name, points, faces, look)
    if round_:
        soft = thing.modifiers.new("round", "BEVEL")
        soft.width, soft.segments = round_, 4
        thing.data.shade_smooth()
    return thing


# --- The home, in m: the robot stands at 0, 0 and looks along x
WEST, EAST, SOUTH, NORTH, TOP = -1.6, 4.6, -2.1, 2.3, 2.45
DOOR = -0.62, 0.23  # the doorway in the far wall, across
WINDOW = 1.7, 3.0, 0.85, 2.05  # in the south wall: from, to, sill and top


def room(dark=False, east=EAST):
    wall = plain("wall paint", "#e4e0d8", 0.85, 0.3, grain=0.0002)
    trim = plain("white trim", "#eceae4", 0.35)
    floor = surface("laminate_floor_03", 2.08, tone=(0.22, 0.2, 0.19), depth=0.0008) if dark else surface("laminate_floor_02", 1.7, depth=0.0008, turn=90)
    box("floor", (WEST, 8.5), (SOUTH, NORTH), (-0.1, 0), floor)
    ceiling = box("ceiling", (WEST, 8.5), (SOUTH, NORTH), (TOP, TOP + 0.1), wall)
    thick = 0.12
    parts = [ceiling, box("back wall", (WEST - thick, WEST), (SOUTH, NORTH), (0, TOP), wall)]
    parts += [box("north wall", (WEST, east), (NORTH, NORTH + thick), (0, TOP), wall)]
    from_, to, sill, top = WINDOW
    for x, z in (((WEST, from_), (0, TOP)), ((to, east), (0, TOP)), ((from_, to), (0, sill)), ((from_, to), (top, TOP))):
        parts += [box("south wall", x, (SOUTH - 0.2, SOUTH), z, wall)]
    middle = (from_ + to) / 2
    for x, z in (((from_, from_ + 0.05), (sill, top)), ((to - 0.05, to), (sill, top)), ((middle - 0.03, middle + 0.03), (sill, top)), ((from_, to), (sill, sill + 0.05)), ((from_, to), (top - 0.05, top))):
        parts += [box("window frame", x, (SOUTH - 0.14 - (0.003 if z == (sill, top) else 0), SOUTH - 0.08 + (0.003 if z == (sill, top) else 0)), z, trim, 0.004)]
    box("window sill", (from_ - 0.05, to + 0.05), (SOUTH - 0.06, SOUTH + 0.05), (sill - 0.03, sill), trim, 0.004)
    # The far wall with the doorway, and a hallway behind it
    for y, z in (((SOUTH, DOOR[0]), (0, TOP)), ((DOOR[1], NORTH), (0, TOP)), (DOOR, (2.05, TOP))):
        box("far wall", (east, east + thick), y, z, wall)
    for y in ((DOOR[0] - 0.07, DOOR[0]), (DOOR[1], DOOR[1] + 0.07)):
        box("door frame", (east - 0.018, east + thick + 0.018), y, (0, 2.12), trim, 0.004)
    box("door frame", (east - 0.02, east + thick + 0.02), (DOOR[0] - 0.075, DOOR[1] + 0.075), (2.05, 2.125), trim, 0.004)
    box("hall end", (7.4, 7.5), (SOUTH, NORTH), (0, TOP), wall)
    box("hall side", (east + thick, 7.5), (0.75, 0.85), (0, TOP), wall)
    box("hall side", (east + thick, 7.5), (-1.15, -1.05), (0, TOP), wall)
    for x, y in (((WEST, east), (NORTH - 0.014, NORTH)), ((WEST, east), (SOUTH, SOUTH + 0.014)), ((east - 0.014, east), (SOUTH, DOOR[0] - 0.07)), ((east - 0.014, east), (DOOR[1] + 0.07, NORTH)), ((7.386, 7.4), (-1.05, 0.75))):
        box("baseboard", x, y, (0, 0.08), trim, 0.003)
    return parts


def rug(x, y, high=0.022):
    """The fluffy one."""
    look = surface("curly_teddy_natural", 0.34, tone=(0.95, 0.93, 0.9), depth=0.008, rough=0.95)
    return box("rug", x, y, (0, high), look, 0.01)


def sofa(x, y):
    """Along the north wall, with its front toward the room, on short dark legs."""
    cloth = plain("sofa cloth", "#6d7780", 0.95, 0.2, grain=0.0012)
    (west, east), (front, back) = x, y
    box("sofa", (west, east), (front + 0.03, back), (0.11, 0.27), cloth, 0.02)
    box("sofa", (west + 0.01, east - 0.01), (back - 0.2, back + 0.005), (0.2, 0.8), cloth, 0.05)
    for a in ((west - 0.01, west + 0.17), (east - 0.17, east + 0.01)):
        box("sofa", a, (front, back), (0.11, 0.6), cloth, 0.045)
    half = (west + east) / 2
    for a in ((west + 0.18, half - 0.004), (half + 0.004, east - 0.18)):
        box("sofa", a, (front - 0.01, back - 0.2), (0.275, 0.45), cloth, 0.05)
        box("sofa", a, (back - 0.36, back - 0.17), (0.45, 0.84), cloth, 0.07)
    legs = plain("dark legs", "#1d1a18", 0.4)
    for a in (west + 0.07, east - 0.11):
        for b in (front + 0.07, back - 0.1):
            box("sofa leg", (a, a + 0.04), (b, b + 0.04), (0, 0.12), legs, 0.004)


def table(x, y):
    """A dining table on thin black metal legs."""
    metal = plain("black metal", "#17181a", 0.45, 0.5)
    box("table", x, y, (0.72, 0.745), surface("laminate_floor_03", 2.08, tone=(0.8, 0.75, 0.7)), 0.004)
    for a in (x[0] + 0.03, x[1] - 0.06):
        for b in (y[0] + 0.03, y[1] - 0.06):
            box("table leg", (a, a + 0.03), (b, b + 0.03), (0, 0.72), metal, 0.002)


def shoe(x, y, turn, mirror=False, black=False):
    """A sneaker, 29 cm long, with its toe along x."""
    url = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/MaterialsVariantsShoe/glTF-Binary/MaterialsVariantsShoe.glb"
    things = bring(fetch(url, "shoe.glb"))
    bpy.context.view_layer.update()
    corners = np.array([thing.matrix_world @ Vector(c) for thing in things for c in thing.bound_box])
    low, high = corners.min(0), corners.max(0)
    size = 0.29 / (high - low).max()
    long = int(np.argmax(high - low))
    turned = Matrix.Rotation(math.radians(0 if long == 0 else 90), 4, "Z")
    middle = Matrix.Translation(-Vector((low + high) / 2))
    for thing in things:
        thing.matrix_world = Matrix.Scale(size, 4) @ turned @ middle @ thing.matrix_world
        if black:
            thing.data.materials[0] = plain("black shoe", "#1c1c1e", 0.7, 0.3, grain=0.0006)
    return place(things, x, y, turn, mirror=mirror)


def person(x, y, turn, tall=1.74):
    """Somebody standing there in jeans and a sweater, looking along `turn`. The body is MakeHuman's
    base shape, with its arms let down and clothes a little wider than the skin."""
    url = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/3dobjs/base.obj"
    points, faces, group = [], [], ""
    for line in fetch(url, "person.obj").read_text().splitlines():
        kind, *rest = line.split() or [""]
        if kind == "v":
            points.append([float(value) for value in rest])
        elif kind == "g":
            group = rest[0]
        elif kind == "f" and group == "body":
            faces.append([int(corner.split("/")[0]) - 1 for corner in rest])
    points = np.array(points)
    used = np.unique(np.concatenate([np.array(face) for face in faces]))
    low, high = points[used].min(0), points[used].max(0)
    points = (points - [0, low[1], 0]) * tall / (high[1] - low[1])
    points = points[:, [2, 0, 1]]  # x ahead, y to its left, z up
    side, height = np.abs(points[:, 1]), points[:, 2]
    shoulder = np.array([0.17, 0.815 * tall])
    out = np.clip((side - 0.155) / 0.06, 0, 1) * (height > shoulder[1] - 0.14 - 1.3 * (side - 0.155))
    angle = np.radians(34) * out  # let the arms down
    across, up = side - shoulder[0], height - shoulder[1]
    new_side = shoulder[0] + across * np.cos(angle) + up * np.sin(angle)
    new_up = shoulder[1] - across * np.sin(angle) + up * np.cos(angle)
    points[:, 1] = np.sign(points[:, 1]) * np.where(out > 0, new_side, side)
    points[:, 2] = np.where(out > 0, new_up, height)
    points[:, 1] -= np.sign(points[:, 1]) * 0.11 * np.clip(0.48 * tall - points[:, 2], 0, None) * (out == 0)  # feet closer together
    arm = out > 0.5
    hand = arm & (side > np.quantile(side[used][arm[used]], 0.72))
    looks = [surface("denim_fabric_03", 0.27, tone=(1.0, 0.95, 0.85), depth=0.0015), plain("sweater", "#8a4b3a", 0.95, 0.2, grain=0.002), plain("skin", "#c79a80", 0.55, 0.4), plain("hair", "#2c2019", 0.7)]
    belt, neck, crown = 0.56 * tall, 0.85 * tall, 0.945 * tall
    kept, wears = [], []
    for face in faces:
        z = points[face][:, 2].mean()
        if z < 0.05 * tall:  # inside the shoes
            continue
        kept.append(face)
        wears.append(2 if hand[face].any() else 1 if arm[face].any() or belt < z < neck else 0 if z <= belt else 3 if z > crown else 2)
    body = add("person", points.tolist(), kept, looks[0])
    for look in looks[1:]:
        body.data.materials.append(look)
    shape = bmesh.new()
    shape.from_mesh(body.data)
    shape.faces.ensure_lookup_table()
    for face, wear in zip(shape.faces, wears):
        face.material_index = wear
    torso = [face for face in shape.faces if not any(arm[v.index] for v in face.verts)]
    around = {part for face in torso for part in (face, *face.edges, *face.verts)}
    bmesh.ops.bisect_plane(shape, geom=list(around), plane_co=(0, 0, belt), plane_no=(0, 0, 1))
    for face in shape.faces:  # a straight hem
        if face.material_index < 2 and belt - 0.1 < face.calc_center_median().z < belt + 0.1 and abs(face.calc_center_median().y) < 0.19:
            face.material_index = int(face.calc_center_median().z > belt)
    shape.to_mesh(body.data)
    shape.free()
    cloth = body.vertex_groups.new(name="cloth")
    loose = {i: face.material_index for face in body.data.polygons if face.material_index < 2 for i in face.vertices}
    for i, wear in loose.items():
        cloth.add([i], 1.0 if wear else 0.6, "REPLACE")
    body.modifiers.new("smooth", "SUBSURF").render_levels = 2
    wide = body.modifiers.new("wide", "DISPLACE")
    wide.strength, wide.mid_level, wide.vertex_group = 0.02, 0, "cloth"
    folds = bpy.data.textures.new("folds", "CLOUDS")
    folds.noise_scale = 0.09
    fold = body.modifiers.new("folds", "DISPLACE")
    fold.texture, fold.strength, fold.vertex_group = folds, 0.018, "cloth"
    body.data.shade_smooth()
    move = Matrix.Translation((x, y, 0.012)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    body.matrix_world = move
    ankles = [points[used][(height[used] < 0.07 * tall) & (np.sign(points[used][:, 1]) == s)].mean(0) for s in (1, -1)]
    things = [body]
    for ankle, mirror in zip(ankles, (False, True)):
        at = move @ Vector((ankle[0] + 0.0, ankle[1], 0))
        things += shoe(at.x, at.y, turn + (6 if not mirror else -6), mirror)
    return things


def home():
    """The living room that all pictures show."""
    parts = room()
    rug((1.25, 3.35), (-0.05, 1.3))
    sofa((1.2, 3.2), (NORTH - 0.93, NORTH - 0.03))
    furniture("modern_coffee_table_01", 2.45, 0.75, 0)
    table((2.75, 4.2), (SOUTH + 0.25, SOUTH + 1.1))
    furniture("dining_chair_02", 3.0, -0.75, 200)
    furniture("dining_chair_02", 2.35, -1.45, -80)
    furniture("potted_plant_04", 4.3, 1.9, 0)
    person(1.75, -0.62, 160)
    shoe(1.2, 0.33, 60)
    return parts


def black_things():
    """Next to the beam: a black shoe and a chair with black legs, on a dark floor."""
    room(dark=True)
    sofa((1.2, 3.2), (NORTH - 0.93, NORTH - 0.03))
    furniture("dining_chair_02", 1.75, -1.15, 200)
    shoe(1.3, -0.62, 70, black=True)
    shoe(1.35, 0.42, 110, black=True)


def stairs(edge=1.05):
    """A hallway that ends in stairs going down, `edge` m ahead of the robot."""
    wall, wood = plain("wall paint", "#e4e0d8", 0.85, 0.3, grain=0.0002), surface("laminate_floor_02", 1.7, depth=0.0008, turn=90)
    trim = plain("white trim", "#eceae4", 0.35)
    box("floor", (-1.5, edge), (-0.95, 0.95), (-0.1, 0), wood)
    for step in range(1, 9):
        at = edge + 0.27 * (step - 1)
        box("step", (at, at + 0.29), (-0.95, 0.95), (-0.18 * step - 0.04, -0.18 * step), wood, 0.004)
        box("riser", (at - 0.02, at), (-0.95, 0.95), (-0.18 * step, -0.18 * step + 0.14), trim)
    for y in ((-1.05, -0.95), (0.95, 1.05)):
        box("wall", (-1.5, edge + 3), y, (-2.0, TOP), wall)
    box("wall", (edge + 2.9, edge + 3), (-1, 1), (-2.0, TOP), wall)
    box("wall", (-1.6, -1.5), (-1, 1), (0, TOP), wall)
    box("ceiling", (-1.6, edge + 3), (-1, 1), (TOP, TOP + 0.1), wall)


def lineup(far: float):
    """Somebody's legs, a chair and a shoe, this many m ahead of the camera."""
    room(east=6.6)
    x = EYE[0] + far
    person(x, 0.32, 180)
    furniture("dining_chair_02", x + 0.1, -0.36, 180)
    shoe(x - 0.05, -0.02, 90)


# --- Other light


def glow(name, kind, at, target, lumens, color, size):
    light = bpy.data.lights.new(name, kind)
    light.energy, light.color = lumens, color
    if kind == "AREA":
        light.shape, light.size = "DISK", size
    else:
        light.shadow_soft_size = size
    thing = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(thing)
    aim(thing, at, target)
    return thing


def evening():
    """The ceiling lamp and the one in the hallway on: two ordinary bulbs."""
    return [glow("ceiling lamp", "AREA", (1.8, 0.2, TOP - 0.06), (1.8, 0.2, 0), 1500, tint(3000), 0.35), glow("hall lamp", "AREA", (6, -0.15, TOP - 0.06), (6, -0.15, 0), 600, tint(3000), 0.25)]


def street():
    """A street lamp 12 m away that puts 1 lux on what it reaches through the window, and a cloudy city
    sky (NIGHT_SKY). A full moon gives 0.2 lux."""
    lamp = Vector((5.2, SOUTH - 10.5, 5.6))
    far = (Vector((2.4, 0, 0.5)) - lamp).length
    return [glow("street lamp", "POINT", lamp, (2.4, 0, 0.5), 4 * math.pi * far**2, tint(3000), 0.12)]


# --- Drawing


def start(samples: int, size=SIZE):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode, scene.render.threads = "FIXED", THREADS
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces = 8, 5
    scene.cycles.sample_clamp_indirect = 0
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    world = bpy.data.worlds.new("black")
    scene.world = world
    world.node_tree.nodes["Background"].inputs[1].default_value = 0
    return scene


NIGHT_SKY = 0.03  # cd/m2, a guess: 0.0002 in the country, up to 0.1 over a big city


def light_of(name: str, lamps: list, sky=0.0) -> np.ndarray:
    """The scene lit by only these lamps, in cd/m2. Kept on disk, since light adds up: a picture
    with two lamps is the sum of two of these."""
    path = OUT / "light" / f"{name}.npy"
    if not path.exists():
        for thing in bpy.data.objects:
            if thing.type == "LIGHT":
                thing.hide_render = thing not in lamps
        background = bpy.context.scene.world.node_tree.nodes["Background"]
        background.inputs[0].default_value = (*tint(3500), 1)
        background.inputs[1].default_value = sky
        path.parent.mkdir(parents=True, exist_ok=True)
        # Blender gives brightness 1 for 1 W/m2/sr, and lumens went in as W, so it comes out in cd/m2
        file = path.with_suffix(".exr")
        scene = bpy.context.scene
        scene.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(file))
        image.colorspace_settings.name = "Non-Color"
        wide, tall = image.size
        values = np.empty(wide * tall * 4, np.float32)
        image.pixels.foreach_get(values)
        bpy.data.images.remove(image)
        file.unlink()
        np.save(path, values.reshape(tall, wide, 4)[::-1, :, :3])
        print("drew", name, flush=True)
    return np.load(path).astype(float)


# --- How the head moves while it walks


def shake(speed: float, share=0.5):
    """The head's movement while one picture is taken, walking at this speed with the head
    steadied (robot/steady.py), in the simulator with the measured servo: how far the camera moves,
    in m, and how it turns, as a matrix. share: how many of the pictures move less than this."""
    import level_head
    import mujoco

    bob = level_head.robot_for(level_head.Try(share=0.5, command=(speed, 0, 0)))
    straight = mujoco.MjData(bob.model)
    straight.qpos[3] = 1
    mujoco.mj_kinematics(bob.model, straight)
    head = bob.model.body("head_assembly").id
    level = straight.xmat[head].reshape(3, 3).copy()
    eye = level.T @ (np.array([EYE[0], EYE[1], HIGH - 0.177]) - straight.xpos[head])
    turns, places = [], []
    for tick in range(600):
        if tick == 50:
            bob.drive(speed, 0, 0)
        bob.think()
        for _ in range(level_head.STEPS_PER_TICK):
            bob.step()
            turn = bob.data.xmat[head].reshape(3, 3).copy()
            turns.append(turn @ level.T)
            places.append(bob.data.xpos[head] + turn @ eye)
    steps = round(SHUTTER / 0.002)
    starts = range(1000, 6000 - steps, 5)
    moved = [turns[i + steps] @ turns[i].T for i in starts]
    degrees = np.array([np.linalg.norm(level_head.as_vector(turn)) for turn in moved])
    typical = int(np.argsort(degrees)[int(len(degrees) * share)])
    i = starts[typical]
    print(f"walking at {speed} m/s, the head turns {degrees[typical]:.1f} degrees or less during {share:.0%} of the pictures")
    return places[i + steps] - places[i], moved[typical]


def move(things, shift, turn, middle=EYE):
    """Let the camera and the lamp move by this while the picture is taken."""
    scene = bpy.context.scene
    scene.render.use_motion_blur = True
    scene.render.motion_blur_position, scene.render.motion_blur_shutter = "START", 1.0
    half = Matrix(turn.tolist()).to_quaternion()
    for thing in things:
        rest = thing.matrix_world.copy()
        thing.rotation_mode = "QUATERNION"
        for frame, share in ((1, -0.5), (2, 0.5)):
            part = Matrix.Rotation(half.angle * share, 4, half.axis)
            around = Matrix.Translation(Vector(middle) + share * Vector(shift)) @ part @ Matrix.Translation(-Vector(middle))
            thing.matrix_world = around @ rest
            thing.keyframe_insert("location", frame=frame)
            thing.keyframe_insert("rotation_quaternion", frame=frame)
        for curve in curves(thing):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    scene.frame_set(1)


def curves(thing):
    """The animation curves of an object. Blender keeps them in layers now."""
    return [curve for layer in thing.animation_data.action.layers for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves]


# --- Labels


def spot(point) -> tuple[float, float]:
    """Where a place in the home, in m, is in the camera's picture, in pixels."""
    x, y, z = np.array(point) - EYE
    tan = math.hypot(y, z) / x
    out = 2.75 * tan * (1 - 0.0325 * tan**2) / 0.0014 * SIZE[0] / 4608 / max(tan, 1e-9) / x
    return SIZE[0] / 2 - y * out, SIZE[1] / 2 - z * out


def words(draw, at, text, size=26, middle=True):
    """Small white words on a dark patch."""
    from PIL import ImageFont

    font = ImageFont.load_default(size)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y = at[0] - (right - left) / 2 * middle, at[1]
    draw.rounded_rectangle((x - 9, y - 6, x + right - left + 9, y + bottom - top + 8), 8, fill=(15, 16, 18, 190))
    draw.text((x - left, y - top), text, font=font, fill=(255, 255, 255, 255))


def labeled(picture, labels, reach=None):
    """A picture with words at places in the home. reach: the lamp to mark the clear floor of."""
    from PIL import Image, ImageDraw

    image = Image.fromarray(picture)
    draw = ImageDraw.Draw(image, "RGBA")
    if reach:
        edge = [(a, floor_reach(BEAMS[reach], LUMENS, 0, a)) for a in range(-24, 25)]
        draw.line([spot((EYE[0] + far * math.cos(math.radians(a)), EYE[1] + far * math.sin(math.radians(a)), 0)) for a, far in edge], fill=(255, 214, 90, 230), width=4)
    for point, text in labels:
        words(draw, spot(point), text, 24)
    return image


def page(name: str, title: str, pictures: list, columns: int, note=""):
    """Pictures with a line under each, on one 1920 x 1080 page."""
    from PIL import Image, ImageDraw, ImageFont

    sheet = Image.new("RGB", (1920, 1080), "#f4f2ee")
    draw = ImageDraw.Draw(sheet)
    rows = math.ceil(len(pictures) / columns)
    head, foot, line, gap = 74, 46 if note else 14, 40, 20
    tall = (1080 - head - foot) // rows - line
    first = pictures[0][0] if isinstance(pictures[0][0], Image.Image) else Image.fromarray(pictures[0][0])
    wide = min((1920 - gap * (columns + 1)) // columns, tall * first.width // first.height)
    tall = wide * first.height // first.width
    left = (1920 - columns * wide - (columns - 1) * gap) // 2
    extra = (1080 - head - foot - rows * (tall + line)) // (rows + 1)
    draw.text((left, 20), title, font=ImageFont.load_default(38), fill="#1c1c1c")
    for i, (picture, text) in enumerate(pictures):
        image = picture if isinstance(picture, Image.Image) else Image.fromarray(picture)
        x, y = left + i % columns * (wide + gap), head + extra + i // columns * (tall + line + extra)
        sheet.paste(image.resize((wide, tall), Image.LANCZOS), (x, y))
        draw.text((x + 2, y + tall + 6), text, font=ImageFont.load_default(24 if columns < 3 else 21), fill="#1c1c1c")
    if note:
        draw.text((left, 1080 - 40), note, font=ImageFont.load_default(22), fill="#5a5a5a")
    sheet.save(OUT / f"{name}.png")
    print(OUT / f"{name}.png", flush=True)


# --- The pictures

LUMENS = led()[1]
THINGS = [((1.12, 0.33, -0.03), "shoe 1.1 m"), ((1.62, -0.62, -0.1), "person 1.6 m"), ((1.9, 0.75, 0.52), "table 1.8 m"), ((EAST, 1.35, 1.2), "back wall 4.5 m"), ((2.25, -1.45, 0.62), "chair 2.2 m")]


def dark(evening_light):
    """About 0.01 lux: the blinds closed, and a few tiny lights on the devices."""
    return evening_light * 1e-4


def picture_lamp(samples):
    """Lamp off and on, in the dark and with a street lamp outside. Then the same with the room lights on."""
    from PIL import Image

    start(samples)
    home()
    camera()
    lit = light_of(f"home {PICK}", [headlamp(BEAMS[PICK], LUMENS)])
    room_light, outside = light_of("home evening", evening()), light_of("home street", street(), NIGHT_SKY)
    low = dark(room_light)
    on = develop(low + lit)
    for name, picture in {"off": develop(low, 3000), "on": on, "evening": develop(room_light, 3000)}.items():
        Image.fromarray(picture).save(OUT / f"{name}.png")
    page("1-lamp-off-and-on", "Bob's own view at night", [
        (develop(low, 3000), "Dark home, lamp off"), (labeled(on, THINGS, PICK), f"Dark home, lamp on. The floor is clear up to the yellow line, {floor_reach(BEAMS[PICK], LUMENS, 0, 0):.1f} m"),
        (develop(outside, 3000), "Street lamp outside, lamp off"), (develop(outside + lit, 5500), "Street lamp outside, lamp on"),
    ], 2, "Standing still. 1 watt lamp, 79 lumens when warm, with the silver cone we picked (76 degrees).")
    page("2-room-lights", "The same place with the room lights on", [(labeled(develop(room_light, 3000), THINGS), "Two ordinary bulbs, 1500 lumens here and 600 in the hallway")], 1)
    page("3-how-sure", "How sure is this? The real camera may see half as well, or twice as well", [
        (develop(low + lit, better=better)[:, 330:980], text) for better, text in ((0.5, "If it sees half as well"), (1, "Our best estimate"), (2, "If it sees twice as well"))
    ], 3, "The lamp's light is worked out in real units. The camera's sensitivity comes from Raspberry Pi's published settings for the same sensor and lens.")


def picture_walking(samples):
    """How much the picture smears while he walks, with the head steadied."""
    lamp = f"home {PICK}"
    if not (OUT / "light" / f"{lamp}.npy").exists():
        start(samples)
        home()
        camera()
    shots = [(light_of(lamp, [headlamp(BEAMS[PICK], LUMENS)]), "Standing still")]
    for speed, share, text in ((0.25, 0.5, "Walking at 0.25 m/s, a typical moment"), (0.5, 0.5, "Walking at 0.5 m/s, a typical moment"), (0.5, 0.9, "Walking at 0.5 m/s, one of the worst moments")):
        start(samples)
        home()
        moving = [camera(), headlamp(BEAMS[PICK], LUMENS)]
        bpy.context.view_layer.update()
        move(moving, *shake(speed, share))
        shots.append((light_of(f"home walking {speed} {share} {PICK}", moving[1:]), text))
    x, y = 250, 330  # the part with the shoe, the table and the feet
    wide, tall = 760, 367
    pictures = [(develop(light)[y : y + tall, x : x + wide], text) for light, text in shots]
    page("4-walking", "Walking blurs the picture, but things stay recognizable", pictures, 2, "The middle of the view, enlarged a little. The movement is from the walking simulator, with the head steadied.")


def picture_hard(samples):
    """What is hard to see even with the lamp."""
    start(samples)
    black_things()
    camera()
    lamp = headlamp(BEAMS[PICK], LUMENS)
    beside = light_of(f"black {PICK}", [lamp])
    beside_day = light_of("black evening", evening())
    start(samples)
    home()
    near = (EAST - 0.4, 1.35, HIGH)
    camera(near)
    wall = light_of(f"wall {PICK}", [headlamp(BEAMS[PICK], LUMENS, (near[0] - 0.0023, near[1] - 0.028, HIGH))])
    start(samples)
    stairs()
    camera()
    ceiling = [glow("ceiling lamp", "AREA", (0.2, 0, TOP - 0.06), (0.2, 0, 0), 800, tint(3000), 0.3)]
    down, down_day = light_of(f"stairs {PICK}", [headlamp(BEAMS[PICK], LUMENS)]), light_of("stairs evening", ceiling)
    black = [((1.3, -0.62, -0.03), "black shoe 1.2 m"), ((1.35, 0.42, -0.03), "black shoe 1.2 m"), ((1.75, -1.15, 0.62), "black chair 1.6 m")]
    page("5-hard-to-see", "What is hard to see", [
        (labeled(develop(beside), black), "Black things on a dark floor, lamp on: easy to miss"), (develop(beside_day, 3000), "The same with the room lights on"),
        (labeled(develop(down), [((1.05, 0, 0.06), "stairs start here, 0.9 m")]), "Stairs going down, lamp on: the drop looks like a wall"), (develop(down_day, 3000), "The same with the hallway light on: no better"),
    ], 2)
    page("6-white-wall", "A white wall, 40 cm away: he does not blind himself", [(develop(wall), "The camera turns itself down, and the lamp's bright spot stays readable")], 1)


def small_things():
    """Low things to trip over: a cable, two toy bricks and a book."""
    rubber, red, yellow = plain("cable", "#e9e7e2", 0.5), plain("red brick", "#a8372d", 0.35), plain("yellow brick", "#d9a92c", 0.35)
    bend = bpy.data.curves.new("cable", "CURVE")
    bend.dimensions, bend.bevel_depth = "3D", 0.003
    line = bend.splines.new("BEZIER")
    places = [(1.6, -2.0), (1.45, -1.2), (1.75, -0.7), (1.4, -0.25), (1.52, -0.05)]
    line.bezier_points.add(len(places) - 1)
    for point, (x, y) in zip(line.bezier_points, places):
        point.co, point.handle_left_type, point.handle_right_type = (x, y, 0.003), "AUTO", "AUTO"
    bend.materials.append(rubber)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("cable", bend))
    box("brick", (1.0, 1.032), (-0.12, -0.056), (0, 0.019), red, 0.0006)
    box("brick", (1.17, 1.202), (-0.42, -0.356), (0, 0.019), yellow, 0.0006)
    box("book", (1.25, 1.4), (-0.02, 0.2), (0, 0.022), plain("book", "#8d7f6b", 0.6), 0.001)


def picture_shadows(samples):
    """What the lamp's place does to shadows: next to the camera, or low on the chest."""
    start(samples)
    room()
    small_things()
    camera()
    places = {"face": (LAMP, "Lamp in the face, right next to the camera: hardly any shadows"), "chest": ((0.06, 0, 0.17), "The same lamp on his chest, 20 cm lower: long shadows show every edge")}
    pictures = []
    for name, (at, text) in places.items():
        light = light_of(f"small {name} {PICK}", [headlamp(BEAMS[PICK], LUMENS, at)])
        pictures.append((develop(light)[395:680, 465:905], text))
    page("7-shadows", "Small things on the floor: a cable, two toy bricks and a thin book, about 1 m away", pictures, 2, "The middle of the view, enlarged.")


def picture_strip(samples):
    """Legs, a chair and a shoe, further and further away."""
    pictures = []
    for far in (1, 2, 3, 5):
        start(samples)
        lineup(far)
        camera()
        light = light_of(f"lineup {far} {PICK}", [headlamp(BEAMS[PICK], LUMENS)])
        pictures.append((develop(light)[240:600, 320:960], f"{far} m"))
    page("8-how-far", "Legs, a chair and a shoe, at 1, 2, 3 and 5 m", pictures, 2, "The middle half of Bob's view, with the 1 watt lamp and its silver cone.")


LENSES = {  # beam, tipped down in degrees, and what to call it
    "bare": (0, "No lens, only a clear window (140 degrees)"),
    "10170 reflector": (0, "Reflector, 76 degrees"),
    "10003/25 wide": (0, "Lens, 41 degrees"),
    "10003/25 wide, down": (10, "The same lens, tipped 10 degrees down"),
    "10003/L25 oval": (0, "Oval lens, 44 x 15 degrees"),
    "10193 narrow": (0, "Narrow lens, 18 degrees"),
}


def clear(light, better=1.0):
    """How far each pixel stands out from the grain: above 3 or so, things are easy to make out."""
    shade = np.array(tuning("alsc")["luminance_lut"]).reshape(32, 32)
    shade = np.repeat(np.repeat(shade, math.ceil(SIZE[1] / 32), 0), SIZE[0] // 32, 1)[: SIZE[1]]
    caught = (light @ LUMA) * LENS * CAUGHT * better / shade * SHUTTER * PIXELS / 2
    return caught / np.sqrt(caught + READ**2 * PIXELS / 2)


def picture_lenses(samples):
    """The same view with six ways to shape the light."""
    start(samples)
    home()
    camera()
    pictures = []
    print(f"{'':22} middle cd   share of the view that is clear   floor clear up to, m: ahead, 20 and 40 degrees aside")
    for name, (down, text) in LENSES.items():
        beam = BEAMS[name.removesuffix(", down")]
        light = light_of(f"home {name.replace('/', '-')}", [headlamp(beam, LUMENS, down=down)])
        seen = clear(light) > 3
        floors = [floor_reach(beam, LUMENS, down, aside) for aside in (0, 20, 40)]
        print(f"{name:22} {beam.toward(0, 0, 1, LUMENS):9.0f} {seen.mean():9.0%}   {seen[SIZE[1] // 2:].mean():9.0%} of the lower half   ", *(f"{far:.1f}" for far in floors))
        pictures.append((develop(light), text))
    page("9-lenses", "Which lens? The same 1 watt lamp, six ways", pictures, 3, "All with the same 1 watt LED. The beams are the lens maker's measurements on similar LEDs, the cone's sharp edge is measured too.")

    now, bare = (light_of(f"home {name}", [headlamp(BEAMS[name], LUMENS)]) for name in (PICK, "bare"))
    for name, times in (("bare", 1), (PICK, 1), (PICK, 2)):
        beam, lumens = BEAMS[name], LUMENS * times
        floor = " ".join(f"{floor_reach(beam, lumens, 0, aside):.1f}" for aside in (0, 20, 40))
        things = ", ".join(f"{what} {reach(beam, lumens, bright):.1f}" for what, bright in (("jeans", 0.15), ("black chair", 0.03), ("white wall", 0.75)))
        print(f"{name} x{times}: floor clear up to {floor} m, ahead and 20 and 40 degrees aside. Standing things ahead, m: {things}")
    page("10-our-pick", "Our pick: the silver cone with 1 watt", [
        (develop(bare), f"No cone, 1 watt: the floor is clear up to {floor_reach(BEAMS['bare'], LUMENS, 0, 0):.1f} m"),
        (develop(now), f"Silver cone, 1 watt: {floor_reach(BEAMS[PICK], LUMENS, 0, 0):.1f} m"),
        (develop(2 * now), f"Silver cone, twice the light: {floor_reach(BEAMS[PICK], 2 * LUMENS, 0, 0):.1f} m"),
        (develop(now, better=0.5), f"Silver cone, 1 watt, if the camera sees half as well as we think: {floor_reach(BEAMS[PICK], LUMENS / 2, 0, 0):.1f} m"),
    ], 2, "The cone's beam is the maker's own measurement. Twice the light means two LEDs, or a 3 watt one.")


def reach(beam, lumens, brightness, aside=0, better=1.0):
    """How far away, in m, something that stands there is still clear, by the lamp's own light."""
    strength = beam.toward(math.sin(math.radians(aside)), 0, math.cos(math.radians(aside)), lumens)
    return max((far for far in np.arange(0.4, 15, 0.05) if plain_to_see(strength / far**2 * brightness / math.pi, better)), default=0)


def plain_to_see(brightness, better=1.0):
    """Whether the camera sees something this bright, in cd/m2, 3 times as strong as the grain."""
    caught = brightness * LENS * CAUGHT * better * SHUTTER * PIXELS / 2
    return caught / math.sqrt(caught + READ**2 * PIXELS / 2) > 3


def floor_reach(beam, lumens, down, aside, brightness=0.35):
    """How far ahead, in m, a wooden floor is still clear in the picture, by the lamp's own light."""
    best = 0
    for far in np.arange(0.4, 8, 0.01):
        x, y = far * math.cos(math.radians(aside)), far * math.sin(math.radians(aside))
        tip = math.radians(down)
        ray = np.array([y, -HIGH * math.cos(tip) + x * math.sin(tip), x * math.cos(tip) + HIGH * math.sin(tip)]) / math.hypot(far, HIGH)
        lux = beam.toward(*ray, lumens) * HIGH / math.hypot(far, HIGH) ** 3
        if plain_to_see(lux * brightness / math.pi):
            best = far
    return best


def eyes(light, bright: float):
    """The scene the way your own eyes might see it once they are used to the dark. `bright`: cd/m2 that look white."""
    shown = 1 - np.exp(-2.5 * np.clip(light, 0, None) / bright)
    return (np.where(shown < 0.0031308, 12.92 * shown, 1.055 * shown ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


def bob():
    """The robot itself, standing at 0, 0."""
    from scene import Robot, sim

    model = sim.build_model(sim.our_robot())
    Robot(model).stand(model)


def picture_above(samples, choice=PICK, down=0.0):
    """Where the light falls and what the camera sees, from above and from behind him."""
    from PIL import Image, ImageDraw

    start(samples, (1600, 900))
    ceiling = home()[0]
    bob()
    ceiling.visible_camera = False
    beam = BEAMS[choice]
    lamp, others = headlamp(beam, LUMENS, down=down), evening()
    view = bpy.data.cameras.new("above")
    view.type, view.ortho_scale = "ORTHO", 8.0
    above = bpy.data.objects.new("above", view)
    above.location = (2.2, 0.1, 9)
    bpy.context.scene.collection.objects.link(above)
    bpy.context.scene.camera = above
    lit = light_of(f"above {choice}", [lamp]) + 0.006 * light_of("above evening", others)
    image = Image.fromarray(eyes(lit, 2))
    draw = ImageDraw.Draw(image, "RGBA")

    def at(x, y):
        return 800 + (x - 2.2) * 200, 450 - (y - 0.1) * 200

    def ring(far, reach=51.0):
        return [at(EYE[0] + far * math.cos(a), EYE[1] + far * math.sin(a)) for a in np.radians(np.linspace(-reach, reach, 80))]

    blue, yellow = (120, 200, 255, 255), (255, 214, 90, 255)
    for side in (-51, 51):
        draw.line([at(*EYE[:2]), ring(6, 51)[0 if side < 0 else -1]], fill=blue, width=3)
    for far in (1, 2, 3, 4):
        draw.line(ring(far), fill=(120, 200, 255, 130), width=2)
        words(draw, (at(EYE[0] + far, 0)[0], 640 + 20 * far), f"{far} m", 22)
    edge = [at(EYE[0] + r * math.cos(a), EYE[1] + r * math.sin(a)) for a in np.radians(np.linspace(-51, 51, 103)) if (r := floor_reach(beam, LUMENS, down, math.degrees(a)))]
    draw.line(edge, fill=yellow, width=5)
    draw.line(ring(HIGH / math.tan(math.radians(33.5))), fill=(255, 130, 110, 255), width=4)
    words(draw, (330, 16), "Blue: what the camera sees, 102 degrees wide", 22)
    words(draw, (330, 56), "Yellow: up to here the floor is clear in the picture", 22)
    words(draw, (330, 96), "Red: closer than 0.6 m the floor is below his view", 22)
    image.save(OUT / "above.png")
    page("11-from-above", "Where the light falls, and what the camera sees", [(image, "From above, as your eyes would see it once used to the dark. A little room light is added, so that the furniture shows")], 1)
    view.type, view.lens = "PERSP", 24
    aim(above, (-1.15, -0.75, 1.05), (1.35, 0.1, 0.12))
    behind = light_of(f"behind {choice}", [lamp]) + 0.003 * light_of("behind evening", others)
    Image.fromarray(eyes(behind, 3)).save(OUT / "behind.png")
    page("12-from-behind", "Bob lighting his way", [(eyes(behind, 3), "From behind him, as your eyes would see it. A little room light is added, so that the furniture shows")], 1)


PAGES = {"lamp": picture_lamp, "walking": picture_walking, "hard": picture_hard, "shadows": picture_shadows, "strip": picture_strip, "lenses": picture_lenses, "above": picture_above}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pictures", nargs="*", metavar="picture", help=", ".join(PAGES))
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--again", action="store_true", help="work the light out again, after a change to the home or the lamp")
    args = parser.parse_args()
    if unknown := set(args.pictures) - set(PAGES):
        parser.error(f"no picture called {', '.join(unknown)}. There are: {', '.join(PAGES)}")
    if args.again:
        for old in (OUT / "light").glob("*.npy"):
            old.unlink()
    print(f"The lamp: {led()[0] * 1000:.0f} mA, {LUMENS:.0f} lm when warm")
    for name in args.pictures or PAGES:
        PAGES[name](args.samples)


if __name__ == "__main__":
    main()
