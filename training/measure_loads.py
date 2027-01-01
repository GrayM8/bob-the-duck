"""Measure what every joint and printed part has to carry, in simulation.

`uv run judge_frame.py` in hardware/model does all of this and then judges every frame part. By hand:

    uv run measure_loads.py record              run every case, in pieces of about a minute. Stop it whenever you
                                                like: it goes on where it was, unless the robot has changed
    uv run measure_loads.py write               turn the runs into hardware/model/loads.json
    uv run measure_loads.py fresh               does loads.json belong to the robot as it is now?
    uv run measure_loads.py compare             after a small change: is the new robot loaded alike? Takes a quarter of
                                                the runs. If so, loads.json goes on being used for it
    uv run measure_loads.py settings            how much the peaks depend on what we assume about stiffness

    --workers 4      how many processors it may use, 9 if not given
    --minutes 5      record: start no new piece after this many minutes

`hardware/model/loads.py` reads that file and `hardware/model/LOADS.md` explains it.

Loads are in N and N·mm. Places are in mm in robot coordinates: from the base point, x forward,
y left, z up, with the robot standing straight-legged. Every load is turned back into that pose
together with the part it acts on, so it can be put straight onto the part's 3D shape.
"""

import argparse
import hashlib
import io
import json
import pickle
import sys
import time
import tokenize
from dataclasses import asdict, dataclass, replace
from functools import cache
from multiprocessing import get_context
from pathlib import Path

import mujoco
import numpy as np

import head_springs
import sim
import sole
from sim import JOINTS, LIMITS, TICK

RUNS = Path(__file__).parent / "_out" / "loads"  # the runs of every robot, in a folder of its own
RECORD = 4e-4  # s between the moments that are written down
MORE_IN_HEAD = 30  # g more than drawn, to be on the safe side
STALL_12V6 = 2.94 * 12.6 / 12  # N·m, 30 kg·cm at 12 V on the datasheet, on a full battery
GRAVITY = 9.81
FEET = "foot_assembly", "foot_assembly_2"


@dataclass
class Setup:
    """How the simulator treats contacts and joints."""

    name: str
    dt: float = sim.SIM_DT  # s
    softness: float | None = None  # s, MuJoCo's contact time constant. None: as in sim.py
    # Our own contact instead of MuJoCo's: a plain spring of this many N/m at every point that
    # touches the floor. Real shells and soles are springs, MuJoCo's contacts are not. The soles stand on the
    # springs of sole.py and the head lands on those of head_springs.py. Their numbers here say how many times as stiff.
    spring: dict | None = None
    bounce_loss: float = 0.4  # s/m, damping of the shell's springs (Hunt-Crossley)
    friction: float = 0.6
    flex: float | None = None  # N·m/rad between servo gears and the part on the horn
    tilt: float | None = None  # N·m/rad when a joint is bent sideways: plates, screws, servo case
    covers: float = 1.0  # how many times as stiff as in COVERS the trunk's covers are


REPO = Setup("repo")
# N/m where a shell meets the floor, from strength.py: 1e5 to 1e6 depending on the spot. The soft toe cap is a
# guess. The joints' give is from strength.py too: a leg plate holds its horn with 210 to 340 N·m/rad about the
# joint and a pair of plates with 400 to 980 sideways, there is a pair on both sides of every joint, and the gears
# give as well. LOADS.md has the study of what these numbers do to the loads.
SPRINGS = {"sole": 1.0, "toe": 1.0e5, "head": 1.0, "shell": 3.0e5}
# N/m of the trunk's covers on their mounts, each at the place that is hit hardest, from strength.py. The real ones may be half or twice as
# stiff: cover_falls.py compares that. The catch sits behind the tail's face, so the floor never gets to it
COVERS = {"battery_latch": 6.3e5, "trunk_tail": 3.5e5, "pan_rear": 4.6e5, "trunk_front": 2.4e5, "pan_front": 2.0e4}
# A soft edge gets stiffer the more it is squeezed: by so many mm with so many N, and straight lines between. This is the rear belly's strip
# of TPU 95A, hit from behind and below, together with the belly behind it, which is twice as stiff here already (squeeze_edge.py)
SOFT = {"pan_edge": ((0.51, 11), (1.06, 53), (1.66, 143), (2.32, 294), (3.06, 513), (3.88, 809), (4.80, 1193), (5.83, 1680), (8.26, 3000))}
BEHIND = {"pan_edge": "pan_rear"}  # so where both touch the floor, only the stronger one pushes
PHYSICAL = Setup("physical", dt=2e-4, spring=SPRINGS, flex=100.0, tilt=300.0, covers=2.0)  # stiffer covers hit harder


def soft_edge(points) -> tuple[np.ndarray, np.ndarray]:
    """mm and N from the first touch on. Beyond the last point it goes on as steeply."""
    mm, N = np.array([(0, 0), *points], float).T
    return np.append(mm, mm[-1] + 50), np.append(N, N[-1] + 50 * (N[-1] - N[-2]) / (mm[-1] - mm[-2]))


def the_robot() -> dict:
    robot = sim.our_robot()
    robot["section"]["head_assembly"]["grams"] += MORE_IN_HEAD
    return robot


def make(setup: Setup) -> sim.Bob:
    """Our robot with these contact settings."""
    robot = the_robot()
    plain = sim.robot_spec

    def flexible(robot=None):
        spec = plain(robot)
        for name in JOINTS:
            joint = spec.joint(name)
            a = np.array(joint.axis, float)
            u = np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 * np.linalg.norm(a) else [0, 1, 0])
            ways = [("flex", a, setup.flex)]
            if setup.tilt:
                ways += [("tilt", u, setup.tilt), ("tip", np.cross(a, u), setup.tilt)]
            for word, axis, k in ways:
                joint.parent.add_joint(
                    name=f"{name} {word}",
                    type=mujoco.mjtJoint.mjJNT_HINGE,
                    axis=axis / np.linalg.norm(axis),
                    pos=joint.pos,
                    stiffness=k,
                    damping=0.002 * k,
                    armature=1e-5,
                )
        return spec

    sim.robot_spec = flexible if setup.flex else plain
    def on_springs(spec):
        if setup.spring:
            sole.fit(spec, robot["feet_forward"] / 1000)  # with a hard block where the sole is squeezed flat

    try:
        model = sim.build_model(robot, on_springs)
    finally:
        sim.robot_spec = plain
    floor = model.geom("floor").id
    model.opt.timestep = setup.dt
    model.geom_friction[floor, 0] = setup.friction
    if setup.softness:
        model.geom_solref[floor] = [setup.softness, 1]
    if setup.spring:
        # Contacts are still found, but MuJoCo doesn't push back: that begins 1 m below the floor. The gap alone isn't enough since MuJoCo 4
        model.geom_margin[floor], model.geom_gap[floor] = -1.0, 1.001
    return sim.Bob(model, robot=robot)


def cross(a, b):  # np.cross takes most of the time otherwise
    x, y, z = a.T
    u, v, w = b.T
    return np.stack([y * w - z * v, z * u - x * w, x * v - y * u], 1)


class Recorder:
    """Steps one robot and keeps every joint's and part's load."""

    def __init__(self, setup: Setup):
        self.setup, self.robot = setup, make(setup)
        m = self.m = self.robot.model
        d = self.d = self.robot.data
        self.steps = round(TICK / setup.dt)
        self.every = max(1, round(RECORD / setup.dt))  # write down every so many steps
        self.force = np.zeros(6)

        # the zero pose, in mm from the base point
        q = d.qpos.copy()
        d.qpos[:] = 0
        d.qpos[3] = 1
        mujoco.mj_forward(m, d)
        base = d.body("base").xpos.copy()
        self.R0 = d.xmat.reshape(-1, 3, 3).copy()
        self.p0 = (d.xpos - base) * 1000
        self.joint_body = np.array([m.joint(j).bodyid[0] for j in JOINTS])
        self.joint_parent = m.body_parentid[self.joint_body]
        self.anchor0 = (d.xanchor[[m.joint(j).id for j in JOINTS]] - base) * 1000
        self.axis0 = d.xaxis[[m.joint(j).id for j in JOINTS]].copy()
        d.qpos[:] = q
        mujoco.mj_forward(m, d)

        # which moving section every body belongs to, and the parts fixed to one
        self.link = np.arange(m.nbody)
        for b in range(1, m.nbody):
            if not m.body_jntnum[b] and m.body(b).name not in ("base", "trunk_assembly"):
                self.link[b] = self.link[m.body_parentid[b]]
        self.parts = [
            b
            for b in range(1, m.nbody)
            if self.link[b] != b and m.body_mass[b] > 0 and "servo" not in m.body(b).name
        ]
        self.part_names = [m.body(b).name for b in self.parts]
        # how stiff every shape is, except the soles and the head
        spring = setup.spring or {"shell": 0.0, "toe": 0.0, "head": 1.0}
        names = [m.body(b).name for b in m.geom_bodyid]
        covers = {name: k * setup.covers for name, k in COVERS.items()} if setup.spring else {}
        self.kn = np.array([covers.get(name, spring["toe" if "toe_cap" in name else "shell"]) for name in names])
        self.head = self.link[m.body("head_hood").id]
        self.shell = np.array([head_springs.SHELLS.get(name, "") for name in names])  # the head's outside
        assert set(head_springs.SHELLS) <= set(names), "the head has other parts now: see head_springs.py"
        inside = (self.link[m.geom_bodyid] == self.head) & (self.shell == "")
        self.kn[inside] = 0  # the floor never gets to what is in the head
        self.soft = {names.index(name): soft_edge(points) for name, points in SOFT.items() if name in names and setup.spring}  # shape: mm and N
        self.behind = [(m.body(edge).id, m.body(cover).id) for edge, cover in BEHIND.items() if edge in names]
        self.head_springs = head_springs.Springs(spring["head"])
        self.feet = np.array([m.body(name).id for name in FEET])
        self.forward = the_robot()["feet_forward"] / 1000
        self.clear()

    def clear(self):
        self.rows, self.phase = [], []
        if self.setup.spring:
            self.soles = sole.Springs(sole.SOLES[sole.IN_USE], self.forward, 1, self.setup.friction, self.setup.spring["sole"])

    def push_back(self, *_):
        """The floor's push on every shape that touches it, and on the soles."""
        d = self.d
        d.xfrc_applied[:] = 0
        found = [x for x in (self.on_shapes(), self.on_soles()) if x]
        self.touching = [np.concatenate(x) for x in zip(*found, strict=True)] if found else None
        if found:
            b, f, at, twist = self.touching
            np.add.at(d.xfrc_applied, b, np.concatenate([f, cross(at - d.xipos[b], f) + twist], 1))

    def on_soles(self):
        """Bodies, forces, the middle of each push and what twist is left there."""
        d, b = self.d, self.feet
        push = self.soles.push(d.xpos[b][None], d.xmat[b].reshape(1, 2, 3, 3), d.xipos[b][None], self.setup.dt)[0]
        on = push[:, 2] > 0
        b, f, turn = b[on], push[on, :3], push[on, 3:]
        z = -d.xipos[b, 2]  # the floor, from the body's middle of mass
        at = d.xipos[b] + np.stack([(z * f[:, 0] - turn[:, 1]) / f[:, 2], (z * f[:, 1] + turn[:, 0]) / f[:, 2], z], 1)
        return (b, f, at, turn - cross(at - d.xipos[b], f)) if len(b) else None

    def on_shapes(self):
        """The same for everything but the soles. Spring contact: normal force k·x·(1 + c·v), and friction."""
        m, d, s = self.m, self.d, self.setup
        con, floor = d.contact, self.robot.floor
        if not d.ncon:
            return None
        geom, dist = con.geom, con.dist
        hit = np.flatnonzero((geom == floor).any(1) & (dist < 0))
        if not len(hit):
            return None
        g = geom[hit].sum(1) - floor
        b = m.geom_bodyid[g]
        at = con.pos[hit].copy()
        at[:, 2] = dist[hit]  # the deepest point, not halfway
        vel = d.cvel[b]
        v = vel[:, 3:] + cross(vel[:, :3], at - d.subtree_com[2])
        f = np.empty((len(hit), 3))
        f[:, 2] = np.maximum(self.stiffness(g, at) * -dist[hit] * (1 - s.bounce_loss * v[:, 2]), 0) * self.once(g, -dist[hit])
        for edge, cover in self.behind:
            weaker = min(edge, cover, key=lambda one: f[b == one, 2].sum())
            f[b == weaker, 2] *= (b == edge).any() ^ (b == cover).any()  # only if the other one touches as well
        slide = np.hypot(v[:, 0], v[:, 1])
        f[:, :2] = -v[:, :2] * np.minimum(s.friction * f[:, 2] / np.maximum(slide, 1e-9), 60)[:, None]
        return b, f, at, np.zeros_like(f)

    def once(self, geom, deep) -> np.ndarray:
        """A shape is one spring, however many of its points touch: as strong as its deepest point says, shared among all of them. The head
        counts that by itself. Until 31 December each point was a spring of its own: the tail lands on four, and hit up to twice too hard."""
        most = np.zeros(geom.max() + 1)
        np.maximum.at(most, geom, deep)
        return np.where(self.shell[geom] == "", most[geom] / np.bincount(geom, deep)[geom], 1)

    def stiffness(self, geom, at) -> np.ndarray:
        """N/m at every point that touches. at[:, 2] is how deep it is in the floor, less than 0."""
        k, head = self.kn[geom], self.shell[geom] != ""
        if head.any():
            k[head] = 1000 * self.head_springs.stiffness(self.shell[geom][head], self.in_head(at[head]), -1000 * at[head, 2])
        for shape, (mm, N) in self.soft.items():
            if (mine := geom == shape).any():
                deep = -1000 * at[mine, 2].min()  # the deepest point counts, see once()
                k[mine] = 1000 * np.interp(deep, mm, N) / deep
        return k

    def in_head(self, points) -> np.ndarray:
        """mm in the head as it is drawn, from places in the world."""
        turn = self.R0[self.head] @ self.d.xmat[self.head].reshape(3, 3).T
        return (points - self.d.xpos[self.head]) @ turn.T * 1000 + self.p0[self.head]

    def contacts(self) -> np.ndarray:
        """Force and place of the floor on every part: 6 numbers each, in the zero pose."""
        m, d = self.m, self.d
        out = np.zeros((m.nbody, 6))
        if self.setup.spring:
            if not self.touching:
                return out
            b, f, at, _ = self.touching
        else:
            found = []
            for i in range(d.ncon):
                c = d.contact[i]
                if self.robot.floor not in c.geom or c.efc_address < 0:
                    continue
                g = c.geom[0] if c.geom[1] == self.robot.floor else c.geom[1]
                mujoco.mj_contactForce(m, d, i, self.force)
                push = c.frame.reshape(3, 3).T @ self.force[:3]
                found.append((m.geom_bodyid[g], push * np.sign(push[2] or 1), c.pos.copy()))
            if not found:
                return out
            b, f, at = (np.array(x) for x in zip(*found, strict=True))
        l = self.link[b]
        turn = self.R0[l] @ d.xmat[l].reshape(-1, 3, 3).transpose(0, 2, 1)
        size = np.linalg.norm(f, axis=1)[:, None] + 1e-9
        place = np.einsum("nij,nj->ni", turn, at - d.xpos[l]) * 1000 + self.p0[l]
        total = np.zeros((m.nbody, 1))
        np.add.at(out, b, np.concatenate([np.einsum("nij,nj->ni", turn, f), place * size], 1))
        np.add.at(total, b, size)
        out[:, 3:] /= np.maximum(total, 1e-9)
        return out

    def step(self, record=True):
        m, d = self.m, self.d
        # MuJoCo calls this in the middle of its step, once it knows what touches
        mujoco.set_mjcb_control(self.push_back if self.setup.spring else None)
        try:
            self.robot.step()  # with the measured servo, as everywhere else
        finally:
            mujoco.set_mjcb_control(None)
        if record:
            mujoco.mj_rnePostConstraint(m, d)
            com = d.subtree_com[m.body_rootid[2]].copy()
            row = (d.cfrc_int, com, d.xpos, d.xmat, d.xanchor[: m.njnt], self.contacts())
            self.rows.append((d.time, *(np.array(x, np.float32) for x in row)))
            self.phase.append(self.robot.doing)

    def tick(self, record=True):
        self.robot.think()
        for i in range(self.steps):
            self.step(record and i % self.every == 0)

    def history(self) -> dict:
        """Everything recorded so far, turned into the zero pose."""
        time, f, com, x, R, anchor, touch = (np.array(c, float) for c in zip(*self.rows, strict=True))
        R = R.reshape(len(R), -1, 3, 3)
        torque, force = f[..., :3], f[..., 3:]  # from the parent on this body, about com

        def about(b, point):
            return torque[:, b] + np.cross(com[:, None] - point, force[:, b])

        ids = [self.m.joint(j).id for j in JOINTS]
        b, p = self.joint_body, self.joint_parent
        moment = about(b, anchor[:, ids]) * 1000
        child = np.einsum("bij,tbkj->tbik", self.R0[b], R[:, b])
        parent = np.einsum("bij,tbkj->tbik", self.R0[p], R[:, p])
        turn = lambda T, v: np.einsum("tbij,tbj->tbi", T, v)
        on_child = np.concatenate([turn(child, force[:, b]), turn(child, moment)], -1)
        on_parent = -np.concatenate([turn(parent, force[:, b]), turn(parent, moment)], -1)

        # what holds each fixed part to its section, about the base point in the zero pose
        q = np.array(self.parts)
        l = self.link[q]
        T = np.einsum("bij,tbkj->tbik", self.R0[l], R[:, l])
        F = turn(T, force[:, q])
        M = turn(T, about(q, x[:, l])) * 1000 + np.cross(self.p0[l], F)
        return dict(
            time=time,
            phase=np.array(self.phase),
            child=on_child.astype(np.float32),
            parent=on_parent.astype(np.float32),
            part=np.concatenate([F, M], -1).astype(np.float32),
            touch=touch.astype(np.float32),
        )


# ------------------------------------------------------------------ what to keep of a run
STEADY = ("stand", "look", "walk", "shove")
LEVER = 30.0  # mm, weighs moments against forces when looking for the worst moment in time


@cache
def directions(n: int, size: int) -> np.ndarray:
    v = np.random.default_rng(0).normal(size=(n, size))
    return v / np.linalg.norm(v, axis=1)[:, None]


AIM = np.vstack([np.eye(6), -np.eye(6), directions(52, 6)])
SCALE = np.array([1, 1, 1, 1 / LEVER, 1 / LEVER, 1 / LEVER])


def worst(h: dict, want: np.ndarray) -> dict:
    """The moments that load some joint, part or contact hardest, and each one's peak."""
    if not want.any():
        return {}
    at = np.flatnonzero(want)
    child, touch = h["child"][at], h["touch"][at]
    keep = set((child * SCALE @ AIM.T).argmax(0).ravel().tolist())
    keep |= set(np.linalg.norm(h["part"][at][..., :3], axis=-1).argmax(0).tolist())
    size = np.linalg.norm(touch[..., :3], axis=-1)
    keep |= {int(i) for b, i in enumerate(size.argmax(0)) if size[i, b] > 5}
    keep = at[sorted(keep)]
    out = {k: h[k][keep] for k in ("child", "parent", "part")}
    # touch is mostly zeros, so only list what touches
    t, b = np.nonzero(np.linalg.norm(h["touch"][keep][..., :3], axis=-1) > 1)
    out["touch_at"], out["touch"] = np.c_[t, b].astype(np.int32), h["touch"][keep][t, b]
    dt = np.diff(h["time"][:2])[0]
    f, m = np.linalg.norm(child[..., :3], axis=-1), np.linalg.norm(child[..., 3:], axis=-1)

    def peak_time(x):
        """ms the load stays over half of its peak, around the peak"""
        i = x.argmax(0)
        res = []
        for j in range(x.shape[1]):
            high = x[:, j] > x[i[j], j] / 2
            a = b = i[j]
            while a > 0 and high[a - 1]:
                a -= 1
            while b < len(x) - 1 and high[b + 1]:
                b += 1
            res.append((b - a + 1) * dt * 1000)
        return np.array(res)

    out["joint_peak"] = np.c_[f.max(0), m.max(0), np.abs(child).max(0)]
    out["joint_ms"] = np.c_[peak_time(f), peak_time(m)]
    out["touch_peak"], out["touch_ms"] = size.max(0), peak_time(size)
    out["total_peak"] = np.array([touch[..., 2].sum(1).max()])
    return out


# ------------------------------------------------------------------ the cases
def walk(r: Recorder, command, seconds=6.0, look=0, shove=None):
    """Stand or walk with one command. The head looks around if asked, at up to 1 rad/s."""
    r.robot.reset()
    r.clear()
    rng = np.random.default_rng(look)
    goal = np.zeros(4)
    low, high = np.array([LIMITS[j] for j in sim.HEAD]).T * 0.5
    for i in range(int((1 + seconds) / TICK)):
        if i == int(0.6 / TICK):
            r.robot.drive(*command)
        if look and i % 40 == 0:
            goal = rng.uniform(low, high)
        r.robot.head_pose += np.clip(goal - r.robot.head_pose, -0.02, 0.02)
        if shove and i == int(2.5 / TICK):
            r.robot.shove(*shove)
        r.tick(record=i * TICK > 1.0)
    return r.history()


def fall(r: Recorder, command, wait, shove, limp=False, seconds=9.0):
    """Knock it over, let it get up, and stop shortly after, or after so many seconds."""
    r.robot.reset()
    r.clear()
    for i in range(int(wait / TICK)):
        if i == 10:
            r.robot.drive(*command)
        r.tick(record=False)
    if limp:  # the power goes: no torque, only the friction and rotors of the servos
        r.robot.limp = True
        r.robot.live[:] = 0
        r.robot.push()
    r.robot.shove(*shove)
    after = 0
    for i in range(int((1.5 if limp else seconds) / TICK)):
        r.tick()
        after = after + 1 if i * TICK > 0.8 and not r.robot.down else 0
        if after > 25:
            break
    return r.history()


def drop(r: Recorder, height, tilt, seconds=1.2):
    """Let go of it above the floor, in its stance, tilted by a roll and pitch angle."""
    w = r.robot
    w.reset()
    r.clear()
    roll, pitch = tilt
    q = np.zeros(4)
    mujoco.mju_euler2Quat(q, [roll, pitch, 0], "xyz")
    r.d.qpos[3:7] = q
    r.d.qpos[2] = 1.0
    mujoco.mj_forward(r.m, r.d)
    low = min(lowest(r.m, r.d, g) for g in range(r.m.ngeom) if r.m.geom_bodyid[g])
    r.d.qpos[2] += height - low
    mujoco.mj_forward(r.m, r.d)
    for _ in range(int((np.sqrt(2 * height / GRAVITY) + seconds) / TICK)):
        r.tick()
    return r.history()


def lowest(m, d, g):
    k = m.geom_dataid[g]
    if k < 0 or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
        return d.geom_xpos[g][2] - (m.geom_rbound[g] if m.geom_rbound[g] else 0)
    v = m.mesh_vert[m.mesh_vertadr[k] : m.mesh_vertadr[k] + m.mesh_vertnum[k]]
    return (v @ d.geom_xmat[g].reshape(3, 3)[2]).min() + d.geom_xpos[g][2]


def reduce(h: dict, kind: str) -> dict:
    """Peaks per phase, and for steady cases a sample of every load for percentiles."""
    out = {"seconds": float(h["time"][-1] - h["time"][0])}
    if kind in STEADY and (h["phase"] != "walking").any():
        kind = "fall"  # it was only meant to walk, but fell
    if kind in STEADY:
        out[kind] = worst(h, np.ones(len(h["time"]), bool))
        every = max(1, round(0.008 / np.diff(h["time"][:2])[0]))
        out["series"], out["parent_series"] = h["child"][::every], h["parent"][::every]
        size = np.linalg.norm(h["touch"][..., :3], axis=-1)
        out["touch_series"] = size[::every][:, size.max(0) > 1].astype(np.float32)
    elif kind == "fall":
        up = h["phase"] == "getting up"
        rose = np.cumsum(up) > 0
        out["fall"] = worst(h, ~rose)
        out["getup"] = worst(h, rose)
        out["seconds up"] = float(up.sum() * np.diff(h["time"][:2])[0])
    else:
        out[kind] = worst(h, np.ones(len(h["time"]), bool))
    return out


_recorder = {}


def run(job):
    setup, kind, args = job
    key = json.dumps(asdict(setup))
    limp = kind == "fall" and args.get("limp")
    if key not in _recorder:
        _recorder.clear()
        _recorder[key] = Recorder(setup)
    r = _recorder[key]
    try:
        h = (walk if kind in STEADY else globals()[kind])(r, **args)
        out = reduce(h, kind)
        out["ok"] = bool(np.isfinite(h["child"]).all())
        out["stayed up"] = not r.robot.down
    except Exception as error:  # one bad run must not lose the rest
        out = {"ok": False, "error": repr(error)}
    out.update(kind=kind, args=args, setup=setup.name, limp=bool(limp))
    return out


def jobs(setup: Setup, falls=1500, shoves=200, drops=100, seed=0) -> list:
    rng = np.random.default_rng(seed)
    any_command = lambda: tuple(rng.uniform([-0.3, -0.15, -1.2], [0.5, 0.15, 1.2]))
    todo = [("stand", dict(command=(0, 0, 0)))]
    todo += [("look", dict(command=(0, 0, 0), look=k)) for k in range(1, 13)]
    for fwd in (-0.3, -0.15, 0.0, 0.15, 0.35, 0.5):
        for side in (-0.15, 0.0, 0.15):
            for turn in (-1.2, 0.0, 1.2):
                if fwd or side or turn:
                    todo.append(("walk", dict(command=(fwd, side, turn), look=len(todo) % 3)))
    for i in range(shoves):
        a, speed = rng.uniform(0, 2 * np.pi), rng.uniform(0.2, 0.6)
        command = (0, 0, 0) if i % 3 == 0 else any_command()
        todo.append(("shove", dict(command=command, seconds=4.0, shove=(speed * np.cos(a), speed * np.sin(a)))))
    for i in range(falls):
        a, speed = rng.uniform(0, 2 * np.pi), rng.uniform(0.8, 1.6)
        command = (0, 0, 0) if i % 3 == 0 else any_command()
        todo.append(("fall", dict(command=command, wait=float(rng.uniform(1, 2.5)), shove=(speed * np.cos(a), speed * np.sin(a)), limp=i % 10 == 9)))
    for height in (0.1, 0.2):
        for i in range(drops):
            tilt = (0.0, 0.0) if i == 0 else tuple(rng.uniform(-0.2, 0.2, 2))
            todo.append(("drop", dict(height=height, tilt=tilt)))
    return [(setup, *job) for job in todo]


def stall(r: Recorder, poses=60) -> list[dict]:
    """A servo pushing with all it has on a full battery while something holds the robot's body and
    blocks the foot or the head, or the joint sits against its stop. No motion, so plain statics."""
    m, d = r.m, r.d
    rng = np.random.default_rng(1)
    ids = np.array([m.joint(j).id for j in JOINTS])
    low, high = r.robot.low, r.robot.high
    tips = {  # where it can get stuck: mm in robot coordinates, on this section
        "left": ("foot_assembly", [(-72, 90, -196), (-20, 90, -196), (36, 90, -196)]),
        "right": ("foot_assembly_2", [(-72, -90, -196), (-20, -90, -196), (36, -90, -196)]),
        "head": ("head_assembly", [(115, 0, 205), (30, 95, 205), (30, -95, 205), (-100, 0, 205), (30, 0, 240)]),
    }
    out = []
    for k in range(poses):
        q = r.robot.stand.copy() if k == 0 else rng.uniform(low, high)
        d.qpos[:] = 0
        d.qpos[3] = 1
        d.qpos[r.robot.qpos] = q
        mujoco.mj_forward(m, d)
        R = d.xmat.reshape(-1, 3, 3)
        for limb, (section, places) in tips.items():
            tip = m.body(section).id
            chain = [i for i, j in enumerate(JOINTS) if (j in sim.HEAD if limb == "head" else j.startswith(limb))]
            for place in places:
                at = R[tip] @ r.R0[tip].T @ (np.array(place) - r.p0[tip]) / 1000 + d.xpos[tip]
                arm = {i: np.cross(d.xaxis[ids[i]], at - d.xanchor[ids[i]]) for i in chain}
                for i in chain:
                    lever = np.linalg.norm(arm[i])
                    if lever < 0.02:
                        continue
                    f = arm[i] / lever**2 * STALL_12V6  # the push that takes the whole torque of joint i
                    f = f * min(1, *(STALL_12V6 / max(abs(arm[j] @ f), 1e-9) for j in chain))
                    for sign in (1, -1):
                        child, parent = np.zeros((14, 6)), np.zeros((14, 6))
                        for j in chain:
                            moment = np.cross(at - d.xanchor[ids[j]], sign * f) * 1000
                            c, p = r.joint_body[j], r.joint_parent[j]
                            for side, b, s in ((child, c, -1), (parent, p, 1)):
                                turn = r.R0[b] @ R[b].T
                                side[j] = s * np.r_[turn @ (sign * f), turn @ moment]
                        out.append(dict(child=child, parent=parent))
    for i in range(14):  # against its own stop: the torque, and a push back 35 mm from the axis
        for sign in (1, -1):
            for a in np.arange(0, 2 * np.pi, np.pi / 4):
                axis = r.axis0[i]
                u = np.cross(axis, [1, 0, 0] if abs(axis[0]) < 0.9 else [0, 1, 0])
                side = np.cos(a) * u + np.sin(a) * np.cross(axis, u)
                w = np.r_[side * STALL_12V6 / 0.035, axis * sign * STALL_12V6 * 1000]
                child, parent = np.zeros((14, 6)), np.zeros((14, 6))
                child[i], parent[i] = w, -w
                out.append(dict(child=child, parent=parent))
    return out


# The runs behind loads.json. Another seed draws other walks, shoves and falls. Take the next one for a new recording: the same falls
# again would hit the same places, and all recordings count together, see LOADS.md. Record again only when walk or get-up
# change, or weights by more than MAY_CHANGE and compare() says so: every new draw finds a new hardest fall
MANY = dict(falls=400, shoves=200, drops=50, seed=1)


FROM_SHAPES = "mesh_", "bvh_", "geom_", "oct_"  # numbers of the model that come from the parts' shapes
FROM_WEIGHTS = "body_mass", "body_subtreemass", "body_inertia", "body_ipos", "body_iquat", "body_invweight0", "dof_M0", "dof_invweight0", "dof_length", "actuator_acc0", "light_poscom0"


def fingerprint() -> tuple[str, dict]:
    """What the loads depend on. First a mark that changes with everything but the parts' shapes and weights: the joints,
    servos, walk, get-up, sole, how the head gives, and this simulation. It is the same on every computer. Then the body: every
    section's mass and middle, and how far every part reaches. See close() for how much those may change."""
    m = make(PHYSICAL).model
    found = hashlib.sha256(repr((PHYSICAL, MANY)).encode())
    for name in sorted(dir(m)):
        value = getattr(m, name)
        if isinstance(value, np.ndarray) and name != "paths" and not name.startswith(("_", *FROM_SHAPES)) and name not in FROM_WEIGHTS:
            value = np.round(value, 9) + 0.0 if value.dtype.kind == "f" else value
            found.update(name.encode() + value.tobytes())
    for path in (sim.WALK, sim.GETUP, head_springs.FILE):
        found.update(path.read_bytes().replace(b"\r\n", b"\n"))
    settings = sim.measured_servo.settings().register  # without the explanations in that file
    found.update(repr([(name, one["value"]) for name, one in settings.items() if "value" in one]).encode())
    # our own programs without their comments, and of this one the part above that does the recording. The one that asks doesn't count
    here, asks = Path(__file__).resolve(), sys.modules["__main__"]
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if m is not asks and getattr(m, "__file__", None)}
    ours = sorted(f for f in files if here.parents[1] in f.parents and ".venv" not in f.parts and f != here)
    for text in [f.read_text(encoding="utf-8") for f in ours] + [here.read_text(encoding="utf-8").split("\nMANY = ")[0]]:
        words = tokenize.generate_tokens(io.StringIO(text).readline)
        found.update(" ".join(" ".join(w.string for w in words if w.type != tokenize.COMMENT).split()).encode())

    sections = {}
    root = np.array([b if m.body_jntnum[b] else 0 for b in range(m.nbody)])
    for b in range(1, m.nbody):
        root[b] = root[b] or root[m.body_parentid[b]]
    d = mujoco.MjData(m)
    mujoco.mj_kinematics(m, d)
    mujoco.mj_comPos(m, d)
    place = lambda b, x: 1000 * (x - d.xpos[b]) @ d.xmat[b].reshape(3, 3)  # mm in the section
    for r in sorted(set(root[1:])):
        mine = np.flatnonzero(root == r)
        mass = m.body_mass[mine]
        middle = place(r, mass @ d.xipos[mine] / max(mass.sum(), 1e-9))
        sections[m.body(r).name] = [round(float(x), 1) for x in (1000 * mass.sum(), *middle)]
    parts = {}
    for g in range(m.ngeom):
        b, mesh = m.geom_bodyid[g], m.geom_dataid[g]
        if mesh < 0 or not b:
            continue
        v = m.mesh_vert[m.mesh_vertadr[mesh] :][: m.mesh_vertnum[mesh]] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]
        v = place(root[b], v)
        parts.setdefault(m.body(b).name, []).append([round(float(x), 1) for x in (*v.min(0), *v.max(0))])
    return found.hexdigest()[:12], dict(sections=sections, parts=parts)


# How many g may come or go in every piece of him before the loads need another look. 100 g on a foot matter far more than in the trunk
MAY_CHANGE = {
    100: [("base",)],
    50: [("neck_pitch_assembly", "head_pitch_to_yaw", "neck_yaw_assembly", "head_assembly", "left_antenna_holder", "right_antenna_holder")],
    40: [("hip_roll_assembly", "left_roll_to_pitch_assembly", "knee_and_ankle_assembly"), ("hip_roll_assembly_2", "right_roll_to_pitch_assembly", "knee_and_ankle_assembly_3")],
    20: [("knee_and_ankle_assembly_2", "foot_assembly"), ("knee_and_ankle_assembly_4", "foot_assembly_2")],
}


def close(one: dict, two: dict) -> bool:
    """Are these two bodies so alike that the loads of one hold for the other? No part reaches 3 mm farther, no middle of mass has moved
    3 mm, and trunk, neck with head, thighs with hips and feet with shins weigh the same, within MAY_CHANGE."""
    if not one or any({k: np.shape(v) for k, v in one[x].items()} != {k: np.shape(v) for k, v in two[x].items()} for x in ("sections", "parts")):
        return False
    grams = {name: abs(one["sections"][name][0] - two["sections"][name][0]) for name in one["sections"]}
    pieces = [(most, names) for most, some in MAY_CHANGE.items() for names in some]
    assert sorted(grams) == sorted(name for _, names in pieces for name in names), "he has other sections now: see MAY_CHANGE"
    off = lambda x: np.concatenate([np.ravel(np.subtract(one[x][k], two[x][k])) for k in one[x]])
    light = all(sum(grams[name] for name in names) <= most for most, names in pieces)
    return light and abs(np.reshape(off("sections"), (-1, 4))[:, 1:]).max() < 3 and abs(off("parts")).max() < 3


def folder_of(robot: str, body: dict) -> Path:
    """Where the runs of this robot are, or of one so alike that they hold for it."""
    n = 0
    while True:
        out = RUNS / (robot + f"-{n}" * (n > 0))
        kept = out / "body.json"
        if not kept.exists():
            out.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps(body), encoding="utf-8")
        if close(json.loads(kept.read_text(encoding="utf-8")), body):
            return out
        n += 1


def numbers(folder: Path) -> set[int]:
    """Which runs are saved in a folder. Every file holds their numbers first, then the runs."""
    found = set()
    for piece in folder.glob("*.pkl"):
        with open(piece, "rb") as file:
            found |= set(pickle.load(file))
    return found


def numbered(job) -> tuple[int, dict]:
    return job[0], run(job[1])


def simulate(setup: Setup, folder: Path, workers: int, minutes: float | None = None, some=None, **how) -> bool:
    """Every run with these settings, saved about once a minute. It leaves out what is saved already. True if all are done.
    some: only these, as numbers in the list of jobs."""
    folder.mkdir(parents=True, exist_ok=True)
    todo = [job for job in enumerate(jobs(setup, **how)) if some is None or job[0] in some]
    have = numbers(folder)
    left = [job for job in todo if job[0] not in have]
    print(f"{setup.name}: {len(todo)} runs, {len(todo) - len(left)} of them saved already", flush=True)
    start = saved = time.time()
    new = []
    with get_context("spawn").Pool(min(workers, max(len(left), 1))) as pool:
        for i, result in enumerate(pool.imap_unordered(numbered, left), 1):
            new.append(result)
            late = minutes and time.time() - start > 60 * minutes
            if time.time() - saved > 60 or len(new) == 40 or i == len(left) or late:
                piece = folder / f"{new[0][0]:03}.part"  # renamed at the end, so that a stop leaves no half file
                piece.write_bytes(pickle.dumps([number for number, _ in new]) + pickle.dumps([x for _, x in new]))
                piece.replace(piece.with_suffix(".pkl"))
                new, saved = [], time.time()
                print(f"{setup.name}: {len(todo) - len(left) + i} of {len(todo)}, {saved - start:.0f} s", flush=True)
            if late and i < len(left):
                return False
    return True


def saved(setup: Setup, folder: Path) -> tuple[dict, list]:
    """What simulate() left in a folder, in the order of the jobs, and what its numbers stand for."""
    runs = {}
    for piece in folder.glob("*.pkl"):
        with open(piece, "rb") as file:
            runs |= dict(zip(pickle.load(file), pickle.load(file), strict=True))
    runs = [runs[number] for number in sorted(runs)]
    bad = [x for x in runs if not x["ok"]]
    print(f"{setup.name}: {len(runs)} runs, {len(bad)} failed {[x.get('error') for x in bad[:3]]}", flush=True)
    r = Recorder(setup)
    about = dict(
        joints=JOINTS,
        parts=r.part_names,
        bodies=[r.m.body(b).name for b in range(r.m.nbody)],
        anchor=r.anchor0,
        stall=stall(r),
    )
    return about, [x for x in runs if x["ok"]]


# ------------------------------------------------------------------ from raw peaks to loads.json
CASES = {  # case: the runs it comes from
    "steps": ("walk",),
    "walk": ("stand", "look", "walk", "shove"),
    "getup": ("getup",),
    "fall": ("fall",),
    "drop10": ("drop10",),
    "drop20": ("drop20",),
}


def pick(runs: list, case: str) -> list[dict]:
    """What was kept of every run of one case."""
    if case.startswith("drop"):
        return [r["drop"] for r in runs if r["kind"] == "drop" and (r["args"]["height"] < 0.15) == (case == "drop10")]
    return [r[k] for r in runs for k in CASES[case] if r.get(k)]


def summary(about: dict, runs: list) -> dict:
    """Peaks per case: the middle, 99% and worst event, for every joint (both sides together) and shell part."""
    out = {}
    names = list(dict.fromkeys(j.removeprefix("left_").removeprefix("right_") for j in about["joints"]))
    for case in CASES:
        events = pick(runs, case)
        if not events:
            continue
        peak = np.array([e["joint_peak"][:, :2] for e in events])
        ms = np.array([e["joint_ms"] for e in events])
        spread = lambda x: [float(f"{v:.3g}") for v in (np.median(x), np.percentile(x, 99), x.max())]
        row = out[case] = {"events": len(events), "floor": spread(np.array([e["total_peak"][0] for e in events]))}
        for name in names:
            at = [i for i, j in enumerate(about["joints"]) if j.endswith(name)]
            row[name] = {"N": spread(peak[:, at, 0].max(1)), "Nm": spread(peak[:, at, 1].max(1) / 1000), "ms": float(np.median(ms[:, at]).round(1))}
        touch = np.array([e["touch_peak"] for e in events])
        long = np.array([e["touch_ms"] for e in events])
        row["shell"] = {}
        for b, name in enumerate(about["bodies"]):
            hit = touch[:, b] > 5
            if hit.mean() > 0.002 and name not in ("world", "base", "trunk_assembly"):
                row["shell"][name] = {"N": spread(touch[hit, b]), "share": round(float(hit.mean()), 3), "ms": float(np.median(long[hit, b]).round(1))}
    return out


def settings(out: Path, workers: int):
    """The same falls, drops and walks with other guesses about how stiff things are."""

    def stiffer(k):
        return {name: k * x for name, x in SPRINGS.items()}

    tries = [
        replace(PHYSICAL, name="as designed for"),
        replace(PHYSICAL, name="floor contacts 4x softer", spring=stiffer(0.25)),
        replace(PHYSICAL, name="floor contacts 4x stiffer", spring=stiffer(4), dt=1e-4),
        replace(PHYSICAL, name="joints 3x softer", flex=33.0, tilt=100.0),
        replace(PHYSICAL, name="joints 2x stiffer", flex=200.0, tilt=600.0),
        replace(PHYSICAL, name="joints stiff sideways", tilt=None),
        replace(PHYSICAL, name="half the time step", dt=1e-4),
        replace(PHYSICAL, name="grippier floor, 1.0", friction=1.0),
        replace(REPO, name="MuJoCo's own soft contacts, as in sim.py"),
    ]
    path = out / "settings.json"
    done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}  # carry on where it stopped
    for setup in tries:
        if setup.name in done:
            continue
        folder = out / setup.name.replace("'", "").replace(",", "").replace(" ", "-")
        simulate(setup, folder, workers, falls=60, shoves=0, drops=10)
        done[setup.name] = summary(*saved(setup, folder))
        path.write_text(json.dumps(done, indent=1), encoding="utf-8")


MODEL = Path(__file__).parents[1] / "hardware" / "model"
# What hangs on the trunk, group by group: the parts of each, and about where they are fastened, in mm. loads.py treats a group like
# a joint. The force that holds such a part has the floor's hits on it in it, and a hit on the tail can be five times what the battery does
HANGS = {
    "payload": (("battery", "battery_cradle", "battery_bar", "charging jack", "power button", "button_key", "button_housing"), (-92, 0, 30)),
    "tail": (("trunk_tail", "battery_latch"), (-145, 0, 40)),
    "rear_belly": (("pan_rear", "pan_edge"), (-100, 0, 0)),
    "front_belly": (("pan_front",), (10, 0, -25)),
    "top_covers": (("trunk_front", "trunk_mid", "neck_collar"), (-10, 0, 60)),
}
KEEP = 8  # rows kept besides the largest of every number
ONE_BY_ONE = "walk", "getup", "fall"  # what normal use brings, again and again


def hardest(rows: np.ndarray, event: np.ndarray, middle=False, ways=2000) -> list[int]:
    """The rows that are furthest out in some direction. Stress grows with the load, so the worst
    one for any part is among them or close to one. middle: the hardest row of the middle event
    in every direction, not of the worst event."""
    x = rows * np.tile(SCALE, rows.shape[1] // 6)
    aim = np.vstack([np.eye(x.shape[1]), -np.eye(x.shape[1]), directions(400 if middle else ways, x.shape[1])])
    far = x / np.abs(x).max(0).clip(1e-9) @ aim.T
    best = far.argmax(0)
    if middle:
        start = np.flatnonzero(np.diff(event, prepend=-1))
        peak = np.maximum.reduceat(far, start)  # event, direction
        pick = np.argsort(peak, axis=0)[len(peak) // 2]
        best = np.array([np.flatnonzero(event == e)[far[event == e, i].argmax()] for i, e in enumerate(event[start][pick])])
    first = list(dict.fromkeys(best[: 2 * x.shape[1]].tolist()))
    often, count = np.unique(best, return_counts=True)
    return first + [i for i in often[np.argsort(-count)].tolist() if i not in first][:KEEP]


def write(out: Path):
    """Put the hardest moments of every moving section and shell part into loads.json, and those of every single
    fall, get-up and hard walk into _out/single_events.json beside it."""
    before = json.loads((MODEL / "loads.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(MODEL))
    import loads

    about, runs = saved(PHYSICAL, out / "runs")
    joints, anchor = about["joints"], about["anchor"]
    hangs = {group: [about["parts"].index(p) for p in parts] for group, (parts, _) in HANGS.items()}
    three = lambda v: [float(f"{x:.3g}") for x in v]
    still = {side: np.array([s[side] for s in about["stall"]]) for side in ("child", "parent")}
    events = {case: pick(runs, case) for case in CASES} | {"stall": [still]}

    def wrench(event, joint, side):
        """On one side of a joint, about the base point."""
        if joint in HANGS:
            return -event["part"][:, hangs[joint]].sum(1).astype(float) if "part" in event else np.zeros((len(event["child"]), 6))
        w = event[side][:, joints.index(joint)].astype(float)
        return np.c_[w[:, :3], w[:, 3:] + np.cross(anchor[joints.index(joint)], w[:, :3])]

    def short(row, ends):
        return [float(f"{x:.4g}") for x in row / np.tile(loads.SIX, len(ends))]

    robot, body = out.name.split("-")[0], json.loads((out / "body.json").read_text(encoding="utf-8"))
    result = {"robot": robot, "also": [], "body": body, "sections": {}, "shell": {}}
    single = {}
    for name, ends in loads.SECTIONS.items():
        for case, found in events.items():
            rows, event_of = [], []
            for side in ("left_", "right_") if name in loads.LEGS else ("",):
                for event in found:
                    row = [wrench(event, side + j, s) for j, s in ends]
                    # a leg is the other leg's mirror image, so one set does for both
                    rows.append(np.hstack([loads.mirror(w) if side == "right_" else w for w in row]))
                    event_of.append(np.full(len(rows[-1]), len(event_of)))
            rows, event_of = np.concatenate(rows), np.concatenate(event_of)
            # moments about the first joint, not the far-off base point, decide which rows matter
            near = [HANGS[j][1] if j in HANGS else anchor[joints.index(j if j in joints else f"left_{j}")] for j, _ in ends]
            local = np.hstack([np.c_[w[:, :3], w[:, 3:] - np.cross(p, w[:, :3])] for w, p in zip(np.split(rows, len(ends), 1), near)])
            result["sections"].setdefault(name, {})[case] = [short(rows[i], ends) for i in hardest(local, event_of, middle=case == "steps")]
            if case in ONE_BY_ONE:  # and every event by itself, to count how many a part survives
                for i in range(len(found) * (2 if name in loads.LEGS else 1)):  # first the left leg's, then the right one's
                    mine = np.flatnonzero(event_of == i)
                    picked = [mine[k] for k in hardest(local[mine], np.zeros(len(mine), int), ways=200)]
                    side = ("left_", "right_")[i // len(found)] if name in loads.LEGS else ""
                    single.setdefault(side + name, {})[f"{case} {i % len(found)}"] = [short(rows[k], ends) for k in picked]
    for b, part in enumerate(about["bodies"]):
        for case in CASES:
            rows = [e["touch"][e["touch_at"][:, 1] == b] for e in events[case]]
            rows = np.concatenate(rows).astype(float) if rows else np.zeros((0, 6))
            rows = rows[np.argsort(-np.linalg.norm(rows[:, :3], axis=1))]
            kept = []  # the hardest hit in every spot 20 mm wide
            for r in rows[np.linalg.norm(rows[:, :3], axis=1) > 20]:
                if len(kept) < 8 and all(np.linalg.norm(r[3:] - k[3:]) > 20 for k in kept):
                    kept.append(r)
            if kept and part not in ("world", "base", "trunk_assembly"):
                result["shell"].setdefault(part, {})[case] = [three(r) for r in kept]
    result["summary"] = summary(about, runs)
    study = out / "settings.json"
    result["study"] = json.loads(study.read_text(encoding="utf-8")) if study.exists() else before.get("study", {})
    save(result)
    loads.data.cache_clear()
    keep_older(MODEL / "_out", loads.recording())
    text = json.dumps({"recording": loads.recording(), "sections": single}, separators=(",", ":"))
    (MODEL / "_out" / "single_events.json").write_text(text, encoding="utf-8")
    print(f"loads.json is written from {len(runs)} runs")


def keep_older(out: Path, now: str):
    """The falls so far go on counting: they move into _out/earlier, named after their day, and come in as "fall 12 of Dec 31"."""
    (out / "earlier").mkdir(parents=True, exist_ok=True)
    before = out / "single_events.json"
    if before.exists() and json.loads(before.read_text(encoding="utf-8"))["recording"] != now:
        day = time.strftime("%b %d", time.localtime(before.stat().st_mtime))
        names = [day] + [f"{day} no {n}" for n in range(2, 99)]
        before.replace(next(p for p in (out / "earlier" / f"{name}.json" for name in names) if not p.exists()))


def save(result: dict):
    text = json.dumps(result, separators=(",", ":"))
    for key in ("also", "body", "sections", "shell", "summary", "study", *result["sections"]):
        text = text.replace(f'"{key}":', f'\n"{key}":')
    (MODEL / "loads.json").write_text(text + "\n", encoding="utf-8", newline="\n")


def holds(kept: dict, robot: str, body: dict) -> bool:
    """Were these loads recorded with this robot, or with one that compare() found to be loaded alike?"""
    return any(one.get("robot") == robot and close(one.get("body", {}), body) for one in (kept, *kept.get("also", [])))


# What compare() looks at, and from how many times harder on the loads have to be recorded again. Between two halves of one
# recording, falls differ by up to 7%. The hardest get-ups differ by up to 41%, because they hang on a few that go badly.
# What is harder but still alike goes into loads.json, and judge_frame.py names the parts with less reserve than that
ALIKE = {"ordinary steps, middle": ("steps", 0, 1.1), "getting up, middle": ("getup", 0, 1.1), "getting up, 99%": ("getup", 1, 1.4), "falls, 99%": ("fall", 1, 1.1)}


def harder(now: dict, before: dict) -> dict:
    """How many times harder every joint is bent, in each row of ALIKE."""
    joints = [name for name, row in before["fall"].items() if isinstance(row, dict) and "Nm" in row]
    return {joint: [now[case][joint]["Nm"][k] / before[case][joint]["Nm"][k] for case, k, _ in ALIKE.values()] for joint in joints}


def compare(robot: str, body: dict, workers: int, minutes: float | None = None) -> bool | None:
    """The first walks and falls with the robot as it is now, against loads.json. If no joint is bent much harder, loads.json
    counts for this robot too. The runs are the first ones of a full recording, which goes on from there if they aren't alike.
    None if there is more to run."""
    out = folder_of(robot, body)
    kinds = [job[1] for job in jobs(PHYSICAL, **MANY)]
    falls = [n for n, kind in enumerate(kinds) if kind == "fall"]
    some = {n for n, kind in enumerate(kinds) if kind not in ("shove", "fall", "drop")} | set(falls[: len(falls) * 2 // 5])
    if not simulate(PHYSICAL, out / "runs", workers, minutes, some=some, **MANY):
        return None
    kept = json.loads((MODEL / "loads.json").read_text(encoding="utf-8"))
    times = harder(summary(*saved(PHYSICAL, out / "runs")), kept["summary"])
    print("\nBending now / in loads.json: " + "; ".join(f"{name} (up to {limit} is alike)" for name, (*_, limit) in ALIKE.items()))
    for joint, row in times.items():
        print(f"{joint:12}" + "".join(f"{x:7.2f}" for x in row))
    if any(x > limit for row in times.values() for x, (*_, limit) in zip(row, ALIKE.values(), strict=True)):
        print("Harder, so the loads have to be recorded again: uv run measure_loads.py record")
        return False
    most = {name: round(max(column), 2) for name, column in zip(ALIKE, zip(*times.values()))}
    kept["also"] = [*kept.get("also", []), dict(robot=robot, body=body, harder=most)]
    save(kept)
    print("Alike, so loads.json counts for this robot too")
    return True


def main():
    parser = argparse.ArgumentParser(description="What every joint and printed part has to carry")
    parser.add_argument("what", choices=("record", "write", "fresh", "compare", "settings"))
    parser.add_argument("--workers", type=int, default=9, help="how many processors it may use")
    parser.add_argument("--minutes", type=float, help="record and compare: stop after this long, and go on next time")
    args = parser.parse_args()
    robot, body = fingerprint()
    if args.what == "fresh":
        kept = json.loads((MODEL / "loads.json").read_text(encoding="utf-8"))
        same = robot in [one.get("robot") for one in (kept, *kept.get("also", []))]
        why = "its parts or weights changed" if same else "its joints, servos, walk, sole or the simulation changed"
        print("loads.json " + ("still holds" if holds(kept, robot, body) else f"is for another robot: {why}"))
        sys.exit(not holds(kept, robot, body))
    if args.what == "compare":
        sys.exit({True: 0, False: 1, None: 3}[compare(robot, body, args.workers, args.minutes)])
    out = folder_of(robot, body)
    done = simulate(PHYSICAL, out / "runs", args.workers, args.minutes, **MANY) if args.what == "record" else True
    if args.what == "settings":
        settings(out, args.workers)
    if args.what == "write":
        missing = set(range(len(jobs(PHYSICAL, **MANY)))) - numbers(out / "runs")
        assert not missing, f"{len(missing)} runs are missing. First: uv run measure_loads.py record"
        write(out)
    sys.exit(0 if done else 3)  # 3: there is more to record


if __name__ == "__main__":
    main()
