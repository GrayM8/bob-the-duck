"""Finds the numbers in servo.py: the ones with which a pretend servo moves most like the recorded real ones.

    uv run --with cma servo_fit.py                 # a quarter of an hour. Prints every number next to servo.py's
    uv run --with cma servo_fit.py --part          # may only see a third of the recordings, then shows how it does on the rest

The recordings are the ones from servo_data.py. All of them swing at the same time here, in steps of 5 ms, which is much
faster than one simulator each. After changing servo.py, servo_data.py says whether the real simulator agrees.
"""

import argparse
import warnings
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

warnings.filterwarnings("ignore", message="Could not import matplotlib")
import cma  # noqa: E402

from servo import Servo
from servo_data import king, vato
from sim import SIM_DT

DT, STEPS = 0.005, 1200
# The lowest and highest it may try, and where it starts
TRIED = {
    "kt": (1.5, 2.2, 3.0),
    "ohms": (2.5, 4.0, 6.0),
    "inertia": (0.012, 0.02, 0.045),
    "top_speed": (4.5, 4.9, 5.4),
    "delay": (0.001, 0.003, 0.015),
    "friction": (0.0, 0.05, 0.3),
    "start_friction": (0.0, 0.05, 0.3),
    "drag": (0.0, 0.05, 0.2),
    "loss": (0.0, 0.3, 0.6),
    "loss_square": (0.0, 0.03, 0.4),
    "creep": (0.02, 0.04, 0.6),
}
LOW, START, HIGH = np.array(list(TRIED.values())).T
CROOKED = np.radians(5)  # an arm may be screwed on this far from straight. Found for each set-up along the way
# What the recordings can't tell: N·m a C018 held on a scale, and A it took. Share of the voltage, value, how exactly
HELD = [(0.97, 3.3, 0.3), (0.5, 2.16, 0.15)]
TOOK = [(0.97, 2.8, 0.12), (0.25, 0.75, 0.04)]


class Recordings:
    """All of them side by side, one column each."""

    def __init__(self):
        self.logs = [*king(), *vato()]
        at = np.round(np.arange(STEPS) * DT / SIM_DT).astype(int)
        for name in ("angle", "goal", "on"):
            setattr(self, name, np.stack([log[name][np.minimum(at, len(log[name]) - 1)] for log in self.logs], 1).astype(float))
        for name in ("p", "volts", "limit", "load", "inertia", "fitted"):
            setattr(self, name, np.array([log[name] for log in self.logs]))
        self.source = np.array([log["source"] for log in self.logs])
        self.dropped = np.array([log["what"] == "lift_and_drop" for log in self.logs])
        self.setups = sorted({log["folder"] for log in self.logs if log["load"] > 0.01})
        self.setup = np.array([self.setups.index(log["folder"]) if log["load"] > 0.01 else -1 for log in self.logs])


def swing(servo: Servo, all: Recordings, crooked: np.ndarray, see: np.ndarray) -> np.ndarray:
    """The angles this servo goes through in every recording that see picks."""
    p, volts, limit, load, inertia = (each[see] for each in (all.p, all.volts, all.limit, all.load, all.inertia))
    goal, on = all.goal[:, see], all.on[:, see]
    off = np.append(crooked, 0.0)[all.setup[see]]
    late, part = divmod(servo.delay / DT, 1)
    steps = np.arange(STEPS)
    goal = (1 - part) * goal[np.maximum(steps - int(late), 0)] + part * goal[np.maximum(steps - int(late) - 1, 0)]
    angle = all.angle[0, see].copy()
    aim, speed, faster, found = angle.copy(), np.zeros(len(p)), np.zeros(len(p)), np.empty(goal.shape)
    stiffness, top, whole = servo.stiffness(p, volts), servo.most(1.0, volts) * np.minimum(limit, servo.full_duty) / servo.full_duty, inertia + servo.inertia
    for i in range(STEPS):
        found[i] = angle
        aim += np.clip(goal[i] - aim, -servo.top_speed * DT, servo.top_speed * DT)
        to, extra = servo.nudge(aim, angle, volts, stiffness)
        motor = on[i] * (np.clip(stiffness * (to - angle) + extra, -top, top) - servo.braking * speed)
        weight = -load * np.sin(angle + off)
        rubs = servo.held_back(np.clip(weight - inertia * faster, -6, 6), speed) + servo.drag * np.abs(speed)
        stops = whole / DT * speed + motor + weight  # N·m that would bring it to rest within this step
        faster = (motor + weight - np.sign(stops) * np.minimum(np.abs(stops), rubs)) / whole
        speed = speed + faster * DT
        angle = angle + speed * DT
    return found


def holds(servo: Servo, share: float, volts=12.0) -> float:
    """N·m it can just hold still, after what its gears lose."""
    loads = np.linspace(0, 6, 3001)
    kept = servo.most(1.0, volts) * share / servo.full_duty - servo.held_back(loads, 0.0) >= loads
    return loads[kept].max() if kept.any() else 0.0


def unpack(x: np.ndarray) -> tuple[Servo, np.ndarray]:
    x = np.clip(x, 0, 1)
    values = LOW + (HIGH - LOW) * x[: len(TRIED)]
    return replace(Servo(), **dict(zip(TRIED, map(float, values)))), CROOKED * (2 * x[len(TRIED) :] - 1)


def cost(x: np.ndarray) -> float:
    servo, crooked = unpack(x)
    off = np.minimum(np.degrees(np.abs(swing(servo, ALL, crooked, SEE) - ALL.angle[:, SEE])), 6.0).mean(0)
    source, dropped = ALL.source[SEE], ALL.dropped[SEE]
    total = 0.0
    for name in ("king", "vato"):
        total += off[(source == name) & ~dropped].mean() + 0.15 * off[(source == name) & dropped].mean()
    total += 0.01 * sum(((holds(servo, share) - value) / exactly) ** 2 for share, value, exactly in HELD)
    total += 0.01 * sum(((share * 12 / servo.ohms - value) / exactly) ** 2 for share, value, exactly in TOOK)
    return total + 10 * np.sum((x - np.clip(x, 0, 1)) ** 2)


def begin(part: bool):
    global ALL, SEE
    ALL = Recordings()
    SEE = np.flatnonzero(ALL.fitted) if part else np.arange(len(ALL.logs))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--part", action="store_true")
    parser.add_argument("--tries", type=int, default=9000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    begin(args.part)
    x = np.concatenate([(START - LOW) / (HIGH - LOW), np.full(len(ALL.setups), 0.5)])
    search = cma.CMAEvolutionStrategy(x, 0.08, {"seed": args.seed, "maxfevals": args.tries, "popsize": 24, "verbose": -9})
    print(len(ALL.logs), "recordings,", len(SEE), "of them to learn from", flush=True)
    with ProcessPoolExecutor(args.jobs, initializer=begin, initargs=(args.part,)) as pool:
        while not search.stop():
            tries = search.ask()
            search.tell(tries, list(pool.map(cost, tries, chunksize=4)))
            if search.countiter % 50 == 0:
                print(f"  {search.countevals} tries, {search.result.fbest:.3f}", flush=True)

    servo, crooked = unpack(search.result.xbest)
    print(f"\n{'':16}{'found':>8}{'servo.py':>10}")
    for name in TRIED:
        print(f"{name:16}{getattr(servo, name):8.4f}{getattr(Servo(), name):10.4f}")
    print("\nholds at 12 V", ", ".join(f"{holds(servo, share):.2f} N·m with {share:.0%} of the voltage (measured {value})" for share, value, _ in HELD))
    every = np.arange(len(ALL.logs))
    off = np.degrees(np.abs(swing(servo, ALL, crooked, every) - ALL.angle)).mean(0)
    print("\ndegrees off on average, without the drops with the power off:")
    for name in ("king", "vato"):
        for seen in (True, False):
            some = off[(ALL.source == name) & ~ALL.dropped & (np.isin(every, SEE) == seen)]
            if len(some):
                print(f"  {name}, {'learned from' if seen else 'never seen'}: {some.mean():.2f} ({len(some)} recordings)")


if __name__ == "__main__":
    main()
