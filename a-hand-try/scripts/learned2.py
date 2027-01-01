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
    hard = {"1", "2", "6", "7"}  # the sides where a stop helps: ahead left, left, right, ahead right
    edge = sum(len(s) for k, (s, _) in test.items() if k.startswith("drive")) / 180000; flat = hours - edge
    def false_on(limit, start, times=2): return sum(sum(1 for i, j in zip(np.r_[-1000, e[:-1]], e) if j - i > 75) for k, (s, on) in test.items() if k.startswith(start) for e in [np.flatnonzero((s > limit) & (np.r_[-99, s[:-1]] > limit) & on)] if len(e))
    print(f"never seen before: {60 * edge:.0f} minutes over edges, {60 * flat:.0f} on the flat. Of the 3 N pushes at the head while walking, from the four sides where stopping helps:")
    for limit in (-4, -2, -1, 0, 1, 2, 3, 4, 6, 8):
        t = []
        for i, w in enumerate(what):
            if (int(w[4]) // 6) % 2 == 1 and w[0] == "walking" and w[1] == "head" and w[2] == "3.0" and w[3] in hard: z = net(torch.tensor(pushed(i)[0]))[:, 0].numpy(); e = np.flatnonzero((z > limit) & (np.r_[-99, z[:-1]] > limit)); t.append(e[0] * .02 if len(e) else 9.0)
        t = np.array(t); print(f"limit {limit:3}: false alarms an hour {false_on(limit, 'way') / flat:5.0f} flat, {false_on(limit, 'drive') / edge:5.0f} over edges; noticed by 0.16 s {100 * (t <= .16).mean():3.0f} %, by 0.2 s {100 * (t <= .2).mean():3.0f} %, by 0.3 s {100 * (t <= .3).mean():3.0f} %, middle {np.median(t):.2f} s")
