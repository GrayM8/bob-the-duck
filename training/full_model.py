"""The whole 3D model in the simulator: every part, screw and wire of hardware/model/, moving with the joints.

    model = sim.build_model(sim.our_robot(), full_model.add())

It is only there to be looked at. Nothing in it weighs or touches anything, so the robot walks and falls
exactly as it does without it. Wires draws the wires into a picture, because MuJoCo can't bend them.
"""

import json
import os
import struct
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import mujoco
import numpy as np

from sim import BODY, HERE, Bob, build_model, next_robot, our_robot
from sim_shapes import BODIES, straight

MODEL = HERE.parent / "hardware" / "model"
sys.path.append(str(MODEL))
import wire_shape  # noqa: E402  needs nothing but numpy

VERSIONS = {"today": "today's", "new": "next"}  # of the lower legs, and what to call them
# Geom groups, which the viewer shows and hides with the keys 1 to 5. The floor is in group 0.
LAYERS = {"shell": 1, "frame": 2, "servo": 3, "electronics": 4, "screw": 5}
HEAD_LINKS = ("head", "left_antenna", "right_antenna")
COVERS = {"on": 1.0, "see-through": 0.13, "off": 0.0}  # how solid the covers look


def shows(legs: str = "today") -> str:
    """Which version of the robot this is, for titles and file names."""
    return f"new head and body, {VERSIONS[legs]} legs"


def export(legs: str = "today") -> Path:
    """The folder with robot.json and robot.glb, made now if they are missing or out of date."""
    folder = MODEL / "_out" / f"simulation-{legs}"
    file = folder / "robot.json"
    sources = [HERE / "sim.py", BODY / "body.toml"]
    for place in (MODEL, MODEL / "parts", BODY / "design", BODY / "design" / "frame", BODY / "frame"):
        sources += [path for path in place.glob("*.*") if path.is_file()]
    if not file.exists() or file.stat().st_mtime < max(path.stat().st_mtime for path in sources):
        why = "has changed" if file.exists() else "isn't here yet"
        print(f"The 3D model {why}, so hardware/model/export.py makes it. That takes a minute or two at first.", flush=True)
        command = ["uv", "run", "--locked", "export.py", "--legs", legs, "--to", str(folder)]
        clean = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
        if subprocess.run(command, cwd=MODEL, env=clean).returncode:
            raise SystemExit("hardware/model/export.py didn't work: see above.")
    return folder


def read_glb(file: Path) -> tuple[dict, list[list[tuple]]]:
    """What robot.glb describes, and points, normals and triangles for every piece of every mesh.
    It only reads files laid out like those of hardware/model/export.py."""
    raw = file.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    about, data = json.loads(raw[20 : 20 + size]), raw[28 + size :]

    def read(accessor: int, kind) -> np.ndarray:
        entry = about["accessors"][accessor]
        start = about["bufferViews"][entry["bufferView"]]["byteOffset"]
        return np.frombuffer(data, kind, entry["count"], start)

    meshes = []
    for mesh in about["meshes"]:
        meshes.append([])
        for piece in mesh["primitives"]:
            both = read(piece["attributes"]["POSITION"], [("point", "<i2", 4), ("normal", "i1", 4)])
            wide = about["accessors"][piece["indices"]]["componentType"] == 5125
            triangles = read(piece["indices"], "<u4" if wide else "<u2").astype(np.int32)
            normals = both["normal"][:, :3].astype(float)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
            meshes[-1].append((both["point"][:, :3].astype(float), normals, triangles))
    return about, meshes


def add(legs: str = "today") -> Callable[[mujoco.MjSpec], None]:
    """What to give sim.build_model as its second argument."""
    folder = export(legs)
    return lambda spec: put_in(spec, folder)


def put_in(spec: mujoco.MjSpec, folder: Path):
    """Add the exported parts, and hide the simpler shapes that do the touching."""
    robot = json.loads((folder / "robot.json").read_text(encoding="utf-8"))
    about, meshes = read_glb(folder / "robot.glb")
    parts = {part["id"]: part for part in robot["parts"]}

    rest = straight(spec.compile())
    base = rest.body("base").xpos
    links = {link: spec.body(body) for link, body in BODIES.items()}

    def local(link: str, at) -> np.ndarray:
        """A point in mm from the base point, as its link sees it, in m."""
        frame = rest.body(BODIES[link])
        return frame.xmat.reshape(3, 3).T @ (base + np.array(at) / 1000 - frame.xpos)

    # Sharper shadows, only a few meters round the robot. So the light goes along with it.
    spec.visual.map.shadowclip = 5.0
    for light in spec.worldbody.lights:
        light.mode = mujoco.mjtCamLight.mjCAMLIGHT_TRACKCOM
    spec.visual.headlight.ambient, spec.visual.headlight.diffuse = [0.52] * 3, [0.32] * 3

    spec.add_material(name="hidden", rgba=[0, 0, 0, 0])
    for geom in spec.geoms:
        if geom.parent.name != "world":
            geom.material = "hidden"

    for look in about["materials"]:
        surface = look["pbrMetallicRoughness"]
        *color, alpha = surface["baseColorFactor"]
        rough = surface["roughnessFactor"]
        for name in (look["name"], f"cover {look['name']}"):  # covers have their own, to turn see-through
            spec.add_material(
                name=name,
                rgba=[*np.power(color, 1 / 2.2), alpha],
                metallic=surface["metallicFactor"],
                roughness=rough,
                specular=0.35,
                shininess=1 - rough,
            )

    known = set()
    for node in about["nodes"]:
        part, mesh = parts[node["name"]], about["meshes"][node["mesh"]]
        if part["layer"] == "wire":
            continue  # boxes that keep room for wires, and no real parts
        x, y, z, w = node["rotation"]
        turn = np.zeros(4)
        back = rest.body(BODIES[part["body"]]).xquat * [1, -1, -1, -1]
        mujoco.mju_mulQuat(turn, back, np.array([w, x, y, z]))
        for i, (points, normals, triangles) in enumerate(meshes[node["mesh"]]):
            name = f"{mesh['name']} {i}"
            if name not in known:
                known.add(name)
                spec.add_mesh(
                    name=name,
                    uservert=points.ravel() * node["scale"][0] / 1000,
                    usernormal=normals.ravel(),
                    userface=triangles,
                    userfacenormal=triangles,
                    inertia=mujoco.mjtMeshInertia.mjMESH_INERTIA_SHELL,
                )
            look = about["materials"][mesh["primitives"][i]["material"]]["name"]
            links[part["body"]].add_geom(
                name=f"{part['id']} {i}",
                type=mujoco.mjtGeom.mjGEOM_MESH,
                meshname=name,
                pos=local(part["body"], node["translation"]),
                quat=turn,
                material=f"cover {look}" if part["layer"] == "shell" else look,
                group=LAYERS[part["layer"]],
                mass=0,
                contype=0,
                conaffinity=0,
            )


class Wires:
    """Draws the wires the way the web viewer does: along their points, with the loops at the joints bending, and flat
    cables twisting to where they should face. They don't hang or pull."""

    def __init__(self, model: mujoco.MjModel, folder: Path):
        rest = straight(model)
        base = rest.body("base").xpos
        frames = {link: rest.body(body) for link, body in BODIES.items()}

        def local(link: str, places, turn=False) -> np.ndarray:
            """Places in mm in the robot's frame, as the link sees them, in m. turn: ways instead of places."""
            places = np.array(places, float)
            return (places if turn else base + places / 1000 - frames[link].xpos) @ frames[link].xmat.reshape(3, 3)

        self.wires = []
        for wire in json.loads((folder / "robot.json").read_text(encoding="utf-8"))["wires"]:
            on = [link for link, *_ in wire["path"]]
            self.wires.append({
                "body": np.array([model.body(BODIES[link]).id for link in on]),
                "at": np.array([local(link, at) for link, *at in wire["path"]]),
                "loops": [(model.joint(loop["joint"]).qposadr[0], loop["first"], loop["angles"], [local(on[loop["first"]], shape) for shape in loop["points"]]) for loop in wire["loops"]],
                "thin": [(k, local(on[k], side, turn=True)) for k, *side in wire["thin"]],
                "size": np.array(wire["flat"] or [wire["d"]] * 2) / 1000,
                "color": np.array([int(wire["color"][i : i + 2], 16) / 255 for i in (1, 3, 5)] + [1], np.float32),
            })  # fmt: skip

    def draw(self, scene: mujoco.MjvScene, data: mujoco.MjData, steps: int = 3):
        """Adds them to a scene, after everything else. steps: pieces between two points, so 1 is quick and has corners."""
        for wire in self.wires:
            at = wire["at"].copy()
            for joint, first, angles, shapes in wire["loops"]:
                at[first : first + len(shapes[0])] = wire_shape.between(list(zip(angles, shapes)), np.degrees(data.qpos[joint]))
            turned = data.xmat[wire["body"]].reshape(-1, 3, 3)
            points = np.einsum("nij,nj->ni", turned, at) + data.xpos[wire["body"]]
            thin = [(k * steps, turned[k] @ side) for k, side in wire["thin"]]
            turns, middles, long = wire_shape.places(wire_shape.curve(points, steps), thin)
            wide, thick = wire["size"] / 2
            kind = mujoco.mjtGeom.mjGEOM_CAPSULE if wide == thick else mujoco.mjtGeom.mjGEOM_BOX
            for turn, middle, half in zip(turns, middles, long / 2):
                if scene.ngeom >= scene.maxgeom:
                    return
                size = np.array([wide, wide, half]) if wide == thick else np.array([wide, thick, half])
                mujoco.mjv_initGeom(scene.geoms[scene.ngeom], kind, size, middle, turn.ravel(), wire["color"])
                scene.ngeom += 1


def set_covers(model: mujoco.MjModel, option: mujoco.MjvOption, solid: float):
    """How solid the covers look: one of COVERS, or anything between 0 and 1."""
    option.geomgroup[LAYERS["shell"]] = solid > 0
    for i in range(model.nmat):
        if model.material(i).name.startswith("cover "):
            model.mat_rgba[i, 3] = solid


def bob(legs: str = "today") -> Bob:
    """Our robot with the whole 3D model, and a head as heavy as the one drawn there: the simulation
    still has our first head."""
    robot = json.loads((export(legs) / "robot.json").read_text(encoding="utf-8"))
    drawn = sum(part["grams"] for part in robot["parts"] if part["body"] in HEAD_LINKS)
    plain = build_model(our_robot())
    simulated = 1000 * plain.body(BODIES["head"]).subtreemass[0]
    ours = next_robot(head=drawn - simulated, feet=0)
    duck = Bob(build_model(ours, add(legs)), robot=ours)
    duck.wires = Wires(duck.model, export(legs))
    return duck
