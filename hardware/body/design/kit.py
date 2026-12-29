"""What design.py builds on: the frame that stays, and checks for clashes, movement and printing.

Everything is in millimetres in "robot coordinates": x forward, y to the robot's left, z up,
with the robot standing straight-legged and looking ahead (the "zero pose").
"""
import pickle, sys, time, tomllib
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
TRAINING = str(HERE.parents[2] / "training")
OUT = HERE / "_out"  # pictures, checks and caches; not in git
CACHE = OUT / "base.pkl"

BODIES = {
    "trunk": "trunk_assembly",
    "left_hip": "hip_roll_assembly", "right_hip": "hip_roll_assembly_2",
    "left_bracket": "left_roll_to_pitch_assembly", "right_bracket": "right_roll_to_pitch_assembly",
    "left_thigh": "knee_and_ankle_assembly", "right_thigh": "knee_and_ankle_assembly_3",
    "left_shin": "knee_and_ankle_assembly_2", "right_shin": "knee_and_ankle_assembly_4",
    "left_foot": "foot_assembly", "right_foot": "foot_assembly_2",
    "neck_lower": "neck_pitch_assembly", "neck_upper": "head_pitch_to_yaw", "neck_yaw": "neck_yaw_assembly",
    "head": "head_assembly", "left_antenna": "left_antenna_holder", "right_antenna": "right_antenna_holder",
}
GAP_BODY, GAP_LEGS = 3, 5  # mm the legs keep from the body and from each other while walking
WHITE, DARK, FACE, GREY, LENS = "#ebebe9", "#333436", "#3d3d42", "#9a9a9e", "#f5f3e6"

# Frame parts from two community mods (see IMPORTS.md): name -> (body, colour, may be removed)
MODS = {
    "bearing_mount": ("head", GREY, False),
    "trunk_top_back": ("trunk", DARK, False), "trunk_top_front": ("trunk", DARK, False), "trunk_bottom": ("trunk", DARK, False),
    "left_shin_plate": ("left_shin", DARK, False), "right_shin_plate": ("right_shin", DARK, False),
}
REPLACED = {"head", "head_bot_sheet", "body_front", "body_back", "body_middle_bottom", "body_middle_top", "battery_pack_lid",
            "left_cache", "right_cache", "trunk_top", "trunk_bottom", "raspberrypizerow",
            "cell", "holder", "bms", "usb_c_charger", "power_switch"}


def solid(name):
    """One of the mods' parts (a key of MODS) as an editable build123d solid."""
    from build123d import import_brep
    return import_brep(str(HERE / "frame" / f"{name}.brep"))


def triangles(shape):
    if isinstance(shape, (tuple, list)) and len(shape) == 2 and isinstance(shape[0], np.ndarray):
        return np.asarray(shape[0], float), np.asarray(shape[1], int)
    v, f = shape.tessellate(0.15, 0.3)
    return np.array([tuple(p) for p in v], float), np.array(f, int)


def volume(v, f):
    a = v[f]
    return abs(np.einsum("ij,ij->i", a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() / 6) / 1000


def _build_base():
    sys.path.insert(0, TRAINING)
    import mujoco, sim
    model = sim.build_model(); data = mujoco.MjData(model)
    short = {b: s for s, b in BODIES.items()}
    joints = [model.joint(j).qposadr[0] for j in sim.JOINTS]
    limits = np.array([model.joint(j).range for j in sim.JOINTS])

    def frames(q):
        data.qpos[:] = 0; data.qpos[3] = 1; data.qpos[joints] = q
        mujoco.mj_forward(model, data)
        base = data.body("base")
        return {s: (data.body(b).xmat.reshape(3, 3).copy(), (data.body(b).xpos - base.xpos) * 1000) for s, b in BODIES.items()}

    zero = frames(np.zeros(14)); pieces = {}
    for g in range(model.ngeom):
        k = model.geom_dataid[g]
        if k < 0: continue
        mesh, body = model.mesh(k).name, short[model.body(model.geom_bodyid[g]).name]
        if mesh in REPLACED or (mesh == "left_knee_to_ankle_left_sheet" and body == "left_shin") or (mesh == "left_knee_to_ankle_right_sheet" and body == "right_shin"): continue
        v = (model.mesh_vert[model.mesh_vertadr[k]:model.mesh_vertadr[k] + model.mesh_vertnum[k]] @ data.geom_xmat[g].reshape(3, 3).T + data.geom_xpos[g] - data.body("base").xpos) * 1000
        f = model.mesh_face[model.mesh_faceadr[k]:model.mesh_faceadr[k] + model.mesh_facenum[k]].copy()
        c = model.mat_rgba[model.geom_matid[g]][:3] if model.geom_matid[g] >= 0 else model.geom_rgba[g][:3]
        loose = mesh in ("foot_side", "foot_top", "left_antenna_holder", "right_antenna_holder", "antenna")
        name = f"{body}_{mesh.replace('_side', '_shell_side').replace('_top', '_shell_top')}" if mesh.startswith("foot_") and loose else f"{body}_{mesh}"
        name = name.replace("left_foot_foot", "left_foot").replace("right_foot_foot", "right_foot").replace("left_antenna_left_", "left_").replace("right_antenna_right_", "right_")
        base_name, n = name, 2
        while name in pieces: name = f"{base_name}_{n}"; n += 1
        pieces[name] = dict(body=body, v=v, f=f, color="#%02x%02x%02x" % tuple((np.clip(c, 0, 1) * 255).astype(int)), finish="plastic", kind="shell" if loose else "skeleton", new=False)
    for name, (body, color, loose) in MODS.items():
        v, f = triangles(solid(name))
        pieces[name] = dict(body=body, v=v, f=f, color=color, finish="plastic", kind="shell" if loose else "skeleton", new=False)

    # Poses to check movement in: our walk in every direction and when shoved from every side, plus the head's range.
    bob, walking = sim.Bob(), []
    drives = [(0, 0, 0), (.15, 0, 0), (.35, 0, 0), (.5, 0, 0), (-.2, 0, 0), (0, .15, 0), (0, -.15, 0), (0, 0, 1.2), (0, 0, -1.2), (.35, 0, 1.2), (.35, 0, -1.2), (.5, 0, 1.2), (.5, 0, -1.2)]
    shoves = [(.4 * np.cos(a), .4 * np.sin(a)) for a in np.arange(8) * np.pi / 4]
    for start, command, shove in [(t, c, None) for t in (31, 36, 41) for c in drives] + [(20, c, s) for c in ((0, 0, 0), (.25, 0, 0)) for s in shoves]:   # set off at three moments of a step: the first turn swings the hips furthest
        bob.reset()
        for i in range(140):
            if i == start: bob.drive(*command)
            if i == 80 and shove: bob.shove(*shove)
            bob.tick()
            if i % 2 and i > (80 if shove else start): walking.append(bob.data.qpos[bob.qpos].copy())
    home = sim.HOME_POSE.copy(); poses = walking[::20]
    for pitch, look, yaw, roll in ((.5, 0, 0, 0), (-.25, 0, 0, 0), (0, .5, 0, 0), (0, -.5, 0, 0), (0, 0, 1, 0), (0, 0, -1, 0), (0, 0, 0, .35), (0, 0, 0, -.35), (.4, -.4, .8, 0), (.4, -.4, -.8, 0), (.3, .3, .5, .25), (.3, .3, -.5, -.25)):
        q = home.copy(); q[5:9] = np.clip([pitch, look, yaw, roll], limits[5:9, 0], limits[5:9, 1]); poses.append(q)
    look = home.copy(); look[5:9] = [.15, -.22, .45, .22]
    boxes = {p["name"]: (p["on"].replace("body", "trunk"), p["size"], p["at"]) for p in sim.our_robot()["part"] if "wiring" not in p["name"]}
    pickle.dump(dict(pieces=pieces, zero=zero, home=frames(home), look=frames(look), walk=[frames(q) for q in walking], poses=[frames(q) for q in poses], boxes=boxes), open(CACHE, "wb"))


def base():
    made_from = [Path(__file__), *(Path(TRAINING) / n for n in ("sim.py", "walk.onnx", "our_robot.toml")), HERE.parent / "body.toml"]
    if not CACHE.exists() or CACHE.stat().st_mtime < max(f.stat().st_mtime for f in made_from): OUT.mkdir(exist_ok=True); _build_base()
    return pickle.load(open(CACHE, "rb"))


def block(lo, hi):
    lo, hi = np.array(lo, float), np.array(hi, float)
    v = np.array([[(hi if i >> k & 1 else lo)[k] for k in range(3)] for i in range(8)])
    f = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    return v, f


def servo_bodies(pieces):
    """The model only has the 14 mm middle slice of each servo. Fill in the whole case, up to its two horns."""
    out = {}
    for n, p in pieces.items():
        if "middlecase" not in n: continue
        lo, hi = p["v"].min(0), p["v"].max(0); k = int(np.argmin(hi - lo)); a, b = lo[k], hi[k]; others = [i for i in range(3) if i != k]
        for m, q in pieces.items():
            if "palonier" not in m or q["body"] != p["body"]: continue
            ql, qh = q["v"].min(0), q["v"].max(0); c = (ql + qh) / 2
            if all(lo[i] - 2 < c[i] < hi[i] + 2 for i in others) and abs(c[k] - (lo[k] + hi[k]) / 2) < 30:
                if c[k] > hi[k]: b = max(b, min(ql[k], hi[k] + 11))
                else: a = min(a, max(qh[k], lo[k] - 11))
        l2, h2 = lo.copy(), hi.copy(); l2[k], h2[k] = a, b; v, f = block(l2, h2)
        out[f"{p['body']}_servo_{len(out) + 1}"] = dict(body=p["body"], v=v, f=f, color="#232427", finish="plastic", kind="skeleton", new=False)
    return out


class Design:
    """Starts as the bare frame with the stock feet and antennas. Remove, recolour and add from there."""

    def __init__(self, name, idea):
        self.name, self.idea, self.base = name, idea, base()
        self.pieces = self.base["pieces"]; self.pieces.update(servo_bodies(self.pieces)); self.boxes = dict(self.base["boxes"]); self.removed = []

    def remove(self, *names):
        for n in names:
            assert self.pieces[n]["kind"] == "shell", f"{n} is part of the skeleton and has to stay"
            del self.pieces[n]; self.removed.append(n)

    def recolor(self, name, color, finish=None):
        self.pieces[name]["color"] = color
        if finish: self.pieces[name]["finish"] = finish

    def add(self, name, body, shape, color, finish="plastic"):
        """shape: a build123d shape, or (vertices, triangles). finish: plastic, matte, metal, rubber, glass or glow."""
        assert body in BODIES, body
        assert name not in self.pieces, f"{name} is already used"
        v, f = triangles(shape); assert len(f), f"{name} is empty"
        self.pieces[name] = dict(body=body, v=v, f=f, color=color, finish=finish, kind="shell", new=True)

    def move(self, box, at):
        """Move one of our electronics (a key of self.boxes) to a new centre, in mm."""
        self.boxes[box] = (*self.boxes[box][:2], list(at))

    def blank_screens(self):
        """The two eye screens, switched off: plain dark glass, 32.4 mm across, on the front of each eye screen box."""
        for side in ("left", "right"):
            _, size, at = self.boxes[f"{side} eye screen"]; n = 96; t = np.linspace(0, 2 * np.pi, n, endpoint=False); x0 = at[0] + size[0] / 2
            ring = np.c_[np.zeros(n), 16.2 * np.cos(t), 16.2 * np.sin(t)]
            v = np.vstack([ring + [x0 - .5, at[1], at[2]], ring + [x0 + .8, at[1], at[2]], [[x0 - .5, at[1], at[2]], [x0 + .8, at[1], at[2]]]]); i = np.arange(n); j = (i + 1) % n
            f = np.vstack([np.c_[i, j, n + i], np.c_[j, n + j, n + i], np.c_[j, i, np.full(n, 2 * n)], np.c_[n + i, n + j, np.full(n, 2 * n + 1)]])
            self.pieces[f"{side}_screen"] = dict(body="head", v=v, f=f, color="#08090b", finish="glass", kind="skeleton", new=False)

    def printability(self):
        import trimesh
        P = {n: p for n, p in self.pieces.items() if p["kind"] == "shell"}; out = []
        colours = sorted({p["color"] for p in P.values()})
        out.append(f"PARTS          {len(P)} shell parts (limit 40)   {'OVER' if len(P) > 40 else 'ok'}")
        out.append(f"COLOURS        {len(colours)} (limit 5)   {'OVER ' + ' '.join(colours) if len(colours) > 5 else 'ok'}")
        for n, p in P.items():
            m = trimesh.Trimesh(p["v"], p["f"], process=True); m.merge_vertices(digits_vertex=3); size = np.ptp(p["v"], 0)
            lab = trimesh.graph.connected_component_labels(m.face_adjacency, node_count=len(m.faces)); k = lab.max() + 1
            if k > 1: out.append(f"LOOSE PIECES   {n} is {k} separate pieces: join them into one, or make them real parts")
            if size.max() < 15: out.append(f"TINY           {n} is only {size.max():.0f} mm: mould it into a neighbour")
            if size.max() > 220: out.append(f"TOO BIG        {n} is {size.round()} mm: split it to fit a 220 mm printer")
            thick = 2 * volume(p["v"], p["f"]) * 1000 / m.area
            if thick < 1.7: out.append(f"THIN           {n} averages {thick:.1f} mm thick: aim for 2 mm or more")
            if p["finish"] == "glow": out.append(f"GLOW           {n}: nothing glows in this round")
        return out

    def posed(self, piece, frames):
        (R0, p0), (R, p) = self.base["zero"][piece["body"]], frames[piece["body"]]
        return (piece["v"] - p0) @ R0 @ R.T + p

    # ---------------------------------------------------------------- checks
    def check(self):
        import fcl, trimesh
        out = []; say = out.append; new = {n: p for n, p in self.pieces.items() if p["new"]}
        shells = {n: volume(p["v"], p["f"]) for n, p in self.pieces.items() if p["kind"] == "shell"}
        say(f"SHELL PLASTIC  {sum(shells.values()):.0f} cm3 (the two community mods use 909)")
        out.extend(self.printability())

        def tool(v, f):
            m = fcl.BVHModel(); m.beginModel(len(v), len(f)); m.addSubModel(v, f); m.endModel(); return m
        geo = {n: tool(p["v"], p["f"]) for n, p in self.pieces.items()}
        clash = lambda a, Ta, b, Tb: fcl.collide(fcl.CollisionObject(geo[a], Ta), fcl.CollisionObject(geo[b], Tb), fcl.CollisionRequest(), fcl.CollisionResult()) > 0
        still = fcl.Transform()
        for n, p in new.items():
            hits = [o for o, q in self.pieces.items() if q["kind"] == "skeleton" and q["body"] == p["body"] and (p["v"].min(0) < q["v"].max(0)).all() and (q["v"].min(0) < p["v"].max(0)).all() and clash(n, still, o, still)]
            if hits: say(f"CUTS SKELETON  {n} runs into {', '.join(hits)} (fine only where it is meant to be fixed there)")

        for box, (body, size, at) in self.boxes.items():
            round_ = "eye screen" in box
            cm = fcl.Cylinder(size[1] / 2 - .5, size[0] - 1) if round_ else fcl.Box(*(np.array(size) - 1.0))
            R = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float) if round_ else np.eye(3)
            obj = fcl.CollisionObject(cm, fcl.Transform(R, np.array(at, float)))
            hits = [n for n, p in self.pieces.items() if p["body"] == body and not n.endswith("_screen") and fcl.collide(obj, fcl.CollisionObject(geo[n], still), fcl.CollisionRequest(), fcl.CollisionResult()) > 0]
            if hits: say(f"ELECTRONICS    {box} at {at} touches {', '.join(hits)}")

        # movement: every shell against every part on another body, except pairs already touching at rest in the default robot
        F = self.base["poses"]; bodies = sorted({p["body"] for p in self.pieces.values()}); count = {}
        def tf(b, fr): (R0, p0), (R, p) = self.base["zero"][b], fr[b]; Q = R @ R0.T; return fcl.Transform(Q, p - Q @ p0)
        objs = {n: fcl.CollisionObject(geo[n], still) for n in self.pieces}; names = {id(g): n for n, g in geo.items()}
        managers = {b: fcl.DynamicAABBTreeCollisionManager() for b in bodies}
        for b in bodies: managers[b].registerObjects([objs[n] for n, p in self.pieces.items() if p["body"] == b]); managers[b].setup()
        for fr in F:
            for n, p in self.pieces.items(): objs[n].setTransform(tf(p["body"], fr))
            for b in bodies: managers[b].update()
            seen = set()
            for i, a in enumerate(bodies):
                for b in bodies[i + 1:]:
                    cd = fcl.CollisionData(request=fcl.CollisionRequest(num_max_contacts=400, enable_contact=True))
                    managers[a].collide(managers[b], cd, fcl.defaultCollisionCallback)
                    for c in cd.result.contacts:
                        x, y = sorted((names[id(c.o1)], names[id(c.o2)]))
                        if "shell" in (self.pieces[x]["kind"], self.pieces[y]["kind"]): seen.add((x, y))
            for s in seen: count[s] = count.get(s, 0) + 1
        for (x, y), n in sorted(count.items(), key=lambda t: -t[1]):
            tag = "MOVEMENT NEW  " if self.pieces[x]["new"] or self.pieces[y]["new"] else "movement (mod)"
            say(f"{tag} {x} hits {y} in {n} of {len(F)} poses")

        # gaps while walking: the legs keep clear of the body and of each other. Convex hulls rule out most poses quickly
        def link(b):
            names = [n for n, p in self.pieces.items() if p["body"] == b]; vs, fs = [self.pieces[n]["v"] for n in names], [self.pieces[n]["f"] for n in names]
            v = np.vstack(vs); hull = trimesh.convex.convex_hull(v); start = np.cumsum([0] + [len(x) for x in vs])
            return tool(v, np.vstack([f + k for f, k in zip(fs, start)])), tool(hull.vertices, hull.faces), np.repeat(names, [len(f) for f in fs])
        links = {b: link(b) for b in ["trunk"] + [f"{s}_{b}" for s in ("left", "right") for b in ("thigh", "shin", "foot")]}
        def gap(a, b, fr, k):
            r = fcl.DistanceResult(); d = fcl.distance(fcl.CollisionObject(links[a][k], tf(a, fr)), fcl.CollisionObject(links[b][k], tf(b, fr)), fcl.DistanceRequest(), r); return max(d, 0), r
        for what, least, pairs in (("BODY", GAP_BODY, [(f"{s}_{b}", "trunk") for s in ("left", "right") for b in ("thigh", "shin")]),
                                   ("LEGS", GAP_LEGS, [(f"left_{a}", f"right_{b}") for a, b in (("foot", "foot"), ("foot", "shin"), ("shin", "foot"), ("shin", "shin"), ("thigh", "thigh"))])):
            best, close = (np.inf, "", ""), 0
            for fr in self.base["walk"]:
                low = np.inf
                for a, b in pairs:
                    if gap(a, b, fr, 1)[0] >= max(best[0], least): continue
                    d, r = gap(a, b, fr, 0); low = min(low, d); best = min(best, (d, links[a][2][r.b1], links[b][2][r.b2]))
                close += low < least
            verdict = f"TOO CLOSE in {close} of {len(self.base['walk'])} poses" if close else "ok"
            say(f"GAP TO {what}    {best[0]:.1f} mm at the closest, {best[1]} to {best[2]} (limit {least})   {verdict}")
        return out

    # ---------------------------------------------------------------- pictures
    def pictures(self, folder, size=(900, 1040)):
        import pyvista as pv
        from PIL import Image, ImageDraw, ImageFont
        pv.global_theme.allow_empty_mesh = True; w, h = size; folder = Path(folder)
        shots = [("three-quarter", "home", (38, 14), (-22, 0, 68), 1500, 21), ("front", "home", (0, 4), (-22, 0, 68), 1500, 21), ("side", "home", (90, 3), (-22, 0, 68), 1500, 21),
                 ("back", "home", (218, 16), (-22, 0, 68), 1500, 21), ("looking", "look", (22, 6), (-22, 0, 68), 1500, 21), ("face", "home", (28, 8), (30, 0, 205), 900, 17)]
        done = {}
        for pose in ("home", "look"):
            p = pv.Plotter(off_screen=True, window_size=(w * 2, h * 2), lighting="none"); p.set_background("#f4f5f7"); C = np.array([-22, 0, 68.])
            for pos, i in (((900, 700, 1400), .75), ((900, -1200, 500), .38), ((-1200, 300, 700), .35), ((0, 0, -900), .10)): p.add_light(pv.Light(position=pos, focal_point=C, intensity=i))
            low = 0
            for n, q in self.pieces.items():
                v = self.posed(q, self.base[pose]); low = min(low, v[:, 2].min()); f = q["f"]
                mesh = pv.PolyData(v, np.hstack([np.full((len(f), 1), 3), f]).ravel().astype(np.int64)).clean(tolerance=1e-6); fin = q["finish"]
                p.add_mesh(mesh, color=q["color"], specular={"metal": .7, "glass": .9, "plastic": .1}.get(fin, 0), specular_power=30, ambient=1.0 if fin == "glow" else .3, diffuse=0 if fin == "glow" else .85)
                if q["kind"] == "shell":
                    e = mesh.extract_feature_edges(28, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
                    if e.n_points: p.add_mesh(e, color="#3a3d42", line_width=1.6, opacity=.5, lighting=False)
            p.add_mesh(pv.Disc(center=(-22, 0, low - 1), inner=0, outer=190, c_res=120), color="#e6e8ec", lighting=False)
            p.enable_ssao(radius=22, bias=1.0, kernel_size=128); p.enable_anti_aliasing("ssaa")
            for name, at, (az, el), target, dist, angle in shots:
                if at != pose: continue
                a, e = np.radians([az, el]); target = np.array(target, float)
                p.camera_position = [target + dist * np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]), target, (0, 0, 1)]
                p.camera.view_angle = angle; p.reset_camera_clipping_range(); p.render()
                done[name] = Image.fromarray(p.screenshot(return_img=True)).convert("RGB").resize((w, h), Image.LANCZOS)
            p.close()
        sheet = Image.new("RGB", (3 * w, 2 * h + 90), (244, 245, 247)); d = ImageDraw.Draw(sheet)
        d.text((40, 22), self.name, font=ImageFont.truetype("arialbd.ttf", 46), fill=(25, 27, 30))
        for i, (name, *_) in enumerate(shots):
            done[name].save(folder / f"{name}.png"); sheet.paste(done[name], ((i % 3) * w, 90 + (i // 3) * h))
        sheet.resize((3 * w * 2 // 3, (2 * h + 90) * 2 // 3), Image.LANCZOS).save(folder / "sheet.png")

    def save(self, folder=OUT):
        """Write pictures, checks.txt and design.pkl into a folder."""
        folder.mkdir(parents=True, exist_ok=True); t = time.time()
        pickle.dump(dict(name=self.name, idea=self.idea, pieces=self.pieces, base={k: self.base[k] for k in ("zero", "home", "look")}, boxes=self.boxes, removed=self.removed), open(folder / "design.pkl", "wb"))
        if "--no-pictures" not in sys.argv: self.pictures(folder)
        if "--no-check" not in sys.argv:
            lines = self.check(); (folder / "checks.txt").write_text("\n".join(lines), encoding="utf-8"); print("\n".join(lines))
            if any("MOVEMENT NEW" in x or "TOO CLOSE" in x for x in lines): sys.exit("FAILED: parts rub or come too close when it moves")
        print(f"saved {folder} in {time.time() - t:.0f} s")
