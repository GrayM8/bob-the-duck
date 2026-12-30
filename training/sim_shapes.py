"""The robot's real shapes, taken out of the simulator, for the tools that measure or draw it.

Everything is in mm from the robot's base point, x forward, y to the robot's left, z up, with the
robot standing straight-legged and looking ahead. Links have the names of BODIES in
hardware/body/design/kit.py.
"""

import sys
from dataclasses import dataclass

import mujoco
import numpy as np

from sim import BODY, build_model, our_robot

sys.path.insert(0, str(BODY / "design"))
from kit import BODIES  # noqa: E402

NOT_OURS = {"raspberrypizerow"}  # still in the stock model, but we use another computer

BOX_CORNERS = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
BOX_TRIANGLES = np.array(
    [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1]]
    + [[2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]
)


@dataclass(frozen=True)
class Shape:
    name: str
    link: str  # the moving section it is on, a key of BODIES
    kind: str  # "shell", "frame", "servo", or "electronics", which are only boxes so far
    points: np.ndarray
    triangles: np.ndarray
    color: str


def straight(model: mujoco.MjModel, **angles: float) -> mujoco.MjData:
    """The robot standing straight-legged, except for the joint angles given in rad."""
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    for joint, angle in angles.items():
        data.joint(joint).qpos[0] = angle
    mujoco.mj_kinematics(model, data)
    return data


def robot_shapes(model: mujoco.MjModel | None = None) -> list[Shape]:
    robot = our_robot()
    model = model or build_model(robot)
    data = straight(model)
    links = {model.body_weldid[model.body(body).id]: link for link, body in BODIES.items()}
    electronics = {part["name"] for part in robot["part"]}
    shells = {n for n, part in robot["body"]["part"].items() if part["file"].startswith("shell")}
    shells |= {part["name"] for part in robot["printed"] if part["layer"] == "shell"}

    found = []
    for geom in range(model.ngeom):
        body, mesh = model.geom_bodyid[geom], model.geom_dataid[geom]
        link = links.get(model.body_weldid[body])
        if not link or (mesh >= 0 and model.mesh(mesh).name in NOT_OURS):
            continue
        if mesh >= 0:
            name = model.mesh(mesh).name
            first, count = model.mesh_vertadr[mesh], model.mesh_vertnum[mesh]
            points = model.mesh_vert[first : first + count]
            first, count = model.mesh_faceadr[mesh], model.mesh_facenum[mesh]
            triangles = model.mesh_face[first : first + count].copy()
        else:
            name = model.body(body).name
            points = BOX_CORNERS * model.geom_size[geom]
            triangles = BOX_TRIANGLES
        points = points @ data.geom_xmat[geom].reshape(3, 3).T + data.geom_xpos[geom]
        points = (points - data.body("base").xpos) * 1000
        if name in electronics:
            kind = "electronics"
        elif name in shells:
            kind = "shell"
        else:
            kind = "servo" if name.startswith("servo ") else "frame"
        color = model.material(model.geom_matid[geom]).name
        found.append(Shape(name, link, kind, points, triangles, color))
    return found


class Mover:
    """Tells where every link is: a point p of a shape is at turn @ p + shift, in mm."""

    def __init__(self, model: mujoco.MjModel):
        self.rest = self.places(straight(model))

    def places(self, data: mujoco.MjData) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        return {
            link: (data.body(body).xmat.reshape(3, 3).copy(), data.body(body).xpos * 1000)
            for link, body in BODIES.items()
        }

    def __call__(self, data: mujoco.MjData) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        now = {}
        for link, (turn, at) in self.places(data).items():
            rest_turn, rest_at = self.rest[link]
            turn = turn @ rest_turn.T
            now[link] = turn, at - turn @ rest_at
        return now


# --- Exact gaps between shapes. These need python-fcl.


def solid(points: np.ndarray, triangles: np.ndarray):
    import fcl

    mesh = fcl.BVHModel()
    mesh.beginModel(len(points), len(triangles))
    mesh.addSubModel(np.array(points, dtype=float), np.array(triangles))
    mesh.endModel()
    return mesh


def placed(mesh, turn=np.eye(3), shift=(0.0, 0.0, 0.0)):
    import fcl

    return fcl.CollisionObject(mesh, fcl.Transform(turn, np.array(shift, dtype=float)))


def gap(one, other) -> float:
    """mm between two placed solids, 0 if they touch."""
    import fcl

    return 0.0 if fcl.collide(one, other) else fcl.distance(one, other)
