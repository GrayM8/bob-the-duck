"""What does he react to? The same homes with one thing about the robot changed at a time.

    uv run judge_unlike.py run FOLDER                     # every change in 96 homes. Weeks of one core
    uv run judge_unlike.py run FOLDER --only usual "grip 0.3" --homes 4 --jobs 4
    uv run judge_unlike.py table FOLDER                   # what is there so far, against the usual robot
    uv run judge_unlike.py run FOLDER --only usual "no nose rule" --homes 240 --busy   # somebody at his feet all the time

Every home is a file of its own in FOLDER, and what is there isn't done again. So it can be stopped at any time, and
another one can be started to help with the same FOLDER. Windows allows 61 jobs in one. Never compare numbers from
different computers: the simulation takes another way on each.
"""

import argparse
import gc
import json
import math
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from time import strftime, time

import numpy as np

from judge_wander import Trial, run
from unlike import Unlike

CHANGES = {
    "usual": Unlike(),
    "no nose rule": Unlike(nose_rule=False),
    "grip 0.3": Unlike(grip=0.3),
    "grip 0.4": Unlike(grip=0.4),
    "grip 0.8": Unlike(grip=0.8),
    "grip 1.0": Unlike(grip=1.0),
    "servos 15 % weaker": Unlike(servos=0.85),
    "servos 8 % weaker": Unlike(servos=0.92),
    "servos 15 % stronger": Unlike(servos=1.15),
    "10 ms later": Unlike(delay=10),
    "20 ms later": Unlike(delay=20),
    "play 0.5": Unlike(play=0.5),
    "play 1": Unlike(play=1.0),
    "play 2": Unlike(play=2.0),
    "5 % heavier": Unlike(weight=5),
    "10 % heavier": Unlike(weight=10),
    "weight 5 mm ahead": Unlike(middle=(5, 0)),
    "weight 5 mm back": Unlike(middle=(-5, 0)),
    "weight 5 mm left": Unlike(middle=(0, 5)),
    "motion sensor 1 ahead": Unlike(leans=(1, 0)),
    "motion sensor 2 ahead": Unlike(leans=(2, 0)),
    "motion sensor 1 back": Unlike(leans=(-1, 0)),
    "motion sensor 2 back": Unlike(leans=(-2, 0)),
    "motion sensor 1 left": Unlike(leans=(0, 1)),
    "motion sensor 2 left": Unlike(leans=(0, 2)),
    "camera 1 down": Unlike(camera=(1, 0)),
    "camera 2 down": Unlike(camera=(2, 0)),
    "camera 1 up": Unlike(camera=(-1, 0)),
    "camera 2 up": Unlike(camera=(-2, 0)),
    "camera 1 left": Unlike(camera=(0, 1)),
    "camera 2 left": Unlike(camera=(0, 2)),
    "battery nearly empty": Unlike(volts=10.4),  # at rest. Walking it gives 9.6 V, where he sits down
    "battery full": Unlike(volts=12.6),
    "sole half as hard": Unlike(sole=0.5),
    "sole twice as hard": Unlike(sole=2.0),
    # What comes together in reality: a smooth floor and hot servos, loose gears and a slow bus, and then all of it.
    "grip 0.4, servos 15 % weaker": Unlike(grip=0.4, servos=0.85),
    "play 1, 10 ms later": Unlike(play=1.0, delay=10),
    "all four": Unlike(grip=0.4, servos=0.85, play=1.0, delay=10),
}
TAKEN = 3600  # s after which somebody who began a home and never finished it is taken for dead
WOBBLE = 9.0  # degrees. The usual robot leans more than this about once in each home


def one(job: tuple[Path, str, int, bool, float]) -> str:
    path, name, home, busy, minutes = job
    begun = path.with_suffix(".begun")
    if path.exists() or (begun.exists() and time() - begun.stat().st_mtime < TAKEN):
        return ""
    begun.unlink(missing_ok=True)
    try:
        begun.touch(exist_ok=False)
    except FileExistsError:
        return ""  # somebody else was faster
    trial = Trial(home, "depth", minutes, stroll=not busy, busy=busy, rugs=8.0, sills=8.0, sole="v2.1", unlike=CHANGES[name])
    found = run(trial)
    gc.collect()  # a home's 300 MB hang together in circles, and Python would leave several of them lying around
    begun.write_text(json.dumps(found, default=float), encoding="utf-8")
    begun.replace(path)
    return f"{name}, home {home}{' with somebody at his feet' if busy else ''}: {len(found['falls'])} falls"


def place(folder: Path, name: str, home: int, busy: bool) -> Path:
    return folder / name.replace("%", "percent") / f"{'busy' if busy else 'normal'}-{home}.json"


def work(args):
    todo = [(place(args.folder, name, home, args.busy), name, home, args.busy, args.minutes)
            for home in range(args.first, args.first + args.homes) for name in args.only]
    todo = [job for job in todo if not job[0].exists()]
    print(f"{len(todo)} homes to do", flush=True)
    for name in args.only:
        place(args.folder, name, 0, args.busy).parent.mkdir(parents=True, exist_ok=True)
    stop = args.folder / "STOP"  # put a file there, and it begins no more homes

    def finished(done):
        if done.result():
            print(strftime("%H:%M:%S"), done.result(), flush=True)

    with ProcessPoolExecutor(args.jobs) as pool:
        running = set()
        for job in todo:
            if stop.exists():
                break
            running.add(pool.submit(one, job))
            if len(running) >= args.jobs:
                done = next(as_completed(running))
                running.remove(done)
                finished(done)
        for done in as_completed(running):
            finished(done)


# --- What came out

def bumps(found: dict) -> int:
    return sum(bump["push"] > 20 and bump["kind"] != "glass door" for bump in found["bumps"])


# What to count in a home, and out of how much: None for one home like the other.
MEASURES = {
    "falls": (lambda one: len(one["falls"]), None),
    "leans over 9 degrees": (lambda one: sum(tip > WOBBLE for tip in one["tips"]), None),
    "turned back at edges": (lambda one: one["gave up"], lambda one: one["gave up"] + one["crossed"]),
    "stuck": (lambda one: one["stuck"], None),
    "hard bumps": (bumps, None),
    "hard hits on the gears": (lambda one: sum(one["hits"].values()), None),
    "m walked": (lambda one: one["walked"], None),
    "held by a shoe": (lambda one: len(one["held"]), None),
}


def read(folder: Path, name: str, homes: range, busy: bool) -> dict[int, dict]:
    paths = {home: place(folder, name, home, busy) for home in homes}
    return {home: json.loads(path.read_text("utf-8")) for home, path in paths.items() if path.exists()}


def chance(new: list[dict], old: list[dict], measure: str, more=True, many=20000) -> float:
    """How often chance alone would make so big a difference, if the change did nothing: in every home, a coin decides
    which of the two results counts as the new one."""
    count, out_of = MEASURES[measure]
    a, b = (np.array([(count(one), out_of(one) if out_of else 1) for one in some], float) for some in (new, old))

    def apart(first, second):
        (x, n), (y, m) = np.moveaxis(first.sum(-2), -1, 0), np.moveaxis(second.sum(-2), -1, 0)
        return (x / np.maximum(n, 1) - y / np.maximum(m, 1)) * (1 if more else -1)

    swap = np.random.default_rng(0).random((many, len(a), 1)) < 0.5
    return float((apart(np.where(swap, b, a), np.where(swap, a, b)) >= apart(a, b) - 1e-12).mean())


def apart(new: list[dict], old: list[dict], measure: str, many=20000) -> tuple[float, float]:
    """Between what the difference lies in 95 of 100 cases, had we picked as many other homes. For a share: its
    difference, for the rest: how many more in an hour."""
    count, out_of = MEASURES[measure]
    a, b = (np.array([(count(one), out_of(one) if out_of else one["minutes"] / 60) for one in some], float) for some in (new, old))
    picks = np.random.default_rng(0).integers(0, len(a), (many, len(a)))
    (x, n), (y, m) = np.moveaxis(a[picks].sum(1), -1, 0), np.moveaxis(b[picks].sum(1), -1, 0)
    return tuple(np.percentile(x / np.maximum(n, 1e-9) - y / np.maximum(m, 1e-9), [2.5, 97.5]))


def total(some: list[dict], measure: str) -> tuple[float, float]:
    count, out_of = MEASURES[measure]
    return sum(count(one) for one in some), sum(out_of(one) for one in some) if out_of else 0


def span(events: int, hours: float) -> tuple[float, float]:
    """The rates in an hour that go with so many events, in 95 of 100 cases."""
    def tail(rate, n):  # of a Poisson distribution, up to n
        return sum(math.exp(-rate + k * math.log(rate) - math.lgamma(k + 1)) for k in range(n + 1))

    grid = np.linspace(1e-6, events + 5 * math.sqrt(events) + 10, 20000)
    low = 0.0 if not events else next(r for r in grid if 1 - tail(r, events - 1) >= 0.025)
    return low / hours, next(r for r in grid if tail(r, events) <= 0.025) / hours


def table(args):
    homes = range(args.first, args.first + args.homes)
    usual = read(args.folder, args.against, homes, args.busy)
    if len(args.only) == 1:
        return detail(args, usual, read(args.folder, args.only[0], homes, args.busy))
    print(f"{'':24}{'homes':>6}" + "".join(f"{name:>24}" for name in MEASURES))
    print(" " * 30 + f"{'(against ' + args.against + ', and by chance)':>24}")
    for name in args.only:
        found = read(args.folder, name, homes, args.busy)
        both = sorted(found.keys() & usual.keys())
        if not both:
            continue
        new, old = [found[home] for home in both], [usual[home] for home in both]
        line = f"{name:24}{len(both):6}"
        for measure in MEASURES:
            (a, n), (b, m) = total(new, measure), total(old, measure)
            more = measure != "m walked"
            said = f"{a / n:.1%} / {b / m:.1%}" if n and m else f"{a:.0f} / {b:.0f}"
            line += f"{said:>17}" + (f" {chance(new, old, measure, more):6.3f}" if name != args.against else " " * 7)
        print(line)


def detail(args, usual: dict, found: dict):
    both = sorted(found.keys() & usual.keys())
    new, old = [found[home] for home in both], [usual[home] for home in both]
    hours = sum(one["minutes"] for one in new) / 60
    print(f"{args.only[0]} / {args.against}: {len(both)} homes, {hours:.1f} hours each")
    for measure in MEASURES:
        (a, n), (b, m) = total(new, measure), total(old, measure)
        low, high = apart(new, old, measure)
        said = f"{a:.0f} of {n:.0f} / {b:.0f} of {m:.0f}" if n else f"{a:.0f} / {b:.0f}"
        space = f"{low:+.1%} to {high:+.1%}" if n else f"{low:+.1f} to {high:+.1f} an hour"
        print(f"  {measure:24}{said:>24}   by chance as many more {chance(new, old, measure):.3f}, as many fewer "
              f"{chance(new, old, measure, False):.3f}   difference {space}")
    for name, some in ((args.only[0], new), (args.against, old)):
        falls = sum(len(one["falls"]) for one in some)
        low, high = span(falls, hours)
        print(f"  {name}: {falls} falls, {falls / hours:.2f} an hour, {low:.2f} to {high:.2f} in 95 of 100 cases")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["run", "table"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--only", nargs="+", choices=list(CHANGES), default=list(CHANGES), metavar="CHANGE", help=", ".join(CHANGES))
    parser.add_argument("--against", default="usual", choices=list(CHANGES), metavar="CHANGE")
    parser.add_argument("--homes", type=int, default=96)
    parser.add_argument("--first", type=int, default=1000, help="number of the first home")
    parser.add_argument("--minutes", type=float, default=4, help="in each home")
    parser.add_argument("--busy", action="store_true", help="somebody keeps walking past his feet")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    work(args) if args.what == "run" else table(args)


if __name__ == "__main__":
    main()
