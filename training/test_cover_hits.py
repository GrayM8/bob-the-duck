"""Does a cover hit the floor as hard as one spring of the planned stiffness, however many of its points touch?

Until 31 December 2026 each point that touched was a spring of its own. The tail lands on its edge with four, so it was four times
as stiff as planned, and the front deck and the hip carrier looked too weak. Here every cover falls onto the floor flat, on its longest
edge and on a corner. With a mass m and a speed v one spring k gives a peak of sqrt(k m) v and a travel of sqrt(m / k) v. A soft edge
gets stiffer the more it is squeezed: it stops where the area below its curve is as large as the energy m v² / 2.
"""

from functools import cache

import mujoco
import numpy as np
import pytest

import measure_loads as L

LEGS = "left_hip_cap", "left_thigh_shell", "left_knee_cap", "left_shin_guard", "left_foot_shell", "left_toe_cap"
MASS, SPEED = 2.0, 0.5  # kg and m/s
SETUP = L.replace(L.PHYSICAL, bounce_loss=0.0, friction=0.0, dt=2e-5)  # no damping, because the formula knows none


@cache
def robot():
    return L.make(L.PHYSICAL).model


@cache
def hull(cover: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A cover's corners, the triangles of its outside as MuJoCo pushes it against the floor, and which way each of them faces."""
    m = robot()
    geom = next(g for g in range(m.ngeom) if m.body(m.geom_bodyid[g]).name == cover)
    mesh = m.geom_dataid[geom]
    points = m.mesh_vert[m.mesh_vertadr[mesh] :][: m.mesh_vertnum[mesh]].astype(float)
    graph = m.mesh_graph[m.mesh_graphadr[mesh] :]
    many, sides = graph[:2]  # then two numbers for each corner, and one for each corner's edges
    sides = graph[2 + 3 * many + 3 * sides :][: 3 * sides].reshape(-1, 3)
    a, b, c = points[sides].transpose(1, 0, 2)
    faces = np.cross(b - a, c - a)
    faces *= np.sign(np.einsum("ij,ij->i", faces, a - points[np.unique(sides)].mean(0)))[:, None]
    return points, sides, faces


def down(cover: str, how: str) -> np.ndarray:
    """Which way of the cover points to the floor when it lands like this."""
    points, sides, faces = hull(cover)
    size = np.linalg.norm(faces, axis=1)
    unit = faces / np.maximum(size, 1e-15)[:, None]
    if how == "flat":  # triangles that face the same way are one side
        return unit[np.argmax([size[unit @ way > 0.9995].sum() for way in unit])]
    if how == "edge":
        beside = {}
        for i, corners in enumerate(sides):
            for a, b in ((0, 1), (1, 2), (2, 0)):
                beside.setdefault(frozenset((corners[a], corners[b])), []).append(i)
        sharp = [(np.linalg.norm(np.subtract(*points[list(edge)])), i, j) for edge, (i, j) in beside.items() if unit[i] @ unit[j] < 0.95]
        _, i, j = max(sharp)
        return unit[i] + unit[j]
    middle = points[np.unique(sides)].mean(0)
    return points[max(np.unique(sides), key=lambda p: np.linalg.norm(points[p] - middle))] - middle


def drop(cover: str, how: str) -> tuple[float, float, int]:
    """The cover slides straight down onto the floor: its peak force in N, how far it gives in m, and the most points that touched."""
    way = down(cover, how)
    turn = np.zeros(4)
    mujoco.mju_quatZ2Vec(turn, -way / np.linalg.norm(way))
    turn[1:] *= -1  # the other way round: this one turns `way` down
    spec = mujoco.MjSpec()
    spec.option.gravity, spec.option.timestep = (0, 0, 0), SETUP.dt
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=(1, 1, 0.1), margin=-1.0, gap=1.001)
    spec.add_mesh(name=cover, uservert=hull(cover)[0].ravel())
    spec.worldbody.add_body(name="before")  # the robot is the second body in its model as well
    body = spec.worldbody.add_body(name=cover, pos=(0, 0, 1), quat=turn, mass=MASS, inertia=(0.01, 0.01, 0.01), ipos=(0, 0, 0), explicitinertial=True)
    body.add_joint(type=mujoco.mjtJoint.mjJNT_SLIDE, axis=mujoco_down(turn))
    body.add_geom(type=mujoco.mjtGeom.mjGEOM_MESH, meshname=cover, mass=0)
    m = spec.compile()
    d = mujoco.MjData(m)

    r = object.__new__(L.Recorder)  # only what the floor's push needs
    r.m, r.d, r.setup, r.robot = m, d, SETUP, type("Floor", (), {"floor": m.geom("floor").id})
    r.kn, r.shell = np.array([0.0, stiff(cover)]), np.array(["", ""])
    r.soft, r.behind = {1: L.soft_edge(L.SOFT[cover])} if cover in L.SOFT else {}, []

    mujoco.mj_forward(m, d)
    g = 1 - r.robot.floor
    corners = m.mesh_vert.astype(float) @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]
    d.qpos[0] = corners[:, 2].min() - 1e-4  # just above the floor
    d.qvel[0] = SPEED
    peak, lowest, most = 0.0, 0.0, 0
    for _ in range(int(2.5 * planned(cover)[1] / SPEED / SETUP.dt)):  # a spring turns round after 1.6 times that
        mujoco.mj_step1(m, d)
        d.xfrc_applied[:] = 0
        found = r.on_shapes()
        if found:
            b, f, at, _ = found
            np.add.at(d.xfrc_applied, b, np.c_[f, np.zeros_like(f)])
            peak, lowest, most = max(peak, f[:, 2].sum()), min(lowest, at[:, 2].min()), max(most, len(f))
        mujoco.mj_step2(m, d)
    return peak, -lowest, most


def mujoco_down(turn: np.ndarray) -> np.ndarray:
    """Straight down, as a body sees it that is turned like this."""
    back, out = np.zeros(4), np.zeros(3)
    mujoco.mju_negQuat(back, turn)
    mujoco.mju_rotVecQuat(out, np.array([0.0, 0.0, -1.0]), back)
    return out


def stiff(cover: str) -> float:
    """N/m, as planned: LOADS.md says where these numbers come from."""
    return L.COVERS[cover] * SETUP.covers if cover in L.COVERS else L.SPRINGS["toe" if "toe" in cover else "shell"]


def planned(cover: str) -> tuple[float, float]:
    if cover in L.SOFT:
        mm, N = L.soft_edge(L.SOFT[cover])
        deep = np.linspace(0, mm[-1], 100_000)
        push = np.interp(deep, mm, N)
        k = np.searchsorted(np.cumsum(push) * deep[1] / 1000, MASS * SPEED**2 / 2)
        return push[k], deep[k] / 1000
    k = stiff(cover)
    return np.sqrt(k * MASS) * SPEED, np.sqrt(MASS / k) * SPEED


@pytest.mark.parametrize("how", ["flat", "edge", "corner"])
@pytest.mark.parametrize("cover", [*L.COVERS, *L.SOFT, *LEGS])
def test_a_cover_hits_like_one_spring(cover, how):
    force, travel = planned(cover)
    peak, deep, _ = drop(cover, how)
    assert peak == pytest.approx(force, rel=0.15) and deep == pytest.approx(travel, rel=0.15)


def test_strip_and_belly_push_only_once():
    """The strip's curve has the belly behind it in it. So where both touch the floor, only the stronger one pushes."""
    r = L.Recorder(L.PHYSICAL)
    edge, cover = (r.m.body(name).id for name in ("pan_edge", "pan_rear"))
    both = 0
    for tilt in (0, -0.5, -0.8, -1.1, -1.4):  # radians backward
        r.d.qpos[3:7] = np.cos(tilt / 2), 0, np.sin(tilt / 2), 0
        r.d.qpos[2] = 0
        mujoco.mj_kinematics(r.m, r.d)
        lowest = min((r.m.mesh_vert[r.m.mesh_vertadr[i] :][: r.m.mesh_vertnum[i]] @ r.d.geom_xmat[g].reshape(3, 3).T + r.d.geom_xpos[g])[:, 2].min() for g in np.flatnonzero(r.m.geom_bodyid == cover) for i in [r.m.geom_dataid[g]])
        r.d.qpos[2] -= lowest + 0.002  # the belly 2 mm in the floor
        mujoco.mj_forward(r.m, r.d)
        body, force, *_ = r.on_shapes()
        touches = [(body == b).any() for b in (edge, cover)]
        pushes = [force[body == b, 2].sum() > 0 for b in (edge, cover)]
        both += all(touches)
        assert sum(pushes) == (1 if any(touches) else 0), tilt
    assert both


def test_only_our_springs_push():
    """MuJoCo finds what touches the floor, and we push. For a while it pushed as well, with up to 200 N."""
    r = L.Recorder(L.PHYSICAL)
    r.d.qpos[2] -= 0.05  # 5 cm into the floor
    mujoco.mj_forward(r.m, r.d)
    touching = r.d.contact.dist < 0
    assert touching.sum() > 5 and (r.d.contact.efc_address[touching & (r.d.contact.geom == r.robot.floor).any(1)] < 0).all()
    assert r.on_shapes()[1][:, 2].sum() > 1000


def test_this_would_have_found_the_mistake(monkeypatch):
    """With a spring at each point, as before, the tail on its edge hits much too hard."""
    monkeypatch.setattr(L.Recorder, "once", lambda self, geom, deep: np.ones(len(geom)))
    peak, _, points = drop("trunk_tail", "edge")
    assert points > 1 and peak > 1.3 * planned("trunk_tail")[0]
