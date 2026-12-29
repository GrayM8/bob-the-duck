# /// script
# requires-python = "==3.13.*"
# dependencies = [
#     "bpy==5.3.1", "imageio-ffmpeg==0.6.0", "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0",
# ]
# ///
"""Films of the simulated robot, rendered with Blender and saved in _out/.

    uv run film.py walk              # walks, looks around, turns, stops
    uv run film.py getup             # gets knocked over three ways and gets up again
    uv run film.py race              # the stock Open Duck walk and ours, side by side
    uv run film.py race old.onnx     # and this one of ours too
    uv run film.py walk --last 1     # only the first picture, to check the view

It saves every picture, so if you stop it, the same command goes on where it left off. After
changing the robot or its walk, use --again to start over.
"""

import argparse
import math
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import bpy
import numpy as np
from scene import OUT, Robot, camera, lights, look_from, material, render, sim, start, tiles

from judge import side_down  # scene.py makes training/ findable

EVERY = 2  # ticks per picture: 25 pictures a second
LANES = 0.8  # m between robots in a race


@dataclass
class Frame:
    places: list[dict]  # for each robot, where its links are: what Mover returns
    at: np.ndarray  # m on the floor, what the camera follows
    around: float  # degrees, where the camera is


class Recorder:
    """Runs one robot and notes where everything is, with a camera that follows smoothly."""

    def __init__(self, bob: sim.Bob, mover, around: float):
        self.bob, self.mover = bob, mover
        self.around, self.at = around, bob.position[:2]
        self.frames, self.ticks = [], 0

    def tick(self, around: float):
        self.bob.tick()
        self.around += ((around - self.around + 180) % 360 - 180) * 0.015  # the short way round
        self.at = self.at + (self.bob.position[:2] - self.at) * 0.09
        if self.ticks % EVERY == 0:
            self.frames.append(Frame([self.mover(self.bob.data)], self.at, self.around))
        self.ticks += 1

    def go(self, seconds: float, command=(0, 0, 0), head=(0, 0, 0, 0), around=50.0):
        for _ in range(round(seconds / sim.TICK)):
            self.bob.drive(*command)
            self.bob.head_pose = self.bob.head_pose + (np.array(head) - self.bob.head_pose) * 0.07
            self.tick(around)


def walk(model, mover, policies) -> list[Frame]:
    film = Recorder(sim.Bob(model, *policies), mover, around=38)
    for seconds, command, head, around in (
        (0.5, (0, 0, 0), (0, 0, 0, 0), 38),
        (1.0, (0, 0, 0), (0, 0, 0.6, 0.2), 38),
        (1.0, (0, 0, 0), (0, 0, -0.5, -0.15), 40),
        (0.5, (0, 0, 0), (0, 0, 0, 0), 60),
        (3.6, (0.35, 0, 0), (0, 0, 0, 0), 90),
        (2.2, (0.35, 0, 0), (0, -0.1, 0.9, 0.1), 75),
        (2.4, (0.2, 0, 1.2), (0, 0, 0.3, 0), 62),
        (1.6, (0, 0, 0), (0, 0.15, -0.3, -0.25), 45),
    ):
        film.go(seconds, command, head, around)
    if film.bob.down:
        raise SystemExit("It fell on the way, so there is no film.")
    return film.frames


def getup(model, mover, policies) -> list[Frame]:
    """Tries different shoves until it lands on its back, its left side and its belly, in turn."""
    for seed in range(200):
        rng = np.random.default_rng(seed)
        film = Recorder(sim.Bob(model, *policies), mover, around=50)
        film.go(0.4)
        film.go(1.7, (0.35, 0, 0))
        facing = 0.0  # degrees
        for side, push, onward, around in (
            ("back", math.pi, (0.35, 0, 0), 70),
            ("left", math.pi / 2, (0.35, 0, 0.2), 110),
            ("belly", 0, (0.3, 0, 0), 75),
        ):
            if not knock_down(film, side, push, around + facing, rng):
                break
            facing = math.degrees(film.bob.heading)  # it often gets up facing another way
            film.go(0.25, around=48 + facing)
            film.go(1.7, onward, around=48 + facing)
        else:
            film.go(0.7, head=(0, 0, 0.5, 0.2), around=48 + facing)
            film.go(1.0, head=(0, 0.1, -0.5, -0.3), around=48 + facing)
            film.go(0.5, around=48 + facing)
            if not film.bob.down:
                return film.frames
    raise SystemExit("It never fell the three ways this film needs.")


def knock_down(film: Recorder, side: str, push: float, around: float, rng) -> bool:
    """Shove it and wait until it walks again. False if it landed another way or stays down."""
    bob, landed = film.bob, None
    direction = bob.heading + push + rng.uniform(-0.25, 0.25)
    speed = rng.uniform(1.2, 2.0)
    bob.shove(speed * math.cos(direction), speed * math.sin(direction))
    bob.command[:] = 0
    for _ in range(round(7 / sim.TICK)):
        film.tick(around)
        if bob.doing == "getting up":
            landed = landed or side_down(bob)
            if landed != side:
                return False
        if landed and bob.doing == "walking":
            return True
    return False


def race(model, mover, policies) -> list[Frame]:
    robots = [sim.Duck(model), sim.Bob(model), *(sim.Bob(model, file) for file in policies)]
    everyone = []
    for robot in robots:
        robot.TOP_SPEED = np.array([0.5, 0.2, 1.5])
        places = []
        for i in range(500):
            if i >= 50:  # steer back to its lane
                turn = np.clip(-2 * robot.heading - 4 * robot.position[1], -0.6, 0.6)
                robot.drive(0.35, 0, turn)
            robot.tick()
            if i % EVERY == 0:
                places.append(mover(robot.data))
        print(f"walked {robot.position[0]:.1f} m" + (" and fell" if robot.fallen else ""))
        everyone.append(places)
    frames = []
    for places in zip(*everyone, strict=True):
        ahead = [place["trunk"][1][0] / 1000 for place in places]
        frames.append(Frame(list(places), np.array([(max(ahead) + min(ahead)) / 2, 0]), 58))
    return frames


def floor_text(words: str):
    curve = bpy.data.curves.new(words, "FONT")
    curve.body, curve.size, curve.align_x = words, 0.11, "CENTER"
    curve.materials.append(material("#333436", "matte"))
    thing = bpy.data.objects.new(words, curve)
    thing.rotation_euler[2] = math.radians(90)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    films = {"walk": walk, "getup": getup, "race": race}
    parser.add_argument("film", choices=films)
    parser.add_argument("policy", nargs="*", type=Path, help="other walks to film: .onnx files")
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--first", type=int, default=0, help="first picture")
    parser.add_argument("--last", type=int, help="stop before this picture")
    parser.add_argument("--again", action="store_true", help="throw away the pictures so far")
    args = parser.parse_args()
    if len(args.policy) > 1 and args.film != "race":
        parser.error("only a race can have more than one walk")

    model = sim.build_model(sim.our_robot())
    scene = start(args.samples, (1280, 720))
    robots = [Robot(model)]
    frames = films[args.film](model, robots[0].mover, args.policy)
    names = []
    if args.film == "race":
        names = ["Open Duck's walk", "Our walk", *(file.stem for file in args.policy)]
        robots += [robots[0].copy() for _ in names[1:]]
    texts = [floor_text(name) for name in names]

    rig, wide = lights(), bool(names)
    tiles(rig, *((1.6, 4.5) if wide else (0.7, 2.6)))
    eye = camera(50) if wide else camera(62, blur=4)
    folder = OUT / args.film
    if args.again and folder.exists():
        shutil.rmtree(folder)
    began, drawn = time.time(), 0
    for i, frame in list(enumerate(frames))[args.first : args.last]:
        picture = folder / f"{i:04}.jpg"
        if picture.exists():
            continue
        for k, (robot, places) in enumerate(zip(robots, frame.places, strict=True)):
            aside = (k - (len(robots) - 1) / 2) * LANES
            robot.pose(places, aside)
            if texts:
                texts[k].location = (places["trunk"][1][0] / 1000 + 0.3, aside, 0.001)
        x, y = frame.at
        if wide:
            ahead = [places["trunk"][1][0] / 1000 for places in frame.places]
            away = 2.6 + 0.6 * len(robots) + 0.8 * (max(ahead) - min(ahead))
            look_from(eye, frame.around, 27, (x, 0.2, 0.15), float(away))
        else:
            look_from(eye, frame.around, 9, (x - 0.02, y, 0.205), 1.9)
        rig.location = (x, y, 0)
        rig.rotation_euler[2] = math.radians(12 if wide else frame.around - 40)
        render(picture)
        drawn += 1
        if drawn % 25 == 0:
            print(f"{i + 1} of {len(frames)}, {(time.time() - began) / drawn:.1f} s each", flush=True)
    if all((folder / f"{i:04}.jpg").exists() for i in range(len(frames))):
        join(folder, OUT / f"{args.film}.mp4")
    else:
        print(f"Pictures are in {folder}. The film needs all {len(frames)} of them.")


def join(folder: Path, film: Path):
    from imageio_ffmpeg import get_ffmpeg_exe

    command = [get_ffmpeg_exe(), "-y", "-loglevel", "error", "-framerate", "25"]
    command += ["-i", str(folder / "%04d.jpg"), "-c:v", "libx264", "-crf", "19"]
    command += ["-pix_fmt", "yuv420p", "-movflags", "+faststart", str(film)]
    subprocess.run(command, check=True)
    print(f"Saved {film}")


if __name__ == "__main__":
    main()
