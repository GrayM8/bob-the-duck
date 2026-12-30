"""Stands in for gh while test_ship.py runs: one repo on disk, and a list of what happens each time ship.py looks."""

import json
import os
import subprocess
import sys
from pathlib import Path

STATE = Path(os.environ["PRETEND_GH"])
state = json.loads(STATE.read_text(encoding="utf-8"))
WHO = {f"GIT_{role}_{what}": value for role in ("AUTHOR", "COMMITTER") for what, value in (("NAME", "GitHub"), ("EMAIL", "github@example.com"))}


def git(*words, text="", fine=True):
    done = subprocess.run(["git", *words], cwd=state["origin"], input=text.encode(), capture_output=True, env=os.environ | WHO)
    assert not fine or done.returncode == 0, done.stderr
    return done.stdout.decode().strip()


def commit_on_main(tree, message):
    commit = git("commit-tree", tree, "-p", "main", "-F", "-", text=message)
    git("update-ref", "refs/heads/main", commit)
    return commit


def happens(event):
    """A test result, or somebody else's file on main."""
    if isinstance(event, str):
        state["result"] = event
        return
    lines = [line for line in git("ls-tree", "-r", "main").splitlines() if line.split("\t")[1] not in event]
    lines += [f"100644 blob {git('hash-object', '-w', '--stdin', text=text)}\t{file}" for file, text in event.items()]
    os.environ["GIT_INDEX_FILE"] = str(STATE.parent / "pretend-index")
    git("read-tree", "--empty")
    git("update-index", "--index-info", text="\n".join(lines) + "\n")
    commit_on_main(git("write-tree"), "Somebody else's change")


def squash():
    tree = git("merge-tree", "--write-tree", "main", state["branch"]).splitlines()[0]
    state["merged"] = commit_on_main(tree, f"{state['subject']}\n\n{state['said']}\n")


def view():
    if state["events"] and "merged" not in state:
        happens(state["events"].pop(0))
    tip = git("rev-parse", state["branch"], fine=False)
    if state["result"] == "passed" and state.get("auto_merge") and "merged" not in state:
        squash()
    conclusion = {"passed": "SUCCESS", "failed": "FAILURE"}.get(state["result"], "")
    jobs = [("Body / test", conclusion), ("All tests", conclusion)]
    clash = "merged" not in state and "CONFLICT" in git("merge-tree", "--write-tree", "main", state["branch"], fine=False)
    return {
        "state": "MERGED" if "merged" in state else "OPEN",
        "mergeable": "CONFLICTING" if clash else "MERGEABLE",
        "headRefOid": tip,
        "mergeCommit": {"oid": state.get("merged")},
        "statusCheckRollup": [{"name": name, "conclusion": end, "detailsUrl": "https://example.com/runs/5/job/7"} for name, end in jobs],
    }


words = sys.argv[1:]
option = lambda name: words[words.index(name) + 1]
state["calls"].append(words)
if words[:2] == ["repo", "view"]:
    print("me/robot")
elif words[:2] == ["pr", "create"]:
    state.update(branch=option("--head"), title=option("--title"), body=sys.stdin.buffer.read().decode(), number=state["number"] + 1)
    state.pop("merged", None)
    state.pop("auto_merge", None)
    print(f"https://example.com/me/robot/pull/{state['number']}")
elif words[:2] == ["pr", "merge"]:
    state.update(subject=option("--subject"), said=option("--body"))
    if "--auto" in words:
        state["auto_merge"] = True
    else:
        squash()
elif words[:2] == ["pr", "view"]:
    print(json.dumps(view()))
elif words[:2] == ["run", "rerun"]:
    state["result"] = "running"
elif words[1].endswith("/logs"):
    print("2026-12-30T06:00:00.0Z E   assert 3 == 4\n2026-12-30T06:00:00.1Z ##[error]Process completed with exit code 1.\n2026-12-30T06:00:01.0Z Post job cleanup")
elif words[1].endswith("/rules/branches/main"):
    print(json.dumps([{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "All tests"}]}}] if state["rules"] else []))
elif "/check-runs?" in words[1]:
    print(state["main"].pop(0) if len(state["main"]) > 1 else state["main"][0])
elif words[:2] == ["release", "view"]:
    sys.exit(0 if words[2] in state["releases"] else 1)
elif words[:2] == ["release", "create"]:
    state["releases"][words[2]] = {"notes": Path(option("--notes-file")).read_text(encoding="utf-8"), "files": [Path(word).name for word in words[words.index("--notes-file") + 2 :]]}
    print(f"https://example.com/me/robot/releases/tag/{words[2]}")
elif words[1].endswith("/branches/main"):
    print("{}")
else:
    print("true" if state["rules"] else "false")
STATE.write_text(json.dumps(state), encoding="utf-8")
