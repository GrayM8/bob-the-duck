"""Makes the next version of the whole robot, "Bob v0.1.0", out of everything that is in use now: with a tag and a release on
GitHub that holds the 3D model, the parts, the shopping list and what has changed.

    cd hardware/model && uv run check.py && cd ../..       # the clash check has to be as new as the model
    python tools/release.py "The first whole robot that is worth keeping." --try     # only shows it, in tools/_out
    python tools/release.py "The first whole robot that is worth keeping."

It refuses while main's tests have failed or the clash check is older than the model. The number comes by itself: the middle
one goes up when something has a new first number, such as head v5, and the last one if not. --step says it another way: small,
bigger, printed (v1.0.0, the first one that is really printed) or anew (after that: built anew in large parts).

    python tools/release.py --go-on     # the version is on main, but something came between it and its release
"""

import argparse
import csv
import io
import json
import re
import shutil
import sys
import time
from pathlib import Path

import ship
from ship import MAIN, fetch, gh, git, run, say

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "docs"))
import versions  # noqa: E402

MODEL = ROOT / "hardware" / "model"
FOR_THE_PAGE = ("robot.json", "sheet.json", "stress.json", "wiring.webp")  # export.py writes them too, but a release doesn't need them
SHOWN = ("head", "body", "legs")  # their newest pictures, when nobody names others
MADE_FROM = ["hardware", "robot", "shared", "training"]  # what a robot is, besides the versions in use


# ---------------------------------------------------------------- may it be made?


def clash_check_is_new() -> bool:
    """Whether check.py has looked at the robot exactly as it is drawn now."""
    ask = "import json, export, robot; saved = json.loads(export.CLASHES.read_text(encoding='utf-8')); print('mark', saved['mark'] == export.mark(robot.robot()))"
    if not (MODEL / "_out" / "clashes.json").exists():
        return False
    return run(["uv", "run", "--locked", "python", "-c", ask], cwd=MODEL).stdout.strip().endswith("mark True")


def green(repo: str, commit: str):
    """Waits until the commit's tests are through, and stops if they failed."""
    told = False
    for _ in range(int(ship.LONGEST / max(ship.EVERY, 1))):
        said = gh("api", f"repos/{repo}/commits/{commit}/check-runs?check_name={ship.CHECK.replace(' ', '%20')}", "--jq", '.check_runs[0] | .conclusion // .status // "none"')
        if said == "success":
            return
        if said not in ("queued", "in_progress", "pending", "waiting", "none"):
            sys.exit(f"The tests of {commit[:7]} on main didn't pass ({said}). Put main right first.")
        if not told:
            say(f"Waiting for the tests of {commit[:7]} on main.")
            told = True
        time.sleep(ship.EVERY)
    sys.exit(f"The tests of {commit[:7]} on main never came to an end.")


# ---------------------------------------------------------------- what is in the release


def model_files(folder: Path) -> dict:
    """robot.glb into the folder, and what the model knows about the robot."""
    folder.mkdir(parents=True, exist_ok=True)
    run(["uv", "run", "--locked", "export.py", "--to", str(folder)], cwd=MODEL)
    about = json.loads((folder / "robot.json").read_text(encoding="utf-8"))
    about["rows"] = json.loads((folder / "sheet.json").read_text(encoding="utf-8"))["rows"]
    for file in folder.iterdir():
        if file.name in FOR_THE_PAGE:
            file.unlink()
    return about


def shopping_list(folder: Path):
    """What to buy for him, with our prices, links and sums."""
    run(["uv", "run", "--locked", "../build-page/sheet.py"], cwd=MODEL)
    table = (MODEL.parent / "build-page" / "_out" / "sheet.csv").read_text(encoding="utf-8")
    (folder / "shopping-list.csv").write_text(table, encoding="utf-8-sig", newline="")


def print_files(folder: Path):
    """A STEP file of every printed part, turned the way it goes onto the printer, and our slicer settings, all in one zip."""
    run(["uv", "run", "--locked", "printing.py", "--files"], cwd=MODEL)
    shutil.make_archive(str(folder / "print-files"), "zip", MODEL / "_out" / "print")


def parts_list(about: dict) -> str:
    """One line for each kind of part, for any spreadsheet. What it costs is in the shopping list, under the name in the last column."""
    buy, lines = {}, {}
    for row in about["rows"]:
        for words, ids in (("", row["parts"]), ("comes with ", row["with"])):
            for id in ids:
                buy.setdefault(id, []).append(words + row["name"])
    for part in about["parts"]:
        what = (part["name"], part["kind"], part["material"], part["maker"], part["version"], part["grams"], "; ".join(buy.get(part["id"], [])))
        lines[what] = lines.get(what, 0) + 1
    order = {"printed": 0, "bought": 1, "screw": 2}
    page = io.StringIO()
    table = csv.writer(page, lineterminator="\n")
    table.writerow(["How many", "Part", "Kind", "Material", "Maker", "Version", "Grams each", "On the shopping list"])
    table.writerows([count, *what] for what, count in sorted(lines.items(), key=lambda line: (order.get(line[0][1], 9), line[0][0])))
    return page.getvalue()


def pictures(data: dict, named: list[str]) -> list[str]:
    if named:
        return [Path(name).as_posix() for name in named]
    newest = [[one["picture"] for one in data[name]["versions"] if "picture" in one][-1:] for name in SHOWN if name in data]
    return [f"docs/versions/{name}" for found in newest for name in found]


def notes(data: dict, one: dict, about: dict, shown: list[str], commit: str) -> str:
    """The words of the release."""
    things, known = versions.things(data), versions.robots(data)
    before = known[known.index(one) - 1] if known.index(one) else None
    entry = lambda name, version: next(had for had in things[name]["versions"] if had["version"] == version)
    open_ones = [clash for clash in about["clashes"] if not clash["ok"]]
    deep = sum(clash["gap"] < 0 for clash in open_ones)
    clashes = f"The clash check still has {len(open_ones)} open: {deep} times something overlaps or is in the way, and {len(open_ones) - deep} times two parts touch or come too close." if open_ones else "The clash check found nothing."
    lines = [one["what"], ""]
    lines += [" ".join(f'<img src="https://raw.githubusercontent.com/GrayM8/bob-the-duck/{commit}/{file}" height="260" alt="{Path(file).stem}">' for file in shown), ""] if shown else []
    if one["version"].startswith("v0."):
        lines += ["Nothing of this robot is printed or built yet. It is the 3D model, the simulator and the program, checked together.", ""]
    if before:
        lines += [f"## What changed since {before['version']}", ""]
        for name, version in one["parts"].items():
            if version != before["parts"].get(name):
                was = f" (was {before['parts'][name]})" if name in before["parts"] else ""
                lines.append(f"- **{things[name]['name']} {version}**{was}: {entry(name, version)['what']}")
        lines += [f"- No {name} any more." for name in before["parts"] if name not in one["parts"]] + [""]
    lines += ["## What it is made of", "", "| | Version | Since |", "|---|---|---|"]
    lines += [f"| {things[name]['name']} | {version} | {versions.day(entry(name, version)['date'])} |" for name, version in one["parts"].items()]
    if without := [thing["name"].lower() for name, thing in things.items() if name not in one["parts"]]:
        lines += ["", f"Still open: {', '.join(without)}."]
    lines += [
        "", "## Checked", "",
        f"All tests passed on [`{commit[:7]}`]({versions.REPO}/commit/{commit}). {clashes}",
        "", "## Files", "",
        "- `robot.glb`: the whole robot in 3D, for any viewer of glTF files",
        "- `parts.csv`: every part, how many of it, its weight, and what it is called on the shopping list. It opens in any spreadsheet",
        "- `shopping-list.csv`: what to buy for him and where, with prices in US dollars, links and sums. Tick what you have, and it says what is left",
        f"- `print-files.zip`: a STEP file for every printed part, turned the way it goes onto the printer, in one folder for each filament, and our settings for the slicer. [PRINTING.md]({versions.REPO}/blob/{one['version']}/hardware/model/PRINTING.md) says how to print them",
        "", f"Every version and what changed in it: [docs/versions.md]({versions.REPO}/blob/{one['version']}/docs/versions.md)",
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def write(folder: Path, data: dict, one: dict, named: list[str], commit: str):
    about = model_files(folder)
    print_files(folder)
    shopping_list(folder)
    (folder / "parts.csv").write_text(parts_list(about), encoding="utf-8-sig", newline="")
    (folder / "notes.md").write_text(notes(data, one, about, pictures(data, named), commit), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- making it


def take_in(one: dict, data: dict, repo: str):
    """Another part version came to main before this one's release was out. It goes in too, or the list would name a set that was
    never checked together."""
    now = versions.parts_in_use(data)
    changed = ", ".join(versions.differences(one["parts"], now))
    say(f"Changed on main while Bob {one['version']} was on its way: {changed}. That goes in too.")
    if git("rev-parse", "HEAD") != git("rev-parse", MAIN):
        sys.exit("For that, bring your branch to main first: `git pull --rebase origin main`. Then this again with --go-on.")
    if not clash_check_is_new():
        sys.exit("The clash check is older than the model now. Run `uv run check.py` in hardware/model, and then this again with --go-on.")
    green(repo, git("rev-parse", MAIN))
    one.pop("commit", None)
    one["parts"] = now
    versions.save(data)
    git("commit", "--quiet", "--all", "-m", f"Bob {one['version']} with the newest parts")
    ship.follow(ship.send(f"Bob {one['version']} with what came to main meanwhile", f"Its release isn't out yet, so these belong to it: {changed}.", []), wait=True)


def on_main() -> tuple[dict, dict]:
    """The list, and the newest version of the robot in it."""
    data = versions.load()
    versions.fill_in(data)
    if not versions.robots(data):
        sys.exit("There is no version of the robot yet.")
    one = versions.robots(data)[-1]
    if "commit" not in one:
        sys.exit(f"Bob {one['version']} isn't on main yet.")
    return data, one


def publish(one: dict, data: dict, named: list[str], repo: str):
    """The tag and the release of a version that is on main."""
    tag, commit = one["version"], git("rev-parse", one["commit"])
    if git("diff", "--name-only", commit, "HEAD", "--", *MADE_FROM):
        sys.exit(f"Main has gone on since Bob {tag}. Take the robot as it was: `git switch --detach {one['commit']}`, run the clash check, and then this again with --go-on.")
    if not clash_check_is_new():
        sys.exit("The clash check is older than the model. Run `uv run check.py` in hardware/model, and then this again with --go-on.")
    green(repo, commit)
    folder = ROOT / "tools" / "_out" / tag
    write(folder, data, one, named, commit)
    if git("tag", "--list", tag):
        if git("rev-parse", f"{tag}^{{commit}}") != commit:
            sys.exit(f"There is another {tag} tag already.")
    else:
        git("tag", "-a", tag, commit, "-m", f"Bob {tag}: {one['what']}")
    git("push", "--quiet", "origin", f"refs/tags/{tag}")
    url = gh("release", "create", tag, "-R", repo, "--verify-tag", "--title", f"Bob {tag}", "--notes-file", str(folder / "notes.md"), str(folder / "robot.glb"), str(folder / "parts.csv"), str(folder / "shopping-list.csv"), str(folder / "print-files.zip"))
    say(f"Bob {tag} is out: {url}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", help="one plain line: what this robot is, or what changed")
    parser.add_argument("--step", choices=versions.STEPS)
    parser.add_argument("--picture", action="append", default=[], metavar="PATH", help="a picture in the repo. Without it: the newest ones of head, body and legs")
    parser.add_argument("--try", dest="only_show", action="store_true", help="write everything into tools/_out and send nothing")
    parser.add_argument("--go-on", action="store_true", help="the version is on main, but it has no release yet")
    args = parser.parse_args()
    if bool(args.what) == args.go_on:
        parser.error('it takes one plain line, or --go-on: python tools/release.py "What this robot is."')
    ship.steady_output()
    named = [Path(name).as_posix() for name in args.picture]
    if wrong := [name for name in named if not git("ls-files", ":/" + name)]:
        sys.exit(f"No such picture in the repo: {', '.join(wrong)}. Give its path from the top folder, and commit it.")
    if args.what and ship.CREDIT.search(args.what):
        sys.exit("No credits to anybody.")

    if args.only_show:
        data = versions.load()
        one = versions.next_robot(data, args.what, args.step)
        if not clash_check_is_new():
            say("The clash check is older than the model. For the real one, run `uv run check.py` in hardware/model first.")
        folder = ROOT / "tools" / "_out" / one["version"]
        write(folder, data, one, named, git("rev-parse", "HEAD"))
        (folder / "versions.md").write_text(versions.page(data), encoding="utf-8", newline="\n")
        say(f"This is how Bob {one['version']} would look: {folder}. Nothing was sent.")
        return

    fetch("--tags")
    if left := git("status", "--porcelain", "--untracked-files=no"):
        sys.exit(f"Commit these changes or put them back first:\n{left}")
    repo = ship.repo()
    if not args.go_on:
        if git("rev-parse", "HEAD") != git("rev-parse", MAIN):
            sys.exit("A version of the robot is made from main: `git pull --rebase origin main`, and send your own commits first.")
        if not clash_check_is_new():
            sys.exit("The clash check is older than the model. Run `uv run check.py` in hardware/model first.")
        green(repo, git("rev-parse", MAIN))
        data = versions.load()
        versions.fill_in(data)
        one = versions.next_robot(data, args.what, args.step)
        versions.save(data)
        git("commit", "--quiet", "--all", "-m", f"Bob {one['version']}")
        changed = versions.robots(data)[-2:-1]
        text = one["what"] + (f" Changed since {changed[0]['version']}: {', '.join(versions.differences(changed[0]['parts'], one['parts']))}." if changed else "")
        ship.follow(ship.send(f"Bob {one['version']}, a version of the whole robot", text, []), wait=True)
    data, one = on_main()
    if not run([*ship.GH, "release", "view", one["version"], "-R", repo], fine=()).returncode:
        sys.exit(f"Bob {one['version']} has its release already.")
    while one["parts"] != versions.parts_in_use(data):
        take_in(one, data, repo)
        data, one = on_main()
    publish(one, data, named, repo)


if __name__ == "__main__":
    main()
