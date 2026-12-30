"""Films of the simulated robot with every part, screw and wire of the 3D model, drawn in under a minute.

    uv run film.py walk.mp4                       walks, looks around and turns while its covers fade
    uv run film.py walk.mp4 --covers see-through  or on, or off
    uv run film.py turn.mp4 --moves "1 0 0 0, 4 0.3 0 0.5"
    uv run drive.py --full --film mine.mp4        films what you drive yourself

--moves takes seconds, then how fast to go forward, sideways (m/s) and turn (rad/s), and if you like where
to turn the head: neck, nod, turn and tilt (rad). The version of the robot goes into the file's name.
For studio films, with real light but minutes of drawing, see hardware/body/pictures/film.py.
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np
from imageio_ffmpeg import write_frames

import full_model
from full_model import COVERS, VERSIONS
from sim import TICK

SIZE = 1280, 720
MOVES = "1 0 0 0, 1.2 0 0 0 0 0 0.6 0.2, 1.2 0 0 0 0 0 -0.5 -0.15, 4 0.25 0 0, 3 0.22 0 0.7, 1.6 0 0 0 0 0.15 -0.3 -0.2"


class Film:
    """Remembers how the robot stood at every tick, and draws it all at the end."""

    def __init__(self, model: mujoco.MjModel, file: Path, shows: str, wires: full_model.Wires | None = None):
        self.model, self.ticks, self.wires = model, [], wires
        self.file = file.with_stem("-".join([file.stem, *shows.replace("'", "").replace(",", "").split()]))

    def note(self, data: mujoco.MjData, around: float, up=-8.0, away=0.78, covers=1.0):
        """around and up: where the camera is, in degrees. away: in m."""
        self.ticks.append((data.qpos.copy(), (around, up, away), covers))

    def save(self):
        model, data = self.model, mujoco.MjData(self.model)
        camera, option = mujoco.MjvCamera(), mujoco.MjvOption()
        option.geomgroup[:] = 1
        self.file.parent.mkdir(parents=True, exist_ok=True)
        video = write_frames(str(self.file), SIZE, fps=round(1 / TICK), quality=8, macro_block_size=8)
        video.send(None)
        at = self.ticks[0][0][:2]
        with mujoco.Renderer(model, SIZE[1], SIZE[0], max_geom=20_000) as renderer:
            for pose, (camera.azimuth, camera.elevation, camera.distance), covers in self.ticks:
                data.qpos[:] = pose
                mujoco.mj_forward(model, data)
                at = at + 0.09 * (pose[:2] - at)
                camera.lookat[:] = [*at, 0.22]
                full_model.set_covers(model, option, covers)
                renderer.update_scene(data, camera, option)
                if self.wires:
                    self.wires.draw(renderer.scene, data)
                video.send(np.ascontiguousarray(renderer.render()))
        video.close()
        print(f"Saved {self.file}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--moves", default=MOVES)
    parser.add_argument("--covers", choices=[*COVERS, "fade"], default="fade")
    parser.add_argument("--legs", choices=VERSIONS, default="today", help="new: our own lower legs and feet")
    args = parser.parse_args()

    bob = full_model.bob(args.legs)
    film = Film(bob.model, args.file, full_model.shows(args.legs), bob.wires)
    moves = [[float(number) for number in move.split()] for move in args.moves.split(",")]
    ticks = [move for move in moves for _ in range(round(move[0] / TICK))]
    for i, (_, forward, sideways, turn, *head) in enumerate(ticks):
        bob.drive(forward, sideways, turn)
        bob.head_pose = bob.head_pose + 0.07 * (np.array(head or [0.0] * 4) - bob.head_pose)
        bob.tick()
        done = i / len(ticks)
        fade = float(np.interp(done, (0.3, 0.4, 0.75, 0.85), (1, COVERS["see-through"], COVERS["see-through"], 1)))
        around = 205 + 0.6 * np.degrees(bob.heading) - 40 * done
        film.note(bob.data, around, covers=COVERS.get(args.covers, fade))
    if bob.down:
        print("It fell on the way.")
    film.save()


if __name__ == "__main__":
    main()
