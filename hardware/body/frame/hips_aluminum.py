"""The left hip bracket made of two bent aluminum sheets, 2.5 mm thick, as one solid. We chose the printed one, hips.py; this is to compare.

    uv run --project ../../model hips_aluminum.py     # writes _out/left_hip_bracket_aluminum.step

Then `uv run aluminum.py hip` in ../../model says how strong it is. A front sheet with a flange that the hip swing servo is
screwed to, and a U round the hip side servo.
"""

from build123d import export_step

import hips
from hips import CASE_SCREWS, FACE, FRONT, HERE, HIGH, LEAN, REAR, SWING, across, along, bar, box, flat, plug_way, ring, rod

THICK = 2.54  # 0.1 inch, a stock size
TURN = 65.0  # y of the U's outer face
DENSITY = 2.68  # g/cm3, 5052 aluminum


def sheets():
    side = across([(50.5, HIGH), *ring(10.9, 110, 240, 5), (52.6, -19), (66, -19), (66, -15.4), (FACE + THICK, -15.4), (FACE + THICK, HIGH), (66, HIGH), (66, 19), (56, 19)], -60, 20)
    front = side & box(FRONT, FRONT + THICK, 0, FACE + THICK, -30, 30)
    flange = along([(-32, HIGH), (-32, 10.8), (-20.5, -0.7), (-14.5, -3.8), (-10.8, -9), (-8.5, -15.4), (FRONT + THICK, -15.4), (FRONT + THICK, HIGH)], FACE, FACE + THICK)
    arms = side & (box(FRONT + THICK - 0.01, FRONT + 2 * THICK, 0, TURN, -30, 30) + box(REAR - THICK, REAR, 0, TURN, -30, 30))
    web = box(REAR - THICK, FRONT + 2 * THICK, TURN - THICK, TURN, -19, 19) - box(-25, -17, 55, 70, -8.6, 10)
    shape = front + flange + arms + web
    for x, way in ((REAR, 1), (FRONT, -1)):  # the bends are round inside, as far as the servo allows it
        y = TURN - THICK
        shape += flat([(x - 0.01 * way, y + 0.01), (x + 1.5 * way, y + 0.01), (x + 0.45 * way, y - 0.45), (x - 0.01 * way, y - 1.5)], -19, 19)
    for face, out in ((FRONT, 1), (REAR, -1)):
        reach = sorted((face - out, face + out * 16))
        shape -= bar(*LEAN, 7.6, *reach)
        for dy, dz in ((7, 0), (-7, 0), (0, 7), (0, -7)):
            shape -= bar(LEAN[0] + dy, LEAN[1] + dz, 3.2, *reach)
    shape -= plug_way() + rod(*SWING, 21.2, FACE - 1, 120)
    shape -= box(-50, FRONT, FACE - 0.1, 108.2, -7.8, 7.8) & box(-50, -12, 0, 200, -20, 20)  # the servo's label
    for x, z in CASE_SCREWS:
        shape -= rod(x, z, 2.4, FACE - 1, 120)
    return shape


def main():
    out = HERE / "_out"
    out.mkdir(exist_ok=True)
    solid = sheets()
    assert solid.is_valid and len(solid.solids()) == 1
    export_step(solid, str(out / "left_hip_bracket_aluminum.step"))
    print(f"{solid.volume / 1000:.1f} cm3, {solid.volume / 1000 * DENSITY:.0f} g. The printed one: {hips.bracket().volume / 1000 * 1.03:.0f} g in carbon nylon")


if __name__ == "__main__":
    main()
