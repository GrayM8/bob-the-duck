"""same_speed.py: does step 7800 hang at edges more often only because it walks slower? Both walks over the edges of over_edges.py at the same real speed"""
import sys, math
import torch, over_edges as o, walk
from mjlab.envs import ManagerBasedRlEnv
L = "~/open-wigeon-training/logs/rsl_rl/walk-measured/2026-12-30_00-00-00_"
WALKS = {"v3.2": (L + "avga/model_1.pt", 1.0, {0.155: 0.10, 0.25: 0.175, 0.27: 0.207}), "7800": (L + "mv34q/model_7800.pt", 0.83, {0.155: 0.135, 0.25: 0.204, 0.27: 0.263})}
NOW = {}
def somebody(self, ids):  # as in over_edges.py, but always one speed
    chance = torch.rand(len(ids), 4, device=o.DEVICE); self.vel_command_b[ids] = 0.0; self.vel_command_b[ids, 0] = NOW["told"]
    self.vel_command_b[ids, 2] = NOW["turn"] * (0.6 * chance[:, 1] - 0.3) * (chance[:, 2] < 0.5); self.is_standing_env[ids] = self.straight[ids] = False; self.time_left[ids] = 1.5 + 3.5 * chance[:, 3]
@torch.inference_mode()
def drive(env, policy, sills, real):
    robot = env.scene["robot"]; torch.manual_seed(1); seen, _ = env.reset(); D = o.DEVICE; n = o.ROBOTS
    edges = {True: torch.tensor(o.SILLS, device=D), False: torch.tensor([x + s * o.RUG[0] for x in o.RUGS for s in (-1, 1)], device=D)}
    slow, share, hung, crossed, falls = (torch.zeros(n, device=D) for _ in range(5)); share += 1; gone = torch.zeros(2, device=D); before = robot.data.root_link_pos_w[:, 0].clone()
    for tick in range(round(o.SECONDS / env.step_dt)):
        seen, _, fell, late, _ = env.step(policy(seen["actor"])); now, fresh = robot.data.root_link_pos_w[:, 0].clone(), fell | late; falls += fell & (tick * env.step_dt > 1)
        v = robot.data.root_link_lin_vel_b[:, 0]; share = torch.where(fresh, 1.0, share + (v / real - share) * env.step_dt / 0.5); slow = torch.where(share < o.SLOW, slow + env.step_dt, 0.0); hung += (slow >= o.HANGS) & (slow < o.HANGS + env.step_dt)
        near = torch.zeros(n, dtype=torch.bool, device=D)
        for who in (True, False):
            mine = sills == who
            for x in edges[who]: crossed += mine & ~fresh & ((before - x) * (now - x) < 0); near |= mine & ((now - x).abs() < 0.3)
        free = ~near & (tick * env.step_dt > 2); gone += torch.stack([v[free].sum(), free.sum()]); before = now
    return hung, crossed, falls, float(gone[0] / gone[1])
for kind, (stiff, left, plain) in {"planned": (1, 1, 0), "x2": (2, 1, 0), "x4": (4, 1, 0), "worn": (1, .5, 0), "plain": (1, 1, 1)}.items():
    if sys.argv[1] != kind: continue
    walk.STRIPS, walk.NO_RUGS, walk.PLAIN, walk.Walls.OFTEN, walk.Hands.OFTEN = 1.0, 0.0, float(plain), 1e9, 1e9
    walk.SOLE_STIFFNESS, walk.SOLE_DAMPING = (stiff, stiff * 1.001), (1.0, 1.0); walk.WORN, walk.LEFT = float(left < 1), (left, left); walk.Drive._resample_command = somebody
    robot = walk.our_robot(); robot["servo"]["model"] = "measured"; cfg = walk.task(robot); cfg.scene.num_envs, cfg.episode_length_s = o.ROBOTS, o.SECONDS + 1.0; o.as_different_as_there(cfg); cfg.curriculum.pop("shoves", None); NOW.update(told=0.2, turn=1.0)
    env = ManagerBasedRlEnv(cfg, device=o.DEVICE); sills = torch.arange(o.ROBOTS, device=o.DEVICE) < o.ROBOTS // 2; o.lay_out(env, sills)
    for real in (0.155, 0.25, 0.27):
        got = {}
        for name, (path, turn, told) in WALKS.items():
            NOW.update(told=told[real], turn=turn); hung, crossed, falls, goes = drive(env, o.load(path), sills, real); got[name] = hung
            print(f"{kind:8} real {real:.3f}  {name:5} told {told[real]:.3f} goes {goes:.3f}  sills hung {int(hung[sills].sum()):4} of {int(crossed[sills].sum()):5}  rugs hung {int(hung[~sills].sum()):4} of {int(crossed[~sills].sum()):5}  falls {int(falls.sum())}", flush=True)
