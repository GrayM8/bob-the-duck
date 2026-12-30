"""What the servos take from the battery, what each of the power board's cables carries, and what
they give back.

    uv run currents.py                  # standing, walking, falls, getting up, stuck at a wall
    uv run currents.py --volts 9.9      # on a nearly empty battery
    uv run currents.py --limit 60       # with less force while walking

Each servo socket on the board has a slow 4 A fuse, and feeds one cable: the three servos of a
hip, a knee and its ankle, or the neck. The current also lifts the ground at the servos above the
board's, and from 0.6 V their answers can be misread. How long and thick the wires are, and what
their plugs add, is in hardware/power-board/ground_rise.py. Those ohms are guesses.

Uses the measured servo in servo.py. Its currents fit two readings on a real servo that was held
still, and nobody has published any for one that moves, so check them on the bench first.
"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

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
CABLES = {  # what each kind of cable feeds. The left and the right one count together
    "hip": [CHAINS["left leg"][:3], CHAINS["right leg"][:3]],
    "knee": [CHAINS["left leg"][3:], CHAINS["right leg"][3:]],
    "neck": [CHAINS["neck"]],
}
FUSE = 4.0  # A, slow. Its maker's sheet says how soon it may open at the earliest:
# https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/surface-mount-fuses/thin-film-chip-fuses/407
OPENS = [(4.0, 4 * 3600.0), (8.0, 1.0), (12.0, 0.1), (32.0, 0.002)]  # A and s
MISREAD = 0.6  # V of ground rise
CONTACTS = {"good": 0.008, "worn": 0.020}  # ohm in each contact of a plug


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
    rng = np.random.default_rng(detail)
    if kind in ("at furniture", "foot caught"):
        # Something springy holds its body, or one foot, while it wants to walk on.
        bob.drive(*rng.choice([[0.5, 0, 0], [0.25, 0, 0], [-0.2, 0, 0], [0, 0.15, 0], [0.25, 0, 0.7]]))
        for _ in range(int(rng.uniform(40, 100))):
            bob.tick()
        held = "base" if kind == "at furniture" else rng.choice(["foot_assembly", "foot_assembly_2"])
        held, newtons = bob.model.body(held).id, rng.uniform(300, 3000)  # for each m
        spot = bob.data.xpos[held].copy()
        recorder = Recorder(bob)
        for _ in range(4 * 50 * STEPS_PER_TICK):
            if bob.data.time * 1000 % 20 < 1000 * SIM_DT:
                bob.think()
            pull = (spot - bob.data.xpos[held])[:2] * newtons
            bob.data.xfrc_applied[held, :2] = np.clip(pull, -60, 60)
            bob.step()
        bob.data.xfrc_applied[:] = 0
        return recorder.stop() | {"ok": not bob.fallen}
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


def per_try(runs: list[dict], what) -> str:
    """The worst of all tries, and what 99 of 100 tries stay under."""
    found = [what(r) for r in runs]
    return f"{max(found):6.1f}/{np.percentile(found, 99):5.1f}"


def ids(joints: list[str]) -> list[int]:
    return [JOINTS.index(joint) for joint in joints]


def fuse_used(amps: np.ndarray) -> float:
    """How far one of these runs brings the fuse towards opening. At 1 it could open."""
    amps = np.abs(amps)
    at, soonest = np.log(np.array(OPENS)).T
    seconds = np.exp(np.interp(np.log(np.maximum(amps, 1e-3)), at, soonest))
    return float((SIM_DT / seconds)[amps > FUSE].sum())


def grounds() -> dict[str, dict[str, np.ndarray]]:
    """V at each servo for one A at each other, by contacts and cable, wired as planned."""
    sys.path.append(str(Path(__file__).parent.parent / "hardware" / "power-board"))
    from ground_rise import layouts, rises

    found = {}
    for contacts, ohms in CONTACTS.items():
        ways = {cable: ways for cable, ways in layouts(ohms).items()}
        planned = {c: next(w for name, w in ways[c].items() if name.startswith("as planned")) for c in CABLES}
        found[contacts] = {c: rises(wires, len(CABLES[c][0])) for c, wires in planned.items()}
    return found


def cables(name: str, runs: list[dict], net: dict):
    """One line for each kind of cable."""
    for cable, both in CABLES.items():
        servos = [r["amps"][:, ids(joints)] for r in runs for joints in both]
        amps = [s.sum(1) for s in servos]
        used = max(fuse_used(a) for a in amps)
        rise = {c: max(np.abs(s @ net[c][cable]).max() for s in servos) for c in net}
        print(
            f"{name if cable == 'hip' else '':20}{cable:5}"
            f"{max(np.sqrt((a**2).mean()) for a in amps):7.2f}"
            + "".join(f"{max(np.abs(smooth(a, t)).max() for a in amps):7.2f}" for t in (1.0, 0.1, 0.02))
            + f"{max(above(np.abs(a), FUSE) for a in amps) * 1000:8.0f}{used:10.2%}"
            + "".join(f"{v:9.2f}" for v in rise.values())
            + ("   OVER" if rise["worn"] > MISREAD or used > 0.1 else ""),
            flush=True,
        )


def report(name: str, runs: list[dict]):
    def total(r):
        return r["amps"].sum(1)

    print(
        f"{name:20}{len(runs):4}{np.mean([total(r).mean() for r in runs]):6.1f}"
        + "".join(per_try(runs, lambda r, t=t: smooth(total(r), t).max()) for t in (1.0, 0.1, 0.02))
        + "".join(f"{max(above(total(r), a) for r in runs) * 1000:6.0f}" for a in (7.5, 10, 12, 14.7))
        + f"{max((total(r) ** 2).sum() * SIM_DT for r in runs):6.0f}{min(r['volts'].min() for r in runs):6.1f}"
        + f"{max(smooth(r['motor'], 0.02).max() for r in runs):6.1f} |"
        + f"{-min(min(total(r).min(), 0) for r in runs):5.1f}"
        + f"{max(given_back(total(r) * r['volts']) for r in runs) * 1000:5.0f}"
        + f"{sum(bool(r['ok']) for r in runs) / len(runs):6.0%}",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--volts", type=float, default=12.6, help="of the battery without load")
    parser.add_argument("--limit", type=float, help="percent of full force while walking")
    parser.add_argument("--walk", default=str(WALK))
    parser.add_argument("--getup", default=str(GETUP))
    parser.add_argument("--period", type=float)
    parser.add_argument("--head", type=float, default=200)
    parser.add_argument("--foot", type=float, default=6)
    parser.add_argument("--old-legs", action="store_true", help="not our own, heavier ones")
    parser.add_argument("--tries", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    setup = {"servo": "measured", "volts": args.volts, "limit": args.limit, "head": args.head, "foot": args.foot, "legs": not args.old_legs, "period": args.period}
    walking = Setup(args.walk, args.getup, **setup)

    print(f"Battery {args.volts} V without load. A, unless it says otherwise. Two numbers: worst try / 99 of 100 stay under")
    print(f"{'':30}{'highest average over':^36}{'longest ms above':^24}{'whole':>6}{'least':>6}{'one':>6} |{'given back':>10}")
    print(f"{'':20}{'n':>4}{'mean':>6}{'1 s':^12}{'100 ms':^12}{'20 ms':^12}{'7.5':>6}{'10':>6}{'12':>6}{'14.7':>6}{'A2s':>6}{'V':>6}{'motor':>6} |{'A':>5}{'mJ':>5}{'ok':>6}")
    played = {}
    names = ["standing", "forward 0.25", "forward 0.35", "forward 0.50", "backward 0.20", "left 0.15", "turning left", "curving left"]
    seeds = range(args.tries)
    with ProcessPoolExecutor(args.jobs) as pool:
        def play(setup, kind):
            return list(pool.map(scene, zip(repeat(setup), repeat(kind), seeds), chunksize=4))
        for name, run in zip(names, pool.map(scene, [(walking, "walk", COMMANDS[n]) for n in names]), strict=True):
            played[name] = [run]
            report(name, [run])
        for kind in ("at furniture", "foot caught", "shoved over"):
            played[kind] = play(walking, kind)
            report(kind, played[kind])
        for limit in (60, 80):
            rising = Setup(args.walk, args.getup, **setup | {"limit": 80}, getup_limit=limit)
            played[f"getting up at {limit} %"] = play(rising, "getup")
            report(f"getting up at {limit} %", played[f"getting up at {limit} %"])
        for micro in (660, 2000):
            most = list(pool.map(cut_off, [(walking, seed, micro * 1e-6) for seed in seeds], chunksize=4))
            print(f"Supply cut while moving, {micro} uF on it: up to {max(most):.1f} V, middle {np.median(most):.1f} V")

    print(f"\nEach cable: worst of all tries, left and right. Its fuse: {FUSE:.0f} A slow. The ground may rise {MISREAD} V.")
    print(f"{'':25}{'whole':>7}{'highest average over':^21}{'ms above':>8}{'to where':>10}{'ground rise, V':>18}")
    print(f"{'':25}{'rms':>7}{'1 s':>7}{'100 ms':>7}{'20 ms':>7}{'4 A':>8}{'it opens':>10}" + "".join(f"{c:>9}" for c in CONTACTS))
    net = grounds()
    for name, runs in played.items():
        cables(name, runs, net)

    # Everything stuck at once can't really happen, but nothing can take more.
    servo, wires = robot_for(walking).servos.servo, 0.2
    print("\nAll 14 stuck and pushing as hard as they may:", end=" ")
    for limit in (0.6, 0.8):
        share = 14 * limit**2 / servo.ohms
        volts = args.volts / (1 + share * wires)
        print(f"{limit:.0%}: {share * volts:.1f} A at {volts:.1f} V, each motor {limit * volts / servo.ohms:.1f} A", end="; ")
    print()


if __name__ == "__main__":
    main()
