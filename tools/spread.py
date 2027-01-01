"""Spreads a list of jobs over this computer and others, Linux or Windows, and brings the results back.

    python tools/spread.py start homes jobs.txt                # on every computer in tools/computers.toml
    python tools/spread.py start homes jobs.txt --on big here --copy new=HEAD old=e2d395c --with walk.onnx
    python tools/spread.py look homes --wait                   # fetches what is done, until everything is
    python tools/spread.py stop homes                          # at once. `go homes` carries on, and tries failed jobs again
    python tools/spread.py without homes big                   # it's needed elsewhere, or gone: the others do the rest
    python tools/spread.py clean homes                         # everything is here? Then it deletes all of it there

jobs.txt has one job in each line: its name, a folder in one of the copies, and a command. What the command prints is the
result, as tools/_out/spread/homes/results/<name>.txt. It can write files too, as {out}.json or with any other ending.
{in} is the folder with the copies and what came along --with. `python` is the one that runs there, without any packages.

    900/new         new/robot     uv run judge_wander.py --homes 1 --first 900 --minutes 4
    900/old         old/robot     uv run judge_wander.py --homes 1 --first 900 --minutes 4
    short*8         new/training  uv run pick_walk.py {in}/walk.onnx --short --jobs 8

*8 means that it needs 8 processors. Names that differ only after the last slash stay on one computer, because two
computers don't give quite the same: so call both sides of a comparison 900/new and 900/old, and the next ones 901/...

It sends commits, not what you haven't committed yet. Without --copy that is repo=HEAD, so the folders are repo/robot and so
on. --first "new/robot uv sync" runs on every computer before its jobs: with many at once, let it make the environment.

The jobs go on when you close this or ssh ends. `look` also gives a computer that has run dry some of the others' work.
Everything there is in the one folder that computers.toml names, caches too. computers.example.toml explains the file.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import spread_there
from spread_there import MARK, group

REPO = Path(__file__).resolve().parents[1]
OURS = Path(os.environ.get("SPREAD_OURS", REPO / "tools" / "_out" / "spread"))
SSH = shlex.split(os.environ.get("SPREAD_SSH", "ssh -o BatchMode=yes -o ConnectTimeout=15"))  # the tests put stand-ins here
SCP = shlex.split(os.environ.get("SPREAD_SCP", "scp -q -o BatchMode=yes -o ConnectTimeout=15"))
EVERY = float(os.environ.get("SPREAD_EVERY", 60))  # seconds between two looks
NAME = re.compile(r"[A-Za-z0-9_.=-]+(/[A-Za-z0-9_.=-]+)*")
KNOWN = {"ssh", "folder", "jobs", "python", "priority", "least_free_gb", "until", "path", "env"}


class Away(Exception):
    """A computer doesn't answer, or something went wrong there."""


def git(*words, **more) -> str:
    return subprocess.run(["git", *words], cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=True, **more).stdout.strip()


def computers() -> dict[str, dict]:
    """From computers.toml beside this file. A worktree without one takes the main folder's."""
    places = [Path(os.environ["SPREAD_COMPUTERS"])] if "SPREAD_COMPUTERS" in os.environ else [REPO / "tools" / "computers.toml"]
    if "SPREAD_COMPUTERS" not in os.environ:
        places.append(Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent / "tools" / "computers.toml")
    file = next((place for place in places if place.exists()), None)
    if not file:
        sys.exit(f"{places[0]} is missing. Copy computers.example.toml and put in what you have.")
    found = tomllib.loads(file.read_text(encoding="utf-8"))
    for name, one in found.items():
        if strange := set(one) - KNOWN:
            sys.exit(f"{file}: {name} has {', '.join(sorted(strange))}, which means nothing here.")
        if "jobs" not in one or "folder" not in one:
            sys.exit(f"{file}: {name} needs a folder, and how many jobs at once.")
        if "ssh" in one and re.search(r"[^A-Za-z0-9_./:~-]", one["folder"]) or one["folder"].startswith("~"):
            sys.exit(f"{file}: write {name}'s folder in full, with forward slashes and without spaces.")
        if "until" in one:
            one["until"] = str(one["until"])
    return found


class Computer:
    def __init__(self, name: str, run: str, setup: dict):
        self.name, self.setup, self.ssh = name, setup, setup.get("ssh")
        self.folder = f"{setup['folder'].rstrip('/')}/{run}"
        self.python = shlex.split(setup["python"]) if "python" in setup else ["python3" if self.ssh else sys.executable]
        self.made = False  # whether we have made the folder there

    def run(self, *words) -> str:
        """Nothing in words may mean something to sh or PowerShell, because nobody knows which one is there."""
        command = [*SSH, self.ssh, " ".join([*self.python, *words])] if self.ssh else [*self.python, *(word.strip('"') for word in words)]
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Away((done.stderr.strip() or done.stdout.strip() or "no answer").splitlines()[-1])
        return done.stdout

    def there(self, *words) -> dict:
        return json.loads(self.run(f"{self.folder}/spread_there.py", *map(str, words)).strip().splitlines()[-1])

    def send(self, file: Path, name: str):
        if self.ssh:
            self.copy(file.as_posix(), f"{self.ssh}:{self.folder}/{name}")
        else:
            shutil.copy(file, f"{self.folder}/{name}")

    def bring(self, name: str, file: Path):
        if self.ssh:
            self.copy(f"{self.ssh}:{self.folder}/{name}", file.as_posix())
        else:
            shutil.copy(f"{self.folder}/{name}", file)

    def copy(self, *ways: str):
        done = subprocess.run([*SCP, *ways], capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Away((done.stderr.strip() or "scp doesn't work").splitlines()[-1])

    def prepare(self, tars: list[Path], others: list[Path], first: list[dict], here: Path):
        self.run("-c", f"\"import os; os.makedirs('{self.folder}')\"")  # refuses when it is there, so it can't be somebody else's
        self.made = True
        setup = here / f"{self.name}.setup.json"
        setup.write_text(json.dumps(self.setup | {"first": first}), encoding="utf-8")
        self.send(setup, MARK)
        self.send(setup, "setup.json")
        self.send(Path(spread_there.__file__), "spread_there.py")
        for file in tars:
            self.send(file, f"{file.stem}.copy.tar")
        for file in others:
            self.send(file, f"{file.name}.with")
        self.there("unpack")

    def take(self, jobs: list[dict], here: Path):
        file = here / f"{self.name}.more.json"
        file.write_text(json.dumps(jobs), encoding="utf-8")
        self.send(file, "more.json")
        self.there("take", "more.json")


class Run:
    """What this computer knows about one run: who has which job, and how much of it is back."""

    def __init__(self, name: str):
        if not NAME.fullmatch(name) or "/" in name:
            sys.exit("A run's name takes letters, numbers, dots and dashes.")
        self.name, self.folder = name, OURS / name
        self.file, self.results = self.folder / "run.json", self.folder / "results"
        self.now = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else None

    def save(self):
        new = self.file.with_suffix(".new")
        new.write_text(json.dumps(self.now, indent=1), encoding="utf-8")
        os.replace(new, self.file)

    def computers(self) -> list[Computer]:
        return [Computer(name, self.name, setup) for name, setup in self.now["computers"].items()]

    def with_all(self, what, computers=None) -> dict[str, object]:
        """The same on all computers at once. Away instead of an answer, if one doesn't work."""

        def one(computer):
            try:
                return what(computer)
            except Away as away:
                return away

        computers = self.computers() if computers is None else computers
        with ThreadPoolExecutor(max(len(computers), 1)) as pool:
            return dict(zip([computer.name for computer in computers], pool.map(one, computers), strict=True))

    def mine(self):
        """One program at a time changes what is known about the run."""
        return Lock(self.folder / "busy")

    def missing(self) -> list[str]:
        return [name for name in self.now["jobs"] if name not in self.now["done"]]

    def hand_out(self, names: list[str], computers: list[Computer]):
        """Each group goes to whoever has the least to do for its size."""
        if not computers:
            sys.exit("No computer is left.")
        load = {one.name: sum(self.now["jobs"][name]["weight"] for name in self.missing() if self.now["where"].get(name) == one.name and name not in names) for one in computers}
        new, together = {one.name: [] for one in computers}, {}
        for name in names:
            together.setdefault(group(name), []).append(self.now["jobs"][name])
        for some in together.values():
            most = max(job["weight"] for job in some)
            able = [one for one in computers if one.setup["jobs"] >= most]
            if not able:
                sys.exit(f"{some[0]['name']} needs {most} processors, and no computer may use so many.")
            best = min(able, key=lambda one: (load[one.name] + sum(job["weight"] for job in some)) / one.setup["jobs"])
            load[best.name] += sum(job["weight"] for job in some)
            new[best.name] += some
        for one in computers:
            if new[one.name]:
                one.take(new[one.name], self.folder)
                self.now["where"] |= {job["name"]: one.name for job in new[one.name]}
                self.save()
                one.there("start")


class Lock:
    def __init__(self, place: Path):
        self.place = place

    def __enter__(self):
        for _ in range(600):
            try:
                return self.place.mkdir()
            except FileExistsError:
                if time.time() - self.place.stat().st_mtime > 900:  # whoever made it is gone
                    return
                time.sleep(0.2)
        sys.exit(f"Another spread.py is busy with this run. If none is, delete {self.place}")

    def __exit__(self, *_):
        self.place.rmdir()


# ---------------------------------------------------------------- the commands


def read_jobs(file: Path, copies: list[str]) -> dict[str, dict]:
    jobs = {}
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        words = line.split(None, 2)
        if len(words) < 3:
            sys.exit(f"{file}, line {number}: a job is a name, a folder and a command.")
        (name, _, weight), folder, command = words[0].partition("*"), words[1], words[2].strip()
        if not NAME.fullmatch(name) or ".." in name or name in jobs or not (weight or "1").isdigit():
            sys.exit(f"{file}, line {number}: {words[0]} can't be the name of a job, or there are two of them.")
        check_folder(folder, copies)
        jobs[name] = {"name": name, "folder": folder, "command": command, "weight": int(weight or 1)}
    return jobs or sys.exit(f"{file} has no jobs.")


def check_folder(folder: str, copies: list[str]):
    if folder.split("/")[0] not in copies or ".." in folder:
        sys.exit(f"{folder} isn't in any copy. There is {', '.join(copies)}.")


def start(args):
    run, known = Run(args.run), computers()
    if run.now or run.folder.exists():
        sys.exit(f"{args.run} is there already" + (": carry on with `go`, or end it with `clean`." if run.now else f", with its results. Take another name, or delete {run.folder}"))
    if strange := set(args.on or ()) - set(known):
        sys.exit(f"Nobody knows {', '.join(strange)}. There is {', '.join(known)}.")
    copies = dict(copy.split("=", 1) for copy in args.copy)
    if not all(NAME.fullmatch(name) and "/" not in name for name in copies):
        sys.exit("A copy is written as name=commit, such as old=HEAD~3.")
    jobs, first = read_jobs(args.jobs, list(copies)), []
    for line in args.first:
        folder, _, command = line.partition(" ")
        check_folder(folder, list(copies))
        first.append({"folder": folder, "command": command})
    used = {name: known[name] for name in args.on or known}
    for job in jobs.values():
        if job["weight"] > max(one["jobs"] for one in used.values()):
            sys.exit(f"{job['name']} needs {job['weight']} processors, and no computer may use so many.")
    commits = {name: git("rev-parse", "--verify", f"{commit}^{{commit}}") for name, commit in copies.items()}
    if git("status", "--porcelain"):
        print("Careful: some changes here aren't committed, so the other computers don't get them.")
    run.results.mkdir(parents=True)
    tars = []
    for name, commit in commits.items():
        tars.append(run.folder / f"{name}.tar")
        git("-c", "core.autocrlf=false", "archive", "--format=tar", "-o", str(tars[-1]), commit)  # line ends as in the repo
    run.now = {"jobs": jobs, "where": {}, "done": [], "got": {}, "commits": commits, "computers": used}
    run.save()
    with run.mine():
        everybody = run.computers()
        said = run.with_all(lambda one: one.prepare(tars, args.also, first, run.folder), everybody)
        for file in tars:
            file.unlink()
        for one in everybody:
            if wrong := said[one.name]:
                print(f"{one.name} can't help: {wrong}")
                del run.now["computers"][one.name]
                if one.made:
                    run.now.setdefault("not cleaned", {})[one.name] = one.setup
        fine = [one for one in everybody if not said[one.name]]
        run.save()
        run.hand_out(list(jobs), fine)
    print(f"{len(jobs)} jobs on {', '.join(one.name for one in fine)}. `python tools/spread.py look {args.run} --wait` brings back what is done.")


def one_look(run: Run) -> bool:
    """Fetches, moves work from the busy to the idle, and says how it stands. True once nothing will change any more."""

    def fetch(one: Computer):
        state, got = one.there("state"), run.now["got"].get(one.name, 0)
        if state["waiting"] and state["ended"] == spread_there.DONE:  # more came just when it ended
            state = one.there("start")
        if state["done"] > got:
            one.there("pack", got)
            file = run.folder / f"{one.name}.tar"
            one.bring("parcel.tar", file)
            state["files"] = file
        return state

    with run.mine():
        run.now = Run(run.name).now
        states = run.with_all(fetch)
        for name, state in states.items():
            if isinstance(state, Away):
                continue
            if file := state.get("files"):
                spread_there.open_tar(file, run.results)
                file.unlink()
                run.now["got"][name] = state["done"]
        here = {file.relative_to(run.results).with_suffix("").as_posix() for file in run.results.rglob("*.txt")}
        run.now["done"] = [name for name in run.now["jobs"] if name in here]
        run.now["failed"] = {one["name"]: one["why"] for state in states.values() if not isinstance(state, Away) for one in state["failed"] if one["name"] not in here}
        run.save()
        fine = [one for one in run.computers() if not isinstance(states[one.name], Away) and not stopped(states[one.name])]
        moved = level(run, fine, states)
    for name, state in states.items():
        if isinstance(state, Away):
            print(f"  {name}: doesn't answer. {state}")
        else:
            print(f"  {name}: {state['done']} done, {len(state['running'])} running, {state['waiting']} waiting, {state['free_gb']} GB free" + (", getting ready" if state["first"] else "") + (f". It has stopped: {state['ended']}" if state["ended"] else ""))
    left = len(run.missing()) - len(run.now["failed"])
    print(f"{time.strftime('%H:%M')}  {len(run.now['done'])} of {len(run.now['jobs'])} jobs are back" + (f", {len(run.now['failed'])} failed" if run.now["failed"] else "") + f": {run.results}", flush=True)
    return left <= 0 or not moved and not any(not isinstance(state, Away) and state["works"] for state in states.values())


def stopped(state: dict) -> bool:
    return bool(state["ended"]) and state["ended"] != spread_there.DONE


def level(run: Run, fine: list[Computer], states: dict) -> int:
    """Whoever has nothing waiting gets a part of what waits for the busiest one. Returns how many jobs went somewhere else."""
    idle = [one for one in fine if not states[one.name]["waiting"] and states[one.name]["used"] < one.setup["jobs"]]
    busy = max((one for one in fine if one not in idle), key=lambda one: states[one.name]["waiting"] / one.setup["jobs"], default=None)
    given = {(one.name, job) for one in fine for job in states[one.name]["given"]}  # left over from a look that broke off
    if idle and busy:
        room = sum(one.setup["jobs"] for one in idle)
        if share := states[busy.name]["waiting"] * room // (room + busy.setup["jobs"]):
            given |= {(busy.name, job) for job in busy.there("give", share, max(one.setup["jobs"] for one in idle))["given"]}
    where, now = run.now["where"], run.now["computers"]
    homeless = [name for name in run.missing() if where.get(name) not in now or (where[name], name) in given]
    if homeless and fine:
        run.hand_out(homeless, idle or fine)
        print(f"  {len(homeless)} jobs went to {', '.join(sorted({where[name] for name in homeless}))}")
    return len(homeless)


def look(run: Run, args):
    while not one_look(run) and args.wait:
        time.sleep(EVERY)
    if run.now["failed"]:
        for name, why in run.now["failed"].items():
            print(f"\n{name} failed: {' '.join(why.splitlines()[-3:]) if why else 'it said nothing'}")
        sys.exit(1)
    if args.wait and run.missing():
        sys.exit(f"{len(run.missing())} jobs aren't done, and no computer works on them. `go {run.name}` carries on.")


def tell(run: Run, said: dict) -> bool:
    """Who couldn't. True if all could."""
    for name, wrong in said.items():
        if isinstance(wrong, Away):
            print(f"{name}: {wrong}")
    return not any(isinstance(wrong, Away) for wrong in said.values())


def stop(run: Run, args):
    with run.mine():
        fine = tell(run, run.with_all(lambda one: one.there("stop")))
    sys.exit(0 if fine else 1)


def go(run: Run, args):
    with run.mine():
        fine = tell(run, run.with_all(lambda one: one.there("start")))
    sys.exit(0 if fine else 1)


def without(run: Run, args):
    one = next((one for one in run.computers() if one.name == args.computer), None) or sys.exit(f"{args.computer} has no part in {run.name}.")
    try:
        one.there("stop")
    except Away as away:
        print(f"{one.name} doesn't answer: {away}")
    one_look(run)
    with run.mine():
        try:
            one.there("clean")
            print(f"{one.name} is clean.")
        except Away:
            run.now.setdefault("not cleaned", {})[one.name] = one.setup
            print(f"Nobody has cleaned up on {one.name}. `clean {run.name}` tries again.")
        del run.now["computers"][one.name]
        run.save()
    one_look(run)


def clean(run: Run, args):
    if not args.anyway:
        one_look(run)
        if run.missing():
            sys.exit(f"{len(run.missing())} jobs aren't back, so nothing is deleted. With --anyway it is.")
    with run.mine():
        old = [Computer(name, run.name, setup) for name, setup in run.now.get("not cleaned", {}).items()]
        said = run.with_all(lambda one: one.there("clean"), run.computers() + old)
        fine = tell(run, said)
        left = {one.name: one.setup for one in run.computers() + old if isinstance(said[one.name], Away)}
        run.now |= {"computers": {}, "not cleaned": left}
        run.save()
    if not fine:
        sys.exit(f"{', '.join(left)}: not cleaned. Try again when it answers.")
    run.file.unlink()
    print(f"Nothing is left there. The results are in {run.results}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parts = parser.add_subparsers(dest="what", required=True)
    for what in ("start", "look", "stop", "go", "without", "clean"):
        part = parts.add_parser(what)
        part.add_argument("run", help="a name for it all")
        if what == "start":
            part.add_argument("jobs", type=Path)
            part.add_argument("--on", nargs="+", metavar="COMPUTER")
            part.add_argument("--copy", nargs="+", default=["repo=HEAD"], metavar="NAME=COMMIT")
            part.add_argument("--with", dest="also", nargs="+", type=Path, default=[], metavar="FILE")
            part.add_argument("--first", action="append", default=[], metavar="FOLDER COMMAND")
        if what == "look":
            part.add_argument("--wait", action="store_true")
        if what == "without":
            part.add_argument("computer")
        if what == "clean":
            part.add_argument("--anyway", action="store_true", help="also when results are missing")
    args = parser.parse_args()
    if args.what == "start":
        return start(args)
    run = Run(args.run)
    if not run.now:
        sys.exit(f"There is no run called {args.run}.")
    {"look": look, "stop": stop, "go": go, "without": without, "clean": clean}[args.what](run, args)


if __name__ == "__main__":
    main()
