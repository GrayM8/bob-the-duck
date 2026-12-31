"""Starts the training's simulator in the moments before falls that ../../robot/keep_falls.py kept, and gives the servos
the same goals. The two should stay together for some tenths of a second, then chance takes over.

    uv run play_falls.py falls.npz

On December 30, 2026 the body was 10 mm off after 3 ticks: the training's sills weren't where they should be.
"""

import argparse

import numpy as np
import torch
import walk
from mjlab.envs import ManagerBasedRlEnv
from servo_actuator import tensor

STARTS = (0, 10, 20, 30, 40, 50)  # ticks into what was kept
AFTER = (1, 2, 3, 5, 8, 12, 20, 25)
SILLS, SILL = 60.0, (0.03, 4.0, 0.010)  # m, as in judge_blocked.py: where the middle one lies, and half their size


def alike(robots: int, device: str):
    """All robots the same, on the plain floor, and nobody shoves them."""
    walk.STRIPS, walk.NO_RUGS, walk.PLAIN, walk.Walls.OFTEN = 0.0, 0.0, 1.0, 1e9
    walk.GRIP, walk.FLOOR_HARD = (0.6, 0.6), (0.02, 0.02)
    robot = walk.our_robot()
    robot["servo"]["model"] = "measured"
    cfg = walk.task(robot)
    cfg.scene.num_envs, cfg.episode_length_s, cfg.terminations, cfg.curriculum = robots, 1e6, {}, {}
    for name in list(cfg.events):
        if name not in ("place", "pose", "floor_grip", "rug_grip", "strips", "no_rugs", "rugs_there", "rug_sizes", "floor_hardness"):
            cfg.events.pop(name)
    servos = cfg.scene.entities["robot"].articulation.actuators[0]
    servos.delay_min_lag = servos.delay_max_lag = 1
    servos.volts, servos.wires = (11.6, 11.6), (0.2, 0.2)
    servos.stiffness = servos.friction = servos.joint_friction = (1.0, 1.0)
    env = ManagerBasedRlEnv(cfg, device=device)
    env.reset()
    return env


def lay_sills(env, grip):
    floor, device = env.scene["terrain"], env.device
    ids = floor.indexing.geom_ids[[i for i, name in enumerate(floor.geom_names) if name.startswith("rug_")]]
    place = torch.zeros(env.num_envs, len(ids), 3, device=device)
    place[..., 2] = -0.1
    place[:, :9] = torch.tensor([[x, 0.0, 0.0] for x in range(-4, 5)], device=device)
    size = torch.full_like(place, 0.01)
    size[:, :9] = torch.tensor(SILL, device=device)
    tensor(env.sim.model.geom_pos)[:, ids] = tensor(env.sim.data.geom_xpos)[:, ids] = place
    tensor(env.sim.model.geom_friction)[:, ids, 0] = grip.unsqueeze(1)
    walk.resize(env, ids, size)


def lean(qpos):
    """Degrees from upright."""
    return torch.rad2deg(torch.acos((1 - 2 * (qpos[..., 4] ** 2 + qpos[..., 5] ** 2)).clamp(-1, 1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("falls")
    parser.add_argument("--device", default="cuda:0")
    args = parser.parse_args()
    kept = np.load(args.falls)
    falls, ticks = kept["qpos"].shape[:2]
    env = alike(falls * len(STARTS), args.device)
    robot, servos, model, data = env.scene["robot"], env.scene["robot"].actuators[0], env.sim.mj_model, env.sim.data

    which = torch.arange(falls, device=env.device).repeat(len(STARTS))
    start = torch.tensor(STARTS, device=env.device).repeat_interleave(falls)
    there = {
        key: torch.tensor(kept[key], dtype=torch.float32, device=env.device)
        for key in ("qpos", "qvel", "aim", "told", "tells", "grip")
    }
    there["qpos"][..., 0] -= SILLS
    lay_sills(env, there["grip"][which])

    def at(key, tick):
        return there[key][which, (start + tick).clamp(max=ticks - 1)]

    # Both list the joints and servos in an order of their own.
    joints = [model.joint(f"robot/{name}") for name in kept["joints"]]
    order = [list(kept["motors"]).index(name) for name in servos.target_names]
    ids = torch.tensor(robot.find_joints(servos.target_names, preserve_order=True)[0], device=env.device)
    qpos, qvel = tensor(data.qpos), tensor(data.qvel)
    places = [*range(7), *(joint.qposadr[0] for joint in joints)]
    qpos[:, places], qvel[:, [*range(6), *(joint.dofadr[0] for joint in joints)]] = at("qpos", 0), at("qvel", 0)
    env.sim.forward()
    servos.reset()
    servos.aim[:], servos.fresh[:] = at("aim", 0)[:, order], False

    found = []
    for tick in range(max(AFTER) + 1):
        here, real = qpos[:, places], at("qpos", tick)
        found.append((1000 * (here[:, :3] - real[:, :3]).norm(dim=1), lean(here), lean(real)))
        robot.set_joint_position_target(at("tells", tick)[:, order], joint_ids=ids)
        for _ in range(env.cfg.decimation):
            env.scene.write_data_to_sim()
            env.sim.step()
            env.scene.update(dt=env.physics_dt)

    print(f"{falls} falls. For each start: mm the body is off after so many ticks, and how far it leans here / there")
    print(f"{'starts at':>10}", *(f"{tick:>14}" for tick in AFTER))
    for i, begin in enumerate(STARTS):
        mine, row = slice(i * falls, (i + 1) * falls), []
        for tick in AFTER:
            off, here, real = (values[mine].median() for values in found[tick])
            row.append(f"{off:5.1f} {here:3.0f}/{real:2.0f}°" if begin + tick < ticks else "")
        print(f"{begin:>10}", *(f"{text:>14}" for text in row))


if __name__ == "__main__":
    main()
