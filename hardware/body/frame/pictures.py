# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["build123d==0.15.0", "pyvista==0.49.3", "numpy==2.6.0", "scipy==1.18.1", "trimesh==5.2.6", "python-fcl==0.7.0.11", "manifold3d==4.0.0", "pillow==13.0.0"]
# ///
"""Draws the trunk parts, with the bought parts they hold, into _out/. Never the parts they replace, nor the stock ones.

    uv run pictures.py                       the trunk put together and taken apart, from _out/*.step
    uv run pictures.py mine.step other.step  only these shapes, from four sides
"""
import sys
from pathlib import Path

import numpy as np
import pyvista as pv
from build123d import import_step

HERE = Path(__file__).parent
OUT = HERE / "_out"
sys.path.insert(0, str(HERE.parents[1] / "model"))
COLORS = {"trunk_bottom": "#d98a4a", "trunk_top_front": "#7ea6c9", "trunk_top_back": "#8dbb7f", "neck_strap": "#c9b14a", "battery_cradle": "#b9a3cc"}
APART = {"trunk_bottom": (0, 0, -55), "trunk_top_front": (0, 0, 0), "trunk_top_back": (-75, 0, 0), "neck_strap": (45, 0, 0), "battery_cradle": (-75, 0, -60),
         "left_hip_yaw_servo": (85, 0, 0), "right_hip_yaw_servo": (85, 0, 0), "neck_pitch_servo": (0, 0, 75), "left_hip_bearing": (0, 0, 24), "right_hip_bearing": (0, 0, 24),
         "servo_adapter": (-75, 0, 45), "motion_sensor": (-75, 0, -22), "battery": (-175, 0, -60)}
VIEWS = [(35, 25), (215, 25), (35, -30), (90, 0)]


def mesh(file):
    points, faces = import_step(str(file)).tessellate(0.05, 0.2)
    return pv.PolyData(np.array([tuple(p) for p in points]), np.c_[np.full(len(faces), 3), np.array(faces)].ravel())


def bought():
    """The bought parts in the trunk, where the robot model has them: id -> [(mesh, color)]."""
    import robot
    import shapes
    from core import turned

    wanted = {"left_hip_yaw_servo", "right_hip_yaw_servo", "neck_pitch_servo", "left_hip_bearing", "right_hip_bearing", "servo_adapter", "motion_sensor", "battery"}
    found = {}
    for item in [*robot.servos(), *robot.body()]:
        if item.id in wanted:
            move = lambda p: p @ turned(item.turn).T + item.at
            found[item.id] = [(pv.PolyData(move(b.points.astype(float)), np.c_[np.full(len(b.faces), 3), b.faces].ravel()), b.color or "#303236") for b in shapes.build(item.part).bodies]
    return found


def draw(pieces, file, views=VIEWS, size=760, zoom=0.56, lines=True):
    """pieces: [(mesh, color, see-through)]"""
    plot = pv.Plotter(off_screen=True, shape=(1, len(views)), window_size=(size * len(views), size), border=False)
    points = np.vstack([m.points for m, *_ in pieces])
    middle, wide = (points.min(0) + points.max(0)) / 2, np.linalg.norm(np.ptp(points, 0))
    for i, (turn, tilt) in enumerate(views):
        plot.subplot(0, i)
        plot.set_background("white")
        for m, color, glass in pieces:
            plot.add_mesh(m, color=color, opacity=0.25 if glass else 1, ambient=0.25, diffuse=0.8)
            if lines and not glass:
                plot.add_mesh(m.clean().extract_feature_edges(30, boundary_edges=False, non_manifold_edges=False, manifold_edges=False), color="black", line_width=1.2)
        a, b = np.radians([turn, tilt])
        away = np.array([np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b)])
        plot.camera_position = [middle + away * wide * 4, middle, (0, 0, 1) if abs(tilt) < 80 else (1, 0, 0)]
        plot.camera.parallel_projection = True
        plot.camera.parallel_scale = wide * zoom * 0.78
    plot.screenshot(str(file))
    plot.close()
    print(file)


def main():
    if files := [a for a in sys.argv[1:] if a.endswith(".step")]:
        draw([(mesh(f), list(COLORS.values())[i % 5], False) for i, f in enumerate(files)], OUT / "shapes.png")
        return
    ours = {n: mesh(OUT / f"{n}.step") for n in COLORS if (OUT / f"{n}.step").exists()}
    parts = bought()
    together = [(m, COLORS[n], False) for n, m in ours.items()] + [(m, c, False) for b in parts.values() for m, c in b]
    draw(together, OUT / "together.png", [(35, 22), (215, 25), (35, -25)], 900)
    apart = [(m.translate(APART[n]), COLORS[n], False) for n, m in ours.items()] + [(m.translate(APART[n]), c, False) for n, b in parts.items() for m, c in b]
    draw(apart, OUT / "apart.png", [(40, 18), (220, 20)], 1300, 0.5)


if __name__ == "__main__":
    main()
