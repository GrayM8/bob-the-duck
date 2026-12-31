"""What do his servos take from the battery on a usual day, and where does it go? On his soft sole, simulated.

    uv run day_current.py                     # the walk in use
    uv run day_current.py a.onnx b.onnx
    uv run day_current.py --period 0.58       # with slower steps

Three parts: what the servos take for only being switched on, what heats their motors, and what moves him. The day is
a guess: 40 % standing, the rest walking about as he does while he wanders. The head's computer isn't in it, it takes
about 10 W more.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from judge import WALK, Setup, robot_for
from sim import TICK

# What he is told (m/s ahead, m/s to the left, rad/s to the left), and its share of the day.
DAY = {
    "standing": ((0, 0, 0), 0.40),
    "0.10 ahead": ((0.10, 0, 0), 0.25),
    "0.15 ahead": ((0.15, 0, 0), 0.15),
    "a curve": ((0.15, 0, 0.5), 0.10),
    "turning": ((0, 0, 0.5), 0.05),
    "0.25 ahead": ((0.25, 0, 0), 0.05),
}
SETTLES, LASTS = 3.0, 11.0  # s
STARTS = 3
PAIRS = {"hip turn": "hip_yaw", "hip side": "hip_roll", "hip swing": "hip_pitch", "knee": "knee", "ankle": "ankle"}


def drive(task) -> dict:
    """Mean A of all servos, and W for each: heating its motor, and moving."""
    walk, period, way, seed = task
    bob = robot_for(Setup(walk, None, servo="measured", sole="v2.1", period=period))
    bob.reset()
    bob.data.qvel[:2] = np.random.default_rng(seed).normal(0, 0.05, 2)
    if way == "standing":  # he always comes to it from walking
        bob.drive(0.15, 0, 0.2 * seed)
        for _ in range(200):
            bob.tick()
    bob.drive(*DAY[way][0])
    names = [bob.model.actuator(i).name for i in range(bob.model.nu)]
    ours = [i for i, name in enumerate(names) if "antenna" not in name]  # those hang on the head's 5 V
    servos, once, seen = bob.servos, bob.servos.step, []

    def step():
        servo, amps, speed = servos.servo, servos.servo.amps(servos.motor())[ours], servos.data.qvel[servos.dof][ours]
        heat, moving = amps**2 * servo.ohms, servo.kt * speed * amps
        seen.append(((heat + moving).sum() / servos.volts + servo.idle_amps * len(ours), servos.volts, heat, moving))
        once()

    servos.step, ahead = step, []
    for i in range(round((SETTLES + LASTS) / TICK)):
        bob.tick()
        if i * TICK < SETTLES:
            seen.clear()
        else:
            ahead.append(bob.data.qvel[:2] @ [np.cos(bob.heading), np.sin(bob.heading)])
    amps, volts, heat, moving = (np.mean([one[i] for one in seen], axis=0) for i in range(4))
    return {"amps": amps, "volts": volts, "heat": heat, "moving": moving, "names": [names[i] for i in ours], "ahead": np.mean(ahead), "fell": bob.fallen}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walks", nargs="*", default=[str(WALK)])
    parser.add_argument("--period", type=float, help="s for one left and one right step")
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.jobs) as pool:
        for walk in args.walks:
            tasks = [(str(Path(walk).resolve()), args.period, way, seed) for way in DAY for seed in range(STARTS)]
            got, amps = iter(pool.map(drive, tasks)), {}
            print(f"\n{Path(walk).name}\n{'':12}    A      W   switched on   heat   moving   of it: " + "  ".join(f"{pair:>9}" for pair in PAIRS))
            for way in DAY:
                runs = [next(got) for _ in range(STARTS)]
                mean = {key: np.mean([run[key] for run in runs], axis=0) for key in ("amps", "volts", "heat", "moving", "ahead")}
                amps[way], total = mean["amps"], mean["amps"] * mean["volts"]
                heat, moving = mean["heat"].sum(), mean["moving"].sum()
                each = [sum((mean["heat"] + mean["moving"])[i] for i, name in enumerate(runs[0]["names"]) if name.endswith(joint) and not name.startswith("head")) for joint in PAIRS.values()]
                print(
                    f"{way:12} {amps[way]:4.2f} {total:6.1f} {total - heat - moving:13.1f} {heat:6.1f} {moving:8.1f}          "
                    + "  ".join(f"{watts:9.1f}" for watts in each)
                    + (f"   {mean['ahead']:.2f} m/s" if DAY[way][0][0] else "")
                    + ("   FELL" if any(run["fell"] for run in runs) else "")
                )
            walking = 1 - DAY["standing"][1]
            day = sum(amps[way] * share for way, (_, share) in DAY.items())
            print(f"His day: {day:.2f} A. While he walks: {(day - amps['standing'] * (1 - walking)) / walking:.2f} A")


if __name__ == "__main__":
    main()
