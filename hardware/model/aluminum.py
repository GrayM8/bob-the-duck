# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Would aluminum be better? Judges the hip bracket of two bent sheets and the inner shin plate of 1.6 mm sheet like strength.py does the printed ones.

    uv run --project . ../body/frame/hips_aluminum.py      # draws the bracket
    uv run --project . ../body/frame/legs.py               # draws the shin plate, among others
    uv run aluminum.py                                     # both, about ten minutes

The numbers are in hardware/body/README.md and docs/decisions.md: aluminum gains next to nothing there, and stays bent after a fall.
A margin for metal means: how many times the load it takes before it bends for good.
"""

import argparse
from dataclasses import replace
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import frame_parts as parts

DRAWN = Path(__file__).parents[1] / "body" / "frame" / "_out"
# What they bend at for good, and the share of it that is left for a push that comes millions of times. From the usual tables
SHEET = S.Material("5052-H32", 193, 193, 111, 70000, 70000, (1, 0.98, 0.95), 0.6, nu=0.33, squash=1.0, density=2.68)
PLATE = S.Material("6061-T6", 240, 240, 140, 69000, 69000, (1, 1, 1), 0.4, nu=0.33, squash=1.0, density=2.7)


def hip() -> parts.FramePart:
    """The sheets only touch the hip swing servo in front and at its three screws."""
    printed = parts.ALL["left_hip_bracket"]
    screws = [hold for hold in printed.holds["left_hip_pitch"] if isinstance(hold, S.Screw)]
    return replace(printed, holds=printed.holds | {"left_hip_pitch": [*screws, S.Contact((0.05, 90, 0), (1, 0, 0), (1, 14, 12.3))]})


def shin() -> parts.FramePart:
    """Held by the knee's horn, the two screws of the spacer, and the two that go through the plate and its printed cup into the ankle servo."""
    printed = parts.ALL["right_shin_inner_plate"]
    servo = [S.Screw((x, -72.15, -128.37), (0, 1, 0), 1.25, 2.4, 4.0, 6e4) for x in (-24.81, -45.31)]
    return replace(printed, holds={"right_knee": printed.holds["right_knee"], "leg": [*printed.holds["leg"][:2], *servo]})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", nargs="*", choices=["hip", "shin", []], help="hip, shin or both")
    args = parser.parse_args()
    tries = {
        "hip": ("left_hip_bracket of bent sheets", hip(), "left_hip_bracket_aluminum.step", SHEET),
        "shin": ("right_shin_inner_plate of sheet", shin(), "right_shin_metal_plate.step", PLATE),
    }
    for which in args.part or tries:
        name, part, file, metal = tries[which]
        if not (DRAWN / file).exists():
            raise SystemExit(f"{file} isn't drawn yet: see the top of this file.")
        S.MATERIALS[metal.name], parts.ALL[name] = metal, part
        S.report(name, S.judge(name, DRAWN / file, metal.name, temp=23, size=3, fine=0.9, picture=False, infill=1))


if __name__ == "__main__":
    main()
