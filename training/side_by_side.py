"""Films walks or get-ups beside each other: all are told the same, on the soft sole, with every part of the 3D model.

    uv run --with pillow python side_by_side.py walks.mp4 "walk v2=old.onnx" "walk v3.1=walk.onnx"
    uv run --with pillow python side_by_side.py getups.mp4 --getup "get-up v3=getup.onnx" "get-up v4=new.onnx"

Walks go ahead, turn, and cross a rug and a door sill. Get-ups start from the same four falls, and are seen from
both sides and from behind.
"""

import argparse
from collections.abc import Iterator
from pathlib import Path

import mujoco
import numpy as np
from imageio_ffmpeg import write_frames
from PIL import Image, ImageDraw, ImageFont

import full_model
from judge import Setup, drop, lay_floor, robot_for, side_down
from pick_walk import IN_USE
from sim import TICK, WALK, build_model, our_robot

# The floor, where the camera stands in degrees, and what the walk is told: s, m/s ahead, rad/s to the left. None
# keeps it at 12 degrees to the edge, because straight on is easier than what happens at home.
WALKS = [
    (None, 180, [(1, 0, 0, "standing"), (6, 0.25, 0, "ahead, 0.25 m/s"), (1, 0, 0, "standing"),
                 (5, 0, 0.8, "turning on the spot, 0.8 rad/s"), (5, 0.2, 0.7, "a curve, 0.2 m/s and 0.7 rad/s")]),
    (("rug", 8), 120, [(1, 0, 0, "a rug, 8 mm high"), (10, 0.18, None, "over a rug, 8 mm high, 0.18 m/s")]),
    (("sill", 10), 120, [(1, 0, 0, "a door sill, 10 mm high"), (8, 0.18, None, "over a door sill, 10 mm high, 0.18 m/s")]),
]
FALLS, LASTS = ("back", "belly", "left", "right"), 7.0  # s for each
VIEWS = {"from the left": -90, "from the right": 90, "from behind": 0}  # degrees, seen from him


def parts_on(floor):
    """The whole 3D model, and what lies on the floor."""
    add = full_model.add()

    def do(spec):
        add(spec)
        if floor:
            lay_floor(spec, floor)

    return do


def film_walk(title: str, file: str, scene) -> Iterator[tuple]:
    """For every tick: where all his joints are, where the camera looks and stands, and the words."""
    floor, side, moves = scene
    bob = robot_for(Setup(file, None, servo="measured", sole=IN_USE, floor=floor))
    bob.reset()
    at = bob.position[:2].copy()
    for seconds, ahead, turn, words in moves:
        for _ in range(round(seconds / TICK)):
            to_edge = np.clip(2 * (np.radians(12) - bob.heading), -0.6, 0.6)
            bob.drive(ahead, 0, to_edge if turn is None else turn)
            bob.tick()
            at += 0.09 * (bob.position[:2] - at)
            yield bob.data.qpos.copy(), (*at, 0.2), [side], words
    print(f"{title}, {floor or 'even floor'}: ends {np.hypot(*bob.position[:2]):.2f} m from the start{', FELL' * bob.fallen}")


def film_getup(title: str, file: str, seed: int) -> Iterator[tuple]:
    bob = robot_for(Setup(str(WALK), file, servo="measured", sole=IN_USE))
    drop(bob, np.random.default_rng(seed))
    words, poses, up = f"lies on its {side_down(bob)}", [], None
    for tick in range(round(LASTS / TICK)):
        bob.tick()
        poses.append(bob.data.qpos.copy())
        if bob.doing != "walking":
            up = None
        elif up is None:
            up = tick * TICK
    print(f"{title}, {words}: {'NOT UP' if up is None else f'stands after {up:.1f} s'}")
    for pose in poses:  # the camera stands where it sees him from his sides once he is up
        yield pose, (*pose[:2], 0.17), [np.degrees(bob.heading) + side for side in VIEWS.values()], words


def falls() -> list[int]:
    """The first seed that lets him land on each of his sides."""
    bob, found = robot_for(Setup(str(WALK), None, servo="measured", sole=IN_USE)), {}
    for seed in range(200):
        drop(bob, np.random.default_rng(seed))
        found.setdefault(side_down(bob), seed)
        if all(side in found for side in FALLS):
            break
    return [found[side] for side in FALLS]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("film", type=Path)
    parser.add_argument("versions", nargs="+", metavar="NAME=FILE")
    parser.add_argument("--getup", action="store_true", help="these are get-ups, not walks")
    args = parser.parse_args()

    versions = [version.split("=", 1) for version in args.versions]
    scenes = [(None, seed) for seed in falls()] if args.getup else [(scene[0], scene) for scene in WALKS]
    shoot, views = (film_getup, list(VIEWS)) if args.getup else (film_walk, [""])
    wide, high = (640, 480) if args.getup else (640, 720)
    big, small = (ImageFont.load_default(size) for size in (32, 22))
    video = write_frames(str(args.film), (wide * len(versions), high * len(views)), fps=round(1 / TICK), quality=6,
                         macro_block_size=8)
    video.send(None)
    for floor, scene in scenes:
        model = build_model(our_robot(), parts_on(floor))
        data, camera, option = mujoco.MjData(model), mujoco.MjvCamera(), mujoco.MjvOption()
        option.geomgroup[:] = 1
        full_model.set_covers(model, option, 1.0)
        camera.elevation, camera.distance = -10, 1.0 if args.getup else 0.95

        def draw(renderer, title, pose, look_at, sides, words) -> np.ndarray:
            """One robot at one moment, seen from every side, one below the other."""
            data.qpos[:] = pose
            mujoco.mj_forward(model, data)
            camera.lookat[:] = look_at
            pictures = []
            for camera.azimuth, view in zip(sides, views, strict=True):
                renderer.update_scene(data, camera, option)
                picture = Image.fromarray(renderer.render())
                write = ImageDraw.Draw(picture)
                write.text((20, 14), title, font=big, fill="white", stroke_width=2, stroke_fill="black")
                text = ", ".join(filter(None, (words, view)))
                write.text((20, 56), text, font=small, fill="white", stroke_width=1, stroke_fill="black")
                pictures.append(np.asarray(picture))
            return np.concatenate(pictures)

        shots = [list(shoot(title, file, scene)) for title, file in versions]
        with mujoco.Renderer(model, high, wide, max_geom=20_000) as renderer:
            for moment in zip(*shots, strict=True):
                row = [draw(renderer, title, *shot) for (title, _), shot in zip(versions, moment, strict=True)]
                video.send(np.ascontiguousarray(np.concatenate(row, axis=1)))
    video.close()
    print("saved", args.film.resolve())


if __name__ == "__main__":
    main()
