"""How often does a walk hang or fall at door sills and rugs? Thousands of robots at once, so it takes a minute.

    uv run over_edges.py logs/rsl_rl/walk/<folder>/model_3950.pt ...           # saved states, or .onnx files
    uv run over_edges.py ../walk.onnx --plain                                  # on MuJoCo's floor, not on the soft sole

They walk about as in ../../robot/judge_blocked.py, half of them over 10 mm sills, the others over 8 mm rugs. It's
only for sorting out states during a training: judge_blocked.py has the whole robot and decides.
"""

import argparse

import onnx
import onnxruntime
import torch
import walk
from export import Policy
from mjlab.envs import ManagerBasedRlEnv
from servo_actuator import tensor

ROBOTS, SECONDS = 3072, 10
SILLS, SILL = (-1.5, -0.5, 0.5, 1.5), (0.03, 1.8, 0.010)  # m: where they lie, and half their size
RUGS, RUG = (-1.3, 0.0, 1.3), (0.4, 1.8, 0.008)
SLOW, HANGS = 0.3, 2.0  # below this share of the speed it's told, for so many s
DEVICE = "cuda:0"


def somebody(self, ids):
    """Drives them about."""
    chance = torch.rand(len(ids), 4, device=DEVICE)
    self.vel_command_b[ids] = 0.0
    self.vel_command_b[ids, 0] = torch.tensor([0.1, 0.2, 0.25, 0.25], device=DEVICE)[(4 * chance[:, 0]).long()]
    self.vel_command_b[ids, 2] = (0.6 * chance[:, 1] - 0.3) * (chance[:, 2] < 0.5)
    self.is_standing_env[ids] = self.straight[ids] = False
    self.time_left[ids] = 1.5 + 3.5 * chance[:, 3]


def as_different_as_there(cfg):
    """The training makes its robots far more different from each other, and their sensors far noisier."""
    for name in ("shove", "weights", "head_weight", "balance", "feet", "horn_offsets", "servo_drag", "servo_inertia"):
        cfg.events.pop(name, None)
    cfg.events["place"].params["pose_range"]["z"] = (0.01, 0.01)  # some start on a rug, not in it
    cfg.events["floor_grip"].params["ranges"], cfg.events["rug_grip"].params["ranges"] = (0.45, 0.8), (0.4, 1.0)
    cfg.events["floor_hardness"].params["seconds"] = (0.02, 0.02)
    cfg.observations["actor"].enable_corruption = False
    for term in cfg.observations["actor"].terms.values():
        if term.delay_max_lag:
            term.delay_min_lag = term.delay_max_lag  # always a tick late
    servos = cfg.scene.entities["robot"].articulation.actuators[0]
    servos.delay_min_lag = servos.delay_max_lag = 1
    servos.volts, servos.wires, servos.friction = (10.5, 12.4), (0.2, 0.2), (0.8, 1.3)


def lay_out(env, sills):
    """The same edges for all who get sills, and for all who get rugs."""
    floor = env.scene["terrain"]
    ids = floor.indexing.geom_ids[[i for i, name in enumerate(floor.geom_names) if name.startswith("rug_")]]
    place = torch.zeros(ROBOTS, len(ids), 3, device=DEVICE)
    place[..., 2] = -0.1  # what isn't needed lies under the floor
    size = torch.full_like(place, 0.01)
    for who, places, half in ((sills, SILLS, SILL), (~sills, RUGS, RUG)):
        for i, x in enumerate(places):
            place[who, i], size[who, i] = torch.tensor([x, 0, 0], device=DEVICE), torch.tensor(half, device=DEVICE)
    tensor(env.sim.model.geom_pos)[:, ids] = tensor(env.sim.data.geom_xpos)[:, ids] = place
    walk.resize(env, ids, size)


def load(path: str):
    if not path.endswith(".onnx"):
        return Policy(torch.load(path, map_location=DEVICE, weights_only=False)["actor_state_dict"]).to(DEVICE)
    file = onnx.load(path)  # made for one robot
    for end in (file.graph.input[0], file.graph.output[0]):
        end.type.tensor_type.shape.dim[0].dim_param = "robots"
    del file.graph.value_info[:]
    session = onnxruntime.InferenceSession(file.SerializeToString(), providers=["CPUExecutionProvider"])
    name = session.get_inputs()[0].name
    return lambda seen: torch.tensor(session.run(None, {name: seen.cpu().numpy()})[0], device=DEVICE)


@torch.inference_mode()
def drive(env, policy, sills) -> dict:
    robot, told = env.scene["robot"], env.command_manager.get_term("twist")
    torch.manual_seed(1)
    seen, _ = env.reset()
    edges = {"sills": SILLS, "rugs": [x + side * RUG[0] for x in RUGS for side in (-1, 1)]}
    slow, share = torch.zeros(ROBOTS, device=DEVICE), torch.ones(ROBOTS, device=DEVICE)
    hung, crossed, falls = (torch.zeros(ROBOTS, device=DEVICE) for _ in range(3))
    before = robot.data.root_link_pos_w[:, 0].clone()
    for tick in range(round(SECONDS / env.step_dt)):
        seen, _, fell, late, _ = env.step(policy(seen["actor"]))
        now, fresh = robot.data.root_link_pos_w[:, 0].clone(), fell | late
        falls += fell & (tick * env.step_dt > 1)  # some already fall when they are set down on a rug
        speed = robot.data.root_link_lin_vel_b[:, 0] / told.vel_command_b[:, 0]
        share = torch.where(fresh, 1.0, share + (speed - share) * env.step_dt / 0.5)
        slow = torch.where(share < SLOW, slow + env.step_dt, 0.0)
        hung += (slow >= HANGS) & (slow < HANGS + env.step_dt)
        for who, places in ((sills, edges["sills"]), (~sills, edges["rugs"])):
            for x in places:
                crossed += who & ~fresh & ((before - x) * (now - x) < 0)
        before = now
    return {
        what: {"crossed": int(crossed[who].sum()), "hung": int(hung[who].sum()), "falls": int(falls[who].sum())}
        for what, who in (("sills", sills), ("rugs", ~sills))
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walks", nargs="+")
    parser.add_argument("--plain", action="store_true", help="on MuJoCo's own floor instead of the soft sole")
    parser.add_argument("--stiff", type=float, default=1.0, help="a sole so many times as stiff as calculated")
    parser.add_argument("--left", type=float, default=1.0, help="a worn sole, with this share of its height left")
    args = parser.parse_args()

    walk.STRIPS, walk.NO_RUGS, walk.PLAIN, walk.Walls.OFTEN = 1.0, 0.0, float(args.plain), 1e9
    walk.Hands.OFTEN = 1e9
    walk.SOLE_STIFFNESS, walk.SOLE_DAMPING = (args.stiff, args.stiff * 1.001), (1.0, 1.0)
    walk.WORN, walk.LEFT = float(args.left < 1), (args.left, args.left)
    walk.Drive._resample_command = somebody
    robot = walk.our_robot()
    robot["servo"]["model"] = "measured"
    cfg = walk.task(robot)
    cfg.scene.num_envs, cfg.episode_length_s = ROBOTS, SECONDS + 1.0
    as_different_as_there(cfg)
    cfg.curriculum.pop("shoves", None)
    env = ManagerBasedRlEnv(cfg, device=DEVICE)
    sills = torch.arange(ROBOTS, device=DEVICE) < ROBOTS // 2
    lay_out(env, sills)
    for path in args.walks:
        found = drive(env, load(path), sills)
        print(path, *(
            f"{what}: {n['falls']} falls, hung {n['hung']} times at {n['crossed']}" for what, n in found.items()
        ), sep="  |  ", flush=True)


if __name__ == "__main__":
    main()
