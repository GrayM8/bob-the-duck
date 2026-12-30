"""Which version of what we have. The data is in versions.json, and this writes versions.md from it. Needs only Python.

Add a version in one line, commit versions.json and versions.md with your change, and send all of it with tools/ship.py:

    python docs/versions.py add head "The hood is 2 mm lower, so that he looks less stern." --state "in use"
    python docs/versions.py add head "Stiffer screw posts." --state "in use" --small      # v4.2 instead of v5: nobody would notice

--state is "in use", "being worked on" or "tried, not used". What was in use before becomes "replaced" by itself. The number and
the date are filled in for you, and the commit as soon as the change is on main. If your change is on main already, its last
commit is taken, or the one after --commit.

    python docs/versions.py state "inner frame" v1 "in use"     # changes the state of a version
    python docs/versions.py approve head v5                     # the owner said yes. --commit 1a2b3c4 if one on main says so
    python docs/versions.py add "wheel" "First one." --state tried --new --parts "*_wheel"   # something without a history so far
    python docs/versions.py                                     # only writes the page again

Did somebody else add a version at the same time? tools/ship.py puts both in, and gives yours the next number if you both took
the same. If git finds a conflict while you rebase: take theirs with `git checkout --ours docs/versions.json`, run your line
again, then `git add docs` and `git rebase --continue`. If it is only in versions.md, `python docs/versions.py` is enough.
"""

import argparse
import copy
import json
import re
import subprocess
import sys
from datetime import datetime
from difflib import get_close_matches
from fnmatch import fnmatchcase
from pathlib import Path

HERE = Path(__file__).parent
DATA, PAGE, PICTURES = HERE / "versions.json", HERE / "versions.md", HERE / "versions"
COMMIT = "https://github.com/GrayM8/bob-the-duck/commit/"
STATES = ("in use", "being worked on", "tried, not used", "replaced")
VAGUE = re.compile(r"\b(the|our|his) (old|new|previous|current)\b", re.IGNORECASE)


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def number(version: str) -> tuple[int, int]:
    """v2.1 is (2, 1). What we took from Open Duck Mini is "stock" and comes before v1."""
    if version == "stock":
        return 0, 0
    big, _, small = version[1:].partition(".")
    return int(big), int(small or 0)


def in_use(thing: dict) -> dict | None:
    return next((one for one in thing["versions"] if one["state"] == "in use"), None)


def of(part: str, trial: bool = False) -> str:
    """The versions a part of the 3D model belongs to, such as "Head v4.1, face v6". trial: the one being worked on, if there is one."""
    found = []
    for thing in load().values():
        if any(fnmatchcase(part, name) for name in thing["parts"]):
            working = [one for one in thing["versions"] if one["state"] == "being worked on"]
            shown = [one for one in thing["versions"] if one not in working]  # with none in use, the model still shows the last one
            one = working[-1] if trial and working else in_use(thing) or (shown or working)[-1]
            found.append(f"{thing['name']} {one['version']}")
    text = ", ".join(name[0].lower() + name[1:] for name in found)
    return text[:1].upper() + text[1:]


# ---------------------------------------------------------------- what can be wrong


def wrong_words(what: str) -> str | None:
    if VAGUE.search(what):
        return f'Say which version you mean, such as "head v3", instead of "{VAGUE.search(what).group()}".'
    if "\n" in what or not 10 <= len(what) <= 400 or not what.endswith("."):
        return "Say what changed and why in one plain line of 10 to 400 letters, with a period at the end."


def problems(data: dict) -> list[str]:
    found = []
    for name, thing in data.items():
        versions = [one["version"] for one in thing["versions"]]
        for one in thing["versions"]:
            here = f"{name} {one['version']}: "
            if not re.fullmatch(r"stock|v[1-9]\d*(\.[1-9]\d*)?", one["version"]):
                found.append(here + "a version is called stock, v2 or v2.1.")
                continue
            big, small = number(one["version"])
            before = f"v{big}.{small - 1}" if small > 1 else f"v{big}" if small else f"v{big - 1}"
            if big and before != "v0" and before not in versions:
                found.append(here + f"there is no {before} before it.")
            if one["state"] not in STATES:
                found.append(here + f"its state has to be one of: {'; '.join(STATES)}.")
            if wrong_words(one["what"]):
                found.append(here + wrong_words(one["what"]))
            if not re.fullmatch(r"[0-9a-f]{7}", one.get("commit", "0000000")):
                found.append(here + "its commit has to be the 7 letters that git shows.")
            for when in (one["date"], *([one["approved"]["date"]] if "approved" in one else [])):
                datetime.strptime(when, "%Y-%m-%d %H:%M")
            if "picture" in one and not (PICTURES / one["picture"]).exists():
                found.append(here + f"there is no picture docs/versions/{one['picture']}.")
        if len(versions) != len(set(versions)):
            found.append(f"{name}: a version is there twice.")
        if sum(one["state"] == "in use" for one in thing["versions"]) > 1:
            found.append(f"{name}: only one version can be in use.")
    return found


# ---------------------------------------------------------------- the page

TOP = """# Versions

<!-- Written by versions.py from versions.json. Don't edit this page: use the commands in versions.py. -->

Everything here has a number. **Say "head v3", never "the old head".** v2.1 is a small change to v2 that nobody would notice. "Stock" is what we took from Open Duck Mini v2 and from mods other people made for it.

Nothing is built yet. "In use" means: it is what the 3D model, the simulator and the robot's program use now. Dates are when the change was made, from git, in US Central time.

## In use now

| | Version | Since | What changed last |
|---|---|---|---|
"""


def day(date: str) -> str:
    when = datetime.strptime(date, "%Y-%m-%d %H:%M")
    return f"{when:%b} {when.day}, {when.year}, {when:%H:%M}"


def made(one: dict) -> str:
    """When, and the commit once it is known: a change only gets its number when it is on main."""
    return day(one["date"]) + (f", [`{one['commit']}`]({COMMIT}{one['commit']})" if "commit" in one else "")


def anchor(name: str) -> str:
    return "#" + name.lower().replace(" ", "-")


def page(data: dict) -> str:
    lines = [TOP.rstrip("\n")]
    for thing in data.values():
        one = in_use(thing)
        now = (f"**{one['version']}**", day(one["date"]), one["what"]) if one else ("none yet", "", "")
        lines.append(f"| [{thing['name']}]({anchor(thing['name'])}) | {' | '.join(now)} |")
    working = [f"{thing['name'].lower()} {one['version']}" for thing in data.values() for one in thing["versions"] if one["state"] == "being worked on"]
    if working:
        lines += ["", f"Being worked on: {', '.join(working)}."]
    for thing in data.values():
        lines += ["", f"## {thing['name']}", "", thing["about"], ""]
        newest = sorted(thing["versions"], key=lambda one: number(one["version"]), reverse=True)
        shown = [one for one in newest if "picture" in one][::-1]
        if shown:
            lines += [f"| {' | '.join(one['version'] for one in shown)} |", "|" + "---|" * len(shown)]
            lines += [f"| {' | '.join(f'![{thing["name"]} {one["version"]}](versions/{one["picture"]})' for one in shown)} |", ""]
        lines += ["| Version | Made | State | What changed and why |", "|---|---|---|---|"]
        for one in newest:
            yes = one.get("approved")
            said = f" **Approved** {made(yes)}{': ' + yes['note'] if yes.get('note') else '.'}" if yes else ""
            state = f"**{one['state']}**" if one["state"] == "in use" else one["state"]
            lines.append(f"| {one['version']} | {made(one)} | {state} | {one['what']}{said} |")
    return "\n".join(lines) + "\n"


def save(data: dict):
    if found := problems(data):
        sys.exit("\n".join(found))
    DATA.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    PAGE.write_text(page(data), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- the commands


def git(*words: str) -> str:
    done = subprocess.run(["git", *words], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(done.stderr.strip() or f"git {' '.join(words)} didn't work.")
    return done.stdout.strip()


def on_main(commit: str) -> bool:
    return not subprocess.run(["git", "merge-base", "--is-ancestor", commit, "origin/main"], cwd=HERE, capture_output=True).returncode


def commit_on_main(commit: str) -> dict:
    """A commit's 7 letters and its date. Only once it is on main, because it gets another number on the way there."""
    if git("log", "--format=%h", "HEAD..origin/main", "--", DATA.name):
        sys.exit("Somebody else added a version meanwhile. Run `git pull --rebase origin main` first, then this again.")
    full = git("rev-parse", "--verify", f"{commit}^{{commit}}")
    if not on_main(full):
        sys.exit(f"{full[:7]} is not on main yet, and it gets another number on the way there. Leave out --commit: it is filled in later.")
    print(f"From the commit {full[:7]}: {git('show', '-s', '--format=%s', full)}")
    return {"date": git("show", "-s", "--format=%ad", "--date=format:%Y-%m-%d %H:%M", full), "commit": full[:7]}


def when_and_where(commit: str | None) -> dict:
    """The date and commit of a change. One that isn't on main yet has only a date: now."""
    git("fetch", "--quiet", "origin", "main")
    mine = [line for line in git("status", "--porcelain", "--untracked-files=no").splitlines() if DATA.name not in line and PAGE.name not in line]
    if commit or on_main("HEAD") and not mine:
        return commit_on_main(commit or "HEAD")
    print("It goes in with your change: commit both and send them with tools/ship.py.")
    return {"date": f"{datetime.now():%Y-%m-%d %H:%M}"}


def fill_in(data: dict):
    """Looks up the commits of entries that have come to main since they were written."""
    for one in (one for thing in data.values() for one in thing["versions"] if "commit" not in one):
        words = json.dumps(one["what"], ensure_ascii=False)
        found = git("log", "origin/main", "--reverse", "--abbrev=7", "--format=%h", f"-S{words}", "--", DATA.name).split()
        if found:
            one["commit"] = found[0][:7]


def find(data: dict, name: str) -> str:
    name = name.strip().lower()
    if name not in data:
        near = get_close_matches(name, data, 1, 0.5)
        sys.exit(f'There is no "{name}". ' + (f'Did you mean "{near[0]}"? ' if near else "") + f"There are: {', '.join(data)}. For something else add --new.")
    return name


def state_of(words: str) -> str:
    fits = [state for state in STATES if words.strip() and state.startswith(words.strip().lower().replace("-", " "))]
    if len(fits) != 1:
        raise argparse.ArgumentTypeError(f"has to be one of: {'; '.join(STATES)}")
    return fits[0]


def set_state(thing: dict, one: dict, state: str):
    now = in_use(thing)
    if state == "in use" and now and now is not one:
        now["state"] = "replaced"
    one["state"] = state


def next_version(thing: dict, small: bool) -> str:
    known = [number(one["version"]) for one in thing["versions"]]
    if not small:
        return f"v{max((big for big, _ in known), default=0) + 1}"
    big = number(in_use(thing)["version"])[0] if in_use(thing) else known[-1][0]
    return f"v{big}.{max((least for b, least in known if b == big), default=0) + 1}"


def merge(before: dict, main: dict, mine: dict) -> tuple[dict, list[str]]:
    """Main's list with what I changed since `before`. Where main took the number of one of mine, mine gets the next one."""
    both, said = copy.deepcopy(main), []
    for name, thing in mine.items():
        was = before.get(name, {"versions": []})
        there = both.setdefault(name, {**thing, "versions": []})
        there.update({key: thing[key] for key in ("name", "about", "parts") if thing[key] != was.get(key)})
        for one in thing["versions"]:
            old = next((v for v in was["versions"] if v["version"] == one["version"]), None)
            now = next((v for v in there["versions"] if v["version"] == one["version"]), None)
            if old is None and not (now and now["what"] == one["what"]):
                new = {**one, "version": next_version(there, "." in one["version"]) if now else one["version"]}
                if now:
                    said.append(f"{name} {one['version']} is now {new['version']}, because somebody else's {one['version']} came first.")
                there["versions"].append(new)
                set_state(there, new, new["state"])
            elif old and now:
                now.update({key: value for key, value in one.items() if value != old.get(key) and key != "state"})
                if one["state"] != old["state"] and now["state"] == old["state"]:
                    set_state(there, now, one["state"])
    return both, said


def add(data: dict, args) -> str:
    if args.state == "replaced":
        sys.exit("What was in use becomes replaced by itself, when the next version is in use.")
    if wrong := wrong_words(args.what):
        sys.exit(wrong)
    if args.new:
        name = args.name.strip().lower()
        if name in data:
            sys.exit(f'"{name}" is there already. Leave out --new.')
        data[name] = {"name": name[0].upper() + name[1:], "about": args.about or "", "parts": args.parts or [], "versions": []}
    else:
        name = find(data, args.name)
    thing = data[name]
    base = in_use(thing)
    if args.small and (not base or base["version"] == "stock"):
        sys.exit(f"Nothing of ours is in use for {name}, so there is nothing to change a little. Leave out --small.")
    made = when_and_where(args.commit)
    same = [one["version"] for one in thing["versions"] if made.get("commit", "") == one.get("commit")]
    if same and not args.commit:
        sys.exit(f"{name} {same[-1]} already comes from this commit. If that is right, say so with --commit {made['commit']}.")
    version = next_version(thing, args.small)
    one = {"version": version, **made, "state": args.state, "what": args.what}
    if args.picture:
        one["picture"] = args.picture
    thing["versions"].append(one)
    set_state(thing, one, args.state)
    groups = [other for other in data if other != name and thing["parts"] and set(thing["parts"]) < set(data[other]["parts"])]
    if groups:
        print(f'It is a part of the {groups[0]}, so say that there too: add "{groups[0]}" "With {name} {version}." --state "{args.state}" --small{' --commit ' + made['commit'] if 'commit' in made else ''}')
    return f"{name} {version}, {args.state}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    one = commands.add_parser("add")
    one.add_argument("name")
    one.add_argument("what", help="one plain line: what changed and why")
    one.add_argument("--state", type=state_of, required=True)
    one.add_argument("--small", action="store_true", help="nobody would notice: v2.1 instead of v3")
    one.add_argument("--commit", help="the commit on main it comes from, if it isn't your last one")
    one.add_argument("--picture", help="its name in docs/versions/")
    one.add_argument("--new", action="store_true", help="something that has no history so far")
    one.add_argument("--about", help="with --new: one line on what it is")
    one.add_argument("--parts", nargs="*", help="with --new: its parts in the 3D model, * allowed")
    one = commands.add_parser("state")
    one.add_argument("name")
    one.add_argument("version")
    one.add_argument("state", type=state_of)
    one = commands.add_parser("approve")
    one.add_argument("name")
    one.add_argument("version")
    one.add_argument("--commit", help="the commit on main that says so")
    one.add_argument("--note", help="what exactly was approved, if not all of it")
    args = parser.parse_args()

    data, done = load(), "docs/versions.md is up to date"
    fill_in(data)
    if args.command == "add":
        done = add(data, args)
    elif args.command:
        name = find(data, args.name)
        one = next((one for one in data[name]["versions"] if one["version"] == args.version), None)
        if not one:
            sys.exit(f"There is no {name} {args.version}. There are: {', '.join(one['version'] for one in data[name]['versions'])}.")
        if args.command == "state":
            set_state(data[name], one, args.state)
            done = f"{name} {args.version}, {args.state}"
        else:
            one["approved"] = when_and_where(args.commit) | ({"note": args.note} if args.note else {})
            done = f"{name} {args.version}, approved"
    save(data)
    print(f"{done}." + (" Now commit docs/versions.json and docs/versions.md." if args.command else ""))


if __name__ == "__main__":
    main()
