"""Gets the falls that every frame part is judged on. They are too large for the repo, so they lie in a release on GitHub.

    uv run fetch_falls.py

They are 859 falls with 749 get-ups and 473 walks and shoves, from two recordings of 31 December 2026 (LOADS.md says more). It
checks that each file is the right one and puts them where judge_frame.py looks: _out/single_events.json and _out/earlier/.
judge_frame.py does this by itself when they are missing.

To change the set after a new recording (training/measure_loads.py record, then write): pack the files with --pack FOLDER, put them
into a new release, `falls-2`, and copy the lines it prints into RELEASE and FALLS below.
"""

import argparse
import gzip
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

OUT = Path(__file__).parent / "_out"
RELEASE = "https://github.com/GrayM8/bob-the-duck/releases/download/falls-1"
FALLS = {  # name in the release: (where it belongs, its SHA-256)
    "day.json.gz": ("single_events.json", "b9f1b08e62eeda26baa3055ea913e48c65ccf368cb989f77d0294c472ef0baa8"),
    "night.json.gz": ("earlier/the night.json", "3ea024e8a4892aa5248fa4ac805cc8c91293f9d4212eb7306b7988df0808529c"),
}


def unpacked(name: str, data: bytes) -> bytes:
    """The file in it, if it's the one we know."""
    found = hashlib.sha256(data).hexdigest()
    if found != FALLS[name][1]:
        raise ValueError(f"{name} isn't the file it should be: its checksum is {found}")
    return gzip.decompress(data)


def fits(text: bytes) -> bool:
    """Do the newest falls belong to loads.json as it is now?"""
    import loads

    return json.loads(text)["recording"] == loads.recording()


def fetch(out: Path = OUT, source: str = RELEASE) -> bool:
    """Puts every file that is missing into its place. False if the falls are for other loads than loads.json."""
    ready = {}
    for name, (place, _) in FALLS.items():
        if (out / place).exists() and place != "single_events.json":
            continue
        with urllib.request.urlopen(f"{source}/{name}", timeout=60) as answer:
            ready[place] = unpacked(name, answer.read())
    if not fits(ready["single_events.json"]):
        return False
    for place, text in ready.items():
        (out / place).parent.mkdir(parents=True, exist_ok=True)
        part = (out / place).with_suffix(".part")
        part.write_bytes(text)
        part.replace(out / place)
    return True


def pack(folder: Path, out: Path = OUT):
    """The falls as they lie in _out now, ready for a release."""
    folder.mkdir(parents=True, exist_ok=True)
    for file in (out / "single_events.json", *sorted((out / "earlier").glob("*.json"))):
        name = file.stem.replace(" ", "-") + ".json.gz"
        data = gzip.compress(file.read_bytes(), 9, mtime=0)
        (folder / name).write_bytes(data)
        print(f'    "{name}": ("{file.relative_to(out).as_posix()}", "{hashlib.sha256(data).hexdigest()}"),')


def main() -> int:
    parser = argparse.ArgumentParser(description="Gets the falls that every frame part is judged on")
    parser.add_argument("--pack", type=Path, metavar="FOLDER", help="pack the ones in _out for a new release")
    args = parser.parse_args()
    if args.pack:
        pack(args.pack)
        return 0
    if fetch():
        print(f"The falls are in {OUT.name}/, and every checksum is right")
        return 0
    print("These falls were recorded for other loads than loads.json has now, so nothing was changed. See LOADS.md")
    return 1


if __name__ == "__main__":
    sys.exit(main())
