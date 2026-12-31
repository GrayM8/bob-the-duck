# Letting the walk sleep while he stands

Tried on December 31, 2026 with walk v3.2, and not used. What came out is in [training/README.md](https://github.com/GrayM8/bob-the-duck/blob/main/training/README.md#the-servo). This branch keeps the prototype and the scripts, in case his real gears turn out to hold better than the simulated ones.

- `../robot/dozing.py` and the change in `../robot/mind.py`: his legs hold still after 3 s of quiet, ease off, and wake at the first touch.
- `two_minutes.py`, `standing.py`: heat of his motors while he stands, `standing.py` also with friction that holds more firmly.
- `sitting.py`: how far his joints creep while he sits.
- `pushes.py`: the same pushes on the same standing robots, with the walk awake and dozing. `pushes.txt` is what it said.

Not tried: the stiffer sole, the head at its limits, one foot on a rug's edge, and whether going to and fro twitches. `pushes.py` can already do the first two (`--stiff 4`, `--look 30,20,90,20`, in degrees).

Run them in `training/`, for example `uv run python ../dozing-try/standing.py`.
