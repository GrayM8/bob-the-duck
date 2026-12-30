"""Lists the files of a folder whose contents aren't in our git history, newest first. Run it before you clear a folder.

    python tools/not_in_git.py C:/Temp/scratch                      # a folder on this computer
    python tools/not_in_git.py second-computer:bob --skip libs tmp  # over ssh. It needs python3 there, nothing else
    python tools/not_in_git.py C:/Temp/scratch --folders 2          # only how many there are in each folder, two levels deep
    python tools/not_in_git.py C:/Temp/scratch --pushed             # what only this computer has counts as missing, too

It compares contents, so a file that was renamed or moved still counts as saved. Two files with the same contents are listed once.
"""

import argparse
import hashlib
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

KINDS = "py sh ps1 mjs js ts md txt csv json toml yaml yml log cir kicad_pcb kicad_sch".split()
SKIP = "node_modules .venv site-packages __pycache__ .git .cache wandb".split()


def names(data: bytes) -> list[str]:
    """What git calls these contents, as they are and with Unix line ends."""
    return [hashlib.sha1(b"blob %d\0" % len(text) + text).hexdigest() for text in (data, data.replace(b"\r\n", b"\n"))]


def files(folder: str, kinds: list[str], skip: list[str], most: float) -> list[str]:
    """One line for each file: its two names in git, size, time and path."""
    found = []
    for place, below, here in os.walk(os.path.expanduser(folder)):
        below[:] = [name for name in below if name not in skip]
        for name in here:
            path = os.path.join(place, name)
            try:
                if name.rpartition(".")[2].lower() in kinds and os.path.getsize(path) <= most * 1e6:
                    with open(path, "rb") as file:
                        data = file.read()
                    found.append(" ".join([*names(data), str(len(data)), str(int(os.path.getmtime(path))), path.replace("\\", "/")]))
            except OSError:
                print("can't read", path, file=sys.stderr)
    return found


def there(host: str, folder: str, options: list[str]) -> list[str]:
    """The same on another computer: it gets this file through ssh and runs it, and nothing stays behind."""
    ask = " ".join("'" + word.replace("'", "'\\''") + "'" for word in ["--list", *options, "--", folder])
    done = subprocess.run(["ssh", host, f"nice -n 19 python3 - {ask}"], input=Path(__file__).read_bytes(), stdout=subprocess.PIPE)
    if done.returncode:
        sys.exit(f"That didn't work on {host}.")
    return done.stdout.decode("utf-8", "replace").splitlines()


def in_git(pushed: bool) -> set[str]:
    which = "--remotes" if pushed else "--all"
    said = subprocess.run(["git", "rev-list", "--objects", which], cwd=Path(__file__).parent, capture_output=True, check=True).stdout
    return {line[:40].decode() for line in said.splitlines()}


def missing(lines: list[str], known: set[str]) -> list[list[str]]:
    """Newest first, and of equal files only the newest."""
    rows = sorted((line.split(" ", 4) for line in lines), key=lambda row: -int(row[3]))
    once = {row[1]: row for row in reversed(rows) if not known & set(row[:2])}
    return sorted(once.values(), key=lambda row: -int(row[3]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", help="a folder here, or computer:folder for one that ssh reaches")
    parser.add_argument("--kinds", nargs="+", default=KINDS, metavar="END", help=f"file endings to look at. Without it: {' '.join(KINDS)}")
    parser.add_argument("--skip", nargs="+", default=[], metavar="NAME", help=f"folders to leave out, besides {' '.join(SKIP)}")
    parser.add_argument("--most", type=float, default=3, metavar="MB", help="leave out larger files (3)")
    parser.add_argument("--folders", type=int, metavar="DEEP", help="only count them by folder, this many levels deep")
    parser.add_argument("--pushed", action="store_true", help="only what is on GitHub counts as saved")
    parser.add_argument("--list", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    if args.list:
        print("\n".join(files(args.folder, args.kinds, args.skip, args.most)))
        return
    skip = [*SKIP, *args.skip]
    if other := re.fullmatch(r"([^/\\:]{2,}):(.*)", args.folder):  # one letter before the colon is a Windows drive
        folder = other[2] or "."
        lines = there(other[1], folder, ["--most", str(args.most), "--kinds", *args.kinds, "--skip", *skip])
    else:
        folder = args.folder
        if not Path(folder).is_dir():
            sys.exit(f"There is no folder {folder}.")
        lines = files(folder, args.kinds, skip, args.most)
    lines = [line for line in lines if line]
    rows = missing(lines, in_git(args.pushed))

    top = folder.replace("\\", "/").rstrip("/") + "/"
    short = lambda path: path.removeprefix(top)
    if args.folders:
        counts = Counter("/".join(short(row[4]).split("/")[:-1][: args.folders]) or "." for row in rows)
        for name, count in counts.most_common():
            print(f"{count:6}  {name}")
    else:
        for row in rows:
            print(f"{time.strftime('%b %d %H:%M', time.localtime(int(row[3])))} {int(row[2]):9}  {short(row[4])}")
    print(f"{len(lines)} files, {len(rows)} different ones aren't in git{' on GitHub' if args.pushed else ''}.")


if __name__ == "__main__":
    main()
