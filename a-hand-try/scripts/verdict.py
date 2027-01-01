"""verdict.py NAME: a walk against v3.2 by the gate for v3.3 of December 31, 2026, 23:12, with the two rules of 23:47. Pairs on the same shoves and courses."""
import json, sys
from math import comb
from pathlib import Path
import numpy as np
O = Path(__file__).parent / "out"; name = sys.argv[1]; SOLES = ("as-planned", "twice-as-stiff", "four-times-as-stiff", "worn")
def get(w, key): p = O / f"{w}_{key}.json"; return json.loads(p.read_text()) if p.exists() else None
def sign(a, b): n = a + b; return min(1.0, 2 * sum(comb(n, i) for i in range(max(a, b), n + 1)) / 2**n) if n else 1.0
def pairs(title, on, sets):
    a = b = x = y = n = 0
    for i in sets:
        for e in range(8):
            p, q = get(name, f"shoves_{on}_{i}_{e}"), get("v32", f"shoves_{on}_{i}_{e}")
            if p is None or q is None: continue
            n += len(p); a += sum(p); b += sum(q); x += sum(u and not v for u, v in zip(p, q)); y += sum(v and not u for u, v in zip(p, q))
    if n: c = sign(x, y); print(f"{title}: {a} of {n}, v3.2 {b}; only it {x}, only v3.2 {y}, by chance in {100 * c:.1f} of 100", "-> WORSE" if a < b and c < .05 else "-> ok"); return n
pairs("shoves, all sets", "as-planned", range(4)); pairs("   the half that picked", "as-planned", (0, 1)); pairs("   the half nobody picked by", "as-planned", (2, 3)); pairs("shoves, sole four times as stiff", "four-times-as-stiff", (0, 1))
for n, most in ((3, 7), (5, 49), (8, 83)):
    got = [get(name, f"push_{d}_{p}_{n}") for d in ("walking", "standing") for p in ("head", "trunk")]
    if None not in got: print(f"hand of {n} N: {sum(got)} of 96, v3.2 {most}", "-> WORSE" if sum(got) > most else "-> ok")
rng = np.random.default_rng(0)
def course(title, soles, what):
    d = []; a = b = of = ob = 0
    for thing in ("sills", "rugs"):
        for c in range(1000, 1030):
            p, q = [[get(w, f"drive_{s}_{thing}_{c}") for s in soles] for w in (name, "v32")]
            if None in p or None in q: continue
            u, v = sum(x[what] for x in p), sum(x[what] for x in q); d.append(u - v); a += u; b += v; of += sum(x["crossed"] for x in p); ob += sum(x["crossed"] for x in q)
    if d: d = np.array(d); more = (rng.choice([-1, 1], (20000, len(d))) @ d >= d.sum()).mean(); print(f"{title} {what}: {a} of {of} edges, v3.2 {b} of {ob}, {len(d)} courses; chance alone gives as many more in {100 * more:.1f} of 100", "-> WORSE" if a > b and more < .05 else "-> ok")
for what in ("falls", "hung"):
    for s in SOLES: course(s, [s], what)
    course("all four soles", SOLES, what)
for key in ("short", "current"):
    p = O / f"{name}_{key}.txt"
    if p.exists(): t = p.read_text(encoding="utf-8").strip().splitlines(); print("\n".join(l for l in t if "goal" in l or "gates" in l) if key == "short" else t[-1])
