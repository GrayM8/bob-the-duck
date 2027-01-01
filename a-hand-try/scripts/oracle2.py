"""oracle.py walk.onnx jobs: would it help at all to tell him a speed in the direction a hand pushes him? The alarm is perfect here: the simulator
tells when and where to. Only to see whether the idea can work, nothing of this goes on the robot."""
import os, sys
from pathlib import Path
H = Path(__file__).resolve().parent; C = H / "copy" if (H / "copy").exists() else H.parent / "judge-touch"; sys.path[:0] = [str(C / "robot"), str(C / "training")]; os.chdir(C / "robot")
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import numpy as np, judge, judge_push as p
from sim import GETUP, TICK
OFF, NEAR = (0, 0, 0), (-0.15, -0.36, -0.15)  # stop, or go against the hand
HOW = {"nothing": None} | {f"stop, after {late} s": (late, 1.0, OFF, "set") for late in (0.0, 0.06, 0.1, 0.16, 0.2, 0.3, 0.4)}
HOW |= {"stop for 0.5 s, after 0.1 s": (0.1, 0.5, OFF, "set"), "stop for 2 s, after 0.1 s": (0.1, 2.0, OFF, "set"), "against the hand, after 0.1 s": (0.1, 1.0, NEAR, "set"), "against the hand, after 0.2 s": (0.2, 1.0, NEAR, "set")}
EASE = 0.5  # s back to what he was told before
def told(base, side, since, how):
    late, lasts, (ahead, back, aside), way = how
    if since < late: return base
    c, s = np.cos(side * np.pi / 4), np.sin(side * np.pi / 4); v = np.array([c * (ahead if c > 0 else back), s * aside])
    if way == "add": v = np.clip(base + v, [-back, -aside], [ahead, aside])
    share = np.clip((late + lasts + EASE - since) / EASE, 0, 1); return base + share * (v - base)
def one(t):
    walk, name, doing, n, side, moment = t; p.wear("as planned"); r = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole="as planned")); r.reset(); base = np.array([doing, 0.0])
    for i in range(60 + moment):
        if i == 30: r.drive(*base)
        r.tick()
    b = r.model.body("head_assembly").id; how = HOW[name]
    for i in range(175):
        if how: r.drive(*told(base, side, i * TICK, how))
        w = r.heading + side * np.pi / 4; r.push_at(b, r.data.xipos[b].copy(), n * np.array([np.cos(w), np.sin(w), 0]) * (i * TICK < .5)); r.tick()
        if r.fallen: return True
    return False
if __name__ == "__main__":
    walk, jobs = sys.argv[1], int(sys.argv[2]); MOMENTS = [1, 4, 7, 10, 13, 16, 19, 22, 24]
    rows = [(h, 0.25, 3.0) for h in HOW] + [(h, 0.25, 5.0) for h in ("nothing", "stop, after 0.1 s", "stop, after 0.2 s", "against the hand, after 0.1 s")] + [(h, v, 3.0) for v in (0.1, 0.3) for h in ("nothing", "stop, after 0.1 s", "stop, after 0.2 s")]
    tries = [(walk, h, v, n, side, m) for h, v, n in rows for side in range(8) for m in MOMENTS]
    with ProcessPoolExecutor(jobs) as pool: got = np.reshape(list(pool.map(one, tries, chunksize=4)), (len(rows), 8, 9))
    print("falls of 72, of 9 each pushed ahead, ahead left, left, ... | falls that only 'nothing' has, and only this one")
    for (h, v, n), x in zip(rows, got): base = got[rows.index(("nothing", v, n))]; print(f"{v:.2f} m/s {n:.0f} N  {h:32} {x.sum():2}  {str(x.sum(1).tolist()):28} {(base & ~x).sum():3} {(x & ~base).sum():3}")
