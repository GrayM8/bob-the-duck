"""ship.py from the first commit to main, with a repo on disk and a stand-in for GitHub (pretend_gh.py)."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import ship

HERE = Path(__file__).parent
DOCS = HERE.parent / "docs"
TITLE, TEXT = "Lower the hood by 2 mm", "He looked stern with it. The screws stay where they are."


class Desk:
    """A helper's folder, and what GitHub does."""

    def __init__(self, folder: Path):
        self.work, self.state = folder / "work", folder / "gh.json"
        self.git("init", "-q", "--bare", "-b", "main", "origin", at=folder)
        self.git("clone", "-q", "origin", "work", at=folder)
        self.git("config", "user.name", "Owner")
        self.git("config", "user.email", "owner@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.autocrlf", "false")
        self.git("checkout", "-q", "-B", "main")
        self.set(origin=str(folder / "origin"), calls=[], number=0, events=[], result="running", rules=False, main=["success"], releases={})
        self.commit({"hood.txt": "high\n", "notes.md": "one\ntwo\n"}, "Start")
        self.git("push", "-q", "origin", "main")
        self.git("checkout", "-q", "-b", "helper")

    def git(self, *words, at=None):
        done = subprocess.run(["git", *words], cwd=at or self.work, capture_output=True, text=True, encoding="utf-8")
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def set(self, **more):
        old = json.loads(self.state.read_text(encoding="utf-8")) if self.state.exists() else {}
        self.state.write_text(json.dumps(old | more), encoding="utf-8")

    def get(self, name):
        return json.loads(self.state.read_text(encoding="utf-8")).get(name)

    def commit(self, files: dict, message: str):
        for name, text in files.items():
            (self.work / name).parent.mkdir(exist_ok=True)
            (self.work / name).write_text(text, encoding="utf-8", newline="\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)

    def ship(self, *words):
        env = os.environ | {"SHIP_GH": f'"{Path(sys.executable).as_posix()}" "{(HERE / "pretend_gh.py").as_posix()}"', "PRETEND_GH": str(self.state), "SHIP_EVERY": "0"}
        done = subprocess.run([sys.executable, str(HERE / "ship.py"), *words], cwd=self.work, capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def on_main(self, file):
        return self.git("show", f"main:{file}", at=self.get("origin"))


@pytest.fixture
def desk(tmp_path):
    return Desk(tmp_path)


def lock_main(desk, monkeypatch, gone_after: int) -> list:
    """Main has moved, and another worktree is just fetching: it lets go after so many waits. The waits, as they come."""
    desk.commit({"news.txt": "news\n"}, "News")
    desk.git("push", "-q", "origin", "HEAD:main")
    desk.git("update-ref", "refs/remotes/origin/main", "HEAD~1")
    lock, waits = desk.work / ".git" / "refs" / "remotes" / "origin" / "main.lock", []
    lock.touch()

    def sleep(seconds):
        waits.append(seconds)
        if len(waits) == gone_after:
            lock.unlink()

    monkeypatch.chdir(desk.work)
    monkeypatch.setattr(ship.time, "sleep", sleep)
    return waits


def test_two_worktrees_fetch_at_the_same_moment(desk, monkeypatch):
    waits = lock_main(desk, monkeypatch, gone_after=3)
    ship.fetch()
    assert len(waits) == 3 and len(set(waits)) > 1  # by chance, or both would come back at the same moment again
    assert desk.git("rev-parse", "origin/main") == desk.git("rev-parse", "HEAD")


def test_a_fetch_doesnt_try_forever(desk, monkeypatch):
    waits = lock_main(desk, monkeypatch, gone_after=-1)
    with pytest.raises(SystemExit, match="cannot lock ref"):
        ship.fetch()
    assert len(waits) == ship.TRIES - 1


def test_a_fetch_that_fails_for_another_reason_stops_at_once(desk, monkeypatch):
    waits = lock_main(desk, monkeypatch, gone_after=1)
    desk.git("remote", "set-url", "origin", "nowhere")
    with pytest.raises(SystemExit, match="nowhere"):
        ship.fetch()
    assert not waits


def test_from_two_commits_to_one_on_main(desk):
    desk.commit({"hood.txt": "low\n"}, "wip")
    desk.commit({"new.txt": "new\n", "hood.jpg": "picture"}, "wip 2")
    desk.set(events=["running", "running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--picture", "hood.jpg", "--wait")
    assert code == 0, said
    assert desk.on_main("hood.txt") == "low" and desk.on_main("new.txt") == "new"
    message = desk.git("log", "-1", "--format=%B", "main", at=desk.get("origin"))
    assert message == f"{TITLE} (#1)\n\n{TEXT}"
    assert "/hood.jpg)" in desk.get("body") and "hood.jpg" not in message
    assert desk.git("rev-parse", "HEAD") == desk.git("rev-parse", "origin/main")  # the helper's branch is where main is
    assert desk.git("branch", "--show-current") == "helper"
    assert desk.git("branch", "--list", at=desk.get("origin")).split() == ["*", "main"]  # and the pull request's is gone
    assert not [call for call in desk.get("calls") if "--auto" in call]


def test_github_puts_it_in_alone_once_main_has_its_rules(desk):
    desk.set(rules=True)
    desk.commit({"hood.txt": "low\n"}, "Lower")
    code, said = desk.ship(TITLE, TEXT)
    assert code == 0 and "goes in by itself" in said, said
    assert [call for call in desk.get("calls") if "--auto" in call]
    code, said = desk.ship()
    assert code == 0 and "tests are running" in said, said
    desk.commit({"later.txt": "more\n"}, "Go on meanwhile")
    (desk.work / "hood.txt").write_text("not committed yet\n", encoding="utf-8")
    desk.set(events=["passed"])
    code, said = desk.ship()
    assert code == 0 and "is in main" in said, said
    assert desk.git("log", "--format=%s", "origin/main..HEAD") == "Go on meanwhile"  # what came after is kept, on top of main
    assert (desk.work / "hood.txt").read_text(encoding="utf-8") == "not committed yet\n"


def test_a_failed_test_is_shown_and_can_be_fixed(desk):
    desk.commit({"hood.txt": "lwo\n"}, "Lower")
    desk.set(events=["running", "failed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code and "Body / test" in said and "assert 3 == 4" in said and "--again" in said, said
    assert desk.on_main("hood.txt") == "high"
    desk.commit({"hood.txt": "low\n"}, "Fix")
    desk.git("commit", "-q", "--amend", "-m", "Fix it better")
    desk.set(events=["running", "passed"], result="running")
    code, said = desk.ship("--again", "--wait")
    assert code == 0 and desk.on_main("hood.txt") == "low", said
    assert desk.get("number") == 1


def test_a_test_that_failed_by_chance_runs_again(desk):
    desk.commit({"hood.txt": "low\n"}, "Lower")
    desk.set(events=["failed"])
    assert desk.ship(TITLE, TEXT, "--wait")[0]
    desk.set(events=["failed", "failed", "running", "passed"])
    code, said = desk.ship("--again", "--wait")
    assert code == 0 and "failed tests run once more" in said and desk.on_main("hood.txt") == "low", said


def test_main_changes_the_same_file_meanwhile(desk):
    desk.commit({"hood.txt": "high\nand low\n"}, "Lower")
    desk.set(events=["running", {"hood.txt": "very high\n"}, "running"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code and "same lines as you in: hood.txt" in said and "git rebase origin/main" in said and "--again" in said, said
    desk.git("fetch", "-q")
    subprocess.run(["git", "rebase", "-q", "origin/main"], cwd=desk.work, capture_output=True)
    (desk.work / "hood.txt").write_text("very high\nand low\n", encoding="utf-8", newline="\n")
    desk.git("add", ".")
    desk.git("-c", "core.editor=true", "rebase", "--continue")
    desk.set(events=["running", "passed"])
    code, said = desk.ship("--again", "--wait")
    assert code == 0 and desk.on_main("hood.txt") == "very high\nand low", said


def test_main_changes_another_place_in_the_same_file(desk):
    long = "".join(f"{n}\n" for n in range(20))
    desk.commit({"long.txt": long}, "Long")
    desk.git("push", "-q", "origin", "HEAD:main")
    desk.commit({"long.txt": long.replace("2\n", "two\n", 1)}, "Mine")
    desk.set(events=["running", {"long.txt": long.replace("19\n", "nineteen\n")}, "running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code == 0 and "testing again" in said, said
    assert "two\n" in desk.on_main("long.txt") and desk.on_main("long.txt").endswith("nineteen")


def test_it_says_what_else_came_to_main_meanwhile(desk):
    desk.commit({"robot/mine.py": "1\n"}, "Mine")
    desk.set(events=["running", {"robot/theirs.py": "2\n"}, {"README.md": "Hello\n"}, "running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code == 0 and said.count("came to main meanwhile") == 1, said
    assert '"Somebody else\'s change" came to main meanwhile. It touches other files, but the same tests as yours (simulation, driving).' in said


def test_commits_that_would_undo_what_came_to_main_are_refused(desk):
    long = "".join(f"{n}\n" for n in range(20))
    desk.commit({"long.txt": long}, "Long")
    desk.git("push", "-q", "origin", "HEAD:main")
    desk.git("checkout", "-q", "-b", "other")
    desk.commit({"long.txt": long.replace("19\n", "nineteen\n"), "notes.md": "one\ntwo\nthree\n", "new.txt": "new\n"}, "Somebody else's change")
    desk.git("push", "-q", "origin", "HEAD:main")
    desk.git("checkout", "-q", "helper")
    desk.commit({"long.txt": long.replace("2\n", "two\n", 1), "hood.txt": "low\n"}, "Mine")
    desk.git("reset", "-q", "--soft", "origin/main")  # main has moved since: this is how it goes wrong
    desk.git("commit", "-q", "-m", "Mine as one")
    code, said = desk.ship(TITLE, TEXT)
    assert code and "Somebody else's change: long.txt, new.txt, notes.md" in said and "hood.txt" not in said and "--undo" in said, said
    assert desk.get("number") == 0
    desk.git("checkout", "-q", "origin/main", "--", "notes.md", "new.txt")
    desk.commit({"long.txt": long.replace("2\n", "two\n", 1).replace("19\n", "nineteen\n")}, "Get theirs back")
    desk.set(events=["running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code == 0 and desk.on_main("new.txt") == "new" and desk.on_main("long.txt").endswith("nineteen"), said


def test_the_next_change_to_the_same_line_is_fine_and_undoing_on_purpose_too(desk):
    desk.commit({"hood.txt": "low\n", "face.txt": "calm\n"}, "Lower")
    desk.git("push", "-q", "origin", "HEAD:main")
    desk.git("mv", "face.txt", "mood.txt")
    desk.commit({"hood.txt": "lower\n"}, "Lower still")
    desk.set(events=["running", "passed", "running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code == 0 and desk.on_main("hood.txt") == "lower" and desk.on_main("mood.txt") == "calm", said
    desk.commit({"hood.txt": "low\n"}, "Not that low")
    code, said = desk.ship("Lift the hood again", TEXT, "--wait")
    assert code and "would undo" in said, said
    code, said = desk.ship("Lift the hood again", TEXT, "--wait", "--undo")
    assert code == 0 and desk.on_main("hood.txt") == "low", said


def test_two_people_add_a_version_at_the_same_time(desk):
    for name in ("versions.py", "versions.json", "versions.md"):
        (desk.work / "docs").mkdir(exist_ok=True)
        shutil.copy(DOCS / name, desk.work / "docs" / name)
    shutil.copytree(DOCS / "versions", desk.work / "docs" / "versions")
    desk.commit({}, "The list")
    desk.git("push", "-q", "origin", "HEAD:main")

    def add(what):
        desk.commit({"hood.txt": what}, "Change")
        run = subprocess.run([sys.executable, "docs/versions.py", "add", "head", what, "--state", "in use"], cwd=desk.work, capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0 and "tools/ship.py" in run.stdout, run.stdout + run.stderr
        return {f"docs/versions.{end}": (desk.work / f"docs/versions.{end}").read_text(encoding="utf-8") for end in ("json", "md")}

    start = desk.git("rev-parse", "HEAD")
    theirs = add("Theirs, a lower hood.")
    desk.git("reset", "-q", "--hard", start)
    add("Mine, a higher hood.")
    desk.commit({}, "And its version")
    desk.set(events=["running", theirs, "running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code == 0 and "somebody else's" in said, said
    two = json.loads(desk.on_main("docs/versions.json"))["head"]["versions"][-2:]
    assert [(one["what"], one["state"]) for one in two] == [("Theirs, a lower hood.", "replaced"), ("Mine, a higher hood.", "in use")]
    assert int(two[1]["version"][1:]) == int(two[0]["version"][1:]) + 1
    page = desk.on_main("docs/versions.md")
    assert "Theirs, a lower hood." in page and "Mine, a higher hood." in page
    # The next one who uses the list fills in the commits
    subprocess.run([sys.executable, "docs/versions.py"], cwd=desk.work, check=True, capture_output=True)
    mine = json.loads((desk.work / "docs/versions.json").read_text(encoding="utf-8"))["head"]["versions"][-1]
    assert mine["commit"] == desk.git("rev-parse", "--short=7", "origin/main")


def test_two_people_add_a_result_at_the_same_time(desk):
    """And one of them a version too, so both lists change."""
    shutil.copytree(DOCS, desk.work / "docs", ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    test = {"group": "walking", "name": "Shoves survived", "what": "Shoves from all sides while he walks.", "run": "cd training && uv run judge.py walk", "results": []}
    data = {"tests": {"shoves": test}}
    (desk.work / "docs/results.json").write_text(json.dumps(data), encoding="utf-8")
    desk.commit({"training/judge.py": "", "README.md": "Hello\n"}, "The lists")
    subprocess.run([sys.executable, "docs/results.py"], cwd=desk.work, check=True, capture_output=True)
    desk.commit({}, "The page")
    desk.git("push", "-q", "origin", "HEAD:main")

    def add(got):
        run = subprocess.run([sys.executable, "docs/results.py", "add", "shoves", got, "--on", "walk v2", "--from", "README.md"], cwd=desk.work, capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stdout + run.stderr
        return {f"docs/results.{end}": (desk.work / f"docs/results.{end}").read_text(encoding="utf-8") for end in ("json", "md")}

    start = desk.git("rev-parse", "HEAD")
    theirs = add("1 of 288, theirs")
    desk.git("reset", "-q", "--hard", start)
    add("2 of 288, mine")
    desk.commit({"judge.txt": "again"}, "My result")
    desk.set(events=["running", theirs, "running", "passed"])
    code, said = desk.ship(TITLE, TEXT, "--wait")
    assert code == 0, said
    both = json.loads(desk.on_main("docs/results.json"))["tests"]["shoves"]["results"][-2:]
    assert [one["got"] for one in both] == ["1 of 288, theirs", "2 of 288, mine"]
    page = desk.on_main("docs/results.md")
    assert "theirs" in page and "mine" in page
    # The next one who uses the list fills in where the numbers came from
    subprocess.run([sys.executable, "docs/results.py"], cwd=desk.work, check=True, capture_output=True)
    mine = json.loads((desk.work / "docs/results.json").read_text(encoding="utf-8"))["tests"]["shoves"]["results"][-1]
    assert mine["commit"] == desk.git("rev-parse", "--short=7", "origin/main")


def test_the_next_one_waits_for_the_last(desk):
    desk.set(rules=True)
    desk.commit({"hood.txt": "low\n"}, "Lower")
    assert desk.ship(TITLE, TEXT)[0] == 0
    desk.commit({"face.txt": "calm\n"}, "Calm")
    desk.set(events=["running", "passed", "running", "passed"])
    code, said = desk.ship("Give him a calmer face", TEXT, "--wait")
    assert code == 0 and "comes first" in said, said
    assert desk.git("log", "--format=%s", "-3", "main", at=desk.get("origin")).splitlines() == ["Give him a calmer face (#2)", f"{TITLE} (#1)", "Start"]


@pytest.mark.parametrize(
    "words, answer",
    [
        (("Too short", TEXT), "10 to 100 letters"),
        ((TITLE + ".", TEXT), "without a period"),
        ((TITLE,), "a title and a text"),
        ((TITLE, "Because."), "what changed and why"),
        ((TITLE, TEXT + " Co-authored-by: Somebody <a@b.c>"), "No credits"),
        ((TITLE, TEXT, "--picture", "none.jpg"), "No such picture"),
        (("--again",), "Nothing of yours is on its way"),
    ],
)
def test_mistakes_send_nothing(desk, words, answer):
    desk.commit({"hood.txt": "low\n"}, "Lower")
    code, said = desk.ship(*words)
    assert code and answer in said, said
    assert desk.get("number") == 0


def test_more_mistakes_send_nothing(desk):
    code, said = desk.ship(TITLE, TEXT)
    assert code and "main has all your commits" in said
    (desk.work / "hood.txt").write_text("low\n", encoding="utf-8")
    code, said = desk.ship(TITLE, TEXT)
    assert code and "aren't committed" in said
    desk.commit({}, "Lower\n\nCo-Authored-By: Somebody <a@b.c>")
    code, said = desk.ship(TITLE, TEXT)
    assert code and "names somebody besides the owner" in said
    desk.git("commit", "-q", "--amend", "-m", "Lower")
    desk.commit({"notes.md": "<<<<<<< HEAD\none\n=======\ntwo\n>>>>>>> mine\n"}, "Merge")
    code, said = desk.ship(TITLE, TEXT)
    assert code and "leftover merge marks" in said
    assert desk.get("number") == 0
