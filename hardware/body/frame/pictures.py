# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["build123d==0.15.0", "pyvista==0.49.3", "numpy==2.6.0", "scipy==1.18.1", "trimesh==5.2.6", "python-fcl==0.7.0.11", "manifold3d==4.0.0", "pillow==13.0.0"]
# ///
"""Draws the trunk frame with the bought parts it holds, put together and taken apart, into _out/. Only our own parts, never the ones they replace.

    uv run pictures.py                       together.png and apart.png, from the robot model with the new frame
    uv run pictures.py mine.step other.step  only these shapes, from four sides, as shapes.png
"""
import sys
from pathlib import Path

import numpy as np
import pyvista as pv

HERE = Path(__file__).parent
OUT = HERE / "_out"
sys.path.insert(0, str(HERE.parents[1] / "model"))
COLORS = {"trunk_bottom": "#d98a4a", "trunk_top_front": "#7ea6c9", "trunk_top_back": "#8dbb7f", "neck_plate": "#c9b14a", "battery_cradle": "#b9a3cc", "battery_bar": "#cf8fa3", "adapter_holder": "#6fb3a8", "button_key": "#2a2b2e", "button_housing": "#b9a3cc"}
AWAY = {  # how far each part moves in apart.png
    "trunk_bottom": (0, 0, -62), "neck_plate": (62, 0, 0), "adapter_holder": (92, 0, 0), "servo_adapter": (124, 0, 0), "trunk_top_back": (-78, 0, 0), "battery_cradle": (-78, 0, -68), "battery_bar": (-78, 75, -68),
    "left_hip_yaw_servo": (78, 0, 0), "right_hip_yaw_servo": (78, 0, 0), "neck_pitch_servo": (44, 0, 48), "left_hip_bearing": (0, 0, -30), "right_hip_bearing": (0, 0, -30),
    "motion_sensor": (-78, 0, -20), "power_board": (-78, 0, 44), "battery": (-215, 0, -68), "charging_jack": (-100, 0, -68), "jack_washer": (-106, 0, -68), "jack_nut": (-112, 0, -68), **{f"button_{n}": (-115, 0, -44) for n in ("key", "housing", "switch", "light", "board")},
}  # fmt: skip
NAMES = {"trunk_bottom": "hip carrier", "trunk_top_front": "front deck", "trunk_top_back": "back cage", "neck_plate": "neck plate", "battery_cradle": "battery cradle", "battery_bar": "battery bar",
         "left_hip_yaw_servo": "hip servo", "neck_pitch_servo": "neck servo", "left_hip_bearing": "bearing", "power_board": "power board", "battery": "battery", "motion_sensor": "motion sensor", "servo_adapter": "servo board"}  # fmt: skip
VIEWS = [(35, 25), (215, 25), (35, -30), (90, 0)]


def poly(points, faces):
    return pv.PolyData(np.asarray(points, float), np.c_[np.full(len(faces), 3), np.array(faces)].ravel())


def mesh(file):
    from build123d import import_step

    points, faces = import_step(str(file)).tessellate(0.05, 0.2)
    return poly([tuple(p) for p in points], faces)


def model():
    """What the new frame is made of and holds: id -> (item, [(mesh, color)])."""
    import shapes
    from core import turned
    from robot import robot

    found, items = {}, robot().items
    held = {i.id: i for i in items if i.on == "trunk" and i.part.kind == "screw" and i.id not in AWAY}
    for i in items:
        if i.id in AWAY or i.id == "trunk_top_front" or i.id in held:
            turn = turned(i.turn).T
            found[i.id] = i, [(poly(b.points.astype(float) @ turn + i.at, b.faces), COLORS.get(i.id) or b.color or "#303236") for b in shapes.build(i.part).bodies]
    return found


def moved(name, item):
    """Where a part goes in apart.png. An insert stays in its part. A screw backs out of the part it goes through."""
    if name in AWAY or name == "trunk_top_front":
        return np.array(AWAY.get(name, (0, 0, 0)), float)
    if "_insert" in name:
        return np.array(AWAY.get(item.held_by[0], (0, 0, 0)), float)
    through = {"carrier": "trunk_bottom", "deck": "trunk_top_back", "neck_plate": "neck_plate", "adapter_holder": "adapter_holder", "servo_adapter": "servo_adapter", "cradle": "trunk_top_back", "power_board": "power_board", "motion_sensor": "motion_sensor", "battery_bar": "battery_bar"}
    owner = next((part for start, part in through.items() if name.startswith(f"{start}_screw")), "trunk_top_front")
    return np.array(AWAY.get(owner, (0, 0, 0)), float) + np.array(item.pull) * 22


def draw(pieces, file, views=VIEWS, size=(760, 760), zoom=0.56, labels=()):
    """pieces: [(mesh, color)]. labels: [(point, words)]"""
    plot = pv.Plotter(off_screen=True, shape=(1, len(views)), window_size=(size[0] * len(views), size[1]), border=False)
    points = np.vstack([m.points for m, _ in pieces])
    middle, wide = (points.min(0) + points.max(0)) / 2, np.linalg.norm(np.ptp(points, 0))
    for i, (turn, tilt) in enumerate(views):
        plot.subplot(0, i)
        plot.set_background("white")
        for m, color in pieces:
            plot.add_mesh(m, color=color, ambient=0.25, diffuse=0.8)
            plot.add_mesh(m.clean().extract_feature_edges(30, boundary_edges=False, non_manifold_edges=False, manifold_edges=False), color="black", line_width=1.2)
        a, b = np.radians([turn, tilt])
        away = np.array([np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b)])
        if labels:
            plot.add_point_labels(np.array([p for p, _ in labels]), [w for _, w in labels], font_size=22, text_color="black", shape_color="white", shape_opacity=0.8, point_size=1, always_visible=True)
        plot.camera_position = [middle + away * wide * 4, middle, (0, 0, 1) if abs(tilt) < 80 else (1, 0, 0)]
        plot.camera.parallel_projection = True
        plot.camera.parallel_scale = wide * zoom * 0.78
    plot.enable_anti_aliasing("ssaa")
    plot.screenshot(str(file))
    plot.close()
    print(file)


def main():
    if files := [a for a in sys.argv[1:] if a.endswith(".step")]:
        draw([(mesh(f), list(COLORS.values())[i % 6]) for i, f in enumerate(files)], OUT / "shapes.png")
        return
    parts = model()
    draw([piece for _, bodies in parts.values() for piece in bodies], OUT / "together.png", [(38, 22), (215, 28)], (1200, 1000), 0.5)
    apart = {n: [(m.translate(moved(n, i)), c) for m, c in bodies] for n, (i, bodies) in parts.items()}
    labels = [(np.vstack([m.points for m, _ in apart[n]]).max(0) * (0, 0, 1) + np.vstack([m.points for m, _ in apart[n]]).mean(0) * (1, 1, 0), words) for n, words in NAMES.items()]
    draw([piece for bodies in apart.values() for piece in bodies], OUT / "apart.png", [(48, 20)], (2400, 1600), 0.41, labels)


if __name__ == "__main__":
    main()
