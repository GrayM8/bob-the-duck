"""How far does the robot walk on after it was told to stop, and how close do its toes get to an edge before it stands?

    uv run judge_stopping.py             # 24 stops from full speed, and 12 walks at the edge of a table
    uv run judge_stopping.py --speed 0.25 --edges 0

`edges.py` keeps the numbers: it has to slow him down soon enough. README.md quotes both. Run it again for every new walk.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor

import mujoco
import numpy as np

from control import FASTEST, SLOW_DOWN, SPEED_UP
from judge_edges import Edge, OnEdge

from sim import TICK, WALK, Bob, build_model, our_robot


def walks_on(task) -> float:
    """m from where it was told to stop to the farthest it gets, stopping at some moment of a step."""
    walk, speed, moment = task
    robot = our_robot()
    bob = Bob(build_model(robot), walk, robot=robot)
    now = 0.0
    for _ in range(200 + moment):
        now = min(speed, now + SPEED_UP[0] * TICK)
        bob.drive(now)
        bob.tick()
    start, far = bob.position[:2].copy(), 0.0
    for _ in range(round(2 / TICK)):
        now = max(0.0, now - SLOW_DOWN[0] * TICK)
        bob.drive(now)
        bob.tick()
        far = max(far, float(np.linalg.norm(bob.position[:2] - start)))
    return far


def corners(model: mujoco.MjModel, shape: int) -> np.ndarray:
    """The outermost points of a shape in its own frame."""
    if model.geom_type[shape] == mujoco.mjtGeom.mjGEOM_MESH:
        mesh = model.geom_dataid[shape]
        first = model.mesh_vertadr[mesh]
        return model.mesh_vert[first : first + model.mesh_vertnum[mesh]]
    return np.array(np.meshgrid(*[(-1, 1)] * 3)).reshape(3, -1).T * model.geom_size[shape]


def toes(task) -> tuple[float, bool]:
    """m that are left between its toes and the edge of a table at the closest, and whether it went over."""
    how, number, seconds = task
    one = OnEdge(Edge(number, "depth", place="table", how=how, guard=True))
    model, data = one.bob.model, one.bob.data
    table = next(thing for thing in one.home.things if thing.kind == "ground")
    solid = (model.geom_contype > 0) | (model.geom_conaffinity > 0)
    feet = [(g, corners(model, g)) for g in np.flatnonzero(solid) if "foot" in model.body(model.geom_bodyid[g]).name]
    closest = 9.0
    while one.now < seconds and one.off is None:
        one.tick()
        for shape, points in feet if one.now > 4 else ():  # until then it only looks round
            points = points @ data.geom_xmat[shape].reshape(3, 3).T + data.geom_xpos[shape]
            closest = min(closest, float((np.array(table.half[:2]) - np.abs(points[:, :2] - table.at[:2])).min()))
    return closest, one.off is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--speed", type=float, default=float(FASTEST[0]), help="m/s it stops from")
    parser.add_argument("--stops", type=int, default=24)
    parser.add_argument("--edges", type=int, default=6, help="tables to walk at the edge of, each once slowly and once fast")
    parser.add_argument("--seconds", type=float, default=20, help="on each table")
    parser.add_argument("--walk", default=str(WALK), help="another walk's .onnx, for the stops")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()

    with ProcessPoolExecutor(args.jobs) as pool:
        if args.stops:
            far = 100 * np.array(list(pool.map(walks_on, [(args.walk, args.speed, 2 * n) for n in range(args.stops)])))
            print(f"Told to stop at {args.speed:g} m/s, it goes on for {far.min():.0f} to {far.max():.0f} cm, {np.median(far):.0f} in the middle", flush=True)
        for how in ("walk", "fast") if args.edges else ():
            found = list(pool.map(toes, [(how, 5000 + n, args.seconds) for n in range(args.edges)]))
            close = " ".join(f"{100 * far:.1f}" for far, _ in found)
            print(f"Driven at the edge of a table, {how}: its toes stay {close} cm away, and it went over {sum(off for _, off in found)} times", flush=True)


if __name__ == "__main__":
    main()
