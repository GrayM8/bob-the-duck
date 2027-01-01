"""spread.py with two made-up computers that are folders on this one. One of them is behind a stand-in for ssh (pretend_ssh.py)."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).parent
TWICE = "import sys, time; time.sleep(float(sys.argv[2])); print(2 * int(sys.argv[1])); open(sys.argv[3] + '.json', 'w').write(sys.argv[1]) if sys.argv[3:] else 0"


class Desk:
    def __init__(self, folder: Path):
        self.folder, self.repo = folder, folder / "repo"
        (self.repo / "tools").mkdir(parents=True)
        (self.repo / "robot").mkdir()
        for name in ("spread.py", "spread_there.py"):
            (self.repo / "tools" / name).write_bytes((HERE / name).read_bytes())
        (self.repo / "robot" / "twice.py").write_text(TWICE)
        (self.repo / "robot" / "slow.py").write_text("import os, time; time.sleep('/right/' in os.getcwd().replace(os.sep, '/'))")
        (self.repo / ".gitignore").write_text("tools/_out/\n__pycache__/\n")
        self.git("init", "-q", "-b", "main")
        self.commit("Start")
        self.computers(left=3, right=3)
        pretend = f'"{Path(sys.executable).as_posix()}" "{(HERE / "pretend_ssh.py").as_posix()}"'
        self.log = folder / "ssh.log"
        self.env = os.environ | {"SPREAD_SSH": f"{pretend} ssh", "SPREAD_SCP": f"{pretend} scp", "PRETEND_LOG": str(self.log), "SPREAD_EVERY": "0.5", "SPREAD_COMPUTERS": str(folder / "computers.toml")}

    def git(self, *words):
        who = ["-c", "user.name=Owner", "-c", "user.email=owner@example.com", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", *who, *words], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def computers(self, left: int, right: int, more=""):
        at, python = self.folder.as_posix(), Path(sys.executable).as_posix()
        text = f'[left]\nssh = "user@left.example"\nfolder = "{at}/left"\npython = "{python}"\njobs = {left}\nleast_free_gb = 0\n{more}\n[right]\nfolder = "{at}/right"\njobs = {right}\nleast_free_gb = 0\n{more}\n'
        (self.folder / "computers.toml").write_text(text)

    def spread(self, *words, fine=True):
        done = subprocess.run([sys.executable, "tools/spread.py", *map(str, words)], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0 or not fine, done.stdout + done.stderr
        return done.stdout + done.stderr

    def start(self, lines: list[str], *words):
        (self.folder / "jobs.txt").write_text("# a comment\n\n" + "\n".join(lines))
        return self.spread("start", "try", self.folder / "jobs.txt", *words)

    def known(self):
        return json.loads((self.repo / "tools/_out/spread/try/run.json").read_text())

    def result(self, name):
        return (self.repo / "tools/_out/spread/try/results" / name).read_text().strip()

    def done_on(self, computer):
        return [json.loads(line) for line in (self.folder / computer / "try/done.txt").read_text().splitlines()]


@pytest.fixture
def desk(tmp_path):
    desk = Desk(tmp_path)
    yield desk
    for computer in ("left", "right"):  # whatever went wrong, nothing keeps running
        if (tmp_path / computer / "try/spread_there.py").exists():
            subprocess.run([sys.executable, str(tmp_path / computer / "try/spread_there.py"), "stop"], capture_output=True)


def test_all_results_come_back_and_nothing_stays_there(desk):
    jobs = [f"{n}/{side} repo/robot python twice.py {n + k} 0 {{out}}" for n in range(8) for k, side in enumerate(("new", "old"))]
    desk.start(jobs)
    said = desk.spread("look", "try", "--wait")
    assert "16 of 16 jobs are back" in said
    assert all(desk.result(f"{n}/old.txt") == str(2 * n + 2) and desk.result(f"{n}/old.json") == str(n + 1) for n in range(8))
    where = desk.known()["where"]
    assert set(where.values()) == {"left", "right"}
    assert all(where[f"{n}/new"] == where[f"{n}/old"] for n in range(8)), "two sides of a comparison on two computers"
    assert sorted(one["name"] for computer in ("left", "right") for one in desk.done_on(computer)) == sorted(where), "one was done twice"
    desk.spread("clean", "try")
    assert not (desk.folder / "left").exists() and not (desk.folder / "right").exists()
    assert desk.result("7/new.txt") == "14"
    assert "Take another name" in desk.spread("start", "try", desk.folder / "jobs.txt", fine=False)


def test_it_can_be_stopped_and_goes_on(desk):
    desk.start([f"{n} repo/robot python twice.py {n} 0.7" for n in range(12)])
    while not any((desk.folder / computer / "try/done.txt").exists() for computer in ("left", "right")):
        time.sleep(0.1)
    desk.spread("stop", "try")
    before = desk.done_on("left") if (desk.folder / "left/try/done.txt").exists() else []
    said = desk.spread("look", "try", "--wait", fine=False)
    assert "It has stopped: stopped" in said and "carries on" in said
    assert before == (desk.done_on("left") if before else []), "it went on working"
    desk.spread("go", "try")
    desk.spread("look", "try", "--wait")
    assert [desk.result(f"{n}.txt") for n in range(12)] == [str(2 * n) for n in range(12)]
    assert len(desk.done_on("left")) + len(desk.done_on("right")) == 12


def test_a_failed_job_says_why_and_can_be_tried_again(desk):
    desk.start(["good repo/robot python twice.py 4 0", "bad repo/robot python {in}/late.py", "gone repo/robot nobody-has-this"])
    said = desk.spread("look", "try", "--wait", fine=False)
    assert "1 of 3 jobs are back, 2 failed" in said and "late.py" in said and "gone failed: It can't start" in said
    assert "nothing is deleted" in desk.spread("clean", "try", fine=False)
    for computer in ("left", "right"):
        (desk.folder / computer / "try/in/late.py").write_text("print('now')")
    desk.spread("go", "try")
    assert "2 of 3 jobs are back, 1 failed" in desk.spread("look", "try", "--wait", fine=False)
    desk.spread("clean", "try", "--anyway")
    assert not (desk.folder / "left").exists()


def test_the_idle_one_takes_work_from_the_busy_one(desk):
    desk.computers(left=2, right=3)
    desk.start(["long*3 repo/robot python twice.py 1 0", *(f"{n}/{side} repo/robot python slow.py" for n in range(20) for side in "ab")])
    first = desk.known()["where"]
    assert first["long"] == "right", "the small one can't do that"
    said = desk.spread("look", "try", "--wait")
    last = desk.known()["where"]
    assert "jobs went to" in said and first != last
    assert all(last[f"{n}/a"] == last[f"{n}/b"] for n in range(20))
    assert len(desk.done_on("left")) + len(desk.done_on("right")) == 41


def test_a_computer_that_is_gone_leaves_its_work_to_the_others(desk):
    desk.start([f"{n} repo/robot python twice.py {n} 0.3" for n in range(20)])
    Path(f"{desk.log}.away").touch()
    assert "left: doesn't answer. ssh: connect to host left.example port 22: Connection timed out" in desk.spread("look", "try")
    assert "Nobody has cleaned up on left" in desk.spread("without", "try", "left")
    assert "20 of 20" in desk.spread("look", "try", "--wait")
    assert "not cleaned" in desk.spread("clean", "try", fine=False) and (desk.folder / "left/try").exists()
    Path(f"{desk.log}.away").unlink()
    desk.spread("clean", "try")
    assert not (desk.folder / "left").exists() and not (desk.folder / "right").exists()


def test_two_copies_something_to_take_along_and_something_first(desk):
    old = desk.git("rev-parse", "HEAD")
    (desk.repo / "robot/twice.py").write_text("print(open('made').read() + open('../../walk.txt').read())")
    desk.commit("Another way")
    (desk.folder / "walk.txt").write_text("walk")
    first = ["--first", "new/robot python -c \"open('made', 'w').write('made, ')\""]
    desk.start(["a/new new/robot python twice.py", "a/old old/robot python twice.py 3 0"], "--copy", "new=HEAD", f"old={old}", "--with", desk.folder / "walk.txt", *first)
    desk.spread("look", "try", "--wait")
    assert desk.result("a/new.txt") == "made, walk" and desk.result("a/old.txt") == "6"


def test_too_late_to_start_more(desk):
    desk.computers(3, 3, "until = 2020-01-01T10:30:00")
    desk.start(["a repo/robot python twice.py 1 0"])
    assert "it's too late to start more" in desk.spread("look", "try", "--wait", fine=False)


def test_it_never_takes_a_folder_that_is_there(desk):
    (desk.folder / "left/try").mkdir(parents=True)
    (desk.folder / "left/try/mine.txt").write_text("precious")
    assert "left can't help" in desk.start(["a repo/robot python twice.py 1 0"])
    desk.spread("look", "try", "--wait")
    desk.spread("clean", "try")
    assert (desk.folder / "left/try/mine.txt").read_text() == "precious"


@pytest.mark.parametrize("line, why", [("../a repo/robot x", "can't be the name"), ("a other/robot x", "isn't in any copy"), ("a repo/robot", "a folder and a command"), ("a*9 repo/robot x", "needs 9 processors")])
def test_a_wrong_line_is_refused(desk, line, why):
    (desk.folder / "jobs.txt").write_text(line)
    assert why in desk.spread("start", "try", desk.folder / "jobs.txt", fine=False)
    assert not (desk.folder / "left").exists()
