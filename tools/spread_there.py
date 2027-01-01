"""The half of spread.py that goes over to the other computer and does the jobs there. You never start it yourself.

It writes only into its own folder, and needs any Python from 3.8 on. Each job belongs to whoever makes a file for it in
claims/ first. So it can't start twice, and spread.py can take away what hasn't started yet and give it to somebody else.
"""

import ctypes
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
MARK = "made-by-spread.json"
TRIES = 2  # a job that fails gets a second go
DONE = "nothing left to do"
ALIVE = 60  # s. Whoever hasn't said anything for so long is gone


def read(name, otherwise=None):
    try:
        return json.loads((HERE / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return otherwise


def write(name, what):
    """All at once, so that nobody reads half of it."""
    new = HERE / f"{name}.new"
    new.write_text(json.dumps(what), encoding="utf-8")
    for _ in range(50):
        try:
            return os.replace(new, HERE / name)
        except PermissionError:  # on Windows, while somebody reads it
            time.sleep(0.1)


def lines(name):
    try:
        return [json.loads(line) for line in (HERE / name).read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def add_line(name, what):
    with open(HERE / name, "a", encoding="utf-8") as file:
        file.write(json.dumps(what) + "\n")


def free_gb():
    if WINDOWS:

        class Memory(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong), *((name, ctypes.c_ulonglong) for name in "abcdefg")]

        memory = Memory()
        memory.size = ctypes.sizeof(memory)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory))
        return memory.b / 2**30
    try:
        said = Path("/proc/meminfo").read_text()
        return int(said.split("MemAvailable:")[1].split()[0]) / 2**20
    except (OSError, IndexError):
        return 999.0


# ---------------------------------------------------------------- whose job is it?


def claim_file(name):
    return HERE / "claims" / name.replace("/", "~")


def claim(name, who) -> bool:
    try:
        with open(claim_file(name), "x") as file:
            file.write(who)
        return True
    except FileExistsError:
        return False


def claims():
    return {file.name.replace("~", "/"): file.read_text() for file in (HERE / "claims").iterdir()}


def every_job():
    """What this computer was ever given, in order."""
    return [job for file in sorted((HERE / "jobs").glob("*.json"), key=lambda one: int(one.stem)) for job in json.loads(file.read_text(encoding="utf-8"))]


def group(name):
    """a/1 and a/2 belong together, and so do a/1/old and a/1/new, but not with a/2/new. One without a slash is alone."""
    return name.rpartition("/")[0] or name


# ---------------------------------------------------------------- working


class Running:
    def __init__(self, job, setup, env):
        self.name, folder, command, self.weight = job["name"], job["folder"], job["command"], job["weight"]
        self.began, self.part = time.time(), HERE / "part" / self.name.replace("/", "~")
        shutil.rmtree(self.part, ignore_errors=True)
        self.part.mkdir(parents=True)
        out = self.part / self.name.rpartition("/")[2]
        self.said = open(f"{out}.txt", "wb")
        try:
            self.process = launch(command, folder, env, self.said, setup, out.as_posix())
        except OSError as wrong:
            self.said.write(f"It can't start: {wrong}\n".encode())
            self.process = None

    def over(self):
        return self.process.poll() if self.process else 1

    def stop(self):
        if self.process:
            kill(self.process)
        self.said.close()

    def keep(self):
        """Its results, where spread.py fetches them."""
        self.said.close()
        place = HERE / "results" / Path(self.name).parent
        place.mkdir(parents=True, exist_ok=True)
        kept = []
        for file in sorted(self.part.rglob("*")):
            if file.is_file():
                there = place / file.relative_to(self.part)
                there.parent.mkdir(parents=True, exist_ok=True)
                os.replace(file, there)
                kept.append(there.relative_to(HERE / "results").as_posix())
        shutil.rmtree(self.part, ignore_errors=True)
        return kept


def launch(command, folder, env, said, setup, out=""):
    words = [word.replace("{out}", out).replace("{in}", (HERE / "in").as_posix()) for word in shlex.split(command)]
    if words[0] == "python":
        words[0] = sys.executable
    words[0] = shutil.which(words[0], path=env["PATH"]) or words[0]
    low = setup.get("priority", "low") == "low"
    more = {"creationflags": 0x08000000 | (0x4000 if low else 0x20)} if WINDOWS else {"start_new_session": True}
    process = subprocess.Popen(words, cwd=HERE / "in" / folder, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, **more)
    if low and not WINDOWS:
        try:
            os.setpriority(os.PRIO_PGRP, process.pid, 10)
        except OSError:  # it is through already
            pass
    return process


def kill(process):
    """It and everything it has started."""
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass
    process.wait()


def surroundings(setup):
    """Nothing that a job writes by the way ends up outside of our folder."""
    cache = HERE.parent / "cache"
    (HERE / "tmp").mkdir(exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    env.update({name: str(HERE / "tmp") for name in ("TMP", "TEMP", "TMPDIR")})
    env.update({name: str(cache / name.lower()) for name in ("UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "UV_TOOL_DIR", "XDG_CACHE_HOME", "MPLCONFIGDIR")})
    env.update(setup.get("env", {}))
    env["PATH"] = os.pathsep.join([*setup.get("path", []), env.get("PATH", "")])
    return env


def say_alive(running=(), ended="", first=False):
    write("alive.json", {"when": time.time(), "first": first, "running": [one.name for one in running], "used": sum(one.weight for one in running), "ended": ended})


def alive() -> bool:
    last = read("alive.json", {})
    return bool(last) and not last["ended"] and time.time() - last["when"] < ALIVE


def work():
    setup, running, tries = read("setup.json"), [], {}
    env, most, least = surroundings(setup), setup["jobs"], setup.get("least_free_gb", 4)
    until = datetime.fromisoformat(setup["until"]).replace(tzinfo=None) if setup.get("until") else datetime.max
    done = {one["name"] for one in lines("done.txt")}
    for name, who in claims().items():
        if who in ("here", "") and name not in done:  # it was running when everything stopped, or had failed
            claim_file(name).unlink()
    if (HERE / "failed.txt").exists():
        (HERE / "failed.txt").unlink()
    say_alive()
    for number, one in enumerate(setup.get("first", [])):
        if (HERE / f"first-{number}").exists():
            continue
        with open(HERE / "first.txt", "ab") as said:
            try:
                process = launch(one["command"], one["folder"], env, said, setup)
                while process.poll() is None:
                    say_alive(first=True)
                    if (HERE / "stop").exists():
                        kill(process)
                        return say_alive(ended="stopped")
                    time.sleep(0.5)
                code = process.returncode
            except OSError as wrong:
                said.write(f"It can't start: {wrong}\n".encode())
                code = 1
        if code:
            return say_alive(ended=f"`{one['command']}` has to work first, but: " + end_of(HERE / "first.txt"))
        (HERE / f"first-{number}").touch()

    told, parts, jobs = 0.0, 0, []
    while not (HERE / "stop").exists():
        for one in [one for one in running if one.over() is not None]:
            running.remove(one)
            if one.over() == 0:
                add_line("done.txt", {"name": one.name, "files": one.keep(), "s": round(time.time() - one.began, 1)})
                continue
            one.stop()
            tries[one.name] = tries.get(one.name, 0) + 1
            if tries[one.name] >= TRIES:
                add_line("failed.txt", {"name": one.name, "why": end_of(Path(one.said.name))})
            else:
                claim_file(one.name).unlink()
        if time.time() - told > 1:
            told = time.time()
            say_alive(running)
        memory, used = free_gb(), sum(one.weight for one in running)
        if running and memory < 0.75 * least:  # our newest one makes room, and starts anew later
            last = running.pop()
            last.stop()
            claim_file(last.name).unlink()
            time.sleep(1)
            continue
        if parts != len(list((HERE / "jobs").glob("*.json"))):
            jobs = every_job()
            parts = len(list((HERE / "jobs").glob("*.json")))
        taken = {file.name.replace("~", "/") for file in (HERE / "claims").iterdir()}
        waiting = [job for job in jobs if job["name"] not in taken]
        late = datetime.now() > until
        if not running and (late or not waiting):
            return say_alive(ended="it's too late to start more" if waiting else DONE)
        job = next((job for job in waiting if used + job["weight"] <= most), None)
        if job and not late and memory > least and claim(job["name"], "here"):
            running.append(Running(job, setup, env))
            continue
        time.sleep(0.3)
    for one in running:
        one.stop()
        claim_file(one.name).unlink()
    say_alive(ended="stopped")


def end_of(file, most=1500):
    try:
        return Path(file).read_bytes()[-most:].decode("utf-8", "replace").strip()
    except OSError:
        return ""


# ---------------------------------------------------------------- what spread.py asks for


def unpack():
    """Everything came as tar files: the copies of the repo."""
    (HERE / "in").mkdir(exist_ok=True)
    for name in ("jobs", "claims", "part", "results"):
        (HERE / name).mkdir(exist_ok=True)
    for file in HERE.glob("*.copy.tar"):
        open_tar(file, HERE / "in" / file.name[: -len(".copy.tar")])
        file.unlink()
    for file in HERE.glob("*.with"):
        os.replace(file, HERE / "in" / file.name[: -len(".with")])


def open_tar(file, into):
    with tarfile.open(file) as tar:
        tar.extractall(into, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))


def take(file):
    """More jobs. One that went away and comes back is ours again."""
    new = json.loads((HERE / file).read_text(encoding="utf-8"))
    for job in new:
        if claim_file(job["name"]).exists() and claim_file(job["name"]).read_text() == "given away":
            claim_file(job["name"]).unlink()
    known = {job["name"] for job in every_job()}
    write(f"jobs/{len(list((HERE / 'jobs').glob('*.json')))}.json", [job for job in new if job["name"] not in known])
    (HERE / file).unlink()


def give(weight, most):
    """Gives away jobs of about this weight in all that nobody has started, the last ones first. None of them alone needs
    more than `most` processors. Those that belong together stay together."""
    weight, together = int(weight), {}
    for job in every_job():
        together.setdefault(group(job["name"]), []).append(job)
    for some in reversed(list(together.values())):
        if weight <= 0:
            break
        if max(job["weight"] for job in some) > int(most):
            continue
        ours = []
        for job in some:
            if not claim(job["name"], "given away"):
                break
            ours.append(job)
        if len(ours) < len(some):  # one of them has started, so the others stay too
            for job in ours:
                claim_file(job["name"]).unlink()
        else:
            weight -= sum(job["weight"] for job in some)


def state():
    taken, jobs, last = claims(), every_job(), read("alive.json", {})
    waiting = [job for job in jobs if job["name"] not in taken]
    return {
        "running": last.get("running", []) if alive() else [],
        "used": last.get("used", 0) if alive() else 0,
        "waiting": sum(job["weight"] for job in waiting),
        "done": len(lines("done.txt")),
        "failed": lines("failed.txt"),
        "given": [name for name, who in taken.items() if who == "given away"],
        "works": alive(),
        "first": alive() and last.get("first", False),
        "ended": last.get("ended", "") or ("" if alive() or not last else "it went silent, perhaps the computer restarted"),
        "free_gb": round(free_gb()),
    }


def start():
    if alive():
        return
    for name in ("stop", "alive.json"):
        if (HERE / name).exists():
            (HERE / name).unlink()
    command = [sys.executable, str(Path(__file__).resolve()), "work", "log.txt"]
    if WINDOWS:  # Windows ends everything that ssh has started, except what its own service starts
        line = subprocess.list2cmdline(command).replace("'", "''")
        hidden = "(New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0})"
        make = f"Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{{CommandLine='{line}'; CurrentDirectory='{HERE}'; ProcessStartupInformation={hidden}}}"
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", make], check=True, stdout=subprocess.DEVNULL)
    else:
        subprocess.Popen(command, cwd=HERE, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(300):
        if read("alive.json"):
            return
        time.sleep(0.1)
    raise SystemExit("it doesn't start: " + end_of(HERE / "log.txt"))


def stop():
    (HERE / "stop").touch()
    for _ in range(600):
        if not alive():
            return
        time.sleep(0.1)
    raise SystemExit("it doesn't stop")


def pack(since):
    """The results of all jobs done after the first so many."""
    with tarfile.open(HERE / "parcel.tar", "w") as tar:
        for one in lines("done.txt")[int(since) :]:
            for file in one["files"]:
                tar.add(HERE / "results" / file, file)


def clean():
    """Deletes this folder, and what several runs share once no other one is there."""
    assert (HERE / MARK).exists(), f"{HERE} wasn't made by spread.py"
    stop()
    os.chdir(HERE.parent.parent)
    remove(HERE)
    if not list(HERE.parent.glob(f"*/{MARK}")):
        remove(HERE.parent / "cache")
    if not any(HERE.parent.iterdir()):
        HERE.parent.rmdir()


def remove(folder):
    for left in range(20, -1, -1):  # on Windows a program that was just stopped holds on to its files for a moment
        shutil.rmtree(folder, ignore_errors=bool(left))
        if not folder.exists():
            return
        time.sleep(0.3)


def main():
    what, *more = sys.argv[1:]
    if what == "work":
        sys.stdout = sys.stderr = open(HERE / more[0], "a", encoding="utf-8", buffering=1)
        return work()
    {"unpack": unpack, "take": take, "give": give, "start": start, "stop": stop, "pack": pack, "clean": clean, "state": state}[what](*more)
    print(json.dumps(state() if what != "clean" else {}))


if __name__ == "__main__":
    main()
