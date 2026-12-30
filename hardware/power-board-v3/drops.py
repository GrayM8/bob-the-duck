# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.4.1", "scipy==1.17.0", "matplotlib==3.10.8", "shapely==2.1.2"]
# ///
"""Follows the strong currents through board v3's real copper: volts lost, and how hot it gets.

    uv run drops.py         after build_board.py. Draws _out/heat.png too

The arithmetic is the shelved board's ../power-board/heat.py. Copper 1 ounce on both sides, as OSH Park makes it.
"""

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.append(str(HERE.parent / "power-board"))
import heat  # noqa: E402

heat.OUT = HERE / "_out"
SPLIT = {"J3": 1.0, "J4": 1.0, "J5": 1.0, "J6": 1.0, "J7": 1.0}  # A for each servo cable: a hip's share while walking
HEAD, CHARGER = 2.0, 2.0
SERVOS = sum(SPLIT.values())
heat.PINS |= {"in": ("1", "5", "6"), "out": ("4", "11", "12"), "46": ("4", "6")}
STEADY = {
    "VBAT": {("J1", "1"): SERVOS + HEAD, ("F1", "1"): -SERVOS - HEAD},
    "VF": {("F1", "2"): SERVOS + HEAD, ("U1", "in"): -SERVOS - HEAD},
    "VQ": {("U1", "out"): SERVOS + HEAD, ("Q1", "3"): -SERVOS, ("J2", "12"): -HEAD},
    "VS": {("Q1", "2"): SERVOS, **{(f"F{j[1]}", "1"): -a for j, a in SPLIT.items()}},
    **{f"V_{j}": {(f"F{j[1]}", "2"): a, (j, "2"): -a} for j, a in SPLIT.items()},
    "GND": {("J1", "2"): -SERVOS - HEAD, ("J2", "34"): HEAD, **{(j, "1"): a for j, a in SPLIT.items()}},
}
CHARGING = {"CHG_IN": {("J8", "3"): CHARGER, ("D2", "2"): -CHARGER}, "CHG_A": {("D2", "1"): CHARGER, ("Q3", "3"): -CHARGER}, "VF": {("Q3", "2"): CHARGER, ("F1", "2"): -CHARGER},
            "GND": {("J8", "46"): -CHARGER, ("J1", "2"): CHARGER}}
# Watts in the parts, hot: fuse 10 milliohm with its clips, 2815 25, Q1 30, small fuses 25. D2 drops 0.37 V at 2 A when hot, from its curve
PARTS = {"F1": 0.49, "U1": 1.2, "Q1": 0.75, **{f"F{j[1]}": 0.025 * a**2 for j, a in SPLIT.items()}}
PARTS_CHARGING = {"D2": 0.75, "Q3": 0.35, "F1": 0.04}

if __name__ == "__main__":
    board = heat.Board()
    heat.report(board, f"{SERVOS:.0f} A for the servos and {HEAD:.0f} A for the head without a break", STEADY, PARTS)
    print(f"  while walking, with 1.6 A for the servos and 1.5 A for the head, about {(3.1 / (SERVOS + HEAD)) ** 2:.0%} of these degrees")
    heat.report(board, f"Charging with {CHARGER:.0f} A, robot off", CHARGING, PARTS_CHARGING)
