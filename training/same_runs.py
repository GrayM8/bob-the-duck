"""Did a change to the simulation or to his control program leave his movements as they were?

    uv run same_runs.py save before.pkl       before the change, or in a checkout from before it
    uv run same_runs.py compare before.pkl    after it

Runs nine of the 766 runs that measure_loads.py records: standing, walks, shoves, falls and a drop, a minute or two in all. If every
number comes out the same, the loads in hardware/model/loads.json count for the changed program too, and `compare` enters that there. The
same file then does for the next change.
Otherwise `uv run measure_loads.py compare` finds out whether the loads are at least alike. Weights and shapes must be the same in
both, because the smallest difference makes a fall go another way. Compare on the same kind of computer.
"""

import argparse
import json
import pickle
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import measure_loads as loads

RUNS = (0, 17, 40, 100, 200, 274, 300, 359, 740)


def same(one, two) -> bool:
    """Every number, to the last digit."""
    if isinstance(one, dict):
        return one.keys() == two.keys() and all(same(one[k], two[k]) for k in one)
    if isinstance(one, (list, tuple)):
        return len(one) == len(two) and all(map(same, one, two))
    if isinstance(one, np.ndarray):
        return np.array_equal(one, two, equal_nan=one.dtype.kind == "f")
    return one == two or (one != one and two != two)


def main():
    parser = argparse.ArgumentParser(description="Are his movements still the same?")
    parser.add_argument("what", choices=("save", "compare"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    robot, body = loads.fingerprint()
    jobs = loads.jobs(loads.PHYSICAL, **loads.MANY)
    with Pool(args.workers, maxtasksperchild=1) as pool:  # a new process for each run, for a used one keeps traces of the last
        now = pool.map(loads.run, [jobs[n] for n in RUNS], chunksize=1)
    if args.what == "save":
        args.file.write_bytes(pickle.dumps(dict(robot=robot, body=body, runs=now)))
        return
    before = pickle.loads(args.file.read_bytes())
    if before["body"] != body:
        raise SystemExit("The weights or shapes differ, so the runs can't be the same.")
    alike = [same(one, two) for one, two in zip(before["runs"], now, strict=True)]
    for n, equal in zip(RUNS, alike):
        print(f"run {n}, {jobs[n][1]}: {'the same' if equal else 'different'}")
    if not all(alike):
        raise SystemExit(1)
    file = loads.MODEL / "loads.json"
    kept = json.loads(file.read_text(encoding="utf-8"))
    for one in (kept, *kept.get("also", [])):
        if one["robot"] == before["robot"] != robot:
            one["robot"] = robot
            loads.save(kept)
            print("The loads count for the changed program too. That's in loads.json now.")
    args.file.write_bytes(pickle.dumps(before | dict(robot=robot)))  # so the same file does for the next change


if __name__ == "__main__":
    main()
