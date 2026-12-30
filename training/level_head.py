"""How calm does the neck keep the head while the robot walks, and what does it cost?

    uv run level_head.py                      # a still neck against some shares and timings
    uv run level_head.py --all                # still and steadied, for all ways to walk and look
    uv run level_head.py new.onnx --period 0.68 --share 0.55 --ahead 0.10
    uv run level_head.py --speed 0.35 --look 45 --servo datasheet   # with quicker servos
The formula is robot/steady.py. The sensors here are 10 ms late and a little wrong. For shoves,
rugs and heat of the legs, compare "judge.py walk" with "judge.py walk --still-neck".

The goal is not the smallest sway. Seen from outside, the head should lean the same way as the
body, only less: about 40 % of it to the sides, at the same moment, and never more than 1 degree
the other way. Look at that with both servo models, because the real one may be in between.

"Like the body" compares the lean to the sides: the head's share of the body's, how many ms it
is behind (less than 0: early), and how much of the time it leans the other way.
Swings are from the 5th to the 95th percentile, over 10 s. "Shake" is how fast the camera turns on
average apart from the robot's own turning, "fast" the part of that above 8 Hz. Heat is against
what a servo can take for long: 1 is the most.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

import mujoco
import numpy as np

import judge
from sim import HEAD, JOINTS, STEPS_PER_TICK, TICK, WALK, our_robot
from steady import Settings

GYRO_NOISE, DOWN_NOISE, DOWN_OFF = 0.01, np.radians(0.15), np.radians(0.7)  # rad/s and rad
WAYS = {  # forward and sideways m/s, turning rad/s
    "standing": (0, 0, 0),
    "forward 0.15": (0.15, 0, 0),
    "forward 0.25": (0.25, 0, 0),
    "forward 0.35": (0.35, 0, 0),
    "forward 0.50": (0.5, 0, 0),
    "backward 0.20": (-0.2, 0, 0),
    "left 0.15": (0, 0.15, 0),
    "right 0.15": (0, -0.15, 0),
    "turning": (0, 0, 1.0),
    "curving": (0.25, 0, 0.7),
}
LOOKS = {  # degrees up and to the left, walking forward at 0.25 m/s
    "looking down": (-20, 0),
    "looking up": (20, 0),
    "looking left": (0, 45),
    "far right": (-10, -80),
}


@dataclass(frozen=True)
class Try:
    walk: str = str(WALK)
    period: float | None = None  # s, of the walk's step
    share: float = 0.0  # of the sway to counter, 0 keeps the neck still
    ahead: float = Settings.ahead  # s
    ways: tuple = ("tilt", "nod")  # what to counter: leaning to the sides, forward, or "turn"
    command: tuple = (0.25, 0, 0)
    look: tuple = (0, 0)  # degrees up and left
    head: float = 200  # g more in the head than in our_robot.toml
    foot: float = 6  # mm the feet are further forward
    legs: bool = True  # our own lower legs, which are heavier
    servo: str = "measured"
    delay: float = 10  # ms until the sensors' news arrive
    noise: float = 1.0  # times what a good motion sensor has
    seed: int = 0


class NoisyBob(judge.TestBob):
    """Its motion sensor is a little wrong."""

    def sense(self) -> list[np.ndarray]:
        turning, down, *joints = super().sense()
        turning = turning + self.rng.normal(0, GYRO_NOISE * self.noise, 3)
        down = down + self.off + self.rng.normal(0, DOWN_NOISE * self.noise, 3)
        return [turning, down / np.linalg.norm(down), *joints]


def turned(axis: int, angle: float) -> np.ndarray:
    """A turn about the forward (0), left (1) or up (2) axis."""
    quat, matrix = np.zeros(4), np.zeros(9)
    mujoco.mju_axisAngle2Quat(quat, np.eye(3)[axis], angle)
    mujoco.mju_quat2Mat(matrix, quat)
    return matrix.reshape(3, 3)


def as_vector(turn: np.ndarray) -> np.ndarray:
    """Tilt, nod and turn, in degrees."""
    quat, vector = np.zeros(4), np.zeros(3)
    mujoco.mju_mat2Quat(quat, turn.flatten())
    mujoco.mju_quat2Vel(vector, quat, 1)
    return np.degrees(vector)


def swing(values) -> np.ndarray:
    return np.percentile(values, 95, 0) - np.percentile(values, 5, 0)


def robot_for(job: Try) -> NoisyBob:
    bob = judge.robot_for(
        judge.Setup(job.walk, None, head=job.head, foot=job.foot, legs=job.legs,
                    servo=job.servo, delay=job.delay, period=job.period)
    )  # fmt: skip
    bob.__class__ = NoisyBob
    bob.rng, bob.noise = np.random.default_rng(job.seed), job.noise
    bob.off = bob.rng.normal(0, DOWN_OFF * min(job.noise, 1), 3)
    shares = {way: job.share if way in job.ways else 0.0 for way in ("tilt", "nod", "turn")}
    bob.LEVEL = Settings(**shares, ahead=job.ahead) if job.share else None
    bob.reset()
    return bob


def walk(job: Try) -> dict | None:
    """Stand for 1 s, walk for 1 s, then measure for 10 s."""
    bob = robot_for(job)
    model, data = bob.model, bob.data
    head = model.body("head_assembly").id
    straight = mujoco.MjData(model)
    straight.qpos[3] = 1
    mujoco.mj_kinematics(model, straight)
    level = straight.xmat[head].reshape(3, 3).copy()
    neck = [JOINTS.index(joint) for joint in HEAD]

    look = np.radians([0, *job.look, 0])
    wanted = turned(1, -look[1]) @ turned(2, look[2])
    heads, bodies, facing, places, torques, amps = [], [], [], [], [], []
    for i in range(round(12 / TICK)):
        if i == 50:
            bob.drive(*job.command)
        bob.head_pose = look * min(i / 50, 1)
        bob.think()
        for _ in range(STEPS_PER_TICK):
            bob.step()
            if i >= 100:
                torques.append(judge.torque(bob)[neck])
                amps.append(judge.battery_current(bob))
        if bob.fallen:
            return None
        if i >= 100:
            heads.append(data.xmat[head].reshape(3, 3) @ level.T)
            bodies.append(data.body("base").xmat.reshape(3, 3).copy())
            facing.append(bob.heading)
            places.append([*bob.position[:2], data.xpos[head][2]])

    # Its course is where it faces, without the swinging of every step.
    facing, cycle = np.unwrap(facing), round(bob.STEP_PERIOD / TICK)
    course = np.pad(facing, cycle, mode="reflect", reflect_type="odd")
    course = np.convolve(course, np.ones(cycle) / cycle, "same")[cycle:-cycle]
    off = [as_vector((turned(2, c) @ wanted).T @ h) for c, h in zip(course, heads, strict=True)]
    sway = [as_vector(turned(2, c).T @ b) for c, b in zip(course, bodies, strict=True)]
    # The same without the turn: how far body and head lean to the right, seen from behind.
    right = np.array([
        [np.degrees(np.arctan2(*(turned(2, f).T @ part)[[2, 2], [1, 2]])) for part in (b, h)]
        for f, b, h in zip(facing, bodies, [h @ wanted.T for h in heads], strict=True)
    ])  # fmt: skip
    steps = right[: len(right) // cycle * cycle]
    rhythm = np.exp(-2j * np.pi * np.arange(len(steps)) / cycle)
    body, own = (steps - steps.mean(0)).T @ rhythm
    sways = swing(right[:, 0]) > 1  # else there is nothing to compare
    speed = np.array([as_vector(b @ a.T) for a, b in zip(heads, heads[1:])]) / TICK
    speed[:, 2] -= np.degrees(np.diff(course)) / TICK
    waves = np.fft.rfft(speed - speed.mean(0), axis=0)
    waves[np.fft.rfftfreq(len(speed), TICK) < 8] = 0
    fast = np.fft.irfft(waves, len(speed), axis=0)
    places, seconds = np.array(places), (len(places) - 1) * TICK
    step, c, s = np.diff(places[:, :2], axis=0), np.cos(course[:-1]), np.sin(course[:-1])
    heat = np.square(np.array(torques) / rated(job.servo))
    return {
        "off": swing(off),
        "middle": np.mean(off, 0),
        "body": swing(sway),
        "share": swing(right[:, 1]) / swing(right[:, 0]) if sways else np.nan,
        "behind": np.angle(body / own) / 2 / np.pi * bob.STEP_PERIOD * 1000 if sways else np.nan,
        "other way": np.mean(-right[:, 1] * np.sign(right[:, 0]) > 1),
        "shake": np.sqrt((speed**2).sum(1).mean()),
        "fast": np.sqrt((fast**2).sum(1).mean()),
        "bob": swing(places[:, 2]) * 1000,
        "speed": ((step[:, 0] * c + step[:, 1] * s).sum() / seconds,
                  (step[:, 1] * c - step[:, 0] * s).sum() / seconds,
                  (facing[-1] - facing[0]) / seconds),
        "heat": heat.mean(0),
        "amps": np.mean(amps),
    }  # fmt: skip


def rated(servo: str) -> float:
    """What a servo can hold for long, in the N·m that judge.torque() counts."""
    if servo == "measured":
        real = judge.Servo()
        return real.rated_amps * real.kt
    return our_robot()["servo"]["rated_torque"]


def run_all(tries: list[Try], workers: int) -> list[dict | None]:
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(walk, tries))


def show(names: list[str], results: list[dict | None]):
    print(f"{'':26}    like the body     head, swing in deg    body, swing in deg   camera, deg/s  up-down"
          "      walks at          neck servos' heat      battery")  # fmt: skip
    print(f"{'':26} share   ms  other   tilt   nod  turn     tilt   nod  turn    shake    fast    mm"
          "    ahead   left  turn    neck  nod  turn  tilt     A")  # fmt: skip
    for name, r in zip(names, results, strict=True):
        if r is None:
            print(f"{name:26} FELL")
            continue
        three = [" ".join(f"{x:5.1f}" for x in r[key]) for key in ("off", "body")]
        print(
            f"{name:26} {r['share']:5.0%} {r['behind']:+4.0f} {r['other way']:5.1%}  {three[0]}    {three[1]}    {r['shake']:5.0f} {r['fast']:7.1f} {r['bob']:5.0f}"
            f"   {r['speed'][0]:+6.2f} {r['speed'][1]:+6.2f} {r['speed'][2]:+5.2f}   "
            + " ".join(f"{h:5.2f}" for h in r["heat"])
            + f" {r['amps']:5.2f}"
        )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("policy", nargs="?", default=str(WALK), help="another walk than ours")
    parser.add_argument("--period", type=float, help="s for a left and a right step")
    parser.add_argument("--all", action="store_true", help="all ways to walk and look")
    parser.add_argument("--speed", type=float, default=0.25, help="m/s")
    parser.add_argument("--look", type=float, default=0, help="degrees to the left")
    parser.add_argument("--share", type=float, help="only this share of the sway, 0 to 1")
    parser.add_argument("--ahead", type=float, help="only this many s ahead")
    parser.add_argument("--turn", action="store_true", help="counter the body's swinging too")
    parser.add_argument("--delay", type=float, default=Try.delay, help="ms until it feels something")
    parser.add_argument("--noise", type=float, default=Try.noise, help="times the sensor's noise")
    parser.add_argument("--head", type=float, default=Try.head, help="grams to add in the head")
    parser.add_argument("--foot", type=float, default=Try.foot, help="mm to move the feet forward")
    parser.add_argument("--servo", choices=["datasheet", "measured"], default=Try.servo)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()

    still = Try(args.policy, args.period, command=(args.speed, 0, 0), look=(0, args.look),
                head=args.head, foot=args.foot, servo=args.servo, delay=args.delay,
                noise=args.noise,
                ways=("tilt", "nod") + ("turn",) * args.turn)  # fmt: skip
    names, tries = [], []
    if args.all:
        share = Settings.tilt if args.share is None else args.share
        steadied = replace(still, share=share, ahead=args.ahead or Settings.ahead)
        cases = {name: {"command": way} for name, way in WAYS.items()}
        cases |= {name: {"look": look} for name, look in LOOKS.items()}
        for name, case in cases.items():
            names += [f"{name}, still", f"{'':{len(name)}}  steadied"]
            tries += [replace(still, **case), replace(steadied, **case)]
    else:
        names, tries = ["still"], [still]
        for share in (0.25, 0.35, 0.5) if args.share is None else (args.share,):
            for ahead in (0.11, 0.13, 0.15, 0.17) if args.ahead is None else (args.ahead,):
                names.append(f"{share:.0%}, {ahead * 1000:.0f} ms ahead")
                tries.append(replace(still, share=share, ahead=ahead))
    show(names, run_all(tries, args.jobs))


if __name__ == "__main__":
    main()
