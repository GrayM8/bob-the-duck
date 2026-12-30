"""Draws power-board-v3.kicad_sch and our own symbols from design.py and drawing.py, with the shelved board's tools.

    python make_schematic.py <KiCad's symbols folder>
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
import design, drawing  # noqa: E401, E402, F401, ours first: the tools ask for files of the same names

sys.path.insert(0, str(HERE.parent / "power-board"))
sys.modules.pop("make_schematic", None)
import make_schematic as tools  # noqa: E402

tools.HERE, tools.NAME, tools.VERSION, tools.DATE = HERE, "power-board-v3", "3.2", "2026-12-30"

if __name__ == "__main__":
    tools.main(Path(sys.argv[1]))
