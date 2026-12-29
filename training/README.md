# Training and simulation

This runs the Open Duck Mini v2 in [MuJoCo](https://mujoco.org), either as published or as our robot, with its own body, electronics and weights. Both still use its original walking policy.

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```
uv run drive.py           # drive our robot around with the arrow keys
uv run drive.py --stock   # drive the original
uv run pytest             # check that both still walk
```

- `our_robot.toml`: the electronics we add, where they go and what they weigh
- [`../hardware/body/`](../hardware/body/): the printed body
- `sim.py`: the simulated robot
- `drive.py`: the window you drive it in
- `open_duck/`: files from the Open Duck Mini project, unchanged. See [IMPORTS.md](../IMPORTS.md).

What the simulation leaves out so far: parts of the robot pass through each other, the sensors are perfect, and nothing is delayed. The real robot will have a harder time.
