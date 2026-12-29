"""Drive our simulated robot in a window: uv run drive.py, or add --stock for the original."""

import sys
import time

import mujoco
import mujoco.viewer
import numpy as np

from sim import TICK, Duck, Wigeon

UP, DOWN, LEFT, RIGHT, ENTER, DELETE, INSERT = 265, 264, 263, 262, 257, 261, 260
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


def main():
    duck = Duck() if "--stock" in sys.argv else Wigeon()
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

    print(HELP)
    with mujoco.viewer.launch_passive(
        duck.model, duck.data, key_callback=on_key, show_left_ui=False, show_right_ui=False
    ) as viewer:
        with viewer.lock():
            viewer.cam.type = mujoco.mjtCamera.mjCAMERA_TRACKING
            viewer.cam.trackbodyid = duck.model.body("base").id
            viewer.cam.distance, viewer.cam.azimuth, viewer.cam.elevation = 1.1, 140, -14

        down_for = 0.0
        due = time.perf_counter()
        while viewer.is_running():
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
            viewer.sync()

            due += TICK
            wait = due - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            else:
                due = time.perf_counter()


if __name__ == "__main__":
    main()
