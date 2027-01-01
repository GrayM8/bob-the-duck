"""push_ways.py a.onnx ...: for pushes of 3 to 5 N at the head while he walks at 0.25 m/s: from which side they topple him, at which moment of a step, and when"""
import sys, os; S = "SCRATCH/"; C = S + os.environ.get("COPY", "judge-touch"); sys.path[:0] = [C + "/robot", C + "/training"]; os.chdir(C + "/robot")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, judge, judge_push as p
from sim import GETUP, TICK
def one(t):
    walk, doing, place, newtons, side, moment = t; p.wear("as planned"); r = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole="as planned")); r.reset(); speeds = []
    for i in range(60 + moment):
        if i == 30: r.drive(p.SPEEDS[doing])
        r.tick(); speeds.append(r.data.qvel[:2] @ [np.cos(r.heading), np.sin(r.heading)])
    b = r.model.body(p.PLACES[place]).id
    h = r.heading; went = float(np.mean(speeds[-25:])) if speeds else 0.0
    for i in range(175):
        way = r.heading + side * np.pi / 4; r.push_at(b, r.data.xipos[b].copy(), newtons * np.array([np.cos(way), np.sin(way), 0]) * (i * TICK < .5)); r.tick()
        if r.fallen: R = r.data.xmat[1].reshape(3, 3); d = R[:2, 2]; h = r.heading; return went, i * TICK, d[0] * np.cos(h) + d[1] * np.sin(h), d[1] * np.cos(h) - d[0] * np.sin(h)
    return went, None
if __name__ == "__main__":
    names = ["ahead", "ahead left", "left", "back left", "back", "back right", "right", "ahead right"]
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 4))) as pool:
        for f in sys.argv[1:]:
            for n in (3, 5):
                got = list(pool.map(one, [(S + "policies/" + f, "walking", "head", n, s, m) for s in range(8) for m in range(0, 25, 3)]))
                print(f"{f} {n} N, falls of 9 when pushed", ", ".join(f"{names[s]} {sum(x[1] is not None for x in got[9 * s:9 * s + 9])}" for s in range(8)), f"| together {sum(x[1] is not None for x in got)} of 72 at {np.mean([x[0] for x in got]):.2f} m/s", flush=True)
