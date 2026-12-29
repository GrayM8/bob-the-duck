# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#     "mujoco==4.2.0", "numpy==2.6.0", "onnxruntime==1.32.0", "python-fcl==0.7.0.11", "scipy==1.18.1",
# ]
# ///
"""How much room the robot's moving parts have, measured on their real shapes.

    uv run clearance.py drive               # legs to body and leg to leg, in random driving
    uv run clearance.py drive --runs 100    # the same for longer
    uv run clearance.py limits              # what each joint hits first, and at what angle

The boxes for the electronics count too. The antennas and the loose wiring don't: they bend.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from itertools import product

import numpy as np
from scipy.spatial import ConvexHull

import sim
from sim_shapes import BODIES, Mover, gap, placed, robot_shapes, solid, straight

SIDES = ("left", "right")
LEG_TO_BODY = [(f"{side}_{part}", "trunk") for side in SIDES for part in ("thigh", "shin")]
LEG_TO_LEG = [(f"left_{a}", f"right_{b}") for a, b in product(("thigh", "shin", "foot"), repeat=2)]
NARROW = 3  # mm, the least that design.py allows between the legs and the body
STEP = 0.03  # rad, how finely a joint is turned to find the first touch


@cache  # once for each process
def robot() -> tuple[sim.Bob, Mover]:
    ours = sim.Bob()
    return ours, Mover(ours.model)


# --- Random driving


@cache
def link_solids() -> dict:
    """For each link: everything on it as one solid, a simple hull around it, and part names."""
    links = {}
    for link in {link for pair in LEG_TO_BODY + LEG_TO_LEG for link in pair}:
        parts = [shape for shape in robot_shapes(robot()[0].model) if shape.link == link]
        starts = np.cumsum([0] + [len(part.points) for part in parts])
        points = np.vstack([part.points for part in parts])
        triangles = [part.triangles + start for part, start in zip(parts, starts, strict=False)]
        names = np.repeat([part.name for part in parts], [len(t) for t in triangles])
        hull = solid(points, ConvexHull(points).simplices)
        links[link] = solid(points, np.vstack(triangles)), hull, names
    return links


def nearest(pairs: list, places: dict, best: tuple) -> tuple:
    """The closest two parts among these links, if they are closer than the best so far."""
    import fcl

    links = link_solids()
    for a, b in pairs:
        if gap(placed(links[a][1], *places[a]), placed(links[b][1], *places[b])) >= best[0]:
            continue
        found = fcl.DistanceResult()
        one, other = placed(links[a][0], *places[a]), placed(links[b][0], *places[b])
        apart = max(fcl.distance(one, other, fcl.DistanceRequest(), found), 0.0)
        if apart < best[0]:
            best = apart, links[a][2][found.b1], links[b][2][found.b2]
    return best


def drive(seed: int) -> dict:
    """8 s of random commands and head moves, with a shove in every other run."""
    rng = np.random.default_rng(seed)
    bob, mover = robot()
    bob.reset()
    shove_at = rng.integers(120, 360) if seed % 2 else -1
    best = {"legs to body": (np.inf, "", ""), "leg to leg": (np.inf, "", "")}
    change, head = 0, np.zeros(4)
    for i in range(420):
        if i == change:
            change += rng.integers(35, 90)
            command = rng.uniform(-1, 1, 3) * bob.TOP_SPEED * (rng.random(3) < 0.75)
            if rng.random() < 0.8:
                command[0] = abs(command[0])
            else:
                command[0] = -0.2 * rng.random()
            bob.drive(*command)
            head = rng.uniform(bob.low, bob.high)[bob.head] * 0.6
        if i == shove_at:
            direction = rng.uniform(0, 2 * np.pi)
            bob.shove(0.4 * np.cos(direction), 0.4 * np.sin(direction))
        bob.head_pose = bob.head_pose + (head - bob.head_pose) * 0.07
        bob.tick()
        if bob.fallen:
            return {"fell": True, **best}
        if i > 20 and i % 3 == 0:
            places = mover(bob.data)
            best["legs to body"] = nearest(LEG_TO_BODY, places, best["legs to body"])
            best["leg to leg"] = nearest(LEG_TO_LEG, places, best["leg to leg"])
    return {"fell": False, **best}


def judge_drive(runs: int, seed: int, workers: int):
    with ProcessPoolExecutor(workers) as pool:
        results = list(pool.map(drive, range(seed, seed + runs)))
    print(f"{runs} runs of 8 s, {sum(r['fell'] for r in results)} falls")
    for what in ("legs to body", "leg to leg"):
        closest = sorted(r[what] for r in results)
        print(f"\n{what}, the closest in each run: half of them stay {closest[runs // 2][0]:.1f} mm apart,", end=" ")
        print(f"{sum(apart < NARROW for apart, *_ in closest)} come within {NARROW} mm")
        for apart, one, other in closest[:5]:
            print(f"  {apart:5.1f} mm  {one} to {other}")


# --- Joint limits


@cache
def solids() -> list:
    bends = ("antenna", "wiring")
    shapes = [
        shape
        for shape in robot_shapes(robot()[0].model)
        if not any(word in f"{shape.link} {shape.name}" for word in bends)
    ]
    return [(shape.name, shape.link, solid(shape.points, shape.triangles)) for shape in shapes]


def touching(angles: dict[str, float]) -> set[tuple[str, str]]:
    """Every two parts on different links that touch in this pose."""
    import fcl

    places = robot()[1](straight(robot()[0].model, **angles))
    groups, names = {}, {}
    for name, link, mesh in solids():
        names[id(mesh)] = f"{link} {name}"
        groups.setdefault(link, []).append(placed(mesh, *places[link]))
    managers = {}
    for link, objects in groups.items():
        managers[link] = fcl.DynamicAABBTreeCollisionManager()
        managers[link].registerObjects(objects)
        managers[link].setup()
    found = set()
    for a, b in ((a, b) for a in managers for b in managers if a < b):
        ask = fcl.CollisionRequest(num_max_contacts=300, enable_contact=True)
        hits = fcl.CollisionData(request=ask)
        managers[a].collide(managers[b], hits, fcl.defaultCollisionCallback)
        for contact in hits.result.contacts:
            found.add(tuple(sorted((names[id(contact.o1)], names[id(contact.o2)]))))
    return found


def first_touch(task) -> str:
    """Turn one joint from the walk's stance to its limit and on, until something new touches."""
    joint, end, stop = task
    start = sim.STAND.get(joint, 0.0)
    always = touching(sim.STAND) | touching({})
    away = np.sign(end - start)
    for angle in [*np.arange(start, end, away * STEP), end, *np.arange(end, stop, away * STEP)]:
        new = touching({**sim.STAND, joint: angle}) - always
        if new:
            early = abs(angle - start) < abs(end - start) - 1e-6
            note = "TOO EARLY, " if early else ""
            return f"{note}{angle:+.2f}: {' and '.join(sorted(new)[0])}"
    return f"none up to {stop:+.2f}, the stock robot's limit"


def judge_limits(workers: int):
    stock = sim.build_model()
    tasks = []
    for joint in sim.JOINTS:
        for end, stop in zip(sim.LIMITS[joint], stock.joint(joint).range, strict=True):
            tasks.append((joint, end, stop))
    print("Each joint turned on its own, the rest in the walk's stance. Angles in rad.")
    with ProcessPoolExecutor(workers) as pool:
        for (joint, end, _), found in zip(tasks, pool.map(first_touch, tasks), strict=True):
            print(f"{joint:16} limit {end:+.2f}, first touch {found}", flush=True)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("what", choices=["drive", "limits"])
    parser.add_argument("--runs", type=int, default=40)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()
    if args.what == "drive":
        judge_drive(args.runs, args.seed, args.jobs)
    else:
        judge_limits(args.jobs)


if __name__ == "__main__":
    main()
