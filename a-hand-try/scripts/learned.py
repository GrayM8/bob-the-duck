"""learned.py record.npz: how soon could ANY small rule notice a push, from half a second of tilt and turning and the clock of his steps? A net with 32 units,
learned on half of the recordings and tried on the other half. Only to see what the sensor can tell at all."""
import sys
import numpy as np, torch
d = np.load(sys.argv[1]); rng = np.random.default_rng(0); torch.manual_seed(0); PAST = 15
def feel(x): x = np.concatenate([x[:1], x[:-1]]); return np.concatenate([x[:, :3] + rng.normal(0, .01, (len(x), 3)), 3 * (x[:, 3:6] + rng.normal(0, .005, (len(x), 3))), 3 * x[:, 6:9]], 1).astype(np.float32), x[:, 9] > 0
def windows(x): return np.lib.stride_tricks.sliding_window_view(x, PAST, 0).reshape(len(x) - PAST + 1, -1)
names = [k for k in d.files if "|" in k]; odd = lambda k: int(k.split("|")[-1]) % 2 if k.startswith("drive") else hash(k) % 2
normal = {k: feel(d[k]) for k in names}; what = [w.split("|") for w in d["what"]]; P = [feel(x) for x in d["pushes"]]
# For a push the time before it is missing, so the first ticks repeat its first moment of walking
def pushed(i): x, on = P[i]; x = np.concatenate([np.repeat(x[:1], PAST - 1, 0), x]); return windows(x), on
def data(part):
    X, Y = [], []
    for k, (x, on) in normal.items():
        if odd(k) == part and len(x) > PAST: w = windows(x)[on[PAST - 1:]]; X.append(w); Y.append(np.zeros(len(w)))
    for i, w in enumerate(what):
        if (int(w[4]) // 6) % 2 == part and w[2] != "2.0" and w[0] == "walking": x, on = pushed(i); X.append(x[5:35][on[5:35]]); Y.append(np.ones(on[5:35].sum()))
    return torch.tensor(np.concatenate(X)), torch.tensor(np.concatenate(Y), dtype=torch.float32)
X, Y = data(0); net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 32), torch.nn.ELU(), torch.nn.Linear(32, 1)); opt = torch.optim.Adam(net.parameters(), 1e-3, weight_decay=1e-5); loss = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(3.0))
for step in range(4000): i = torch.randint(len(X), (4096,)); opt.zero_grad(); loss(net(X[i])[:, 0], Y[i]).backward(); opt.step()
with torch.no_grad():
    test = {k: (net(torch.tensor(windows(x)))[:, 0].numpy(), on[PAST - 1:]) for k, (x, on) in normal.items() if odd(k) == 1}; hours = sum(len(s) for s, _ in test.values()) / 180000
    def false(limit, times=2): return sum(sum(1 for i, j in zip(np.r_[-1000, e[:-1]], e) if j - i > 75) for s, on in test.values() for e in [np.flatnonzero((s > limit) & (np.r_[-99, s[:-1]] > limit) & on)] if len(e))
    for limit in np.arange(0, 40, .25):
        if false(limit) <= 1: break
    print(f"{60 * hours:.0f} minutes of normal walking it never saw: {false(limit)} false alarms at limit {limit}")
    for n in ("3.0", "5.0"):
        line = []
        for s in range(8):
            t = []
            for i, w in enumerate(what):
                if (int(w[4]) // 6) % 2 == 1 and w[0] == "walking" and w[1] == "head" and w[2] == n and int(w[3]) == s: z = net(torch.tensor(pushed(i)[0]))[:, 0].numpy(); e = np.flatnonzero((z > limit) & (np.r_[-99, z[:-1]] > limit)); t.append(e[0] * .02 if len(e) else np.nan)
            line.append(f"{np.nanmedian(t) if not np.isnan(t).all() else np.nan:.2f}/{np.isnan(t).sum()}")
        print(n, "N at the head while walking, noticed after s / never, by side:", "  ".join(line))
