# /// script
# requires-python = "==3.13.*"
# dependencies = ["bpy==5.3.1", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0"]
# ///
"""Studio photos of the robot, saved in _out/.

    uv run photo.py              # all of them
    uv run photo.py hero open    # only these
    uv run photo.py hero --samples 40 --out somewhere   # quicker and grainier
    uv run photo.py hero foot --head new --legs new     # with the new head (build it first) and our own lower legs

`open` shows the back with the tail off.
"""

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from scene import OUT, Robot, backdrop, camera, lights, look_from, render, sim, start

LOOKING = {"neck_pitch": 0.15, "head_pitch": -0.22, "head_yaw": 0.45, "head_roll": 0.22}
TAIL = ("trunk_tail", "battery_latch")


@dataclass(frozen=True)
class Shot:
    around: float  # degrees from straight ahead, toward the robot's left
    up: float  # degrees
    target: tuple[float, float, float]  # m, from the floor under the robot's base point
    away: float  # m
    lens: float
    size: tuple[int, int]
    looking: bool = False
    blur: float | None = 5.6


SHOTS = {
    "hero": Shot(36, 9, (-0.01, 0, 0.25), 1.35, 78, (1400, 1500), looking=True),
    "front": Shot(0, 5, (-0.02, 0, 0.25), 1.5, 82, (1200, 1500)),
    "side": Shot(90, 5, (-0.03, 0, 0.25), 1.5, 82, (1200, 1500)),
    "back": Shot(215, 14, (-0.03, 0, 0.25), 1.5, 82, (1200, 1500)),
    "face": Shot(24, 7, (0.05, 0, 0.385), 0.75, 85, (1400, 1000), blur=8),
    "foot": Shot(-52, 14, (0.0, -0.09, 0.07), 0.75, 120, (1400, 1000), blur=11),
    "heel": Shot(-125, 16, (-0.02, -0.09, 0.07), 0.75, 120, (1400, 1000), blur=11),
    "open": Shot(208, 24, (-0.08, 0, 0.23), 0.95, 70, (1400, 1500), blur=None),
    "thigh": Shot(75, 6, (-0.03, 0.1, 0.165), 0.7, 85, (1200, 1300), blur=11),
    "hip": Shot(38, -4, (-0.01, 0.06, 0.2), 0.7, 85, (1300, 1100), blur=11),
    "neck": Shot(62, 16, (-0.02, 0, 0.305), 0.7, 85, (1300, 1100), blur=11),
}


def wear_new_head(robot: Robot):
    """Swap today's head for the one that ../design/new_head.py built."""
    sys.path.insert(0, str(Path(__file__).parent))  # there is a new_head.py in ../design too
    from new_head import dress

    dress(robot, "new_head")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("shots", nargs="*", metavar="shot", help=", ".join(SHOTS))
    parser.add_argument("--samples", type=int, default=160)
    parser.add_argument("--out", type=Path, default=OUT)
    for part in ("head", "shell", "legs"):
        parser.add_argument(f"--{part}", choices=("today", "new"), default="today")
    args = parser.parse_args()
    if unknown := set(args.shots) - set(SHOTS):
        parser.error(f"no shot called {', '.join(unknown)}. There are: {', '.join(SHOTS)}")

    model = sim.build_model(sim.our_robot())
    for name in args.shots or SHOTS:
        shot = SHOTS[name]
        scene = start(args.samples, shot.size)
        robot = Robot(model, "--shell", args.shell, "--legs", args.legs)
        if args.head == "new":
            wear_new_head(robot)
        robot.stand(model, **(LOOKING if shot.looking else {}))
        if name == "open":
            for part in TAIL:
                robot[part].hide_render = True
        sheet, rig = backdrop(), lights()
        sheet.rotation_euler[2] = math.radians(shot.around)
        rig.rotation_euler[2] = math.radians(shot.around - 35)
        look_from(camera(shot.lens, shot.blur), shot.around, shot.up, shot.target, shot.away)
        render(args.out.resolve() / f"{name}.jpg")
        print(f"{name}: {args.out / name}.jpg at {scene.cycles.samples} samples", flush=True)


if __name__ == "__main__":
    main()
