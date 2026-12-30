"""How far each servo's ground rises above the board's while Bob walks, gets stuck, falls and gets up, and what the cables carry.

    cd training && uv run python ../hardware/power-board/ground_rise.py

A leg has two cables: one for its three hip servos, one for knee and ankle. The neck has one for its four, and a ground
wire of its own to the last one. Over 0.6 V an answer can be misread. The currents come from training/currents.py.
The ohms are guesses: README.md, test 5, says how to measure them.

"leg" is the way we decided against: all five servos of a leg in one chain, with a cable to each end. The last two rows
show what happens when one of its two plugs works loose, which nobody would notice.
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
THIGH, FAR_END = 200, 550  # mm: third hip servo to knee, board to ankle
TO_HIP, TO_NECK = 250, 450  # mm: an extra ground wire from the board to the third hip servo, to the last neck servo
TRIES = 24
CHAINS = {"hip": ("leg", [0, 1, 2]), "knee": ("leg", [3, 4]), "neck": ("neck", [0, 1, 2, 3]), "leg": ("leg", [0, 1, 2, 3, 4])}


def rises(cables, servos: int) -> np.ndarray:
    """Volts at servo a for one ampere at servo b. cables: (from, to, ohm), 0 is the board, then the servos, then joints in a wire."""
    size = 1 + max(max(a, b) for a, b, _ in cables)
    net = np.zeros((size, size))
    for a, b, ohm in cables:
        net[[a, b], [a, b]] += 1 / ohm
        net[[a, b], [b, a]] -= 1 / ohm
    return np.linalg.inv(net[1:, 1:])[:servos, :servos]


def layouts(plug: float) -> dict:
    """The ways to wire each chain. plug: ohm of one plug's contact. An extra ground wire is soldered to the board."""
    def chain(count, own):
        return [(i, i + 1, HOP * own + 2 * plug) for i in range(count)]

    spliced = [(0, 1, HOP * AWG26 + 2 * plug), (1, 2, HOP * AWG26 + 2 * plug), (2, 4, HOP * AWG26 + plug), (4, 3, plug), (0, 4, TO_HIP * AWG22)]
    whole = chain(3, AWG26) + [(3, 4, THIGH * AWG22 + 2 * plug), (4, 5, ANKLE * AWG22 + 2 * plug)]
    far_end = (0, 5, FAR_END * AWG22 + 2 * plug)
    return {
        "hip": {
            "as planned": chain(3, AWG26),
            "cables in 22 AWG": chain(3, AWG22),
            "ground wire to the last servo's free socket": chain(3, AWG26) + [(0, 3, TO_HIP * AWG22 + plug)],
            "the same, joined to the last cable's ground": spliced,
        },
        "knee": {
            "as planned": [(0, 1, KNEE * AWG22 + 2 * plug), (1, 2, ANKLE * AWG22 + 2 * plug)],
            "ground wire to the last servo's free socket": [(0, 1, KNEE * AWG22 + 2 * plug), (1, 2, ANKLE * AWG22 + 2 * plug), (0, 2, FAR_END * AWG22 + plug)],
        },
        "neck": {
            "without the ground wire": chain(4, AWG26),
            "cables in 22 AWG": chain(4, AWG22),
            "as planned, ground wire 22 AWG": chain(4, AWG26) + [(0, 4, TO_NECK * AWG22 + plug)],
            "ground wire 26 AWG": chain(4, AWG26) + [(0, 4, TO_NECK * AWG26 + plug)],
        },
        "leg": {
            "one chain, fed from both ends": whole + [far_end],
            "the same, plug at the ankle loose": whole,
            "the same, plug at the hip loose": whole[1:] + [far_end],
        },
    }


def play() -> dict[str, dict[str, list[np.ndarray]]]:
    """What each servo of a leg and of the neck takes, in A, 500 times a second."""
    setup = {"servo": "measured", "volts": 12.6}
    walking, rising = Setup(str(WALK), str(GETUP), **setup), Setup(str(WALK), str(GETUP), **setup | {"limit": 80}, getup_limit=60)
    tasks = {name: [(walking, "walk", COMMANDS[name])] for name in ("forward 0.25", "forward 0.50", "turning left")}
    tasks |= {kind: list(zip(repeat(walking), repeat(kind), range(TRIES))) for kind in ("at furniture", "foot caught", "shoved over")}
    tasks["getup"] = list(zip(repeat(rising), repeat("getup"), range(TRIES)))
    ids = {part: [JOINTS.index(joint) for joint in joints] for part, joints in currents.CHAINS.items()}
    with ProcessPoolExecutor(4) as pool:
        found = {name: list(pool.map(currents.scene, tries)) for name, tries in tasks.items()}
    return {name: {"leg": [run["amps"][:, ids[side]] for run in runs for side in ("left leg", "right leg")], "neck": [run["amps"][:, ids["neck"]] for run in runs]}
            for name, runs in found.items()}


def main():
    found = play()
    print("A in each cable: average (rms), highest over 1 s, 0.1 s, 20 ms")
    for chain, (part, servos) in CHAINS.items():
        for name, runs in found.items():
            amps = [run[:, servos].sum(1) for run in runs[part]]
            most = [max(np.sqrt((a**2).mean()) for a in amps), *(max(currents.smooth(a, t).max() for a in amps) for t in (1, 0.1, 0.02))]
            print(f"{chain:6}{name:14}", *(f"{a:6.2f}" for a in most))
    for plug in (0.008, 0.020):
        print(f"\nHighest ground rise in V with {plug * 1000:.0f} milliohm in each contact")
        print(" " * 52 + "".join(f"{name:>14}" for name in found))
        for chain, ways in layouts(plug).items():
            part, servos = CHAINS[chain]
            for title, cables in ways.items():
                net = rises(cables, len(servos))
                most = [max((run[:, servos] @ net).max() for run in runs[part]) for runs in found.values()]
                print(f"{chain:6}{title:46}" + "".join(f"{v:14.2f}" for v in most) + f"   {net[-1, -1]:.2f} ohm at the last servo")


if __name__ == "__main__":
    main()
