# The robot's body

- `shell/`: the 39 shell parts, our own design
- `frame/`: 6 frame parts from two community mods, mostly hidden by the shell. See [IMPORTS.md](../../IMPORTS.md). The rest of the frame is stock Open Duck Mini v2.
- `body.toml`: which part goes where, its color and its estimated weight. The simulator reads this.
- `design/`: the design itself, as code. `uv run design.py` rebuilds and checks the parts, then `uv run export.py` updates everything above.
- `design/walls.py`: how thick the walls of each printed part are, thinnest first
- `pictures/`: studio photos (`uv run photo.py`) and films of it walking, getting up or racing other walks (`uv run film.py walk`), made with Blender from the [3D model](../model/). uv installs Blender's Python package by itself, about 400 MB. It needs an NVIDIA, AMD, Intel or Apple graphics card to be quick: on an RTX 4070 SUPER, a film takes a few minutes.

## Battery, charging and switch

`battery_cradle` holds all three, so the tail comes off without any wires on it.

- The cradle hangs under `trunk_top_back` on four M3x16 screws, into heat-set inserts in its feet. Put it in before `pan_rear`.
- The battery slides in from the back, with 1.5 mm of foam on every side. `battery_bar` goes across behind it, from the robot's left, with one M3x8 screw. The plug sits behind the bar.
- The charging jack (Same Sky PJ-005A) goes through the back plate from the inside, with its washer and nut on the outside. The switch board slides into the grooves at the top, and the tail keeps it there.

Print the cradle standing on its back plate, without supports.

## Status

The legs clear the body when it walks, turns and catches itself from a shove. `design.py` checks this in our own walk and fails if they come within 3 mm of the body or 5 mm of each other. Harder driving breaks that: in 200 runs of random commands and shoves, the legs came within 3 mm of the body in 9 runs, and a thigh touched the tail in 2 of them (`uv run clearance.py drive --runs 200` in [`training/`](../../training/)).

**Not ready to print.** Only the battery cradle has screw mounts so far, some walls are too thin, and the camera and sensor sizes are guesses until we have the real boards.
