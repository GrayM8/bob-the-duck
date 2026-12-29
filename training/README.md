# Training and simulation

For now this runs the stock Open Duck Mini v2 with its own walking policy in [MuJoCo](https://mujoco.org).

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```
uv run drive.py     # drive it around with the arrow keys
uv run pytest       # check that it still walks
```

- `sim.py`: the simulated robot
- `drive.py`: the window you drive it in
- `open_duck/`: files from the Open Duck Mini project, unchanged. See [IMPORTS.md](../IMPORTS.md).

What the simulation leaves out so far: parts of the robot pass through each other, the sensors are perfect, and nothing is delayed. The real robot will have a harder time.
