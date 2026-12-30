"""How far each servo's ground rises above the board's while Bob walks, falls and gets up, and what the cables carry.

    cd training && uv run python ../hardware/power-board/ground_rise.py

A leg has two cables: one for its three hip servos, one for knee and ankle. Over 0.6 V an answer can be misread.
The currents come from training/currents.py. The ohms are guesses: README.md, test 5, says how to measure them.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "training"))
import currents  # noqa: E402
from judge import COMMANDS, Setup  # noqa: E402
from sim import GETUP, JOINTS, WALK  # noqa: E402

AWG22, AWG26 = 53e-6, 134e-6  # ohm for each mm
HOP, KNEE, ANKLE = 150, 450, 110  # mm: a servo's own cable, board to knee, knee to ankle
TRIES = 24


def rises(cables) -> np.ndarray:
    """Volts at servo a for one ampere at servo b. cables: (from, to, ohm), 0 is the board, 1 to 5 the servos from the hip down."""
    net = np.zeros((6, 6))
    for a, b, ohm in cables:
        net[[a, b], [a, b]] += 1 / ohm
        net[[a, b], [b, a]] -= 1 / ohm
    return np.linalg.inv(net[1:, 1:])


def layouts(contact: float) -> dict:
    """contact: ohm of one plug's contact."""
    def leg(own):
        return [(i, i + 1, HOP * own + 2 * contact) for i in range(3)] + [(0, 4, KNEE * AWG22 + 2 * contact), (4, 5, ANKLE * AWG22 + 2 * contact)]

    extra = [(0, 3, 250 * AWG22 + 2 * contact), (0, 5, 550 * AWG22 + 2 * contact)]
    return {
        "as planned": leg(AWG26),
        "hip servos' cables in 22 AWG": leg(AWG22),
        "ground wire to the third hip servo": leg(AWG26) + extra[:1],
        "ground wire to the ankle too": leg(AWG26) + extra,
    }


def play() -> dict[str, list[np.ndarray]]:
    """What each leg's servos take, in A, 500 times a second."""
    setup = {"servo": "measured", "volts": 12.6, "head": 200, "foot": 6}
    walking, rising = Setup(str(WALK), str(GETUP), **setup), Setup(str(WALK), str(GETUP), **setup | {"limit": 80}, getup_limit=60)
    tasks = {name: [(walking, "walk", COMMANDS[name])] for name in ("forward 0.25", "forward 0.50", "turning left")}
    tasks |= {kind: list(zip(repeat(walking), repeat(kind), range(TRIES))) for kind in ("foot caught", "shoved over")}
    tasks["getup"] = list(zip(repeat(rising), repeat("getup"), range(TRIES)))
    legs = [[JOINTS.index(joint) for joint in currents.CHAINS[side]] for side in ("left leg", "right leg")]
    with ProcessPoolExecutor(4) as pool:
        return {name: [run["amps"][:, leg] for run in pool.map(currents.scene, tries) for leg in legs] for name, tries in tasks.items()}


def main():
    found = play()
    print("A in each cable: average (rms), highest over 1 s, 0.1 s, 20 ms")
    for name, runs in found.items():
        print(f"{name:14}", end="")
        for title, part in (("hip servos", slice(0, 3)), ("knee and ankle", slice(3, 5))):
            amps = [run[:, part].sum(1) for run in runs]
            most = [max(np.sqrt((a**2).mean()) for a in amps), *(max(currents.smooth(a, t).max() for a in amps) for t in (1, 0.1, 0.02))]
            print(f"  {title}", *(f"{a:.2f}" for a in most), end="")
        print()
    for contact in (0.008, 0.020):
        print(f"\nHighest ground rise in V with {contact * 1000:.0f} milliohm in each contact: hip servos, knee and ankle")
        print(" " * 36 + "".join(f"{name:>14}" for name in found))
        for title, cables in layouts(contact).items():
            net = rises(cables)
            most = [np.concatenate([run @ net for run in runs]).max(0) for runs in found.values()]
            print(f"{title:36}" + "".join(f"{m[:3].max():9.2f}{m[3:].max():5.2f}" for m in most) + f"   {net[2, 2]:.2f} and {net[4, 4]:.2f} ohm at the ends")


if __name__ == "__main__":
    main()
