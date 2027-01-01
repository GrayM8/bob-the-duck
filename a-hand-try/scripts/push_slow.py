"""push_slow.py walk.onnx jobs: does a hand at the head topple him less when he walks slowly? The 72 pushes of push_ways.py, and 72 at other moments of a step, at several speeds"""
import sys, os; S="SCRATCH/"; C=S+"judge-touch"; sys.path[:0]=[C+"/robot",C+"/training"]; os.chdir(C+"/robot")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, judge, judge_push as p
from sim import GETUP, TICK
def one(t):
    walk, v, n, side, moment = t; p.wear("as planned"); r = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole="as planned")); r.reset(); speeds = []
    for i in range(60 + moment):
        if i == 30: r.drive(v)
        r.tick(); speeds.append(r.data.qvel[:2] @ [np.cos(r.heading), np.sin(r.heading)])
    b = r.model.body("head_assembly").id
    for i in range(175):
        w = r.heading + side * np.pi / 4; r.push_at(b, r.data.xipos[b].copy(), n * np.array([np.cos(w), np.sin(w), 0]) * (i * TICK < .5)); r.tick()
        if r.fallen: return True, np.mean(speeds[-25:])
    return False, np.mean(speeds[-25:])
if __name__ == "__main__":
    walk, jobs = S + "policies/" + sys.argv[1], int(sys.argv[2]); first, other = list(range(0, 25, 3)), [1, 4, 7, 10, 13, 16, 19, 22, 24]
    rows = [(v, 3.0) for v in (0.25, 0.15, 0.10, 0.05, 0.0)] + [(v, 5.0) for v in (0.25, 0.10, 0.0)]
    with ProcessPoolExecutor(jobs) as pool:
        for v, n in rows:
            got = np.array(list(pool.map(one, [(walk, v, n, s, m) for s in range(8) for m in first + other], chunksize=4))).reshape(8, 18, 2)
            print(f"told {v:.2f} m/s, goes {got[..., 1].mean():.2f}, {n:.0f} N: the 72 pushes {int(got[:, :9, 0].sum()):2}, 72 others {int(got[:, 9:, 0].sum()):2}; of 18 each pushed ahead, ahead left, left, ...: {got[..., 0].sum(1).astype(int).tolist()}", flush=True)
