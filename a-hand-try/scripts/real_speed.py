"""real_speed.py a.onnx ...: how fast a walk really goes straight ahead on the sole as planned, for what it is told"""
import sys, os; S="SCRATCH/"; C=S+"judge-touch"; sys.path[:0]=[C+"/training",C+"/robot"]; os.chdir(C+"/training")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, judge
from sim import GETUP
from sole import IN_USE
TOLD = (.10, .15, .18, .20, .22, .24, .25, .26, .28, .30, .32, .34, .36)
def one(t): f, v = t; judge.COMMANDS["x"] = (v, 0, 0); return judge.walk((judge.Setup(S+"policies/"+f, str(GETUP), servo="measured", sole=IN_USE), "x"))["forward"]
if __name__ == "__main__":
    with ProcessPoolExecutor(12) as pool:
        for f in sys.argv[1:]: print(f, " ".join(f"{v:.2f}:{r:.3f}" for v, r in zip(TOLD, pool.map(one, [(f, v) for v in TOLD]))), flush=True)
