"""pushes.py --ways awake,frozen,eased --robots 6 --stiff 1 --kinds ... : the same pushes on the same standing robots, with the walk awake or dozing.

Every robot is a bit different (weights, servos, battery, grip) and feels a little noise like his real sensors. He stands for 11 s, then that moment is
kept and every push starts from it. steady: N for some s at the trunk's or head's middle of mass; shove: m/s at once. A fall: he lets go or tips over within 3.5 s after the push began (6 s for long ones)."""
import sys, os, json, pathlib, copy, argparse, itertools, time
R = str(pathlib.Path(__file__).parent.parent)
sys.path[:0] = [R + "/training", R + "/robot"]
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import judge, sole
from judge import HardBob, Setup, robot_for
from sim import GETUP, JOINTS, WALK
import dozing
judge.TestBob = HardBob
KINDS = {f"trunk {n} N 0.5 s": ("trunk_assembly", n, .5) for n in (2, 3, 5, 8, 12)} | {f"head {n} N 0.5 s": ("head_assembly", n, .5) for n in (2, 3, 5, 8)} \
    | {f"trunk {n} N 3 s": ("trunk_assembly", n, 3.0) for n in (1, 2, 3)} | {f"head {n} N 3 s": ("head_assembly", n, 3.0) for n in (1, 2)} | {f"shove {v} m/s": ("shove", v, 0) for v in (.2, .3, .4, .5, .6)}
class Felt:
    """Noise like the real sensors': gyro 0.005 rad/s, which way is down 0.1 deg, joints in steps of 0.088 deg. Guesses from their data sheets"""
    def __init__(s, seed): s.rng = np.random.default_rng([seed, 5])
    def __call__(s, felt): return [felt[0] + s.rng.normal(0, .005, 3), felt[1] + s.rng.normal(0, .0017, 3), np.round(felt[2] / (2 * np.pi / 4096)) * (2 * np.pi / 4096), felt[3] + s.rng.normal(0, .02, len(felt[3]))]
def standing(way, seed, stiff, look):
    if stiff > 2: sole.STEPS = judge.STEPS = 8
    b = robot_for(Setup(str(WALK), str(GETUP), servo="measured", sole="v2.1", sole_stiffness=stiff, floor=("rug edge", 10) if False else None))
    b.harden(np.random.default_rng(seed)); b.noise = None; b.LATE = 2; b.DOZES = way != "awake"
    dozing.Dozing.EASE = 0.0 if way == "frozen" else dozing.EASE_ if hasattr(dozing, "EASE_") else dozing.Dozing.EASE
    felt = Felt(seed); real = type(b).sense; b.sense = lambda me=b: felt(real(me)); b.reset()
    b.head_pose[:] = np.radians(look)
    for t in range(550):
        b.tick(); b.head_pose[:] = np.radians(look)
    return b
def one(task):
    way, seed, stiff, look, kinds, directions = task; b = standing(way, seed, stiff, look); got = []
    keep = {id(np): np, id(b.model): b.model, id(b.policy): b.policy, id(b.getup): b.getup}
    state = ("asleep" if b.dozing.asleep else "awake", b.doing)
    b.__dict__.pop("sense"); real = type(b).sense
    for kind, k in itertools.product(kinds, range(directions)):
        place, much, long = KINDS[kind]; c = copy.deepcopy(b, dict(keep)); felt = Felt(seed + 1000 * k); c.sense = lambda c=c, felt=felt: felt(real(c)); c.soles.bob = c
        angle = 2 * np.pi * (k + (seed * .37) % 1) / directions; fell = woke = None; start = c.position.copy(); most = 0
        if place == "shove": c.shove(much * np.cos(angle), much * np.sin(angle))
        body = None if place == "shove" else c.model.body(place).id
        for t in range(round(max(3.5, long + 3) / .02)):
            if body is not None: c.push_at(body, c.data.xipos[body].copy(), much * np.array([np.cos(angle), np.sin(angle), 0]) * (t < long / .02))
            c.tick()
            if woke is None and not c.dozing.asleep: woke = t * .02
            if c.fallen or c.doing != "walking": fell = t * .02; break
            most = max(most, np.linalg.norm(c.position[:2] - start[:2]))
        got.append(dict(way=way, seed=seed, stiff=stiff, look=look, kind=kind, k=k, fell=fell, woke=woke, went=round(float(most), 3), was=state))
    return got
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--ways", default="awake,frozen,eased"); p.add_argument("--robots", type=int, default=4); p.add_argument("--first", type=int, default=0); p.add_argument("--stiff", type=float, default=1)
    p.add_argument("--look", default="0,0,0,0"); p.add_argument("--directions", type=int, default=8); p.add_argument("--kinds", default=""); p.add_argument("--jobs", type=int, default=4); p.add_argument("--out"); a = p.parse_args()
    kinds = [k for k in KINDS if not a.kinds or any(w in k for w in a.kinds.split(","))]; look = tuple(float(x) for x in a.look.split(","))
    tasks = [(w, s, a.stiff, look, kinds, a.directions) for s in range(a.first, a.first + a.robots) for w in a.ways.split(",")]
    began, rows = time.time(), []
    with ProcessPoolExecutor(a.jobs) as pool:
        for got in pool.map(one, tasks): rows += got
    if a.out: json.dump(rows, open(a.out, "w"))
    ways = a.ways.split(","); print(f"{a.robots} robots, {a.directions} directions, sole x{a.stiff}, look {look}, {time.time() - began:.0f} s;", {w: sorted({r['was'] for r in rows if r['way'] == w}) for w in ways})
    print(f"{'falls of ' + str(a.robots * a.directions):22}" + "".join(f"{w:>10}" for w in ways))
    for kind in kinds + [""]:
        print(f"{kind or 'all':22}" + "".join(f"{sum(r['fell'] is not None for r in rows if r['way'] == w and kind in r['kind']):10}" for w in ways) + "   woke after " + " ".join(f"{np.median([9 if r['woke'] is None else r['woke'] for r in rows if r['way'] == w and kind in r['kind']]):.2f}" for w in ways))
