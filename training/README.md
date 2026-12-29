# Training and simulation

This runs our robot in [MuJoCo](https://mujoco.org), with its own body, electronics, weights and walk. It can also run the Open Duck Mini v2 it is based on, as published.

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```
uv run drive.py           # drive our robot around with the arrow keys
uv run drive.py --stock   # drive the original
uv run pytest             # check that both still walk
```

- `walk.onnx`: our trained walk. It moves the legs, stays up when shoved, and leaves the head free to look around.
- `our_robot.toml`: the servos and electronics, where they go and what they weigh
- [`../hardware/body/`](../hardware/body/): the printed body
- `sim.py`: the simulated robot
- `drive.py`: the window you drive it in
- `learn/`: how the walk is trained
- `open_duck/`: files from the Open Duck Mini project, unchanged. See [IMPORTS.md](../IMPORTS.md).

What the simulation leaves out so far: parts of the robot pass through each other, the sensors are perfect, and nothing is delayed. The real robot will have a harder time.

## Training a walk

This needs Linux or WSL and an NVIDIA graphics card. About 4,000 copies of the robot practice at once with [mjlab](https://github.com/mujocolab/mjlab), each with slightly different weights, servos, floor grip and delays, and they get shoved now and then. One run takes about 40 minutes on an RTX 4070 SUPER.

```
cd learn
uv run walk.py
```

The result lands in `learn/logs/rsl_rl/walk/`, as an `.onnx` file. Copy it over `walk.onnx`, then run the tests and take it for a drive.

What it is rewarded for is in `learn/walk.py`: following the speed it was asked for, stepping in time, lifting its feet, staying upright, and not overheating the servos.
