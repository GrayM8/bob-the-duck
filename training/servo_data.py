"""Does servo.py move like real servos? Checked against other people's recordings of nine of them.

    uv run servo_data.py            # downloads 50 MB once, then takes a few minutes

Every recording is one 12 V STS3215 swinging a weight on an arm. We put the same arm in the
simulator, send it the same angles, and compare where it goes.

Where they come from. Both are downloaded, not copied here:
- "king": three servos, https://github.com/chrisking1981/so101-bam-pendulum (MIT). Weights of 218
  and 387 g on 0.1 to 0.15 m, gains from 4 to 32, with its acceleration limit off, as on our robot.
- "vato": six servos, https://github.com/termvato/bam/releases (no license given for the
  recordings, so please don't copy them in here). Heavier loads, gains 16 and 32, limit on.

How sure is it? The numbers were first fitted to a third of the recordings and tried on the rest,
other servos and other weights: 0.35 degrees off for "king" and 0.27 for "vato". Then they were
fitted once more to all of them, which changed little. servo.py has those. servo_fit.py does both.

What these recordings can't tell: the currents. Those rest on a test of a C018 held still on a
scale by Robonine, https://robonine.com, and on the maker's sheet. Nor do they say which 12 V
servo it was: C018 and C047 share all numbers on paper, and nobody read the label.
"""

import argparse
import gzip
import io
import json
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

from servo import Battery, Servo, Servos, fit
from sim import SERVO_ARMATURE, SERVO_FRICTION, SERVO_KP, SIM_DT, our_robot

CACHE = Path(__file__).parent / "_recordings"
KING = "chrisking1981/so101-bam-pendulum", "f47880a38f1ba9d846ca56b6efaa4bedc15ddfba"
VATO = "https://github.com/termvato/bam/releases/download/sts3215-accel-profile-data-v1/sts3215_12V_profile_logs.zip"
FITTED = ("id6", "C1T", "C3", "C4")  # the third that the first fit was allowed to see


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as answer:
        return answer.read()


def kept(name: str, download) -> zipfile.ZipFile:
    """An archive from the cache. Its files are only read, never unpacked onto the disk."""
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        print("Downloading", name)
        path.write_bytes(download())
    return zipfile.ZipFile(path)


def king_files() -> bytes:
    """Only the recordings we need: the whole project is 380 MB."""
    project, version = KING
    tree = json.loads(fetch(f"https://api.github.com/repos/{project}/git/trees/{version}?recursive=1"))
    names = [f["path"] for f in tree["tree"] if "/STS3215-12V/" in f["path"] and f["path"].endswith(".json.gz")]
    urls = [f"https://raw.githubusercontent.com/{project}/{version}/{urllib.parse.quote(name)}" for name in names]
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive, ThreadPoolExecutor(6) as pool:
        for name, data in zip(names, pool.map(fetch, urls), strict=True):
            archive.writestr(name, data)
    return packed.getvalue()


def king():
    with kept("king.zip", king_files) as archive:
        for name in sorted(archive.namelist()):
            folder = name.split("/STS3215-12V/")[1].split("/")[0]
            if "backlash" in folder or ("111804" in folder and "zero-corrected" not in name):
                continue
            log = json.loads(gzip.decompress(archive.read(name)))
            entries = log.get("entries")
            if not entries or "goal_position" not in entries[0] or "timestamp" not in entries[0]:
                continue
            yield record(log, "king", folder, 0.5 if "torque-limited" in folder else 1.0, 0.0)


def vato():
    with kept("vato.zip", lambda: fetch(VATO)) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".json"):
                continue
            log = json.loads(archive.read(name))
            limit, most = log.get("acceleration", 0), log.get("maximum_acceleration", 0)
            if "0-254" in name and not limit:
                continue  # unclear which limit it had
            ramp = min(limit or 50, most) * 100 * 2 * np.pi / 4096
            yield record(log, "vato", "/".join(name.split("/")[-3:-1]), 1.0, ramp)


def record(log: dict, source: str, folder: str, limit: float, ramp: float) -> dict:
    entries = log["entries"]
    t = np.array([e["timestamp"] for e in entries]) - entries[0]["timestamp"]
    grid = np.arange(0, min(t[-1], 6.0), SIM_DT)
    last = np.clip(np.searchsorted(t, grid, side="right") - 1, 0, len(t) - 1)

    def read(key):
        return np.array([float(e[key]) for e in entries])

    goal = read("goal_position")
    goal = np.interp(grid, t, ramped(goal, read("position")[0], ramp)) if ramp else goal[last]
    arm, mass, length = log["arm_mass"], log["mass"], log["length"]
    return {
        "source": source, "folder": folder, "what": log["trajectory"], "p": log["kp"], "volts": log["vin"],
        "limit": limit, "angle": np.interp(grid, t, read("position")),
        "goal": goal, "on": read("torque_enable")[last] > 0,
        "load": (mass + arm / 2) * 9.80665 * length, "inertia": (mass + arm / 3) * length**2,
        "fitted": any(name in folder for name in FITTED),
    }  # fmt: skip


def ramped(goal: np.ndarray, start: float, ramp: float, dt=0.005) -> np.ndarray:
    """The angle a servo aims for while its acceleration limit is on. Our robot switches it off."""
    aim, speed, out = start, 0.0, np.empty(len(goal))
    step, top = ramp * dt, Servo.top_speed
    for i, g in enumerate(goal):
        far = abs(g - aim) / (step * dt)
        n = np.floor(np.sqrt(0.25 + 2 * far) - 0.5)
        want = np.clip(np.sign(g - aim) * (far / (n + 1) + n / 2) * step, -top, top)
        speed += np.clip(want - speed, -step, step)
        aim += speed * dt
        out[i] = aim
    return out


def play(log: dict, robot: dict, off: float = 0.0) -> np.ndarray:
    """The angles our servo goes through with the same arm and the same orders."""
    measured = robot["servo"]["model"] == "measured"
    spec = mujoco.MjSpec()
    spec.option.timestep = SIM_DT
    arm = spec.worldbody.add_body(name="arm")
    arm.add_joint(name="left_knee", axis=[0, 1, 0])
    arm.explicitinertial = True
    weight = log["load"] / 9.80665
    arm.mass, arm.ipos = max(weight, 1e-6), [-np.sin(off), 0, -np.cos(off)]  # 1 m away, with
    arm.inertia = [1e-6] * 3  # the difference in inertia put into the joint below
    motor = spec.add_actuator(name="left_knee", target="left_knee")
    motor.trntype = mujoco.mjtTrn.mjTRN_JOINT
    most = robot["servo"]["stall_torque"] * log["limit"]
    if measured:
        fit(spec, robot)
    else:
        joint = spec.joint("left_knee")
        joint.damping = [robot["servo"]["stall_torque"] / robot["servo"]["no_load_speed"], 0, 0]
        joint.frictionloss = SERVO_FRICTION
        joint.armature = SERVO_ARMATURE
        motor.set_to_position(kp=SERVO_KP)
        motor.forcelimited, motor.forcerange = True, [-most, most]
    model = spec.compile()
    # A point weight 1 m away would have far more inertia than theirs at 0.1 m, so take it out.
    model.dof_armature[0] += log["inertia"] - arm.mass
    data = mujoco.MjData(model)
    data.qpos[0] = log["angle"][0]
    goal = log["goal"]
    if measured:
        servos = Servos(model, data, robot)
        servos.p[:], servos.limit, servos.battery = log["p"], log["limit"], Battery(log["volts"], 0.0)
    found = np.empty(len(goal))
    for i in range(len(goal)):
        found[i] = data.qpos[0]
        data.ctrl[0] = goal[i]
        if measured:
            if not log["on"][i]:
                servos.p[:], servos.servo = 0, Servo(least_duty=0.0, kt=1e-6)
            servos.step()
        else:
            if not log["on"][i]:
                model.actuator_forcerange[:] = 0
            mujoco.mj_step(model, data)
    return found


def miss(task) -> float:
    """Degrees it is off on average."""
    log, robot, off = task
    return float(np.degrees(np.abs(play(log, robot, off) - log["angle"]).mean()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    logs = [*king(), *vato()]
    # Torque switched off half way: the arm drops and gets stuck somewhere. Nobody's model says where.
    logs = [log for log in logs if log["what"] != "lift_and_drop"]
    print(len(logs), "recordings")
    robots = {}
    for name in ("measured", "datasheet"):
        robots[name] = our_robot()
        robots[name]["servo"]["model"] = name

    with ProcessPoolExecutor(args.jobs) as pool:
        for name, robot in robots.items():
            # The arm was never screwed on perfectly straight, so find that angle for each set-up.
            setups = defaultdict(list)
            for log in logs:
                if log["load"] > 0.01:
                    setups[log["folder"]].append(log)
            angles = np.radians(np.arange(-5, 5.1, 1.0))
            tasks = [(log, robot, off) for some in setups.values() for log in some[:4] for off in angles]
            found = iter(pool.map(miss, tasks, chunksize=8))
            offs = {}
            for folder, some in setups.items():
                table = np.array([[next(found) for _ in angles] for _ in some[:4]]).mean(0)
                offs[folder] = angles[table.argmin()]
            errors = list(pool.map(miss, [(log, robot, offs.get(log["folder"], 0.0)) for log in logs], chunksize=4))
            print(f"\n{name}: degrees off on average")
            for source in ("king", "vato"):
                for fitted in (True, False):
                    some = [e for e, log in zip(errors, logs, strict=True) if (log["source"], log["fitted"]) == (source, fitted)]
                    print(f"  {source}, {'in the first fit' if fitted else 'the others'}: {np.mean(some):.2f} ({len(some)} recordings, worst {max(some):.1f})")


if __name__ == "__main__":
    main()
