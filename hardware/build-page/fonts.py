# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["brotli==1.2.0", "fonttools==4.63.0"]
# ///
"""Writes the two fonts of the build page into fonts.css, with only the letters it uses. Run it when check.py
says a letter is missing, and build_page.py again after it.

    uv run fonts.py Inter.ttf SpaceGrotesk.ttf

Get the files with all weights in one ("variable") from github.com/google/fonts, in ofl/inter and
ofl/spacegrotesk. Their license is in LICENSES/OFL-1.1.txt.
"""

import base64
import html
import io
import re
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FACES = Path(__file__).parent / "fonts.css"
PAGE = Path(__file__).parent / "_out" / "index.html"  # what build_page.py made
FONTS = (  # name, and what the page uses of it
    ("Inter", {"opsz": 14, "wght": (400, 600)}),
    ("Space Grotesk", {"wght": (600, 700)}),
)


def small(file: str, limits: dict, letters: str) -> tuple[bytes, set[str]]:
    """The font with only these letters and weights, and the letters it doesn't have."""
    options = subset.Options()
    options.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk", "tnum"]
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # keeps the credits and the license
    options.notdef_outline = True
    font = TTFont(file)
    cutter = subset.Subsetter(options)
    cutter.populate(text=letters)
    cutter.subset(font)
    saved = io.BytesIO()
    font.save(saved)
    saved.seek(0)
    font = instantiateVariableFont(TTFont(saved), limits)
    missing = {letter for letter in letters if ord(letter) not in font.getBestCmap()}
    font.flavor = "woff2"
    done = io.BytesIO()
    font.save(done)
    return done.getvalue(), missing


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    page, faces = PAGE.read_text(encoding="utf-8"), FACES.read_text(encoding="utf-8")
    words = re.sub(r"base64,[^)]+", "", page)
    letters = "".join(sorted(c for c in set(html.unescape(words)) | set(map(chr, range(32, 127))) if c.isprintable() or c == "\u00a0"))
    for (name, limits), file in zip(FONTS, sys.argv[1:], strict=True):
        data, missing = small(file, limits, letters)
        place = rf'(font-family:"{name}";[^}}]*?base64,)[^)]+'
        faces, count = re.subn(place, lambda m: m[1] + base64.b64encode(data).decode(), faces, count=1)
        if not count:
            sys.exit(f"fonts.css has no place for {name}.")
        print(f"{name}: {len(data) / 1000:.0f} kB" + (f", but it has no {' '.join(sorted(missing))}" if missing else ""))
    FACES.write_text(faces, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
