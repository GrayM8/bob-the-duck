# Training and simulation

This runs our robot in [MuJoCo](https://mujoco.org), with its own body, electronics, weights and walk. It can also run the Open Duck Mini v2 it is based on, as published.

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```
uv run drive.py           # drive our robot around with the arrow keys
uv run drive.py --stock   # drive the original
uv run pytest             # check that both still walk and ours gets up after a fall
uv run judge.py walk      # speed, drift, servo heat, battery current and shoves survived
uv run judge.py getup     # how well it gets up, and how hard its head hits the floor
uv run judge.py stand     # what each leg servo holds while standing still
uv run level_head.py      # can the neck keep the head level while it walks?
uv run clearance.py drive   # how close the legs get to the body and each other in random driving
uv run clearance.py limits  # what each joint bumps into first, and at what angle
uv run rooms.py 5         # look at furnished home number 5
```

- `walk.onnx`: our trained walk. It moves the legs, stays up when shoved, and leaves the head free to look around.
- `getup.onnx`: our trained get-up. After a fall it puts the robot back on its feet from any side, using its legs and its head, and then the walk takes over.
- `our_robot.toml`: the servos and electronics, where they go and what they weigh
- [`../hardware/body/`](../hardware/body/): the printed body
- `sim.py`: the simulated robot
- `drive.py`: the window you drive it in
- `judge.py`: measures a trained policy. It can also try other servos, less servo force (`--limit 80`), more weight, late sensors or a slippery floor: `uv run judge.py --help`
- `measure_loads.py`: records what every joint and shell part has to carry in walks, shoves, falls and drops, and writes `hardware/model/loads.json`
- `clearance.py`: gaps between moving parts, exact to the real shapes. `sim_shapes.py` takes those shapes out of the simulator, for this and the tools in `hardware/body/`.
- `rooms.py`: furnished homes to wander in, a different one for every number, with what is hard for a small robot: thin legs, gaps under the sofa and bed, cables, rugs, slippers, somebody's feet and a glass door
- `sensors.py`: what the depth camera (RealSense D421) and the small distance sensor (ST VL53L8CX) would report in them, with their noise, gaps and blind spots. Every number has its source next to it. The wandering that uses them is in [`robot/`](../robot/).
- `learn/`: how the walk and the get-up are trained
- `open_duck/`: files from the Open Duck Mini project, unchanged. See [IMPORTS.md](../IMPORTS.md).

What the simulation leaves out so far: the sensors are perfect, nothing is delayed, the floor is flat and hard, and the antennas don't touch anything. On the stock robot, parts also pass through each other. The real robot will have a harder time.

## Training a walk

This needs Linux or WSL and an NVIDIA graphics card. About 4,000 copies of the robot practice at once with [mjlab](https://github.com/mujocolab/mjlab), each with slightly different weights, servos, floor grip and delays, and they get shoved now and then. One run takes about 40 minutes on an RTX 4070 SUPER.

```
cd learn
uv run walk.py
```

The result lands in `learn/logs/rsl_rl/walk/`, as an `.onnx` file. Copy it over `walk.onnx`, then run the tests and take it for a drive.

What the walk is rewarded for is in `learn/walk.py`: following the speed it was asked for, stepping in time, lifting its feet, staying upright, and not overheating the servos.

## Training the get-up

Same setup, same folder, about 30 minutes:

```
uv run getup.py
```

The result lands in `learn/logs/rsl_rl/getup/`. Copy it over `getup.onnx`.

Each try starts from a robot that was dropped in a random pose and came to rest: on its back, belly, either side, standing badly, propped on its forehead, or in between. Simple boxes stand in for the shells, because they are much faster to simulate. After changing the body, `uv run boxes.py` tells whether they still match, and with `--fit` it finds new ones. It is rewarded for getting its weight over its feet, standing up into the walk's stance and holding still there, and it loses points for hot servos, fast or jerky moves and hard knocks. Those points start small, so it first learns to get up at all and then to do it gently.
