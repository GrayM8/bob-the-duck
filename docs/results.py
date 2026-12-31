"""What came out of everything we have tested. The data is in results.json, and this writes results.md from it. Needs only Python.

Add a result in one line, commit results.json and results.md with your change, and send all of it with tools/ship.py:

    python docs/results.py list walking                      # the tests there are, with their short names
    python docs/results.py add shoves "282 of 288" --on "walk v2" "get-up v3" --from training/README.md
    python docs/results.py add steps-ahead "0 a minute" --on "walk v2" --passed --from training/README.md

--on names the versions it was tested with, as in versions.json: all that matter for the result, and no others.
--passed or --short says whether it reaches the test's goal. A test without a goal takes neither.
--from is where the number stands: a file in the repo, or a link. Without one, say what it was made with in --note.
--day 2026-12-29 if it wasn't today, --run "..." if this one needs another command than the test's own, and --measured
if it was measured on a real part. Without that it counts as calculated, and a simulation is a calculation too.

    python docs/results.py new steps-ahead --group walking --name "Hard steps, straight ahead" \\
        --what "How often a minute the gears carry more than 3 N·m." --goal "under 50" --run "cd training && uv run judge.py walk"
    python docs/results.py void shoves --on "sole v2" --why "The sole's force was calculated too coarsely."
    python docs/results.py                                   # only writes the page again

Never change or delete an older result: the page shows the newest one and keeps the others below it, so that walk v2 can be
compared with v3. One that turned out to be wrong stays too, marked by `void`. Did somebody else add a result at the same
time? tools/ship.py puts both in. If git finds a conflict while you rebase: take theirs with `git checkout --ours docs/results.json`,
run your line again, then `git add docs` and `git rebase --continue`.
"""

import argparse
import copy
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
DATA, PAGE = HERE / "results.json", HERE / "results.md"
BENCH = "bench"
REPO = "https://github.com/GrayM8/bob-the-duck"
GROUPS = {  # in the order of the page: what each is about
    "walking": ("Walking", "How well he walks, and what he copes with. A hit on the gears is a moment in which a leg servo carries more than 3 N·m, which wears its gears out."),
    "head": ("A calm head", "The neck takes away a little of the body's sway, so that the head leans with the body, only less."),
    "getting up": ("Getting up", "After a fall he gets up by himself, with his legs and his head."),
    "falls": ("Falls", "What a fall does to him."),
    "edges and rugs": ("Edges and rugs", "Rugs and door sills he has to get over, and tables and stairs he must not fall off."),
    "in the way": ("Something in the way", "He has to notice when a wall, a chair leg or a hand stops him, and stand."),
    "wandering": ("Wandering", "He walks through furnished homes by himself."),
    "strength": ("Strength of the parts", "How many times over a printed part holds the load. 1.0 is just enough, and the goal has a reserve on top."),
    "wires and clashes": ("Wires, gaps and taking apart", "Checked on the 3D model, with all joints moving."),
    "power": ("Power and battery", "Currents, fuses, heat, and how long the battery lasts."),
    "sole": ("Sole", "How far the soft sole gives way."),
    "servo": ("The servo in the simulation", "Whether the simulated servo moves like a real one. Everything about walking rests on that."),
    "seeing and hearing": ("Seeing and hearing", "Cameras, microphones and speaker."),
    BENCH: ("To do on the real parts", "Only what is strictly necessary, in this order. Everything else he shows in normal use."),
}
VAGUE = re.compile(r"\b(the|our|his) (old|new|previous) (?!one)", re.IGNORECASE)  # "the current" means amps here


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def newest(test: dict) -> dict | None:
    """The result that counts now: the last one that still holds."""
    return next((one for one in reversed(in_order(test)) if "void" not in one), None)


def in_order(test: dict) -> list[dict]:
    """By day, and those of one day as they were added."""
    return sorted(test["results"], key=lambda one: one["day"])


# ---------------------------------------------------------------- what can be wrong


def known_versions() -> dict[str, list[str]]:
    import versions

    data = versions.load()
    known = {name: [one["version"] for one in thing["versions"]] for name, thing in versions.things(data).items()}
    return known | {"bob": [one["version"] for one in versions.robots(data)]}


def wrong_version(words: str, known: dict) -> str | None:
    """ "walk v2" has to be in versions.json."""
    name, _, version = words.rpartition(" ")
    if name not in known:
        return f'"{words}": there is no "{name}" in versions.json. There are: {", ".join(known)}.'
    if version not in known[name]:
        return f'"{words}": there is no such version. There are: {", ".join(known[name]) or "none yet"}.'


def wrong_command(run: str) -> str | None:
    """It has to start a program that is in the repo."""
    folder = re.match(r"cd (\S+) && ", run)
    scripts = re.findall(r"(?<!\S)[\w./-]+\.py\b", run)
    if not scripts and "pytest" not in run:
        return "it needs the command that runs it again, such as `cd training && uv run judge.py walk`."
    for script in scripts:
        if not (HERE.parent / (folder[1] if folder else ".") / script).exists():
            return f"there is no {script} in {folder[1] if folder else 'the top folder'}. Bring it into the repo first."


def wrong_words(text: str, least: int, most: int, period: bool) -> str | None:
    if "\n" in text or "|" in text or not least <= len(text) <= most or period and not text.endswith("."):
        return f"one plain line of {least} to {most} letters{', with a period at the end' if period else ''}, and no | in it: {text[:60]!r}"
    if found := VAGUE.search(text):
        return f'say which version you mean, such as "walk v2", instead of "{found.group().strip()}".'


def problems(data: dict) -> list[str]:
    found, known = [], known_versions()
    for id, test in data["tests"].items():
        say = lambda text, here=id: found.append(f"{here}: {text}")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", id):
            say("a short name has only small letters, numbers and dashes.")
        if test["group"] not in GROUPS:
            say(f"its group has to be one of: {', '.join(GROUPS)}.")
        for wrong in (wrong_words(test["name"], 4, 70, False), wrong_words(test["what"], 10, 400, True), test.get("goal") and wrong_words(test["goal"], 1, 300, False)):
            if wrong:
                say(wrong)
        real = test["group"] == BENCH
        if real and not (test.get("how") and test.get("goal")):
            say("a test on real parts says how to do it and what counts as passed.")
        if not real and (wrong := wrong_command(test.get("run", ""))):
            say(wrong)
        if "run" in test and real and (wrong := wrong_command(test["run"])):
            say(wrong)
        seen = set()
        for one in test["results"]:
            here = f"{id}, {one['day']}, {one['got'][:40]!r}"
            date.fromisoformat(one["day"])
            if key(one) in seen:
                say("the same result is there twice.", here)
            seen.add(key(one))
            for wrong in (wrong_words(one["got"], 1, 250, False), one.get("note") and wrong_words(one["note"], 5, 500, True), one.get("void") and wrong_words(one["void"], 10, 400, True)):
                if wrong:
                    say(wrong, here)
            for words in one["on"]:
                if wrong := wrong_version(words, known):
                    say(wrong, here)
            if not one["on"] and not one.get("note"):
                say("without a version it needs a note that says what was tested.", here)
            if ("passed" in one) != bool(test.get("goal")):
                say("it says whether the goal is reached, --passed or --short, if the test has a goal, and only then.", here)
            if not (one.get("from") or one.get("note")):
                say("it needs --from, where the number stands, or a --note.", here)
            if "commit" in one and not re.fullmatch(r"[0-9a-f]{7}", one["commit"]):
                say("its commit has to be the 7 letters that git shows.", here)
            if (source := one.get("from")) and "://" not in source and "commit" not in one and not (HERE.parent / source.partition("#")[0]).exists():
                say(f"there is no {source} in the repo.", here)
            if real and not one["measured"]:
                say("a test on real parts is measured, not calculated.", here)
            if "run" in one and (wrong := wrong_command(one["run"])):
                say(wrong, here)
    return found


# ---------------------------------------------------------------- the page

TOP = """# Test results

<!-- Written by results.py from results.json. Don't edit this page: use the commands in results.py. -->

"""


def day(text: str) -> str:
    when = date.fromisoformat(text)
    return f"{when:%b} {when.day}, {when.year}"


def anchor(name: str) -> str:
    return "#" + re.sub(r"[^\w -]", "", name.lower()).replace(" ", "-")


def upper(text: str) -> str:
    return text[:1].upper() + text[1:]


def verdict(one: dict) -> str:
    return "no longer valid" if "void" in one else {True: "passes", False: "**short**", None: ""}[one.get("passed")]


def made(one: dict) -> str:
    """When, whether somebody measured it, and where it stood then: the file may say something newer by now."""
    source = one.get("from")
    if source and "://" not in source:
        source = f"{REPO}/blob/{one['commit']}/{source}" if "commit" in one else f"../{source}"
    when = f"[{day(one['day'])}]({source})" if source else day(one["day"])
    return f"{'**Measured**' if one['measured'] else 'Calculated'} {when}"


def tried_on(one: dict) -> str:
    return upper(", ".join(one["on"]))


def cell(*parts: str) -> str:
    return "<br>".join(part for part in parts if part)


def glance(tests: dict) -> list[str]:
    lines = ["## At a glance", "", "| | Tests | Reach the goal | Fall short | Without a goal |", "|---|---|---|---|---|"]
    for group, (title, _) in GROUPS.items():
        now = [newest(test) for test in tests.values() if test["group"] == group]
        if not now or group == BENCH:
            continue
        count = lambda answer, now=now: sum(one is not None and one.get("passed") is answer for one in now)
        short = f"**{count(False)}**" if count(False) else "0"
        lines.append(f"| [{title}]({anchor(title)}) | {len(now)} | {count(True)} | {short} | {count(None)} |")
    bench = [test for test in tests.values() if test["group"] == BENCH]
    if bench:
        done = sum(newest(test) is not None for test in bench)
        lines += ["", f"On real parts: **{done} of {len(bench)}** tests done. [The list]({anchor(GROUPS[BENCH][0])}) says in which order."]
    return lines


def short_ones(tests: dict) -> list[str]:
    found = [(test, one) for test in tests.values() if (one := newest(test)) and one.get("passed") is False]
    if not found:
        return []
    lines = ["", "## What falls short now", "", "| | | Goal | Result | On |", "|---|---|---|---|---|"]
    title = lambda test: GROUPS[test["group"]][0]
    return lines + [f"| [{title(test)}]({anchor(title(test))}) | **{test['name']}** | {test['goal']} | {one['got']} | {tried_on(one)} |" for test, one in found]


def group_table(tests: dict) -> list[str]:
    lines = ["| What was tested | Goal | Result | Tested on |", "|---|---|---|---|"]
    for test in tests.values():
        one = newest(test)
        result = cell(f"**{one['got']}**", verdict(one), one.get("note", "")) if one else "none that still holds"
        lines.append(f"| **{test['name']}.** {test['what']} | {test.get('goal') or 'none set'} | {result} | {cell(tried_on(one), made(one)) if one else ''} |")
    return lines


def history(tests: dict) -> list[str]:
    """All results of the tests that have more than one, newest first."""
    lines = []
    for test in tests.values():
        if len(test["results"]) < 2 and newest(test):
            continue
        lines += ["", f"**{test['name']}** (goal: {test.get('goal') or 'none set'})", "", "| Tested on | Result | | When |", "|---|---|---|---|"]
        for one in reversed(in_order(test)):
            void = "void" in one
            why = f"No longer valid: {one['void'][:1].lower() + one['void'][1:]}" if void else verdict(one)
            lines.append(f"| {tried_on(one)} | {f'~~{one["got"]}~~' if void else one['got']} | {cell(why, one.get('note', ''))} | {made(one)} |")
    return lines


def commands(tests: dict) -> list[str]:
    lines = ["", "**To run them again,** from the top folder:", "", "```"]
    runs = {}
    for test in tests.values():
        for name, run in [(test["name"], test["run"]), *((f"{test['name']}, {', '.join(one['on'])}", one["run"]) for one in test["results"] if "run" in one)]:
            runs.setdefault(run, []).append(name)
    for run, names in runs.items():
        lines += [f"# {'; '.join(names)}", run]
    return [*lines, "```"]


def bench_list(tests: dict) -> list[str]:
    lines = [
        "Whoever does one adds what came out: `python docs/results.py add its-short-name \"what came out\" --on \"power board v3.3\" --passed --note \"what it was measured with.\"`",
        "", "| | Test | It passes when | Result |", "|---|---|---|---|",
    ]  # fmt: skip
    for number, (id, test) in enumerate(tests.items(), 1):
        one = newest(test)
        result = cell(f"**{one['got']}**", verdict(one), one.get("note", ""), tried_on(one), day(one["day"])) if one else ""
        lines.append(f"| {number} | **{test['name']}.** {test['what']}<br>`{id}` | {test['goal']} | {result} |")
    lines += ["", "<details><summary>How to do each of them</summary>", ""]
    for number, test in enumerate(tests.values(), 1):
        more = f" Program: `{test['run']}`." if "run" in test else ""
        source = f" [More about it](../{test['from']})." if "from" in test else ""
        lines.append(f"{number}. **{test['name']}.** {test['how']}{more}{source}")
    lines += history({id: test for id, test in tests.items() if len(test["results"]) > 1})
    return [*lines, "", "</details>"]


def page(data: dict) -> str:
    tests = data["tests"]
    all_of_them = [one for test in tests.values() for one in test["results"] if "void" not in one]
    measured = sum(one["measured"] for one in all_of_them)
    if measured:
        start = f"**{measured} of {len(all_of_them)} results were measured on real parts,** and are marked so. The others are calculated or simulated on a computer."
    else:
        start = "**So far everything here is calculated or simulated on a computer. Nothing has been measured on a real part yet.**"
    text = "What each version is: [versions.md](versions.md). The newest result that still holds is shown, and the older ones are below each table."
    lines = [TOP.rstrip("\n"), "", start + " " + text, "", *glance(tests), *short_ones(tests)]
    for group, (title, about) in GROUPS.items():
        some = {id: test for id, test in tests.items() if test["group"] == group}
        if not some:
            continue
        lines += ["", f"## {title}", "", about, ""]
        if group == BENCH:
            lines += bench_list(some)
        else:
            older = history(some)
            what = "Older results, and how to run these tests again" if older else "How to run these tests again"
            lines += [*group_table(some), "", f"<details><summary>{what}</summary>", *older, *commands(some), "", "</details>"]
    return "\n".join(lines) + "\n"


def text(data: dict) -> str:
    """How results.json is written."""
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def save(data: dict):
    if found := problems(data):
        sys.exit("\n".join(found))
    DATA.write_text(text(data), encoding="utf-8", newline="\n")
    PAGE.write_text(page(data), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- the commands


def key(one: dict) -> tuple:
    """What makes a result a different one."""
    return one["day"], tuple(one["on"]), one["got"]


def git(*words: str) -> str:
    return subprocess.run(["git", *words], cwd=HERE, capture_output=True, text=True, encoding="utf-8").stdout


def fill_in(data: dict):
    """Looks up the commit of results that have come to main since they were written, so that their source can be found for good."""
    waiting = {(id, key(one)): one for id, test in data["tests"].items() for one in test["results"] if "from" in one and "://" not in one["from"] and "commit" not in one}
    still = dict(waiting)
    for commit in git("log", "origin/main", "--abbrev=7", "--format=%h", "--", DATA.name).split() if waiting else []:
        there = {(id, key(one)) for id, test in json.loads(git("show", f"{commit}:./{DATA.name}"))["tests"].items() for one in test["results"]}
        still = {what: one for what, one in still.items() if what in there}
        for one in still.values():
            one["commit"] = commit[:7]  # the last one that has it, going back, is where it came from


def put(tests: dict, id: str, test: dict, after: str | None):
    """Adds a test right behind another one, because those on real parts have an order. At the end if there is no such test."""
    names = list(tests)
    tests[id] = test
    for later in names[names.index(after) + 1 :] if after in names else []:
        tests[later] = tests.pop(later)


def merge(before: dict, main: dict, mine: dict) -> tuple[dict, list[str]]:
    """Main's list with what I changed since `before`."""
    both, said, none, last = copy.deepcopy(main), [], {"results": []}, None
    news = lambda some, id: {key(one) for one in some["tests"][id]["results"]} - {key(one) for one in before["tests"][id]["results"]}
    for id in before.get("tests", {}):  # taken out by one of us. It only stays if the other one has a new result of it
        if id in main["tests"] and id not in mine["tests"] and not news(main, id):
            del both["tests"][id]
    for id, test in mine["tests"].items():
        was = before.get("tests", {}).get(id, none)
        if id in before.get("tests", {}) and id not in main["tests"] and not news(mine, id):
            continue
        if id not in both.setdefault("tests", {}):
            put(both["tests"], id, {**test, "results": []}, last)
        there, last = both["tests"][id], id
        there.update({name: value for name, value in test.items() if name != "results" and value != was.get(name)})
        olds, nows = ({key(one): one for one in some["results"]} for some in (was, there))
        for one in test["results"]:
            if key(one) not in nows:
                if key(one) not in olds:
                    there["results"].append(copy.deepcopy(one))
            else:
                nows[key(one)].update({name: value for name, value in one.items() if value != olds.get(key(one), {}).get(name)})
    return both, said


def find(data: dict, id: str) -> dict:
    if id not in data["tests"]:
        from difflib import get_close_matches

        near = get_close_matches(id, data["tests"], 3, 0.4)
        sys.exit(f'There is no test "{id}". ' + (f"Did you mean {' or '.join(near)}? " if near else "") + "`python docs/results.py list` shows them all, and `new` adds one.")
    return data["tests"][id]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    one = commands.add_parser("list", help="the tests and their short names")
    one.add_argument("group", nargs="?")
    one = commands.add_parser("add", help="a result")
    one.add_argument("test")
    one.add_argument("got", help='what came out, such as "282 of 288"')
    one.add_argument("--on", nargs="*", default=[], help='the versions it was tested with, such as "walk v2"')
    one.add_argument("--passed", action="store_const", const=True)
    one.add_argument("--short", dest="passed", action="store_const", const=False)
    one.add_argument("--measured", action="store_true", help="on a real part")
    one.add_argument("--from", dest="source", help="the file or link the number stands in")
    one.add_argument("--note", help="one line that somebody needs to read it right")
    one.add_argument("--day", default=f"{date.today()}")
    one.add_argument("--run", help="its own command, if the test's doesn't make this number")
    one = commands.add_parser("new", help="a test")
    one.add_argument("test")
    one.add_argument("--group", required=True, choices=GROUPS)
    one.add_argument("--name", required=True)
    one.add_argument("--what", required=True, help="in plain words, one line")
    one.add_argument("--goal", help="what counts as passed")
    one.add_argument("--run", help="the command that runs it, from the top folder")
    one.add_argument("--how", help="for tests on real parts: how to do it")
    one.add_argument("--from", dest="source", help="where more about it stands, a file in the repo")
    one.add_argument("--after", help="the test it comes right behind. Tests on real parts have an order")
    one = commands.add_parser("void", help="results that turned out to be wrong")
    one.add_argument("test")
    one.add_argument("--on", nargs="+", required=True, help="those tested with all of these versions")
    one.add_argument("--why", required=True)
    args = parser.parse_args()

    data, done = load(), "docs/results.md is up to date"
    fill_in(data)
    if args.command == "list":
        for id, test in data["tests"].items():
            if args.group in (None, test["group"]):
                print(f"{id:26} {test['name']}. Goal: {test.get('goal') or 'none set'}")
        return
    if args.command == "add":
        test = find(data, args.test)
        result = {"day": args.day, "on": args.on, "got": args.got, "measured": args.measured or test["group"] == BENCH}
        result |= {name: value for name, value in (("passed", args.passed), ("note", args.note), ("from", args.source), ("run", args.run)) if value is not None}
        test["results"].append(result)
        done = f"{args.test}: {args.got}"
    elif args.command == "new":
        if args.test in data["tests"]:
            sys.exit(f'"{args.test}" is there already.')
        if args.after:
            find(data, args.after)
        made = {"group": args.group, "name": args.name, "what": args.what, "goal": args.goal, "run": args.run, "how": args.how, "from": args.source}
        put(data["tests"], args.test, {name: value for name, value in made.items() if value} | {"results": []}, args.after)
        done = f"{args.test} is a test now"
    elif args.command == "void":
        hit = [one for one in find(data, args.test)["results"] if set(args.on) <= set(one["on"]) and "void" not in one]
        if not hit:
            sys.exit(f"{args.test} has no result on {' and '.join(args.on)} that still holds.")
        for one in hit:
            one["void"] = args.why
        done = f"{len(hit)} of {args.test} no longer valid"
    save(data)
    print(f"{done}." + (" Now commit docs/results.json and docs/results.md." if args.command else ""))


if __name__ == "__main__":
    main()
