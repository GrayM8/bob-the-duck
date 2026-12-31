"""Gets your commits into main: opens a pull request, which goes in by itself once its tests have passed. Needs git and gh.

    python tools/ship.py "Lower the hood by 2 mm" "He looked stern with it. The screws stay where they are."
    python tools/ship.py "Lower the hood by 2 mm" "He looked stern with it." --picture docs/versions/head-v5.jpg --wait

    python tools/ship.py            # how is my last one doing? Once it is in, this brings your branch up to main
    python tools/ship.py --wait     # the same, and waits until it is in, or says which test failed and why
    python tools/ship.py --again    # after a fix: puts your new commits into the same pull request

Commit first, in as many commits as you like: main gets them as one, with the title and the text. Your own branch isn't
touched until it is in. If main has changed the same files meanwhile, --wait takes that in and lets the tests run again.

It refuses commits that would undo what others brought to main. `git reset --soft origin/main` makes such commits when main
has moved since your last rebase, so rebase first. --undo sends them anyway, for when you do want to take something back.
"""

import argparse
import json
import os
import random
import re
import shlex
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

import which_tests

GH = shlex.split(os.environ.get("SHIP_GH", "gh"))  # the tests put a stand-in here
EVERY = float(os.environ.get("SHIP_EVERY", 15))  # seconds between two looks at the tests
LONGEST = 40 * 60  # seconds that --wait waits
CHECK = "All tests"  # the last job of .github/workflows/tests.yml
MAIN = "origin/main"
TRIES = 8  # for a fetch while somebody else fetches
CREDIT = re.compile(r"co-?authored-by|generated (with|by) |claude-session|noreply@anthropic|\U0001f916", re.IGNORECASE)
BACK = 40  # how many of main's last changes it looks at, for one that my commits undo
LISTS = ("versions", "results")  # docs/versions.py and docs/results.py: each writes a page from a list that nearly everybody adds to
VERSIONS = {f"docs/{name}.{end}" for name in LISTS for end in ("json", "md")}


def run(words: list[str], fine=(0,), text: str = "", **more) -> subprocess.CompletedProcess:
    """fine: the exit codes that don't stop everything. None of them does when it is empty."""
    done = subprocess.run(words, capture_output=True, input=text.encode(), **more)  # as bytes, or Windows changes the line ends
    done.stdout, done.stderr = (said.decode("utf-8", "replace").replace("\r\n", "\n") for said in (done.stdout, done.stderr))
    if fine and done.returncode not in fine:
        sys.exit(f"`{' '.join(words[:4])} ...` didn't work:\n{(done.stderr or done.stdout).strip()}")
    return done


def git(*words: str, **more) -> str:
    return run(["git", *words], **more).stdout.strip()


def gh(*words: str, **more) -> str:
    return run([*GH, *words], **more).stdout.strip()


def fetch(*more: str):
    """Brings origin/main up to date. All worktrees share it, so when two fetch at the same moment, one of them can't lock it:
    that one waits a moment and tries again. Anything else that goes wrong stops everything at once."""
    for tries_left in reversed(range(TRIES)):
        words = ["git", "fetch", "--quiet", *more, "origin", "main"]
        done = run(words, fine=())
        if not done.returncode:
            return
        if not tries_left or "cannot lock ref" not in done.stderr:
            sys.exit(f"`{' '.join(words)}` didn't work:\n{done.stderr.strip()}")
        time.sleep(random.uniform(0.2, 1.5))


def steady_output():
    """A test's words may have letters that a Windows window can't show."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")


def say(*words):
    print(f"{time.strftime('%H:%M')} ", *words, flush=True)


# ---------------------------------------------------------------- what I sent last, kept in this worktree's own git folder


def note() -> Path:
    return Path(git("rev-parse", "--absolute-git-dir")) / "ship.json"


def last() -> dict | None:
    return json.loads(note().read_text(encoding="utf-8")) if note().exists() else None


def remember(sent: dict):
    note().write_text(json.dumps(sent, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- what can be wrong before anything is sent


def without(commit: str, change: str) -> tuple[set[str], set[str]]:
    """Takes one change of main out of a commit. Gives the files that this alters, and those where it doesn't fit any more."""
    words = ["merge-tree", "--write-tree", "--name-only", "--no-messages", "-X", "no-renames", f"--merge-base={change}", commit, f"{change}^"]
    tree, *clash = run(["git", *words], fine=(0, 1)).stdout.strip().splitlines()
    return set(git("diff", "--name-only", "--no-renames", commit, tree).splitlines()), {file for file in clash if file}


def undone() -> dict[str, list[str]]:
    """The changes to main that aren't in my files any more, though main still has them, each with its files."""
    before = git("merge-base", MAIN, "HEAD")
    mine = set(git("diff", "--name-only", "--find-renames", before, "HEAD").splitlines())
    found = {}
    lately = git("log", f"-{BACK}", "--min-parents=1", "--first-parent", "--no-renames", "--name-only", "--format=%x00%h", before)
    for one in lately.split("\0")[1:]:
        change, *files = one.split("\n")
        gone = mine & set(files)
        gone = gone and gone - set.union(*without("HEAD", change))
        if gone and (gone := gone & set.union(*without(before, change))):
            found[git("log", "-1", "--format=%h %s", change)] = sorted(gone)
    return found


def check(title: str, text: str, pictures: list[str], undo: bool = False):
    if "\n" in title or not 10 <= len(title) <= 100 or title.endswith("."):
        sys.exit("The title is one line of 10 to 100 letters that says what changes, without a period.")
    if len(text) < 20:
        sys.exit("Say in the text what changed and why, in a plain sentence or two.")
    if left := git("status", "--porcelain", "--untracked-files=no"):
        sys.exit(f"These changes aren't committed, so they would stay behind. Commit them, or put them back:\n{left}")
    if not git("log", "--format=%h", f"{MAIN}..HEAD"):
        sys.exit("There is nothing to send: main has all your commits.")
    if new := git("ls-files", "--others", "--exclude-standard").splitlines():
        say(f"Not in it, because git doesn't know them: {', '.join(new[:5])}{' and more' if len(new) > 5 else ''}")
    me = git("config", "user.email")
    for line in git("log", "--no-merges", "--format=%h%x09%ae%x09%B%x00", f"{MAIN}..HEAD").split("\0"):
        commit, _, rest = line.strip().partition("\t")
        author, _, message = rest.partition("\t")
        if commit and (author != me or CREDIT.search(message)):
            sys.exit(f"{commit} names somebody besides the owner, as its author or in its message. Only {me} may be there: `git commit --amend --reset-author`.")
    if CREDIT.search(title + text):
        sys.exit("No credits to anybody in the title or the text.")
    added = git("diff", f"{MAIN}...HEAD")
    if marks := re.search(r"^\+(<{7}|>{7}) .*", added, re.MULTILINE):
        sys.exit(f"There are leftover merge marks in it: {marks.group()}")
    if not undo and (lost := undone()):
        sys.exit(
            "Your commits would undo what others brought to main:\n"
            + "".join(f"  {change}: {', '.join(files)}\n" for change, files in lost.items())
            + "That happens after `git reset --soft origin/main` when main has moved since your last rebase.\n"
            "Get a file back with `git checkout origin/main -- FILE`, or put both changes together in it if it is yours too, and commit.\n"
            "If you do want to take it back, add --undo."
        )
    known = set(git("ls-files", "--full-name", ":/").splitlines())
    if wrong := [name for name in pictures if name.replace("\\", "/") not in known]:
        sys.exit(f"No such picture in the repo: {', '.join(wrong)}. Give its path from the top folder, and commit it.")


# ---------------------------------------------------------------- one commit out of mine and main


def content(tree: str, file: str) -> str | None:
    done = run(["git", "show", f"{tree}:{file}"], fine=())
    return done.stdout if done.returncode == 0 else None


def with_files(tree: str, files: dict[str, str]) -> str:
    """The same tree with some files changed, without touching the files on disk."""
    with tempfile.TemporaryDirectory() as folder:
        env = os.environ | {"GIT_INDEX_FILE": str(Path(folder) / "index")}
        git("read-tree", tree, env=env)
        for file, text in files.items():
            blob = git("hash-object", "-w", "--stdin", text=text)
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{file}", env=env)
        return git("write-tree", env=env)


def both_lists(name: str, tree: str, main: str, mine: str) -> dict[str, str]:
    """The list of versions or of results with main's entries and mine, and its page."""
    program = types.ModuleType(name)
    program.__file__ = str(Path(git("rev-parse", "--show-toplevel")) / "docs" / f"{name}.py")
    exec(compile(content(tree, f"docs/{name}.py"), program.__file__, "exec"), program.__dict__)
    before = git("merge-base", main, mine)
    lists = [json.loads(content(commit, f"docs/{name}.json") or "{}") for commit in (before, main, mine)]
    data, said = program.merge(*lists)
    for line in said:
        say(line)
    return {f"docs/{name}.json": program.text(data), f"docs/{name}.md": program.page(data)}


def together(mine: str) -> str:
    """The files of main with my changes in them."""
    done = run(["git", "merge-tree", "--write-tree", "--name-only", "--no-messages", MAIN, mine], fine=(0, 1))
    tree, *clash = done.stdout.strip().splitlines()
    clash = [file for file in clash if file]
    if set(clash) - VERSIONS:
        sys.exit(
            f"Main has changed the same lines as you in: {', '.join(clash)}\n"
            "Run `git rebase origin/main`, put both changes together in these files, `git add` them, `git rebase --continue`,\n"
            "and then this again" + (" with --again." if last() else ".")
        )
    changed = lambda commit: set(git("diff", "--name-only", git("merge-base", MAIN, mine), commit).splitlines())
    for name in LISTS:
        if f"docs/{name}.json" in changed(MAIN) & changed(mine) or {f"docs/{name}.json", f"docs/{name}.md"} & set(clash):
            tree = with_files(tree, both_lists(name, tree, MAIN, mine))
    return tree


def push(sent: dict):
    """Puts my commits, as one on top of main, onto the pull request's branch. Always adds to it, never overwrites it."""
    mine = sent["mine"]
    tree = together(mine)
    main = git("rev-parse", MAIN)
    if tree == git("rev-parse", f"{MAIN}^{{tree}}"):
        sys.exit("There is nothing to send: main has all of this already.")
    parents = [sent["pushed"], *([main] if main != sent["main"] else [])] if "pushed" in sent else [main]
    commit = git("commit-tree", tree, *(word for parent in parents for word in ("-p", parent)), "-F", "-", text=f"{sent['title']}\n\n{sent['text']}\n")
    git("push", "--quiet", "origin", f"{commit}:refs/heads/{sent['branch']}")
    sent.update(pushed=commit, main=main)


# ---------------------------------------------------------------- the pull request


def repo() -> str:
    return gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")


def goes_in_alone(name: str) -> bool:
    """Whether GitHub puts it in by itself: auto-merge is on, and main asks for the tests. Without the second it wouldn't wait."""
    if gh("api", f"repos/{name}", "--jq", ".allow_auto_merge") != "true":
        return False
    rules = json.loads(gh("api", f"repos/{name}/rules/branches/main"))
    asked = [one["context"] for rule in rules if rule["type"] == "required_status_checks" for one in rule["parameters"]["required_status_checks"]]
    older = json.loads(gh("api", f"repos/{name}/branches/main")).get("protection", {}).get("required_status_checks", {}).get("contexts", [])
    return CHECK in asked + older


def merge(sent: dict, alone: bool):
    """Takes it in as one commit with my title and text, now or, with `alone`, as soon as GitHub may. The words are given here,
    because GitHub's own would list everybody who wrote one of the commits."""
    more = ["--auto"] if alone else []
    subject = f"{sent['title']} (#{sent['number']})"
    words = ["pr", "merge", str(sent["number"]), "-R", sent["repo"], *more, "--squash", "--subject", subject, "--body", sent["text"], "--author-email", git("config", "user.email")]
    done = run([*GH, *words], fine=())
    if done.returncode:
        say(f"GitHub didn't take that, so it is tried again: {done.stderr.strip()}")
        time.sleep(EVERY)


def send(title: str, text: str, pictures: list[str]) -> dict:
    name = repo()
    short = re.sub(r"[^a-z0-9]+", "-", title.lower())[:40].strip("-")
    mine = git("rev-parse", "HEAD")
    sent = {"repo": name, "title": title, "text": text, "branch": f"{short}-{mine[:7]}", "mine": mine}
    push(sent)
    shown = "".join(f"\n\n![{Path(p).stem}](https://raw.githubusercontent.com/{name}/{sent['pushed']}/{Path(p).as_posix()})" for p in pictures)
    url = gh("pr", "create", "-R", name, "--base", "main", "--head", sent["branch"], "--title", title, "--body-file", "-", text=text + shown)
    sent.update(number=int(url.rstrip("/").rsplit("/", 1)[1]), url=url.splitlines()[-1])
    remember(sent)
    sent["alone"] = goes_in_alone(name)
    if sent["alone"]:
        merge(sent, True)
    remember(sent)
    say(f"Pull request {sent['number']} is open: {sent['url']}")
    return sent


def look(sent: dict) -> dict:
    return json.loads(gh("pr", "view", str(sent["number"]), "-R", sent["repo"], "--json", "state,mergeable,statusCheckRollup,mergeCommit,headRefOid"))


BAD = ("FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE")


def why(sent: dict, job: dict) -> str:
    """The end of what a failed job wrote."""
    number = re.search(r"/job/(\d+)", job.get("detailsUrl") or "")
    if not number:
        return ""
    log = gh("api", f"repos/{sent['repo']}/actions/jobs/{number.group(1)}/logs", fine=())
    lines = [re.sub(r"^\S+Z ", "", line) for line in log.splitlines()]
    end = next((i for i, line in enumerate(lines) if line.startswith("##[error]")), len(lines))
    return "\n".join("    " + line for line in lines[max(0, end - 40) : end + 1])


def tested(sent: dict, seen: dict) -> str:
    """Says "passed", "running", or stops with what failed."""
    jobs = [job for job in seen["statusCheckRollup"] or [] if job.get("name")] if seen["headRefOid"] == sent["pushed"] else []
    failed = [job for job in jobs if job["conclusion"] in BAD and job["name"] != CHECK]
    final = next((job for job in jobs if job["name"] == CHECK), None)
    if failed or final and final["conclusion"] in BAD:
        for job in failed[:3]:
            say(f"{job['name']}: {job['conclusion'].lower().replace('_', ' ')}. {job.get('detailsUrl')}\n{why(sent, job)}")
        sys.exit(
            f"Pull request {sent['number']} did not pass: {', '.join(job['name'] for job in failed) or CHECK}.\n"
            "Fix it, commit, and run `python tools/ship.py --again --wait`. Without a new commit that runs the failed tests once more."
        )
    return "passed" if final and final["conclusion"] == "SUCCESS" else "running"


def behind(sent: dict) -> list[str]:
    """What both main and I changed since my commits were put on top of it. Texts, the versions and the results don't count: no
    test depends on how two changes to them go together, and nearly everybody changes them."""
    since = lambda commit: set(git("diff", "--name-only", sent["main"], commit).splitlines()) - VERSIONS
    return sorted(file for file in since(MAIN) & since(sent["pushed"]) if not file.endswith(".md"))


def landed(sent: dict, before: str) -> list[str]:
    """One line for each change that came to main since then and has to do with mine."""
    files = lambda start, end: git("diff", "--name-only", "--no-renames", start, end).splitlines()
    mine, said = files(sent["main"], sent["pushed"]), []
    for commit in git("log", "--reverse", "--format=%H", f"{before}..{MAIN}").splitlines():
        theirs = files(f"{commit}^", commit)
        same = [file for file in theirs if file in mine and file not in VERSIONS]
        tests = [name for name in which_tests.TESTS if name in which_tests.needed(theirs) & which_tests.needed(mine)]
        if same or tests:
            what = f"the same files as yours ({', '.join(same[:3])}{' and more' if len(same) > 3 else ''})" if same else f"other files, but the same tests as yours ({', '.join(tests)})"
            said.append(f'"{git("show", "-s", "--format=%s", commit)}" came to main meanwhile. It touches {what}. There is nothing you have to do.')
    return said


def settle(sent: dict, seen: dict):
    """It is in: brings my branch to main, keeps what I did since, and removes the pull request's branch."""
    merged = seen["mergeCommit"]["oid"]
    for _ in range(10):
        fetch()
        if not run(["git", "merge-base", "--is-ancestor", merged, MAIN], fine=()).returncode:
            break
        time.sleep(min(EVERY, 3))
    done = run(["git", "rebase", "--quiet", "--autostash", "--onto", MAIN, sent["mine"]], fine=())
    if done.returncode:
        run(["git", "rebase", "--abort"], fine=())
        note().unlink()
        sys.exit(f"Pull request {sent['number']} is in main, but what you did since doesn't fit on top. Run `git rebase --onto {MAIN} {sent['mine'][:9]}` and put it right.")
    run(["git", "push", "--quiet", "origin", "--delete", sent["branch"]], fine=())
    note().unlink()
    say(f"Pull request {sent['number']} is in main as {merged[:7]}, and your branch is up to date with it.")


def follow(sent: dict, wait: bool) -> bool:
    """Looks how it is doing, once or until it is in. True when it is in."""
    start, told, main = time.time(), False, git("rev-parse", MAIN)
    while True:
        fetch()
        seen = look(sent)
        if seen["state"] == "OPEN" and main != git("rev-parse", MAIN):
            for line in landed(sent, main):
                say(line)
            main = git("rev-parse", MAIN)
        if seen["state"] == "MERGED":
            settle(sent, seen)
            return True
        if seen["state"] == "CLOSED":
            note().unlink()
            sys.exit(f"Somebody closed pull request {sent['number']} without taking it in. Your commits are still here.")
        now = tested(sent, seen)
        same = behind(sent)
        if (seen["mergeable"] == "CONFLICTING" or same) and wait:
            say(f"Main has changed the same files ({', '.join(same[:4]) or 'see the pull request'}): taking that in and testing again.")
            push(sent)
            remember(sent)
            continue
        if now == "passed" and not sent["alone"]:
            merge(sent, False)
            continue
        if not wait:
            say(f"Pull request {sent['number']}: {'its tests passed and it goes in now' if now == 'passed' else 'its tests are running'}. {sent['url']}")
            return False
        if not told:
            say("Waiting for its tests, about 6 minutes at most." if now == "running" else "Its tests passed. GitHub puts it in now.")
            told = True
        if time.time() - start > LONGEST:
            sys.exit(f"Still not in after {LONGEST // 60} minutes: {sent['url']}")
        time.sleep(EVERY)


def again(sent: dict):
    """My commits as they are now, in the same pull request. Without a new one, the failed tests run once more."""
    mine = git("rev-parse", "HEAD")
    if mine == sent["mine"] and not behind(sent):
        runs = {found.group(1) for job in look(sent)["statusCheckRollup"] or [] if job.get("conclusion") in BAD and (found := re.search(r"/runs/(\d+)", job.get("detailsUrl") or ""))}
        if not runs:
            sys.exit("There is no new commit, and no test failed.")
        for one in runs:
            gh("run", "rerun", one, "--failed", "-R", sent["repo"])
        say("No new commit, so the failed tests run once more.")
        for _ in range(8):  # until GitHub has forgotten that they failed
            time.sleep(min(EVERY, 10))
            if not any(job.get("conclusion") in BAD for job in look(sent)["statusCheckRollup"]):
                break
        return
    sent["mine"] = mine
    push(sent)
    remember(sent)
    say(f"Pull request {sent['number']} has your new commits.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("title", nargs="?", help="what changes, in one line: it becomes the line in main's history")
    parser.add_argument("text", nargs="?", help="what changed and why, in a few plain sentences")
    parser.add_argument("--picture", action="append", default=[], metavar="PATH", help="a picture in the repo to show, as often as you like")
    parser.add_argument("--wait", action="store_true", help="until it is in main")
    parser.add_argument("--again", action="store_true", help="after a fix, for the pull request that is open")
    parser.add_argument("--undo", action="store_true", help="your commits take back something that is in main, and that is what you want")
    args = parser.parse_args()
    if args.title and not args.text:
        parser.error('it takes a title and a text: python tools/ship.py "Title" "What changed and why."')

    steady_output()
    os.chdir(git("rev-parse", "--show-toplevel"))
    fetch()
    sent = last()
    if sent and args.title:
        say(f"Your last pull request, {sent['number']}, comes first.")
        follow(sent, wait=True)
        sent = None
    if args.title:
        check(args.title, args.text, args.picture, args.undo)
        sent = send(args.title, args.text, args.picture)
        if not args.wait and sent["alone"]:
            say("It goes in by itself once its tests pass. `python tools/ship.py` says how it is doing.")
            return
        if not args.wait:
            say("Until main has its rules, GitHub can't put it in by itself, so this waits for the tests and does it.")
        follow(sent, wait=True)
        return
    if not sent:
        sys.exit("Nothing of yours is on its way." + ("" if args.again or args.wait else " " + __doc__.split("\n\n")[1].strip()))
    if args.again:
        check(sent["title"], sent["text"], [], args.undo)
        again(sent)
    follow(sent, args.wait or args.again and not sent["alone"])


if __name__ == "__main__":
    main()
