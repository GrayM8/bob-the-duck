"""The plastics the printed parts are made of, and how heavy they are. Which part gets which, and why, is in
docs/decisions.md. The numbers behind it are in LOADS.md."""

import json
from functools import cache
from pathlib import Path

NYLON, ASA, SOFT_TPU, TPU, CLEAR = "carbon nylon (PA612-CF15)", "ASA", "TPU 85A", "TPU 95A", "clear PETG"
FILAMENT = {NYLON: 1.03, ASA: 1.07, SOFT_TPU: 1.20, TPU: 1.21, CLEAR: 1.27}  # g/cm3
FILLED = {NYLON: 0.957, ASA: 0.938, SOFT_TPU: 0.955, TPU: 0.965, CLEAR: 0.914}  # how much of a solid print is plastic, as the slicer lays it. The rest is air between its lines
WEIGHT = {plastic: FILAMENT[plastic] * FILLED[plastic] for plastic in FILAMENT}  # g for each cm3 of a solid print
SLICED = Path(__file__).parents[1] / "slicer" / "sliced.json"


@cache
def sliced() -> dict[str, dict]:
    """What the slicer found out about every printed part. slicing.py writes it."""
    return json.loads(SLICED.read_text(encoding="utf-8")) if SLICED.exists() else {}


def cover(id: str) -> float:
    """What one of the covers weighs. They aren't printed solid, so only the slicer knows. A cover it hasn't seen yet weighs
    nothing, and test_slicing.py says so."""
    return round(sliced().get(id, {}).get("grams", 0.0), 1)
