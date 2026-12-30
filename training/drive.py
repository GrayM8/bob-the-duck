"""Drive our simulated robot in a window.

    uv run drive.py                        # our robot as the simulator sees it
    uv run drive.py --stock                # the original
    uv run drive.py --full                 # with every part, screw and wire of the 3D model
    uv run drive.py --covers see-through   # the same, and look inside while it walks. Or: off
    uv run drive.py --full --film my.mp4   # saves a film of it when you close the window
"""

import argparse
import time
from pathlib import Path

import mujoco
import mujoco.viewer
import numpy as np

import full_model
from film import Film
from full_model import COVERS, VERSIONS
from sim import TICK, Bob, Duck

UP, DOWN, LEFT, RIGHT, ENTER, DELETE, INSERT, HOME = 265, 264, 263, 262, 257, 261, 260, 268
HELP = """
  Up / Down      walk faster forward / backward
  Left / Right   turn
  Enter          stop
  Delete         shove it in a random direction
  Insert         knock it over
  Mouse          drag to look around, scroll to zoom

Our robot gets back up by itself. If it can't, or with the original, it is put back on its
feet after a few seconds. Close the window to quit.
"""
FULL_HELP = """
  Home           covers on, see-through, off
  1 2 3 4 5      show or hide covers, frame, servos, electronics, screws
  V              show or hide the wires"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stock", action="store_true", help="the original Open Duck Mini v2")
    parser.add_argument("--full", action="store_true", help="every part of the 3D model, and its head's weight")
    parser.add_argument("--covers", choices=COVERS, help="how to start; turns --full on")
    parser.add_argument("--legs", choices=VERSIONS, help="new: our own lower legs and feet; turns --full on")
    parser.add_argument("--film", type=Path, metavar="FILE", help="save a film; turns --full on")
    args = parser.parse_args()
    full = args.full or args.covers or args.legs or args.film
    if full and args.stock:
        parser.error("there is no full model of the original")

    film, names = None, list(COVERS)
    if full:
        legs = args.legs or "today"
        duck = full_model.bob(legs)
        film = Film(duck.model, args.film, full_model.shows(legs), duck.wires) if args.film else None
        print(f"\nBob with his {full_model.shows(legs)}")
    else:
        duck = Duck() if args.stock else Bob()
    covers = [names.index(args.covers or "on")]  # the last one counts
    drive = np.zeros(3)  # forward, sideways, turn, each from -1 to 1
    shoves = []

    def on_key(key):
        if key in (UP, DOWN):
            drive[0] = np.clip(drive[0] + (0.5 if key == UP else -0.5), -1, 1)
        elif key in (LEFT, RIGHT):
            drive[2] = np.clip(drive[2] + (0.5 if key == LEFT else -0.5), -1, 1)
        elif key == ENTER:
            drive[:] = 0
        elif key in (DELETE, INSERT):
            shoves.append(0.4 if key == DELETE else 1.6)
        elif key == HOME:
            covers.append((covers[-1] + 1) % len(names))

    mouse = HELP.index("\n\nOur robot")
    print(HELP[:mouse] + (FULL_HELP if full else "") + HELP[mouse:])
    with mujoco.viewer.launch_passive(
        duck.model, duck.data, key_callback=on_key, show_left_ui=False, show_right_ui=False
    ) as viewer:
        with viewer.lock():
            viewer.cam.type = mujoco.mjtCamera.mjCAMERA_TRACKING
            viewer.cam.trackbodyid = duck.model.body("base").id
            viewer.cam.distance, viewer.cam.azimuth, viewer.cam.elevation = 1.1, 140, -14

            if full:
                viewer.opt.geomgroup[:] = 1

        down_for, shown = 0.0, None
        due = time.perf_counter()
        while viewer.is_running():
            if full and shown != covers[-1]:
                shown = covers[-1]
                with viewer.lock():
                    full_model.set_covers(duck.model, viewer.opt, COVERS[names[shown]])
                viewer.sync()  # the whole model, colors too
            duck.drive(*(drive * duck.TOP_SPEED))
            while shoves:
                speed, angle = shoves.pop(), np.random.uniform(0, 2 * np.pi)
                duck.shove(speed * np.cos(angle), speed * np.sin(angle))
            duck.tick()

            down_for = down_for + TICK if duck.down else 0.0
            if down_for > duck.PATIENCE:
                duck.reset()
                drive[:] = 0
                down_for = 0.0
            if full:
                with viewer.lock():
                    viewer.user_scn.ngeom = 0
                    duck.wires.draw(viewer.user_scn, duck.data, steps=1)
            viewer.sync(state_only=True)
            if film:
                cam = viewer.cam
                film.note(duck.data, cam.azimuth, cam.elevation, cam.distance, COVERS[names[shown]])

            due += TICK
            wait = due - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            else:
                due = time.perf_counter()

    if film:
        print("Drawing the film. This takes about as long as you drove.", flush=True)
        film.save()


if __name__ == "__main__":
    main()
