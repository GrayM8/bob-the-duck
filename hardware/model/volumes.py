"""Writes the volume of every printed frame part of the trunk into parts/trunk.py, after a shape has changed. Its weight comes from that.

    uv run volumes.py

After it: uv run simulation.py --write, then printing.py and wiring.py, so that everything counts with the new weights.
"""

import re
from pathlib import Path

from parts import trunk

FILE = Path(__file__).parent / "parts" / "trunk.py"
BY_HAND = "button_key", "light_bar", "button_housing"  # too small for one digit after the point


def main():
    text = FILE.read_text(encoding="utf-8")
    for name in trunk.PARTS:
        if name in BY_HAND:
            continue
        volume = round(trunk.shape(name).volume / 1000, 1)
        written = re.escape(re.sub("^(left|right)_", "{side}_", name))  # left and right share one line
        line = re.compile(rf'("{written}": _printed\(.*, )([0-9.]+)(\),?\n)')
        if not (found := line.search(text)):
            raise SystemExit(f"{name} has {volume} cm3, but {FILE.name} has no line for it")
        if float(found[2]) != volume:
            print(f"{name}: {found[2]} -> {volume} cm3")
            text = line.sub(rf"\g<1>{volume}\g<3>", text)
    FILE.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
