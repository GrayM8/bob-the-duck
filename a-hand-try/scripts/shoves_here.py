"""shoves_here.py jobs a.onnx ...: half the sudden shoves of pick_walk.py (the first two sets, 576) on this PC, next to walk v3.2's from another computer, by side"""
import sys, os, json, glob, re; S="SCRATCH/"; C=S+"judge-touch"; sys.path[:0]=[C+"/robot",C+"/training"]; os.chdir(C+"/robot")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, judge, judge_soles
from sim import GETUP
def one(t): walk, e, v, m = t; judge_soles.wear("as planned"); return bool(judge.survives((judge.Setup(walk, str(GETUP), servo="measured", sole="as planned"), e*np.pi/4, v, m))[0])
if __name__ == "__main__":
    base = np.array([[json.load(open(f"{S}beam/out/v32_shoves_as-planned_{i}_{e}.json")) for i in range(2)] for e in range(8)])  # side, set, speed and moment
    with ProcessPoolExecutor(int(sys.argv[1])) as pool:
        for f in sys.argv[2:]:
            got = np.reshape(list(pool.map(one, [(S+"policies/"+f, e, v, m) for e in range(8) for i in range(2) for v in judge.SHOVES for m in range(i, 27, 3)], chunksize=4)), base.shape)
            print(f"{f} stands {got.sum()} of 576, v3.2 {base.sum()}; only this one {(got & ~base).sum()}, only v3.2 {(base & ~got).sum()}; of 72 shoved", ", ".join(f"{n} {got[e].sum()} ({base[e].sum()})" for e, n in enumerate(["ahead","ahead left","left","back left","back","back right","right","ahead right"])), flush=True)
