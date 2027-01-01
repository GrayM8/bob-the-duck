"""Which tests a change needs. GitHub asks this for every pull request and every merge (.github/workflows/tests.yml).

    python tools/which_tests.py origin/main    # what the commits here would start

A test that reads a file must have that file in its list, or a change can break it unseen. When in doubt, list the folder.
"""

import json
import os
import re
import subprocess
import sys

MIND = [f"robot/{name}" for name in ("mind.py", "course.py", "joints.toml", "falling.py", "steady.py", "servo_watch.py", "power_board.toml", "servo_settings.toml")]
SIMULATOR = ["training/*", "training/open_duck/**", *MIND]  # what `import sim` reads
MODEL = ["hardware/model/**", "hardware/body/**", "hardware/power-board/*", "docs/versions.py", *SIMULATOR]

TESTS = {
    "body": ["hardware/body/**", "hardware/model/**", *SIMULATOR],
    "model": [*MODEL, "shared/**", "hardware/build-page/**", "hardware/power-board-v3/design.py", "robot/pins.toml"],
    "viewer": ["hardware/viewer/**", *MODEL, "hardware/build-page/**", "hardware/power-board-v3/design.py", "docs/results.py"],
    "simulation": ["training/**", "robot/*", "shared/**", "hardware/model/**", "hardware/body/**", "hardware/power-board/*"],
    "driving": ["robot/**", "shared/**", "training/**", "hardware/body/**"],
}
EVERYTHING = [".github/**", "tools/which_tests.py"]  # how the tests themselves are run
NOTHING = ["**.md", "hardware/body/pictures/**", "training/learn/**"]  # no test here reads these
BUT = ["hardware/model/FIT_TEST.md", "hardware/model/PRINTING.md"]  # except these


def fits(file: str, patterns: list[str]) -> bool:
    """* stands for anything within a folder, ** for anything at all."""
    return any(re.fullmatch(re.escape(p).replace(r"\*\*", ".*").replace(r"\*", "[^/]*"), file) for p in patterns)


def needed(files: list[str]) -> set[str]:
    if any(fits(file, EVERYTHING) for file in files):
        return set(TESTS)
    files = [file for file in files if fits(file, BUT) or not fits(file, NOTHING)]
    return {name for name, patterns in TESTS.items() if any(fits(file, patterns) for file in files)}


def changed(before: str) -> list[str] | None:
    """The files that differ from an earlier commit, or None if nobody can tell."""

    def git(*words):
        return subprocess.run(["git", *words], capture_output=True, text=True, encoding="utf-8")

    if not before.strip("0"):
        return None
    if git("cat-file", "-e", f"{before}^{{commit}}").returncode:
        git("fetch", "--quiet", "--depth=1", "origin", before)
    # Without --no-renames, a file that moves away from a folder would only count for the new one
    said = git("-c", "core.quotePath=false", "diff", "--name-only", "--no-renames", before, "HEAD")
    return None if said.returncode else said.stdout.splitlines()


def failed(results: dict) -> list[str]:
    """What didn't pass. Skipped is only fine for tests this change doesn't need."""
    asked = results["which"].get("outputs", {})
    fine = lambda name, result: result == "success" or result == "skipped" and asked.get(name) == "false"
    return [f"{name}: {job['result']}" for name, job in results.items() if not fine(name, job["result"])]


def main():
    if sys.argv[1:] == ["--results"]:
        wrong = failed(json.loads(os.environ["RESULTS"]))
        sys.exit("\n".join(wrong) if wrong else print("Everything this change needs has passed."))
    files = changed(sys.argv[1] if len(sys.argv) > 1 else "")
    run = set(TESTS) if files is None else needed(files)
    print("Changed:", *(files if files is not None else ["nobody knows, so everything is tested"]), sep="\n  ", file=sys.stderr)
    print(*(f"{name}={'true' if name in run else 'false'}" for name in TESTS), sep="\n")


if __name__ == "__main__":
    main()
