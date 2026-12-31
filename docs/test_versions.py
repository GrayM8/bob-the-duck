"""The list of versions makes sense, the page says the same, and the command can't be used wrongly.

    uv run --with pytest pytest docs/test_versions.py
"""

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import versions


def test_the_list_makes_sense():
    assert versions.problems(versions.load()) == []


def test_the_page_matches_the_list():
    assert versions.PAGE.read_text(encoding="utf-8") == versions.page(versions.load()), "Run `python docs/versions.py`."


def test_every_picture_is_used_and_small():
    used = {one["picture"] for thing in versions.things(versions.load()).values() for one in thing["versions"] if "picture" in one}
    files = {file.name for file in versions.PICTURES.glob("*")}
    assert used == files
    assert all((versions.PICTURES / name).stat().st_size < 60_000 for name in used)


def test_a_part_knows_its_versions():
    feet, sole = (versions.in_use(versions.load()[name])["version"] for name in ("feet", "sole"))
    assert versions.of("left_sole") == f"Feet {feet}, sole {sole}"
    assert versions.of("computer") == ""


def git(folder: Path, *words: str) -> str:
    who = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", *who, *words], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A small copy of the repo with a main branch to push to."""
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin")
    git(tmp_path, "clone", "-q", "origin", "work")
    work = tmp_path / "work"
    git(work, "checkout", "-q", "-B", "main")
    shutil.copytree(versions.HERE, work / "docs", ignore=shutil.ignore_patterns("__pycache__"))
    data = versions.load()  # a version that is still on its way has no commit. Here everything is on main already
    for one in (one for thing in versions.things(data).values() for one in thing["versions"]):
        one.setdefault("commit", "0000000")
    (work / "docs" / "versions.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    (work / "docs" / "versions.md").write_text(versions.page(data), encoding="utf-8", newline="\n")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "Lower the hood")
    git(work, "push", "-q", "origin", "main")
    return work


def run(repo: Path, *words: str):
    done = subprocess.run([sys.executable, "docs/versions.py", *words], cwd=repo, capture_output=True, text=True, encoding="utf-8")
    data = json.loads((repo / "docs" / "versions.json").read_text(encoding="utf-8"))
    assert (repo / "docs" / "versions.md").read_text(encoding="utf-8") == versions.page(data)
    return done.returncode, done.stdout + done.stderr, data


def test_a_new_version_in_one_line(repo):
    was = versions.in_use(versions.load()["head"])["version"]
    big = max(versions.number(one["version"])[0] for one in versions.load()["head"]["versions"])
    code, said, data = run(repo, "add", "Head", "The hood is 2 mm lower, so that he looks less stern.", "--state", "in use")
    assert code == 0 and "Lower the hood" in said, said
    states = {one["version"]: one["state"] for one in data["head"]["versions"]}
    assert states[f"v{big + 1}"] == "in use" and states[was] == "replaced"
    assert data["head"]["versions"][-1]["commit"] == git(repo, "rev-parse", "--short=7", "HEAD")

    code, said, _ = run(repo, "add", "head", "The same thing once more by mistake.", "--state", "in use")
    assert code and "already comes from this commit" in said
    git(repo, "commit", "-q", "--allow-empty", "-m", "Stiffen the posts")
    code, said, _ = run(repo, "add", "head", "Stiffer screw posts.", "--state", "in-use", "--small", "--commit", "HEAD")
    assert code and "not on main yet" in said
    code, said, data = run(repo, "add", "head", "Stiffer screw posts.", "--state", "in-use", "--small")
    assert code == 0 and data["head"]["versions"][-1]["version"] == f"v{big + 1}.1", said
    assert "commit" not in data["head"]["versions"][-1] and "tools/ship.py" in said
    git(repo, "commit", "-q", "-a", "-m", "Its version")
    git(repo, "push", "-q", "origin", "main")
    code, said, data = run(repo)  # whoever uses the list next fills in the commit
    assert data["head"]["versions"][-1]["commit"] == git(repo, "rev-parse", "--short=7", "HEAD")
    git(repo, "commit", "-q", "-a", "-m", "Fill it in")
    git(repo, "push", "-q", "origin", "main")
    code, said, data = run(repo, "approve", "head", f"v{big + 1}.1", "--commit", "HEAD")
    assert code == 0 and "approved" in data["head"]["versions"][-1]


def test_a_small_change_to_one_that_is_not_in_use(repo):
    was = versions.in_use(versions.load()["head"])["version"]
    code, said, data = run(repo, "add", "head", "The first head, only tried again.", "--state", "tried", "--of", "v1")
    assert code == 0 and data["head"]["versions"][-1]["version"].startswith("v1."), said
    assert versions.in_use(data["head"])["version"] == was
    code, said, _ = run(repo, "add", "head", "Of nothing.", "--state", "tried", "--of", "v99")
    assert code and "There is no head v99" in said


def test_two_lists_become_one():
    before = {"sole": {"name": "Sole", "about": "Soft.", "parts": [], "versions": [{"version": "v1", "state": "in use", "what": "First."}]}}
    first, main, mine = before["sole"]["versions"][0], copy.deepcopy(before), copy.deepcopy(before)
    for data, what in ((main, "Theirs."), (mine, "Mine.")):
        data["sole"]["versions"] = [{**first, "state": "replaced"}, {"version": "v2", "state": "in use", "what": what}]
    mine["sole"]["versions"].append({"version": "v3", "state": "tried, not used", "what": "Mine too."})
    mine["wheel"] = {"name": "Wheel", "about": "", "parts": [], "versions": [{"version": "v1", "state": "in use", "what": "New."}]}
    both, said = versions.merge(before, main, mine)
    assert [(one["version"], one["state"], one["what"]) for one in both["sole"]["versions"]] == [
        ("v1", "replaced", "First."), ("v2", "replaced", "Theirs."), ("v3", "in use", "Mine."), ("v4", "tried, not used", "Mine too."),
    ]  # fmt: skip
    assert both["wheel"] == mine["wheel"] and len(said) == 2
    assert versions.merge(before, before, mine)[0] == mine and versions.merge(before, main, before)[0] == main


def robot_of(*numbers):
    """A list with two things in it, and robots with these numbers."""
    thing = lambda name, *had: {"name": name, "about": "", "parts": [], "versions": [{"version": v, "date": "2026-12-30 01:00", "state": "replaced", "what": f"{name} {v} is good."} for v in had]}
    data = {"head": thing("Head", "v1", "v1.1", "v2"), "sole": thing("Sole", "stock", "v1")}
    data["head"]["versions"][0]["state"] = data["sole"]["versions"][0]["state"] = "in use"
    for step in numbers:
        versions.next_robot(data, "A robot that works.", step)
        moved = data["head"]["versions"]
        versions.set_state(data["head"], next(one for one in moved if one["state"] != "in use"), "in use")
    return data


def test_versions_of_the_whole_robot():
    data = robot_of(None)
    assert [one["version"] for one in versions.robots(data)] == ["v0.1.0"]
    assert versions.robots(data)[0]["parts"] == {"head": "v1", "sole": "stock"}
    versions.next_robot(data, "A stiffer head.")  # v1 to v1.1
    versions.set_state(data["head"], data["head"]["versions"][2], "in use")
    versions.next_robot(data, "A head that looks different.")  # v1.1 to v2
    with pytest.raises(SystemExit, match="Nothing in use has changed"):
        versions.next_robot(data, "The same once more.")
    with pytest.raises(SystemExit, match="the step can be: small"):
        versions.set_state(data["sole"], data["sole"]["versions"][1], "in use")
        versions.next_robot(data, "Too early for this.", "anew")
    versions.next_robot(data, "The first printed one.", "printed")
    assert [one["version"] for one in versions.robots(data)] == ["v0.1.0", "v0.1.1", "v0.2.0", "v1.0.0"]
    assert versions.robot_numbers("v1.0.0") == {"small": "v1.0.1", "bigger": "v1.1.0", "anew": "v2.0.0"}
    assert [one["state"] for one in versions.robots(data)] == ["replaced"] * 3 + ["in use"]
    assert versions.robot_problems(data) == []
    page = versions.page(data)
    assert "**[v1.0.0](" in page and "sole stock to v1" in page and "head v1.1 to v2" in page
    versions.robots(data)[1]["version"] = "v0.3.0"
    assert "it can't come after v0.1.0" in versions.robot_problems(data)[0]


def test_the_robot_is_no_part():
    data = robot_of(None)
    assert versions.ROBOT not in versions.things(data)
    with pytest.raises(SystemExit, match="There are: head, sole"):
        versions.find(data, "robot")
    main, mine = copy.deepcopy(data), copy.deepcopy(data)
    versions.next_robot(mine, "A stiffer head.")
    assert versions.merge(data, main, mine)[0] == mine
    versions.next_robot(main, "Somebody else's.")
    with pytest.raises(SystemExit, match="Somebody else made a version of the robot"):
        versions.merge(data, main, mine)


def test_somebody_else_was_quicker(repo):
    git(repo.parent, "clone", "-q", "origin", "other")
    other = repo.parent / "other"
    assert run(other, "add", "sole", "Softer by one half.", "--state", "in use")[0] == 0
    git(other, "commit", "-q", "-a", "-m", "Enter the softer sole")
    git(other, "push", "-q", "origin", "main")
    code, said, _ = run(repo, "add", "head", "Something is different.", "--state", "in use")
    assert code and "git pull --rebase" in said


@pytest.mark.parametrize(
    "words, answer",
    [
        (("add", "haed", "Something is different.", "--state", "in use"), 'Did you mean "head"?'),
        (("add", "head", "Smaller than the old one.", "--state", "in use"), 'Say which version you mean, such as "head v3"'),
        (("add", "head", "no period", "--state", "in use"), "with a period at the end"),
        (("add", "head", "Something is different.", "--state", "done"), "has to be one of"),
        (("add", "head", "Something is different."), "--state"),
        (("add", "head", "Something is different.", "--state", "in use", "--picture", "none.jpg"), "there is no picture"),
        (("state", "head", "v99", "in use"), "There is no head v99"),
    ],
)
def test_mistakes_change_nothing_and_say_what_is_wrong(repo, words, answer):
    was = json.loads((repo / "docs" / "versions.json").read_text(encoding="utf-8"))
    code, said, data = run(repo, *words)
    assert code and answer in said, said
    assert data == was
