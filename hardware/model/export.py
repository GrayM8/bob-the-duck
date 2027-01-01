"""Writes the model for the viewer and for CAD programs into _out.

    uv run export.py              robot.json, robot.glb, stress.json, and the build sheet: sheet.json and wiring.webp
    uv run export.py --step       robot.step too
    uv run export.py --to folder  the three files into another folder
"""

import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

import numpy as np

import check
import joints
import shapes
import stress_map
from core import Item, Loop, Part, Robot, Wire, turned
from robot import robot

sys.path.append(str(shapes.HERE.parents[1] / "docs"))
import versions  # noqa: E402

CLASHES = shapes.OUT / "clashes.json"  # what check.py found, and for which robot

# How each finish looks: metallic, roughness, see-through.
FINISH = {
    "plastic": (0.0, 0.55, 1.0),
    "metal": (0.9, 0.35, 1.0),
    "glass": (0.0, 0.05, 1.0),
    "rubber": (0.0, 0.95, 1.0),
    "board": (0.0, 0.45, 1.0),
    "glow": (0.0, 0.6, 1.0),
}


def linear(color: str) -> list[float]:
    """A web color as the brightness values a 3D file wants."""
    parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [round(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4, 5) for c in parts]


def quaternion(matrix: np.ndarray) -> list[float]:
    from scipy.spatial.transform import Rotation

    return [round(float(v), 7) + 0.0 for v in Rotation.from_matrix(matrix).as_quat()]


class Glb:
    """A binary glTF file with one node per item. Items of the same part share their triangles.

    Points are whole numbers between -32767 and 32767, which the node scales back to millimeters."""

    def __init__(self):
        self.data = bytearray()
        self.views, self.accessors, self.meshes, self.nodes, self.materials = [], [], [], [], []
        self.looks: dict[tuple[str, str], int] = {}
        self.done: dict[str, tuple[int, np.ndarray, float]] = {}

    def view(self, raw: bytes, target: int, stride: int | None = None) -> int:
        self.data += b"\0" * (-len(self.data) % 4)
        view = {"buffer": 0, "byteOffset": len(self.data), "byteLength": len(raw), "target": target}
        if stride:
            view["byteStride"] = stride
        self.data += raw
        self.views.append(view)
        return len(self.views) - 1

    def material(self, color: str, finish: str) -> int:
        if (color, finish) not in self.looks:
            metallic, roughness, alpha = FINISH[finish]
            look = {
                "name": f"{finish} {color}",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [*linear(color), alpha],
                    "metallicFactor": metallic,
                    "roughnessFactor": roughness,
                },
            }
            if finish == "glow":
                look["emissiveFactor"] = linear(color)
            self.looks[color, finish] = len(self.materials)
            self.materials.append(look)
        return self.looks[color, finish]

    def mesh(self, part: Part) -> tuple[int, np.ndarray, float]:
        """The part's triangles, and the middle and step that turn its whole numbers into mm."""
        if part.id in self.done:
            return self.done[part.id]
        built = shapes.build(part)
        low, high = built.corners.min(0), built.corners.max(0)
        middle, step = (low + high) / 2, float((high - low).max() / 2 / 32767)
        pieces = []
        for body in built.bodies:
            points = np.round((body.points - middle) / step).clip(-32767, 32767).astype("<i2")
            normals = np.round(body.normals * 127).astype("i1")
            both = np.zeros(len(points), dtype=[("p", "<i2", 4), ("n", "i1", 4)])
            both["p"][:, :3], both["n"][:, :3] = points, normals
            wide = len(points) > 65535
            vertices = self.view(both.tobytes(), 34962, 12)
            corners = self.view(body.faces.astype("<u4" if wide else "<u2").tobytes(), 34963)
            first = len(self.accessors)
            self.accessors += [
                {"bufferView": vertices, "componentType": 5122, "count": len(points), "type": "VEC3", "min": points.min(0).tolist(), "max": points.max(0).tolist()},
                {"bufferView": vertices, "byteOffset": 8, "componentType": 5120, "normalized": True, "count": len(points), "type": "VEC3"},
                {"bufferView": corners, "componentType": 5125 if wide else 5123, "count": body.faces.size, "type": "SCALAR"},
            ]  # fmt: skip
            pieces.append({"attributes": {"POSITION": first, "NORMAL": first + 1}, "indices": first + 2, "material": self.material(body.color, body.finish), "extras": {"name": body.name}})
        self.meshes.append({"name": part.id, "primitives": pieces})
        self.done[part.id] = len(self.meshes) - 1, middle, step
        return self.done[part.id]

    def add(self, item: Item):
        mesh, middle, step = self.mesh(item.part)
        way = turned(item.turn)
        self.nodes.append(
            {
                "name": item.id,
                "mesh": mesh,
                "translation": [round(float(v), 4) for v in way @ middle + item.at],
                "rotation": quaternion(way),
                "scale": [step] * 3,
            }
        )

    def write(self, file):
        self.data += b"\0" * (-len(self.data) % 4)
        head = {
            "asset": {"version": "2.0", "generator": "bob-the-duck hardware/model"},
            "extensionsUsed": ["KHR_mesh_quantization"],
            "extensionsRequired": ["KHR_mesh_quantization"],
            "scene": 0,
            "scenes": [{"nodes": list(range(len(self.nodes)))}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "materials": self.materials,
            "accessors": self.accessors,
            "bufferViews": self.views,
            "buffers": [{"byteLength": len(self.data)}],
        }
        text = json.dumps(head, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        total = 12 + 8 + len(text) + 8 + len(self.data)
        file.write_bytes(
            struct.pack("<III", 0x46546C67, 2, total)
            + struct.pack("<II", len(text), 0x4E4F534A) + text
            + struct.pack("<II", len(self.data), 0x004E4942) + self.data
        )  # fmt: skip


def rounded(values, digits=2) -> list[float]:
    return [round(float(v), digits) + 0.0 for v in values]


def part_entry(item: Item) -> dict:
    """What the viewer knows about one item. Places and directions are for the robot at rest."""
    part, way = item.part, turned(item.turn)
    points = shapes.put(item, shapes.build(part).corners)
    return {
        "id": item.id,
        "name": part.name,
        "area": item.area,
        "body": item.on,
        "layer": part.layer,
        "kind": part.kind,
        "purpose": part.purpose,
        "material": part.material,
        "version": versions.of(item.id, trial=part.id.endswith("_new")),  # such as "Head v4.1, face v6", or nothing
        "maker": part.maker,
        "grams": part.grams,
        "price": part.price,
        "link": part.link,
        "shape": {
            "truth": part.shape.truth,
            "link": part.shape.link,
            "tolerance": part.shape.tolerance,
            "note": part.shape.note,
        },
        "box": [rounded(points.min(0)), rounded(points.max(0))],
        "pull": rounded(item.pull, 3),
        "order": item.order,
        "held_by": list(item.held_by),
        "decided": item.decided,
        "ports": [
            {"name": port.name, "at": rounded(way @ port.at + item.at), "out": rounded(way @ port.out, 3), "plug": port.plug, "pins": list(port.pins)}
            for port in part.ports
        ],
    }  # fmt: skip


def wire_entry(wire: Wire, items: dict[str, Item]) -> dict:
    points = check.way_points(wire, items)
    needed = check.length(np.array([place for _, place in points]))
    loops, number = [], 2
    for point in wire.via:
        if isinstance(point, Loop):
            loops.append({"joints": point.joints, "first": number, "angles": point.angles, "points": [[rounded(at, 1) for at in shape] for shape in point.shapes]})
        number += len(point.shapes[0]) if isinstance(point, Loop) else 1
    still = {body: (np.eye(3), np.zeros(3)) for body, _ in points}
    return {
        "id": wire.id,
        "name": wire.name,
        "from": wire.start,
        "to": wire.end,
        "path": [[on, *rounded(place, 1)] for on, place in points],
        "loops": loops,
        "thin": [[k, *rounded(side, 2)] for k, side in check.thin_sides(wire, items, still)],
        "d": wire.d,
        "flat": wire.flat,
        "color": wire.color,
        "carries": wire.carries,
        "gauge": wire.gauge,
        "version": versions.of("wire"),
        "length": round(wire.long or needed),
        "price": wire.part.price if wire.part else None,
        "link": wire.part.link if wire.part else "",
        "decided": wire.decided,
    }


def mark(model: Robot) -> str:
    """Changes whenever a part's shape or place does."""
    places = [(i.id, shapes.fingerprint(i.part), i.on, i.at, i.turn, i.may_touch, i.held_by, i.order) for i in model.items]
    ways = [(w.id, w.start, w.end, w.via, w.d, w.flat, w.long, w.decided) for w in model.wires]
    plan = [(step.adds, step.bench) for step in model.steps]
    return hashlib.md5(repr((places, ways, plan)).encode()).hexdigest()


def checked(model: Robot) -> dict:
    """What check.py found, if it looked at this very robot."""
    if CLASHES.exists():
        saved = json.loads(CLASHES.read_text(encoding="utf-8"))
        if saved["mark"] == mark(model):
            return saved
    print("The robot changed since the last check: run check.py to find out what clashes.")
    return {"clashes": [], "questions": []}


def sheet(model: Robot, folder: Path):
    """What to buy, what to check and how he goes together, from hardware/build-page/facts.py."""
    sys.path.append(str(shapes.HERE.parent / "build-page"))  # at the end: it has a check.py too
    import facts

    (folder / "sheet.json").write_text(json.dumps(facts.facts(facts.Robot(model)), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (folder / "wiring.webp").write_bytes(facts.picture()[0])


def step(model: Robot):
    """One STEP file with every part named and colored, for any CAD program."""
    from copy import copy

    from build123d import Color, Compound, Extrinsic, Location, export_step

    parts, areas = {}, {}
    for item in model.items:
        if item.part.id not in parts:
            parts[item.part.id] = shapes.cad(item.part)
        pieces = []
        for solid, body in zip(parts[item.part.id], shapes.build(item.part).bodies):
            piece = copy(solid)
            piece.label, piece.color = body.name, Color(body.color)
            pieces.append(piece)
        whole = Compound(label=item.id, children=pieces)
        areas.setdefault(item.area, []).append(whole.moved(Location(item.at, item.turn, Extrinsic.XYZ)))
        areas[item.area][-1].label = item.id
    robot = Compound(label="Bob", children=[Compound(label=area, children=items) for area, items in areas.items()])
    export_step(robot, shapes.OUT / "robot.step", write_pcurves=False)


def chosen() -> argparse.Namespace:
    """Where the files go."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--to", type=Path, default=shapes.OUT)
    return parser.parse_known_args()[0]


def main(folder: Path = shapes.OUT):
    start = time.time()
    model = robot()
    glb = Glb()
    for item in model.items:
        glb.add(item)
    folder.mkdir(parents=True, exist_ok=True)
    glb.write(folder / "robot.glb")
    found = checked(model)
    about = {
        "units": "mm",
        "bodies": joints.bodies(),
        "parts": [part_entry(item) for item in model.items],
        "wires": [wire_entry(wire, {item.id: item for item in model.items}) for wire in model.wires],
        "clashes": found["clashes"],
        "questions": found["questions"],
        "steps": [{"title": s.title, "text": s.text, "tool": s.tool, "adds": list(s.adds)} for s in model.steps],
    }
    (folder / "robot.json").write_text(json.dumps(about, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (folder / "stress.json").write_text(json.dumps(stress_map.for_viewer(model), separators=(",", ":")), encoding="utf-8")
    sheet(model, folder)
    size = sum((folder / name).stat().st_size for name in ("robot.glb", "robot.json", "stress.json", "sheet.json", "wiring.webp")) / 1e6
    print(f"{len(model.items)} items, {size:.1f} MB, {time.time() - start:.1f} s -> {folder}")
    if "--step" in sys.argv:
        start = time.time()
        step(model)
        print(f"robot.step, {(shapes.OUT / 'robot.step').stat().st_size / 1e6:.0f} MB, {time.time() - start:.0f} s")


if __name__ == "__main__":
    main(chosen().to)
