# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#     "build123d==0.15.0", "trimesh==5.2.6", "python-fcl==0.7.0.11", "pyvista==0.49.3", "scipy==1.18.1",
#     "pillow==13.0.0", "numpy==2.6.0", "mujoco==4.2.0", "onnxruntime==1.32.0",
# ]
# ///
"""Write the design into the repo: one file per printed part, plus body.toml for the simulator. Run design.py first.

The simulated robot keeps our first head and our first body until the walk is trained with the new ones. So their files
and lines stay as they are, until HEAD_TOO and BODY_TOO are True. To try the new body before that, --try writes it into
_out/body/ instead, and BOB_BODY=that folder makes the simulator use it.
"""
import sys, pickle, shutil, tomllib, numpy as np, trimesh, mujoco
import kit
sys.path.insert(0, kit.TRAINING); import sim
TRY = "--try" in sys.argv; NOW = kit.HERE.parent
HEAD_TOO = False; BODY_TOO = TRY
OUT = kit.OUT / "body" if TRY else NOW; D = pickle.load(open(kit.OUT / "design.pkl", "rb")); P = D["pieces"]; zero = D["base"]["zero"]
MODS = kit.MODS
CREDIT = "# By {}, from github.com/apirrone/Open_Duck_Mini. Converted from STEP, {}.\n# SPDX-License-Identifier: Apache-2.0\n"
# What the stock battery parts weigh in the published model, in grams. It only gives one sum for the whole trunk; these fit its weight, centre and inertia.
STOCK = {"cell": 41, "holder": 3, "bms": 1, "usb_c_charger": 1, "power_switch": 1}

def solid(v, f):
    m = trimesh.Trimesh(v, f, process=True); m.merge_vertices(digits_vertex=4); m.update_faces(m.nondegenerate_faces()); m.fix_normals()
    return m
def write_obj(m, path, credit=""):
    """With normals that stay sharp at every edge over 30 degrees, so flat faces look flat."""
    n = m.face_normals; area = m.area_faces; around = m.vertex_faces; V, N, F = m.vertices, [], []
    for f, tri in enumerate(m.faces):
        for v in tri:
            near = around[v]; near = near[near >= 0]; near = near[n[near] @ n[f] > .866]; q = (n[near] * area[near, None]).sum(0); N.append(q / np.linalg.norm(q))
    N = np.round(N, 3) + 0.0; N, i = np.unique(N, axis=0, return_inverse=True); i = i.reshape(-1, 3) + 1
    path.write_text(credit + "\n".join(["v %.3f %.3f %.3f" % tuple(v) for v in V] + ["vn %g %g %g" % tuple(q) for q in N] + ["f " + " ".join(f"{a + 1}//{b}" for a, b in zip(t, k)) for t, k in zip(m.faces, i)]) + "\n", encoding="ascii", newline="\n")
def grams(m):   # a print is about 1 mm of solid wall with 15% infill inside, at 1.24 g/cm3
    V = abs(m.volume); S = min(V, m.area); return 1.24 * (S + .15 * (V - S)) / 1000
def inertial(m, name=""):   # grams, centre in mm, inertia about the centre in g mm2
    g = STOCK.get(name) or grams(m); return g, m.center_mass.copy(), m.moment_inertia * g / abs(m.volume)
def shift(g, d): return g * (d @ d * np.eye(3) - np.outer(d, d))

model = sim.build_model(); data = mujoco.MjData(model); data.qpos[3] = 1; mujoco.mj_forward(model, data); base = data.body("base").xpos.copy()
gone = {}
for g in range(model.ngeom):
    k = model.geom_dataid[g]
    if k < 0: continue
    mesh = model.mesh(k).name; link = model.body(model.geom_bodyid[g]).name; short = next((s for s, b in kit.BODIES.items() if b == link), None)
    if mesh in kit.REPLACED - {"raspberrypizerow"} or mesh in ("foot_side", "foot_top", "left_antenna_holder", "right_antenna_holder", "antenna") or (mesh, short) in (("left_knee_to_ankle_left_sheet", "left_shin"), ("left_knee_to_ankle_right_sheet", "right_shin")):
        v = (model.mesh_vert[model.mesh_vertadr[k]:model.mesh_vertadr[k] + model.mesh_vertnum[k]] @ data.geom_xmat[g].reshape(3, 3).T + data.geom_xpos[g] - base) * 1000
        gone.setdefault(link, []).append((mesh, solid(v, model.mesh_face[model.mesh_faceadr[k]:model.mesh_faceadr[k] + model.mesh_facenum[k]])))

lines = ["# Our printed body, for the simulator. Written from the 3D design, so change the design and not this file.", "#",
         "# [link]  one moving section of the stock robot after taking off the parts we replace: what is left of its",
         "#         weight (kg), its centre (m), its inertia (kg m2) and the turn to the axes of that inertia",
         "# [part]  one printed part. The files are in mm, placed as on the robot standing straight-legged and looking ahead",
         "#         (x forward, y left, z up, from the base point). Weights are estimates: 1 mm of solid wall, 15% infill, PLA.", ""]
for link, parts in gone.items():
    b = model.body(link).id; R = data.xmat[b].reshape(3, 3); M = model.body_mass[b] * 1000; c = (data.xipos[b] - base) * 1000; Ri = data.ximat[b].reshape(3, 3); I = Ri @ np.diag(model.body_inertia[b]) @ Ri.T * 1e9
    m2, mc, I0 = M, M * c, I + shift(M, c)
    for name, s in parts:
        g, gc, gi = inertial(s, name); m2 -= g; mc -= g * gc; I0 -= gi + shift(g, gc)
    c2 = mc / m2; I2 = I0 - shift(m2, c2); w, Q = np.linalg.eigh(I2); ok = w[0] > 0 and w[0] + w[1] >= w[2]
    print(f"{link:32} {M:6.1f} g, off {M - m2:6.1f}, left {m2:6.1f}   centre {c.round(1)} -> {c2.round(1)}   inertia {'ok' if ok else 'BAD'} {w.round()}")
    if not ok:   # the estimate took off a little too much around one axis: keep it physical
        w = np.maximum(w, .05 * w[2]); w[2] = min(w[2], w[0] + w[1]); w[1] = max(w[1], w[2] - w[0]); I2 = Q @ np.diag(w) @ Q.T
    p = (R.T @ (c2 / 1000 + base - data.xpos[b])); J = R.T @ I2 @ R * 1e-9; eig, vec, quat = np.zeros(3), np.zeros(9), np.zeros(4); mujoco.mju_eig3(eig, vec, quat, J.flatten()); m2 = max(m2, .1)
    lines += [f'[link.{link}]', f"replaces = [{', '.join(chr(34) + n + chr(34) for n in dict.fromkeys(n for n, _ in parts))}]", f"mass = {m2 / 1000:.5f}", f"center = [{', '.join(f'{x:.5f}' for x in p)}]",
              f"inertia = [{', '.join(f'{x:.4e}' for x in eig)}]", f"turn = [{', '.join(f'{x:.5f}' for x in quat)}]", ""]

HEAD = ("head", "left_antenna", "right_antenna"); STAYS = [b for b in kit.BODIES if not (HEAD_TOO if b in HEAD else BODY_TOO)]; old = tomllib.loads((NOW / "body.toml").read_text(encoding="utf-8"))["part"]
parts = {n: p for n, p in old.items() if p["on"] in [kit.BODIES[b] for b in STAYS]}
for sub in ("shell", "frame"):
    (OUT / sub).mkdir(parents=True, exist_ok=True)
    for file in (OUT / sub).glob("*.obj"):  # the .py files in there are sources
        if f"{sub}/{file.name}" not in [p["file"] for p in parts.values()]: file.unlink()
for p in parts.values() if TRY else (): shutil.copy(NOW / p["file"], OUT / p["file"])
total = sum(p["grams"] for p in parts.values())
for n, p in P.items():
    if p["kind"] != "shell" and n not in MODS or p["body"] in STAYS: continue
    sub = "frame" if n in MODS else "shell"; m = solid(p["v"], p["f"]); g = grams(m); total += g; write_obj(m, OUT / sub / f"{n}.obj", CREDIT.format("Justin Andrews (Codezombie23)" if n == "bearing_mount" else "Jaime Machuca (jmachuca77)", "with four screw holes added" if n == "trunk_top_back" else "shape unchanged") if n in MODS else "")
    if not m.is_watertight: print("   not watertight:", n)
    parts[n] = dict(file=f"{sub}/{n}.obj", on=kit.BODIES[p["body"]], color=p["color"], grams=g)
for n in sorted(parts, key=lambda n: list(old).index(n) if n in old else len(old)):   # in the same order as before, so the simulation stays the same to the last digit
    p = parts[n]; lines += [f"[part.{n}]", f'file = "{p["file"]}"', f'on = "{p["on"]}"', f'color = "{p["color"]}"', f"grams = {p['grams']:.1f}", ""]
servo = [(kit.BODIES[p["body"]], (p["v"].min(0) + p["v"].max(0)) / 2, np.ptp(p["v"], axis=0)) for n, p in P.items() if "_servo_" in n]
(OUT / "body.toml").write_text("\n".join(lines[:7] + ["# Servo cases, only for looks: the published model has just a slice of each. Place and size in mm.", "servos = ["] + [f'  {{ on = "{b}", at = [{", ".join(f"{x:.1f}" for x in at)}], size = [{", ".join(f"{x:.1f}" for x in s)}] }},' for b, at, s in servo] + ["]", ""] + lines[7:]), encoding="utf-8", newline="\n")
print(f"printed parts {total:.0f} g, robot without our electronics {model.body_mass.sum() * 1000 - sum(inertial(s, n)[0] for q in gone.values() for n, s in q) + total:.0f} g, stock {model.body_mass.sum() * 1000:.0f} g")
