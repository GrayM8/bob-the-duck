"""What a training really runs with, read back from the finished setup, next to the recipe in main.

    uv run recipe.py MAIN logs/rsl_rl/walk/FOLDER model_6600.pt main.json   # main's own recipe. MAIN: a folder with main's files
    uv run walk.py --planned plan.txt --recipe main.json --agent.resume True ...     # then any training with a plan
    uv run walk.py --planned plan.txt --recipe main.json --only-check                # the same without training

On December 31, 2026 four settings in one night did something else than they were thought to: one did nothing, one did
too much, one was off by 30 times, and a heavier recipe than the one in use ran for hours. So whoever starts a training
writes down first what he changes, one "key = value" a line, such as "reward.low_feet.weight = -8", and for changed
code "code.walk.task = changed". Just before the first step this reads everything back: what every reward weighs there,
all stages to come, the events, the robot, the learning settings, the constants, and the code of every function. If a
difference isn't written down, or one that is written down isn't there, the training doesn't start. The table of all
differences is saved beside the run, as recipe.txt.
"""

import ast
import dataclasses
import hashlib
import json
import sys
from pathlib import Path

TERMS = ("reward", "curriculum", "termination", "metrics")  # managers that hold their terms in the same way
LEARNS = ("desired_kl", "entropy_coef", "learning_rate", "schedule", "clip_param", "gamma", "lam", "num_learning_epochs",
          "num_mini_batches", "value_loss_coef", "max_grad_norm")
NOT_ASKED = ("runner.run_name",)  # only a name
COMES_ALONG = ("learning.learning_rate",)  # from the state he goes on from, and it adapts after every step. Shown, but not asked for


def short(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def worded(value) -> str:
    """One value as text. Long lists only with their ends, and a mark of what is between."""
    if isinstance(value, float):
        return f"{value:.4g}"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key}: {worded(one)}" for key, one in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        parts = [worded(one) for one in value]
        return "[" + ", ".join(parts) + "]" if len(parts) <= 7 else f"{len(parts)} from {parts[0]} to {parts[-1]}, {short(str(parts))}"
    if hasattr(value, "tolist"):
        return worded(value.tolist())
    if callable(value):
        return getattr(value, "__qualname__", type(value).__qualname__)
    if value is None or isinstance(value, (bool, int, str)):
        return str(value)
    return type(value).__qualname__


def flat(value, key: str, out: dict):
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        value = {field.name: getattr(value, field.name) for field in dataclasses.fields(value)}
    if isinstance(value, dict) and value:
        for name, one in value.items():
            flat(one, f"{key}.{name}", out)
    else:
        out[key] = worded(value)


def code(path: Path) -> dict:
    """A mark for every function and class of a file, without comments and docstrings."""
    found = {}
    for part in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(part, (ast.FunctionDef, ast.ClassDef)):
            for one in ast.walk(part):
                if isinstance(one, (ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(one) is not None:
                    one.body = one.body[1:] or [ast.Pass()]
            found[part.name] = short(ast.dump(part))
    return found


def read(runner, walk, robots: int | None = None) -> dict:
    """Everything, as it is for the next step. robots: if the setup was built with fewer only to read it."""
    env, out = runner.env.unwrapped, {}
    env.curriculum_manager.compute()  # so the stages that are due count
    flat(env.cfg, "env", out)
    for name in (*TERMS, "event"):
        for key in [key for key in out if key.startswith(f"env.{'metrics' if name == 'metrics' else name + 's' if name != 'curriculum' else name}.")]:
            del out[key]  # the managers have copies of their own, and those count
    for name in TERMS:
        manager = getattr(env, f"{name}_manager")
        for term, cfg in zip(manager._term_names, manager._term_cfgs, strict=True):
            flat(cfg, f"{name}.{term}", out)
    for mode, names in env.event_manager._mode_term_names.items():
        for term, cfg in zip(names, env.event_manager._mode_term_cfgs[mode], strict=True):
            flat(cfg, f"event.{term}", out)
    model = env.sim.mj_model
    out["robot.grams"] = f"{1000 * model.body_mass.sum():.1f}"
    out["robot.shape"] = short("".join(getattr(model, name).round(6).tobytes().hex() for name in ("body_pos", "body_inertia", "geom_pos", "geom_size", "jnt_range", "actuator_gainprm")))
    flat({key: one for key, one in runner.cfg.items()}, "runner", out)
    for name in LEARNS:
        if hasattr(runner.alg, name):
            out[f"learning.{name}"] = worded(getattr(runner.alg, name))
    out["learning.noise"] = f"{float(runner.alg.actor.distribution.std_param.mean()):.3f}"
    out["learning.from_step"] = str(runner.current_learning_iteration)
    for name, value in vars(walk).items():
        if name.isupper():
            out[f"walk.{name}"] = worded(value)
        elif isinstance(value, type) and value.__module__ == walk.__name__:
            out |= {f"walk.{name}.{inner}": worded(one) for inner, one in vars(value).items() if inner.isupper()}
    top = Path(walk.__file__).resolve().parents[1]
    for module in list(sys.modules.values()):
        path = Path(getattr(module, "__file__", None) or "/").resolve()
        if top in path.parents and path.is_file() and path.name != Path(__file__).name and ".venv" not in path.parts:
            out |= {f"code.{path.stem}.{name}": mark for name, mark in code(path).items()}
    if robots:
        out |= {key: str(robots) for key in out if key.startswith("env.scene.") and key.endswith(".num_envs")}
    return {key: value for key, value in out.items() if key not in NOT_ASKED}


def differences(base: dict, now: dict) -> dict:
    """Code only as new or changed: nobody can write down a mark beforehand."""
    out = {}
    for key in sorted(base.keys() | now.keys()):
        if base.get(key) != now.get(key):
            out[key] = "gone" if key not in now else ("changed" if key in base else "new") if key.startswith("code.") else now[key]
    return out


def check(now: dict, base: dict, planned: Path, beside: Path) -> bool:
    """Prints every difference as one table, saves it beside the run, and says whether it is what was planned."""
    found = differences(base, now)
    wanted = dict(map(str.strip, line.split("=", 1)) for line in planned.read_text(encoding="utf-8").splitlines() if line.strip() and line[0] != "#")
    along = {key: found.pop(key) for key in COMES_ALONG if key in found}
    lines = [f"{'':9} {'setting':46} {'in use':34} now"]
    for key in sorted(found.keys() | wanted.keys()):
        mark = "" if found.get(key) == wanted.get(key) else "UNPLANNED" if key not in wanted else "MISSING" if key not in found else "OTHER"
        lines.append(f"{mark:9} {key:46} {base.get(key, '-'):34} {found.get(key, 'as in use')}" + (f"   planned: {wanted[key]}" if mark in ("MISSING", "OTHER") else ""))
    lines += [f"{'comes':9} {key:46} {base.get(key, '-'):34} {one}" for key, one in along.items()]
    fine = found == wanted
    lines.append("All of it was planned." if fine else "NOT AS PLANNED. It doesn't start.")
    beside.mkdir(parents=True, exist_ok=True)
    (beside / "recipe.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (beside / "recipe.json").write_text(json.dumps(now, indent=1) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return fine


def checked(runner, walk, options: list[str]):
    """The same runner, but it only learns when everything is as planned. Takes its own options out of the list."""
    def take(name):
        i = options.index(name)
        options.pop(i)
        return Path(options.pop(i)).resolve()

    planned, base = take("--planned"), json.loads(take("--recipe").read_text(encoding="utf-8"))
    only = "--only-check" in options
    if only:
        options.remove("--only-check")

    class Checked(runner):
        def learn(self, *args, **kwargs):
            fine = check(read(self, walk), base, planned, Path(self.logger.log_dir))
            if only or not fine:
                sys.exit(0 if fine else 4)
            return super().learn(*args, **kwargs)

    return Checked


def main():
    source, run, model, out = sys.argv[1:]
    sys.path.insert(0, str(Path(source).resolve() / "training" / "learn"))
    import walk
    from mjlab.envs import ManagerBasedRlEnv
    from mjlab.rl import RslRlVecEnvWrapper

    cfg, rl = walk.task(walk.our_robot()), walk.learner("walk")
    robots, cfg.scene.num_envs = cfg.scene.num_envs, 16
    rl.resume, rl.load_run, rl.load_checkpoint, cfg.seed = True, Path(run).name, model, rl.seed  # as mjlab's own start does
    runner = walk.MirrorRunner(RslRlVecEnvWrapper(ManagerBasedRlEnv(cfg, device="cpu")), dataclasses.asdict(rl), None, "cpu")
    runner.load(str(Path(run) / model))
    now = read(runner, walk, robots)
    Path(out).write_text(json.dumps(now, indent=1) + "\n", encoding="utf-8")
    print(len(now), "settings in", out)


if __name__ == "__main__":
    main()
