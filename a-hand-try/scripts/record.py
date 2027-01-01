"""record.py walk.onnx jobs out.npz: what his motion sensor shows, 50 times a second: in every normal way of walking, over sills and rugs on four soles,
and while a hand pushes him. To find out what normal walking never shows. Turning (3), down (3), what he's told (3), and whether he is on his feet."""
import os, sys
from pathlib import Path
H = Path(__file__).resolve().parent; C = H / "copy" if (H / "copy").exists() else H.parent / "judge-touch"; sys.path[:0] = [str(C / "robot"), str(C / "training")]; os.chdir(C / "robot")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, mind, judge, judge_soles, judge_push as p
from sim import GETUP, TICK
SEEN = []
think = mind.Mind.think
def watched(self):
    turning, down = self.sense()[:2]; SEEN.append([*turning, *down, *self.command, self.doing == "walking"]); think(self)
mind.Mind.think = watched
def drive(t):
    walk, on, thing, n = t; SEEN.clear(); judge_soles.put_on(on); got = judge_soles.drive(judge_soles.judge_blocked.Try(thing, 0.0, n, 60.0, walk=walk, sole=on)); return np.array(SEEN, np.float32), got["falls"]
def normal(t):
    walk, on, way, k = t; SEEN.clear(); judge_soles.wear(on); judge.walk((judge.Setup(walk, str(GETUP), servo="measured", sole=on, weight=(0, 3, -3)[k]), way)); return np.array(SEEN, np.float32), 0
def push(t):
    walk, doing, place, n, side, moment = t; p.wear("as planned"); r = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole="as planned")); r.reset(); SEEN.clear()
    for i in range(60 + moment):
        if i == 30: r.drive(p.SPEEDS[doing])
        r.tick()
    b = r.model.body(p.PLACES[place]).id; start = len(SEEN); fell = -1
    for i in range(100):
        w = r.heading + side * np.pi / 4; r.push_at(b, r.data.xipos[b].copy(), n * np.array([np.cos(w), np.sin(w), 0]) * (i * TICK < .5)); r.tick()
        if r.fallen: fell = i; break
    x = np.zeros((100, 10), np.float32); got = np.array(SEEN[start:], np.float32); x[:len(got)] = got; return x, fell
if __name__ == "__main__":
    walk, jobs, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; judge.COMMANDS |= judge.WAYS
    soles = (judge_soles.PLANNED, *judge_soles.HARD); drives = [(walk, on, thing, n) for on in soles for thing in judge_soles.THINGS for n in range(1100, 1106)]
    ways = [(walk, on, way, k) for on in soles for way in judge.WAYS for k in range(3 if on == soles[0] else 1)]; pushes = [(walk, d, pl, n, s, m) for d in ("walking", "standing") for pl in ("head", "trunk") for n in (2.0, 3.0, 5.0) for s in range(8) for m in range(0, 25, 6)]
    with ProcessPoolExecutor(jobs) as pool:
        d = pool.map(drive, drives); w = pool.map(normal, ways); q = pool.map(push, pushes, chunksize=4)
        d, w, q = list(d), list(w), list(q)
    keep = {f"drive|{on}|{thing}|{n}": x for (_, on, thing, n), (x, _) in zip(drives, d)} | {f"way|{on}|{way}|{k}": x for (_, on, way, k), (x, _) in zip(ways, w)}
    np.savez_compressed(out, **keep, pushes=np.stack([x for x, _ in q]), fell=np.array([f for _, f in q]), what=np.array([f"{d}|{pl}|{n}|{s}|{m}" for _, d, pl, n, s, m in pushes]))
    print("falls in the drives", sum(f for _, f in d), "of", len(drives), "minutes; saved", out)
