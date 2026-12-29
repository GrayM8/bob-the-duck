"""Drive our simulated robot in a window: uv run drive.py, or add --stock for the original."""

import sys
import time

import mujoco
import mujoco.viewer
import numpy as np

from sim import MAX_COMMAND, TICK, Duck, build_model, our_robot

UP, DOWN, LEFT, RIGHT, ENTER, DELETE = 265, 264, 263, 262, 257, 261
HELP = """
  Up / Down      walk faster forward / backward
  Left / Right   turn
  Enter          stop
  Delete         shove it in a random direction
  Mouse          drag to look around, scroll to zoom

It gets put back on its feet 3 seconds after a fall. Close the window to quit.
"""


def main():
    duck = Duck(build_model(None if "--stock" in sys.argv else our_robot()))
    drive = np.zeros(3)  # forward, sideways, turn, each from -1 to 1
    shoves = []

    def on_key(key):
        if key in (UP, DOWN):
            drive[0] = np.clip(drive[0] + (0.5 if key == UP else -0.5), -1, 1)
        elif key in (LEFT, RIGHT):
            drive[2] = np.clip(drive[2] + (0.5 if key == LEFT else -0.5), -1, 1)
        elif key == ENTER:
            drive[:] = 0
        elif key == DELETE:
            shoves.append(np.random.uniform(0, 2 * np.pi))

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
            duck.drive(*(drive * MAX_COMMAND))
            while shoves:
                angle = shoves.pop()
                duck.shove(0.4 * np.cos(angle), 0.4 * np.sin(angle))
            duck.tick()

            down_for = down_for + TICK if duck.fallen else 0.0
            if down_for > 3:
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
