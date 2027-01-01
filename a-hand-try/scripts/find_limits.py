"""find_limits.py record.npz: which limit on tilt and turning rate does normal walking never pass, and how soon does a push pass it? With the sensor's noise,
one round (20 ms) late. T: the lean he'll have in T seconds if he goes on turning like this."""
import sys
import numpy as np
d = np.load(sys.argv[1]); rng = np.random.default_rng(0); HOLD = 75  # ticks an alarm lasts
def feel(x):
    x = np.concatenate([x[:1], x[:-1]]) if len(x) else x  # one round late
    turning, down = x[:, :3] + rng.normal(0, 0.01, (len(x), 3)), x[:, 3:6] + rng.normal(0, 0.005, (len(x), 3)); return turning, down, x[:, 9] > 0
normal = {k: feel(d[k]) for k in d.files if "|" in k and k not in ("pushes", "fell", "what")}
group = lambda k: k.split("|")[0] + " " + k.split("|")[1] + (" " + k.split("|")[2] if k.startswith("drive") else "")
minutes = {}
for k, (t, *_ ) in normal.items(): minutes[group(k)] = minutes.get(group(k), 0) + len(t) / 3000
pushes, fell, what = d["pushes"], d["fell"], [w.split("|") for w in d["what"]]
def soon(turning, down, T): return down[:, 0] + T * turning[:, 1], down[:, 1] - T * turning[:, 0]  # ahead and left, as the sine
def events(over, on, times=1):
    run = last = 0; n = 0; last = -10**6
    for i in np.flatnonzero(over & on):
        run = run + 1 if i and over[i - 1] else 1
        if run >= times and i - last > HOLD: n += 1; last = i
    return n
print("minutes of normal walking:", {k: round(v, 1) for k, v in minutes.items()}, "together", round(sum(minutes.values())))
walking = [i for i, w in enumerate(what) if w[0] == "walking" and w[1] == "head" and w[2] == "3.0"]; felt = {i: feel(pushes[i]) for i in range(len(what))}
for T in (0.0, 0.05, 0.1, 0.15, 0.2, 0.3):
    for times in (1, 2, 3):
        got = {k: (soon(t, dn, T), on) for k, (t, dn, on) in normal.items()}
        ahead = np.concatenate([np.sort((x - 0)[on])[-5:] for (x, y), on in got.values()]); 
        for name, pick in (("ahead", lambda x, y: x), ("aside", lambda x, y: np.abs(y))):
            line = []
            for share in np.arange(0.05, 0.8, 0.01):
                false = sum(events(pick(x, y) > share, on, times) for (x, y), on in got.values())
                if false <= 1: break
            late = {}
            for s in range(8):
                ticks = []
                for i in walking:
                    if int(what[i][3]) != s: continue
                    t, dn, on = felt[i]; over = pick(*soon(t, dn, T)) > share; run = np.convolve(over, np.ones(times), "valid") >= times; ticks.append((int(run.argmax()) + times - 1) * 0.02 if run.any() else np.nan)
                late[s] = np.array(ticks)
            print(f"T {T:.2f} s, {times} in a row, {name}: limit {share:.2f} ({false} false)  noticed after s, by side:", "  ".join(f"{np.nanmedian(v):.2f}/{np.isnan(v).sum()}" if not np.isnan(v).all() else " -  " for v in late.values()))
