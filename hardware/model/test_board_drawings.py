"""The drawings to solder the head's little boards by have to show the boards as they are."""

import pytest
from PIL import Image

import board_drawings


@pytest.mark.parametrize("path", board_drawings.DRAWINGS, ids=lambda path: path.stem)
def test_the_saved_drawing_is_up_to_date(path):
    assert Image.open(path).info.get("Mark") == board_drawings.DRAWINGS[path]().mark(), "run `uv run board_drawings.py` and commit the pictures"
