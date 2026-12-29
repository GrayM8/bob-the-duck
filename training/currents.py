"""What the servos take from the battery, and what they give back.

    uv run currents.py                  # standing, walking, falls, getting up, stuck at a wall
    uv run currents.py --volts 9.9      # on a nearly empty battery
    uv run currents.py --limit 60       # with less force while walking

Uses the measured servo in servo.py. Its currents fit two readings on a real servo that was held
still, and nobody has published any for one that moves, so check them on the bench first.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat

import mujoco
import numpy as np

from judge import COMMANDS, Setup, drop, knock_over, robot_for
from servo import Battery
from sim import GETUP, JOINTS, SIM_DT, STEPS_PER_TICK, WALK

LEG = ["hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle"]  # in the order their cables go
CHAINS = {
    "left leg": [f"left_{joint}" for joint in LEG],
    "right leg": [f"right_{joint}" for joint in LEG],
    "neck": ["neck_pitch", "head_pitch", "head_yaw", "head_roll"],
}
# Ohm, plus and minus wire together. Guesses from the wires' length, thickness and plugs.
HOP, NEAR, FAR = 0.045, 0.045, 0.06  # servo to servo, board to first servo, board to the ankle


def split(amps: np.ndarray, both_ends: bool) -> np.ndarray:
    """A through each cable of a chain, from what each servo takes. Rows are moments.

    The first is the one from the board, then servo to servo, and last the one from the board
    to the far end, if there is one."""
    count = amps.shape[1]
    if not both_ends:
        return np.cumsum(amps[:, ::-1], axis=1)[:, ::-1]
    ohms = np.array([NEAR, *[HOP] * (count - 1), FAR])
    # Whatever the first cable carries, the rest follows, and both ways to the board must match.
    taken = np.cumsum(np.column_stack([np.zeros(len(amps)), amps]), axis=1)
    first = taken @ ohms / ohms.sum()
    return first[:, None] - taken


class Recorder:
    """Notes what every servo takes, 500 times a second."""

    def __init__(self, bob):
        self.bob, self.amps, self.motor, self.volts = bob, [], [], []
        self.plain = bob.step
        bob.step = self.step

    def step(self):
        self.plain()
        servos = self.bob.servos
        motor = servos.motor()
        watts = servos.servo.watts(motor, servos.data.qvel[servos.dof])
        self.amps.append((watts / servos.volts + servos.servo.idle_amps)[self.bob.ctrl])
        self.motor.append(np.abs(servos.servo.amps(motor))[self.bob.ctrl])
        self.volts.append(servos.volts)

    def stop(self) -> dict:
        self.bob.step = self.plain
        return {k: np.array(getattr(self, k)) for k in ("amps", "motor", "volts")}


def scene(task) -> dict | None:
    """Plays one scene and returns what was recorded."""
    setup, kind, detail = task
    bob = robot_for(setup)
    bob.reset()
    if kind == "walk":
        for _ in range(50):
            bob.tick()
        bob.drive(*detail)
        for _ in range(50):
            bob.tick()
        recorder = Recorder(bob)
        for _ in range(500):
            bob.tick()
        return recorder.stop() | {"ok": not bob.fallen}
    if kind == "wall":  # something heavy holds it by the middle while it wants to walk on
        bob.drive(*detail)
        recorder = Recorder(bob)
        for _ in range(500):
            here = bob.data.qpos[0]
            base = bob.model.body("base").id
            bob.data.xfrc_applied[base, 0] = -max(0.0, here - 0.1) * 400
            bob.tick()
        bob.data.xfrc_applied[:] = 0
        return recorder.stop() | {"ok": not bob.fallen}
    rng = np.random.default_rng(detail)
    if kind == "shoved over":
        recorder = Recorder(bob)
        fell = knock_over(bob, rng)
        for _ in range(25):
            bob.tick()
        found = recorder.stop()
        last = round(2.0 / SIM_DT)  # the shove and the fall, not the walk before
        return {k: v[-last:] for k, v in found.items()} | {"ok": fell}
    drop(bob, rng)
    recorder = Recorder(bob)
    for _ in range(600):
        bob.tick()
        if bob.doing == "walking":
            break
    return recorder.stop() | {"ok": bob.doing == "walking"}


def cut_off(task) -> float:
    """Volts the servos' supply climbs to when it is cut while they move, with only the board's
    capacitors left on it. Nothing here soaks up the rest, as the board's spike absorber would."""
    setup, seed, farads = task
    bob = robot_for(setup)
    rng = np.random.default_rng(seed)
    bob.reset()
    bob.drive(*rng.choice([[0.5, 0, 0], [0.25, 0, 0.7], [0, 0.15, 0], [-0.2, 0, 0]]))
    for _ in range(int(rng.uniform(60, 160))):
        bob.tick()
    if seed % 2:
        bob.shove(*(rng.normal(size=2) * 0.8))
    for _ in range(int(rng.uniform(0, 200))):
        bob.step()
    servos = bob.servos
    intact, volts, most = servos.battery, servos.volts, 0.0
    for _ in range(250):
        servos.battery = Battery(volts, 0.0)
        servos.step()
        watts = servos.servo.watts(servos.motor(), servos.data.qvel[servos.dof]).sum()
        watts += servos.servo.idle_amps * 14 * volts
        volts = np.sqrt(max(volts**2 - 2 * watts * SIM_DT / farads, 25.0))
        most = max(most, volts)
    servos.battery = intact
    return most


def smooth(values: np.ndarray, seconds: float) -> np.ndarray:
    """The running average along the first axis."""
    steps = max(1, round(seconds / SIM_DT))
    if len(values) < steps:
        return values.mean(0, keepdims=True)
    total = np.cumsum(np.insert(values, 0, 0, axis=0), axis=0)
    return (total[steps:] - total[:-steps]) / steps


def above(values: np.ndarray, limit: float) -> float:
    """The longest time in a row above a limit, in s."""
    longest = now = 0
    for high in values > limit:
        now = now + 1 if high else 0
        longest = max(longest, now)
    return longest * SIM_DT


def given_back(watts: np.ndarray) -> float:
    """The most J that ever flow back in one go, while the servos together don't need it."""
    most = now = 0.0
    for w in watts:
        now = max(0.0, now - w * SIM_DT)
        most = max(most, now)
    return most


def report(name: str, runs: list[dict], supply_ohms=0.2):
    runs = [r for r in runs if r]
    total = [r["amps"].sum(1) for r in runs]
    chains = {}
    for chain, joints in CHAINS.items():
        ids = [JOINTS.index(joint) for joint in joints]
        chains[chain] = [split(r["amps"][:, ids], "leg" in chain) for r in runs]
    legs = [np.abs(c) for chain in ("left leg", "right leg") for c in chains[chain]]
    all_leg = [r["amps"][:, [JOINTS.index(j) for j in CHAINS[c]]].sum(1) for r in runs for c in ("left leg", "right leg")]
    back = [np.minimum(t, 0) for t in total]
    print(
        f"{name:22}{np.mean([t.mean() for t in total]):6.1f}"
        f"{max(smooth(t, 0.1).max() for t in total):7.1f}{max(smooth(t, 0.02).max() for t in total):7.1f}"
        f"{max(t.max() for t in total):7.1f}{max(above(t, 10) for t in total) * 1000:7.0f}"
        f"{max(above(t, 14.7) for t in total) * 1000:7.0f}{max((t**2).sum() * SIM_DT for t in total):7.0f}"
        f"{min(r['volts'].min() for r in runs):7.1f}"
        f"{max(smooth(a, 0.02).max() for a in all_leg):8.1f}"
        f"{max(np.sqrt((c**2).mean(0)).max() for c in legs):7.1f}{max(smooth(c, 0.02).max() for c in legs):6.1f}"
        f"{max(smooth(np.abs(c), 0.02).max() for c in chains['neck']):7.1f}"
        f"{max(smooth(r['motor'], 0.02).max() for r in runs):7.1f}"
        f"{-min(b.min() for b in back):7.1f}"
        f"{max(given_back(t * r['volts']) for t, r in zip(total, runs, strict=True)) * 1000:7.0f}"
        f"{sum(r['ok'] for r in runs):6}/{len(runs)}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--volts", type=float, default=12.6, help="of the battery without load")
    parser.add_argument("--limit", type=float, help="percent of full force while walking")
    parser.add_argument("--walk", default=str(WALK))
    parser.add_argument("--getup", default=str(GETUP))
    parser.add_argument("--period", type=float)
    parser.add_argument("--head", type=float, default=300)
    parser.add_argument("--foot", type=float, default=0)
    parser.add_argument("--tries", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    setup = {"servo": "measured", "volts": args.volts, "limit": args.limit, "head": args.head, "foot": args.foot, "period": args.period}
    walking = Setup(args.walk, args.getup, **setup)

    print(f"Battery {args.volts} V without load, A unless it says otherwise")
    print(f"{'':22}{'mean':>6}{'100 ms':>7}{'20 ms':>7}{'2 ms':>7}{'ms>10':>7}{'>14.7':>7}{'A2s':>7}{'least V':>7}"
          f"{'one leg':>8}{'plug,rms':>7}{'peak':>6}{'neck':>7}{'motor':>7}{'back':>7}{'mJ':>7}{'ok':>6}")
    names = ["standing", "forward 0.25", "forward 0.35", "forward 0.50", "backward 0.20", "left 0.15", "turning left", "curving left"]
    with ProcessPoolExecutor(args.jobs) as pool:
        def play(tasks):
            return list(pool.map(scene, tasks))
        for name, run in zip(names, play([(walking, "walk", COMMANDS[n]) for n in names]), strict=True):
            report(name, [run])
        report("held at a wall, 0.25", play([(walking, "wall", (0.25, 0, 0))]))
        report("held at a wall, 0.50", play([(walking, "wall", (0.5, 0, 0))]))
        report("shoved over", play(zip(repeat(walking), repeat("shoved over"), range(args.tries))))
        for limit in (60, 80, 97):
            rising = Setup(args.walk, args.getup, **setup | {"limit": max(limit, args.limit or 80)}, getup_limit=limit)
            report(f"getting up at {limit} %", play(zip(repeat(rising), repeat("getup"), range(args.tries))))

        for micro in (660, 2000):
            most = list(pool.map(cut_off, [(walking, seed, micro * 1e-6) for seed in range(args.tries)]))
            print(f"Supply cut while moving, {micro} uF on it: up to {max(most):.1f} V, middle {np.median(most):.1f} V")

    # Everything stuck at once can't really happen, but nothing can take more.
    servo, wires = robot_for(walking).servos.servo, 0.2
    print("\nAll 14 stuck and pushing as hard as they may:", end=" ")
    for limit in (0.6, 0.8, 0.97):
        share = 14 * limit**2 / servo.ohms
        volts = args.volts / (1 + share * wires)
        print(f"{limit:.0%}: {share * volts:.1f} A at {volts:.1f} V, each motor {limit * volts / servo.ohms:.1f} A", end="; ")
    print()


if __name__ == "__main__":
    main()
