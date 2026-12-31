# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.4.1"]
# ///
"""Calculates what happens to the battery when nobody presses the key on his back, down to the last drop.

    uv run empty.py                # with the limits in robot/power_board.toml
    uv run empty.py 10.0 9.5       # sits and lets go at these volts instead

Nothing here is measured on our parts. The cells' curve is read off a chart that somebody measured, and the watts in the
head are from ../power-board/review/head-5v.md, partly guesses. So take the hours as "about".
"""

import sys
import tomllib
from pathlib import Path

import numpy as np

# LG MJ1: Ah taken out, and the volts it then has at 0.2 A. From the chart at https://lygte-info.dk/review/batteries2012/LG%2018650%20MJ1%203500mAh%20(Green)%20UK.html
# The last point: LG promises 3.35 Ah down to 2.5 V, and that chart stops at 2.8.
TAKEN = [0, 0.17, 0.65, 1.0, 1.3, 1.66, 2.12, 2.33, 2.47, 2.67, 2.76, 2.88, 2.98, 3.07, 3.15, 3.20, 3.22, 3.30]
VOLTS = [4.2, 4.1, 4.0, 3.9, 3.8, 3.7, 3.6, 3.55, 3.5, 3.45, 3.4, 3.3, 3.2, 3.1, 3.0, 2.9, 2.82, 2.5]
FULL = 0.17  # Ah already missing when he comes off the charger, which stops at about 4.1 V for each cell
CELLS = 0.19  # ohm, all three: the same chart at 3 A
WIRES = 0.05  # ohm: protection, plug, fuse and board. A guess
TO_SERVOS = 0.05  # ohm to the best placed servo, whose volts the program reads
STOPS = 2.5  # V for each cell: usual for the protection in such packs, the shop doesn't say. At the same time what LG allows

REGULATOR = 0.88  # how much of the power comes out of it
KEY = 0.012  # A as long as the key is in: 4 for the main switch, 5 for the timer's 5 V, 2 for the light, 1 other
HEAD = 9.0  # W at 5 V: computer 5, depth camera 1.5, hearing 1.25, eyes 1
HEARING, EYES, ANTENNAS = 1.25, 1.0, 0.25  # W that stay on when the computer is off, because they hang on the regulator
COMPUTER_OFF, COMPUTER_HALTED = 0.12, 1.39  # W with and without POWER_OFF_ON_HALT=1, Raspberry Pi's own numbers
WALKING, SITTING = 18.4, 7.0  # W into the servos: 1.7 A with walk v3.2 at 0.25 m/s on his soft sole, 2.0 on a hard floor. And 0.6 A. Simulated
PROTECTION = 30e-6  # A that it takes for itself. A guess
BY_ITSELF = 0.02 * 3.4 / 30 / 24  # A, 2 % of it a month. Usual
HARM = 0.08 * 3.35  # Ah below empty: from there on copper dissolves in a cell, by a study of similar ones: https://www.ornl.gov/publication/effects-short-term-over-discharge-cycling-performance-commercial-21700-lithium-ion


def at_rest(taken: float) -> float:
    return float(np.interp(taken, TAKEN, VOLTS))


def drain(taken: float, watts: float, amps: float = 0.0, to_servos: float = 0.0, until=lambda cell, pack, read: False, most: float = 1e9) -> tuple[float, float]:
    """Takes so many watts and amps out until a condition is met, or for the hours in most. Returns hours, and Ah taken."""
    hours, step = 0.0, 1 / 3600
    while hours < most:
        rest = 3 * at_rest(taken)
        pack = rest
        for _ in range(4):
            now = watts / pack + amps
            pack = rest - now * (CELLS + WIRES)
        cell = (rest - now * CELLS) / 3
        if cell <= STOPS or taken >= TAKEN[-1] or until(cell, pack, pack - to_servos / pack * TO_SERVOS):
            break
        taken, hours = taken + now * step, hours + step
    return hours, taken


def main(sits: float, lets_go: float):
    left = lambda taken: f"{100 * (TAKEN[-1] - taken) / (TAKEN[-1] - FULL):3.0f} %"
    say = lambda what, hours, taken: print(f"{what:62} {hours:7.2f} h   {3 * at_rest(taken):5.1f} V at rest   {left(taken)} left")
    head = HEAD / REGULATOR
    print(f"He sits at {sits} V and lets go at {lets_go} V, as the servos read it.\n")
    say("or stands all the time until he sits down", *drain(FULL, SITTING + head, KEY, SITTING, lambda cell, pack, read: read < sits))
    hours, taken = drain(FULL, WALKING + head, KEY, WALKING, lambda cell, pack, read: read < sits)
    say("walks all the time until he sits down", hours, taken)
    hours, taken = drain(taken, SITTING + head, KEY, SITTING, lambda cell, pack, read: read < lets_go)
    say("sits until he lets go", hours, taken)
    hours, forgotten = drain(taken, head, KEY)
    say("  if the computer just ran on: the protection cuts it off", hours, forgotten)
    hours, taken = drain(taken, head, KEY, most=1 / 60)
    say("a minute later the computer is off", hours, taken)
    print("\nThen, with the key still in, until the protection cuts everything off:")
    others = HEARING + EYES + ANTENNAS
    for what, watts in (
        ("  computer only halted, hearing, eyes and antennas on", others + COMPUTER_HALTED),
        ("  computer really off, hearing, eyes and antennas on", others + COMPUTER_OFF),
        ("  the same, eyes asleep", others - 0.9 * EYES + COMPUTER_OFF),
        ("  the whole head cut off, only the key's 12 mA", 0.0),
    ):
        hours, end = drain(taken, watts / REGULATOR, KEY)
        say(what, hours, end)
    days = HARM / (PROTECTION + BY_ITSELF) / 24
    print(f"\nEmpty and left alone after that: about {days:.0f} days until his cells take harm, or {HARM / (3 * (PROTECTION + BY_ITSELF)) / 24:.0f} if they lose three times as much.")
    itself = 0.15e-3  # A, for a TL431 with its resistors
    spared = TAKEN[-1] - np.interp(-3.0, [-v for v in VOLTS], TAKEN)
    print(f"A small cutoff in the key's wire that opens at 9 V would add {spared / (itself + BY_ITSELF) / 24:.0f} days.")


if __name__ == "__main__":
    limits = tomllib.loads((Path(__file__).parents[2] / "robot" / "power_board.toml").read_text(encoding="utf-8"))["battery"]
    main(*(map(float, sys.argv[1:3]) if len(sys.argv) > 2 else (limits["sit_below"], limits["let_go_below"])))
