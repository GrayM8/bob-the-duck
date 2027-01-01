"""trial.py <setting> <scratch|run folder> [mjlab options]: train with one of the settings below. Older settings are in HANDOFF.md."""
import os, sys
from pathlib import Path
sys.path.insert(0, os.environ.get("SRC", "~/open-wigeon-training/src-sole") + "/training/learn")
import json, walk, recipe
from mjlab.envs import mdp
from mjlab.managers.curriculum_manager import CurriculumTermCfg

def gait(period, stance, change=None):  # s for a step cycle, share on the ground
    return dict(period=period, stance=stance, change=change)
SETTINGS = {  # all on the measured servo, with rugs, a leveled head and soft steps
    "m50": gait(0.50, 0.55),
    "m54": gait(0.54, 0.55),
    "m58": gait(0.58, 0.56),
}
if __name__ == "__main__":
    name, start, *rest = sys.argv[1:]
    from mjlab.scripts import train
    from mjlab.tasks.registry import register_mjlab_task
    os.environ["WANDB_MODE"] = "disabled"
    g = SETTINGS[name]; walk.STEP_PERIOD, walk.STANCE = g["period"], g["stance"]
    robot = walk.our_robot(); assert robot["servo"]["model"] == "measured"
    cfg = walk.task(robot)
    if g["change"]: g["change"](cfg)
    rl = walk.learner("walk-measured"); rl.run_name = os.environ.get('RUN', name + '-on')
    if start == "old":  # it can walk already, so everything at full difficulty soon
        cfg.curriculum["speeds"].params["velocity_stages"] = [{"step": 0, **walk.SPEEDS[-1][1]}]
        cfg.curriculum["shoves"].params["stages"] = [(0, float(os.environ.get("SHOVE", 0.5)))]
        cfg.curriculum["servo_heat"].params["stages"] = [{"step": 0, "weight": -0.15}, {"step": 300 * 24, "weight": -0.3}]
    if os.environ.get("SHOVE"): cfg.curriculum["shoves"].params["stages"] = [(0, float(os.environ["SHOVE"]))]  # until December 31, 2026, 18:53 this was only done for "old", so SHOVE did nothing: always 0.75
    GENTLE = ("strained_gears", "servo_heat", "hard_steps", "battery", "squeezed_soles", "sway", "leaning_ahead", "leaning_back", "swings_too_far", "narrow_feet", "wobble", "slipping", "low_feet", "stalling")
    GENTLE = tuple(x for x in GENTLE if x in cfg.rewards)
    if os.environ.get("MOVE"): GENTLE = tuple(x for x in GENTLE if x not in ("low_feet", "stalling", "slipping"))  # or he learns to shuffle on the spot, which is hard to topple
    if os.environ.get("FREE"):  # only to find out what he can do at all: everything that asks him to be gentle counts for a tenth
        for name in ("strained_gears", "servo_heat"): cfg.curriculum.pop(name, None)
        for name in GENTLE: cfg.rewards[name].weight *= 0.1
    if os.environ.get("RAMP"):  # first,last,share,share of the gears: between those two steps the gentle costs come back, from that share of the recipe to all of it
        first, last, least, gears = [float(x) for x in os.environ["RAMP"].split(",")]
        full = {name: cfg.curriculum[name].params["stages"][-1]["weight"] if name in cfg.curriculum else cfg.rewards[name].weight for name in GENTLE}
        for name in GENTLE:
            low = gears if name == "strained_gears" else least
            stages = [{"step": 0 if k == 0 else int((first + k / 6 * (last - first)) * walk.STEPS_PER_ITERATION), "weight": full[name] * (low + k / 6 * (1 - low))} for k in range(7)]
            cfg.rewards[name].weight = stages[0]["weight"]; cfg.curriculum[name] = CurriculumTermCfg(func=mdp.reward_curriculum, params={"reward_name": name, "stages": stages})
    if os.environ.get("LOW_FEET"): cfg.rewards["low_feet"].weight = -float(os.environ["LOW_FEET"])
    if os.environ.get("TURN"): cfg.rewards["follow_turn"].weight = float(os.environ["TURN"])
    if os.environ.get("SHOVES_EVERY"): cfg.events["shove"].interval_range_s = tuple(float(x) for x in os.environ["SHOVES_EVERY"].split(","))  # s
    if start != "scratch": rl.resume = True; rl.load_run = start; rl.load_checkpoint = os.environ.get("FROM", "model_.*.pt")
    rl.algorithm.desired_kl = float(os.environ.get('KL') or 0.01)
    walk.CalmRunner.POLISH = int(os.environ.get("POLISH", 1100))
    if os.environ.get("QUIET"): walk.MirrorRunner.QUIET = tuple(float(x) for x in os.environ["QUIET"].split(","))
    class Louder(walk.MirrorRunner):  # NOISE: try more again after loading
        def load(self, *a, **k):
            r = super().load(*a, **k)
            if os.environ.get("NOISE"): self.alg.actor.distribution.std_param.data.fill_(float(os.environ["NOISE"]))
            return r
        def learn(self, *a, **k):  # PLANNED: what I wrote down that changes. BASE: main's own recipe. CHECK: only read, on the processor
            now = recipe.read(self, walk, robots)
            fine = recipe.check(now, json.loads(Path(os.environ["BASE"]).read_text()), Path(os.environ["PLANNED"]), Path(os.environ["BESIDE"]))
            if os.environ.get("CHECK") or not fine: os._exit(0 if fine else 4)
            return super().learn(*a, **k)
    robots = cfg.scene.num_envs
    if os.environ.get("CHECK"): cfg.scene.num_envs = 16
    register_mjlab_task(task_id="trial", env_cfg=cfg, play_env_cfg=walk.task(robot, play=True), rl_cfg=rl, runner_cls=Louder)
    sys.argv = [sys.argv[0], "trial", *rest]
    train.main()
