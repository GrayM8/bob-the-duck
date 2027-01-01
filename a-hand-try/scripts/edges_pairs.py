"""edges_pairs.py jobs new.onnx old.onnx: the edges of pick_walk.py for two walks, try by try: its usual ones and the --others, on the plain floor and on the soft sole"""
import sys, os; S="SCRATCH/"; C=S+"judge-touch"; sys.path[:0]=[C+"/training",C+"/robot"]; os.chdir(C+"/training")
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from math import comb
import numpy as np, judge_edges as e
from judge import Setup
from pick_walk import HARD_EDGES
from sim import GETUP
from sole import IN_USE
def sign(a, b): n=a+b; return min(1.0, 2*sum(comb(n,i) for i in range(max(a,b),n+1))/2**n) if n else 1.0
if __name__ == "__main__":
    jobs, *walks = int(sys.argv[1]), *sys.argv[2:]; total = {}
    with ProcessPoolExecutor(jobs) as pool:
        for floor, things in (("plain", list(e.EDGES)), ("soft sole", HARD_EDGES)):
            for others in (False, True):
                slants, moments = ((0,-12,25,-40),(3,9,16,22)) if others else ((0,12,-25,40),(0,6,12,19)); ways = [(v,a,m) for v in (.10,.18,.25) for a in slants for m in moments]
                got = []
                for w in walks:
                    s = Setup(S+"policies/"+w, str(GETUP), servo="measured", sole=IN_USE); s = replace(s, sole=None) if floor == "plain" else s
                    x = np.array(list(pool.map(e.gets_over, [(s, t, *way) for t in things for way in ways], chunksize=2))).reshape(len(things), -1, 2); got.append(x[:, :, 1] >= e.HUNG)
                a, b = got; kind = "others" if others else "usual"; total.setdefault(floor, []).append((a, b))
                print(f"{floor}, {kind} tries: " + "; ".join(f"{t} {mm} mm {a[i].sum()} against {b[i].sum()}" for i, (t, mm) in enumerate(things)) + f"; together {a.sum()} against {b.sum()} of {a.size}, only the new one {(a&~b).sum()}, only the old one {(b&~a).sum()}, by chance {100*sign((a&~b).sum(), (b&~a).sum()):.0f} of 100", flush=True)
