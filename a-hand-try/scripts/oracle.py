"""oracle.py walk.onnx jobs: would it help at all to tell him a speed in the direction a hand pushes him? The alarm is perfect here: the simulator
tells when and where to. Only to see whether the idea can work, nothing of this goes on the robot."""
import os, sys
from pathlib import Path
H = Path(__file__).resolve().parent; C = H / "copy" if (H / "copy").exists() else H.parent / "judge-touch"; sys.path[:0] = [str(C / "robot"), str(C / "training")]; os.chdir(C / "robot")
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import numpy as np, judge, judge_push as p
from sim import GETUP, TICK
NEAR, WIDE = (0.36, 0.15, 0.15), (0.5, 0.3, 0.3)  # m/s ahead, back, sideways: what he practiced and may be told on the robot, and more
HOW = {"nothing": None, "stop, after 0.1 s": (0.1, 1.0, (0, 0, 0), "set")}
HOW |= {f"his way, after {late} s": (late, 1.0, NEAR, "set") for late in (0.0, 0.1, 0.2, 0.3)}
HOW |= {"added, after 0.1 s": (0.1, 1.0, NEAR, "add"), "for 0.6 s": (0.1, 0.6, NEAR, "set"), "for 1.5 s": (0.1, 1.5, NEAR, "set"),
        "faster than he practiced, after 0.1 s": (0.1, 1.0, WIDE, "set"), "faster than he practiced, at once": (0.0, 1.0, WIDE, "set")}
EASE = 0.5  # s back to what he was told before
def told(base, side, since, how):
    late, lasts, (ahead, back, aside), way = how
    if since < late: return base
    c, s = np.cos(side * np.pi / 4), np.sin(side * np.pi / 4); v = np.array([c * (ahead if c > 0 else back), s * aside])
    if way == "add": v = np.clip(base + v, [-back, -aside], [ahead, aside])
    share = np.clip((late + lasts + EASE - since) / EASE, 0, 1); return base + share * (v - base)
def one(t):
    walk, name, doing, n, side, moment = t; p.wear("as planned"); r = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole="as planned")); r.reset(); base = np.array([p.SPEEDS[doing], 0.0])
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
    walk, jobs = sys.argv[1], int(sys.argv[2]); tries = [(walk, *t) for t in product(HOW, ("walking", "standing"), (3.0, 5.0), range(8), range(0, 25, 3))]
    with ProcessPoolExecutor(jobs) as pool: got = np.reshape(list(pool.map(one, tries, chunksize=4)), (len(HOW), 2, 2, 8, 9)).sum(-1)
    print(f"{'falls of 72, of 9 each pushed ahead, ahead left, left, ...':62} walking 3 N{'':22} walking 5 N{'':22} standing 3 N / 5 N")
    for name, x in zip(HOW, got): print(f"{name:62} " + "  ".join(f"{x[0, k].sum():2}  {str(x[0, k].tolist()):28}" for k in range(2)) + f"  {x[1, 0].sum():2} / {x[1, 1].sum():2}")
