# A hand that pushes him in the training

A trial from the night to January 1, 2027. Walk v3.2 stayed in use. What came of it is in [`training/README.md`](https://github.com/GrayM8/bob-the-duck/blob/main/training/README.md) in main, under "Staying up when a hand pushes him".

- `../training/learn/walk.py`: the recipe with the hand, `class Hands`. Its settings come from `scripts/trial_sole.py`, and `legs/` has what each run really ran with, next to walk v3.2's recipe
- `states/`: 15 states. The number is the step. `mv34q-7800c` is the best one, with the factor for turning in its file, which `../robot/mind.py` here reads
- `cards/`: what was measured. `table-*` are the quick checks during a run, `edges-7800.txt` and `same-speed.txt` the edges on the graphics card
- `scripts/`: what ran it all, as it was. Paths are replaced by SCRATCH and REPO, so nothing here starts without changes
