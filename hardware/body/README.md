# The robot's body

- `shell/`: the 37 shell parts, our own design
- `frame/`: 6 frame parts from two community mods, mostly hidden by the shell. See [IMPORTS.md](../../IMPORTS.md). The rest of the frame is stock Open Duck Mini v2.
- `body.toml`: which part goes where, its color and its estimated weight. The simulator reads this.
- `design/`: the design itself, as code. `uv run design.py` rebuilds and checks the parts, then `uv run export.py` updates everything above.

**Not ready to print.** There are no screw mounts yet, some walls are too thin, and the camera and sensor sizes are guesses until we have the real boards. The thigh shells also brush the body on turns and sidesteps, so one side needs a few millimetres taken off.
