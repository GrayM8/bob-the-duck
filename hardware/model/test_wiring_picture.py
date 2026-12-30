"""The wiring picture has to show the robot as it is."""

from PIL import Image

import wiring_picture


def test_no_wire_or_part_is_missing():
    wiring_picture.check()


def test_the_saved_picture_is_up_to_date():
    saved = Image.open(wiring_picture.PICTURE).info.get("Mark")
    assert saved == wiring_picture.mark(), "run `uv run wiring_picture.py` and commit wiring.png"
