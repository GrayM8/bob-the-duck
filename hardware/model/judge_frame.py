"""Is every printed frame part strong enough for the robot as it is now? One command does it all.

    uv run judge_frame.py                        everything below, and a table at the end
    uv run judge_frame.py --minutes 10           stop after about 10 minutes, and go on next time
    uv run judge_frame.py --same-loads           don't record, judge with loads.json as it is
    uv run judge_frame.py --same-loads trunk_top only this part
    uv run judge_frame.py --table                only show what has been found so far
    uv run judge_frame.py --keep turn_link       keep the solved part in _out/solved, for quick_strength.py, stress_pictures.py
                                                 and print_ways.py. Up to 0.6 GB each, so otherwise it goes once its row is there
    uv run judge_frame.py --threads 40           on a bigger computer: records with 40 processors, and
                                                 solves several parts at once, with 6 for each

1. If the robot, its walk or its sole has changed, a quarter of the runs shows first whether he is still loaded alike. If not,
   it records again what every joint has to carry: 766 walks, shoves, falls and drops (training/measure_loads.py). Then it writes
   loads.json. The falls so far go on counting.
2. It draws the parts and solves each one that has changed (strength.py).
3. It judges each of them in every single walk, get-up and fall, as it happened and mirrored (worst_falls.py). The table names
   the one that decides. Each part's map for the viewer goes into stress/ (stress_map.py). Commit it with the verdict.
4. Where a part is the same on both sides, it compares left and right in the hardest fall (check_sides.py). If they differ by more than
   5%, or if a finer mesh still changes the numbers, the table says so.

Stop it whenever you like. It saves the recording once a minute and every part when it is done, and starts again from
there. With 4 processors the recording takes one to two hours. Each part is solved again with finer meshes at its weakest places
until the numbers settle. That takes ten minutes to an hour or two, and several hours for the hip carrier and the front deck.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fetch_falls
from loads import CASES, data, earlier, recording, single_events

HERE = Path(__file__).parent
sys.path.append(str(HERE.parents[1] / "docs"))

import versions  # noqa: E402

FRAME = HERE.parent / "body" / "frame"
TRAINING = HERE.parents[1] / "training"
OUT = HERE / "_out" / "judged"

# part in frame_parts.py: the plastic it gets, and the program that draws it. The other leg is the mirror image.
PARTS = {
    "trunk_bottom": ("PA-CF", "trunk_bottom.py"),
    "trunk_top": ("PA-CF", "bolted.py"),  # front deck, neck plate and back cage in one. The cage is ASA: frame_parts.py says so
    "trunk_top_back": ("ASA", "trunk_top_back.py"),  # the back cage once more, by itself on the deck
    "battery_cradle": ("ASA", "battery_cradle.py"),
    "nod_link": ("PA-CF", "bolted.py"),  # the two links in the neck, each with the part that is screwed to it
    "turn_link": ("PA-CF", "bolted.py"),
    "neck_left_plate": ("PA-CF", "neck_plates.py"),
    "neck_right_plate": ("PA-CF", "neck_plates.py"),
    "head_servo_mount": ("PA-CF", "head_holder.py"),
    "left_hip_upper": ("PA-CF", "hip_upper.py"),
    "left_hip_bracket": ("PA-CF", "hips.py"),
    "left_hip_lower": ("PA-CF", "hips.py"),
    "right_thigh_outer_plate": ("PA-CF", "thighs.py"),
    "right_thigh_inner_plate": ("PA-CF", "thighs.py"),
    "right_shin_plate": ("PA-CF", "legs.py"),
    "right_shin_inner_plate": ("PA-CF", "legs.py"),
    "right_foot_outer_arm": ("PA-CF", "feet.py"),
    "right_foot_inner_arm": ("PA-CF", "feet.py"),
    "right_foot_plate": ("PA-CF", "feet.py"),
    "bearing_mount": ("ASA", "bearing.py"),
}
# what the table calls each of them, and its id in the 3D model where that is another one. The version comes from docs/versions.json
NAMES = {
    "trunk_bottom": ("Hip carrier",),
    "trunk_top": ("Front deck and neck plate", "trunk_top_front"),
    "trunk_top_back": ("Back cage",),
    "battery_cradle": ("Battery cradle",),
    "nod_link": ("Nod link", "neck_head_link"),
    "turn_link": ("Turn link", "head_neck_link"),
    "neck_left_plate": ("Left neck plate",),
    "neck_right_plate": ("Right neck plate",),
    "head_servo_mount": ("Head servo holder",),
    "left_hip_upper": ("Upper hip block",),
    "left_hip_bracket": ("Hip bracket",),
    "left_hip_lower": ("Lower hip block",),
    "right_thigh_outer_plate": ("Outer thigh plate",),
    "right_thigh_inner_plate": ("Inner thigh plate",),
    "right_shin_plate": ("Outer shin plate",),
    "right_shin_inner_plate": ("Inner shin plate",),
    "right_foot_outer_arm": ("Outer foot arm",),
    "right_foot_inner_arm": ("Inner foot arm",),
    "right_foot_plate": ("Foot plate",),
    "bearing_mount": ("Bearing holder in the head", "head_bearing_mount"),
}
SETTLED = 0.03  # a number counts as it is once the next finer mesh changes it by less than this, as in strength.py
SAME_ON_BOTH_SIDES = "trunk_bottom", "trunk_top", "trunk_top_back", "battery_cradle", "head_servo_mount", "bearing_mount"
WORDS = {"steps": "ordinary steps", "walk": "hardest walking", "getup": "getting up", "stall": "blocked servo", "fall": "a fall", "drop10": "10 cm drop", "drop20": "20 cm drop"}


os.environ.pop("VIRTUAL_ENV", None)  # uv sets it for this program, and would warn all the others about it


def shape(part: str) -> Path:
    return FRAME / "_out" / f"{part}.step"


def fetched() -> bool:
    """Gets the falls from GitHub, if this computer doesn't have them."""
    try:
        found = fetch_falls.fetch()
    except (OSError, ValueError) as error:
        print(f"The falls couldn't be fetched, so they are recorded again: {error}")
        return False
    single_events.cache_clear()
    return found and bool(single_events())


def record(threads: int, minutes: float) -> bool:
    """Brings loads.json up to date. False if there is more to record."""
    tool = ["uv", "run", "measure_loads.py"]
    if subprocess.run([*tool, "fresh"], cwd=TRAINING).returncode == 0 and (single_events() or fetched()):
        return True
    how = ["--workers", str(threads), "--minutes", str(minutes)]
    if single_events():  # a quarter of the runs may show that he is still loaded alike
        found = subprocess.run([*tool, "compare", *how], cwd=TRAINING).returncode
        if found in (0, 3):
            return found == 0
    found = subprocess.run([*tool, "record", *how], cwd=TRAINING).returncode
    if found == 3:
        return False
    assert found == 0, "the recording failed, see above"
    subprocess.run([*tool, "write"], cwd=TRAINING, check=True)
    return True


def stamp(part: str) -> str:
    """Changes with everything the verdict depends on."""
    found = hashlib.sha256(shape(part).read_bytes().split(b"DATA;", 1)[-1] + PARTS[part][0].encode() + recording().encode())
    for name in ("strength.py", "worst_falls.py", "frame_parts.py", "loads.py"):
        found.update((HERE / name).read_bytes())
    for older in earlier():
        found.update(f"{older.name} {older.stat().st_size}".encode())
    return found.hexdigest()


def saved(part: str) -> dict:
    """A part's verdict, {} if it has none. If the finest mesh still changed its numbers by more than SETTLED, they count less that change."""
    file = OUT / f"{part}.json"
    r = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if r.get("change", 0) > SETTLED and "worst" in r:
        for case in (r[c] for c in CASES):
            case.update({k: case[k] * (1 - r["change"]) for k in ("margin", "hardest") if k in case})
    return r


def solved(part: str) -> Path:
    return HERE / "_out" / "solved" / f"{part}.pkl"


def judge(part: str, threads: int, keep: bool):
    """Solve and judge one part in a process of its own, so that a crash of the mesh program costs one part only. stress_map.py runs
    strength.py and also writes how loaded each spot is, for the viewer."""
    now, answer = stamp(part), OUT / f"{part}.part"
    answer.unlink(missing_ok=True)
    command = ["uv", "run", "stress_map.py", part, "--shape", str(shape(part)), "--material", PARTS[part][0], "--keep", "--json", str(answer)]
    said = OUT / f"{part}.log"  # to look at while it runs: a large part takes hours
    with said.open("w", encoding="utf-8") as log:
        subprocess.run(command, cwd=HERE, env=os.environ | {"THREADS": str(threads), "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}, stdout=log, stderr=subprocess.STDOUT)
    print(said.read_text(encoding="utf-8", errors="replace"), flush=True)
    found = json.loads(answer.read_text(encoding="utf-8"))[part] if answer.exists() else {}
    answer.unlink(missing_ok=True)
    (OUT / f"{part}.json").write_text(json.dumps({"stamp": now, **found}, indent=1), encoding="utf-8")
    if found.get("singles") and part in SAME_ON_BOTH_SIDES:
        done = subprocess.run(["uv", "run", "check_sides.py", part], cwd=HERE, env=os.environ | {"THREADS": str(threads)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        print(done.stdout, flush=True)
    if found and not keep:
        solved(part).unlink(missing_ok=True)


def number(x: float) -> str:
    return "-" if x > 900 else f"{x:.1f}" if x >= 10 else f"{x:.2f}"


def score(result: dict, case) -> float:
    """1 is just enough. A case with `hardest` asks for two things: enough in 99 of 100 events, and a little less in the hardest one."""
    return min(result["margin"] / case.needs, result.get("hardest", 9e9) / case.hardest if case.hardest else 9e9)


def called(part: str) -> str:
    """What the table calls a part, with the version in use: "Turn link, `turn_link`, neck links v2.7"."""
    name, *id = NAMES[part]
    version = versions.of(*id or [part]).split(", ")[-1]  # the last one is the closest: "hip bracket v1.5" and not "hips v4.3"
    return f"{name}, `{part}`, {version[0].lower()}{version[1:]}"


def table(parts: list[str]) -> str:
    """One line for each part, the weakest first, as in LOADS.md. Bold is the case that decides, and every one that is short. The last
    column names the single event that decides, and which way he went. Drops stand last, because normal use doesn't need them."""
    head = ["Part", "Plastic"]
    for c, k in CASES.items():
        head.append(f"{WORDS[c].capitalize()}, {'99 of 100, ' * bool(k.hardest)}{'needs' if k.normal else 'a wish:'} {k.needs}")
        if k.hardest:
            head.append(f"The hardest one of them, needs {k.hardest}")
    head.append("The hardest one")
    lines, rest = [], []
    for part in parts:
        r = saved(part)
        if "worst" not in r:
            rest.append(f"| {called(part)} | {PARTS[part][0]} | {'failed, see above' if r else 'not judged yet'} |" + " |" * (len(head) - 3))
            continue
        doubt = "" if r.get("singles") else ", ONLY A SELECTION"
        if r.get("change", 0) > SETTLED:
            doubt += f", less {r['change']:.0%} because the finest mesh still changed it by that much"
        if two := [v for v in r.get("sides", {}).values() if isinstance(v, float)]:
            if (differ := max(two) / min(two) - 1) > 0.05:
                doubt += f", left and right differ by {differ:.0%} (check_sides.py)"
        old = "" if shape(part).exists() and r["stamp"] == stamp(part) else ", but something has changed since"
        cells = [f"{called(part)}{doubt}{old}", PARTS[part][0]]
        for c, k in CASES.items():
            for name, needs in (("margin", k.needs), ("hardest", k.hardest))[: 2 if k.hardest else 1]:
                holds = r[c].get(name, r[c]["margin"])  # a verdict from before 31 December has only the hardest one, as its margin
                short = k.normal and holds < needs
                decides = c == r["worst"] and holds / needs <= score(r[c], k)
                cells.append(f"**{number(holds)}{', short' * short}**" if short or decides else number(holds))
        w = r[r["worst"]]
        cells.append(w.get("event", WORDS[r["worst"]]) + (f". {w['short']} of {w['of']} {'is' if w['short'] == 1 else 'are'} below {w['needs']}" if w.get("short") else ""))
        lines.append((score(w, CASES[r["worst"]]), "| " + " | ".join(cells) + " |"))
    return "\n".join(["| " + " | ".join(head) + " |", "|---" * len(head) + "|", *(line for _, line in sorted(lines)), *rest, *too_little_reserve(parts, data())])


def too_little_reserve(parts: list[str], loads: dict) -> list[str]:
    """measure_loads.py compare lets loads count for a changed robot when they are only a little harder for it. A part that holds
    them by less than that isn't safe, and this names it."""
    harder = loads["also"][-1]["harder"] if loads.get("also") else {}
    lines = []
    for case, name in {"steps": "ordinary steps, middle", "getup": "getting up, middle", "fall": "falls, 99%"}.items():
        times = max(harder.get(name, 1), 1)
        for part in parts:
            r = saved(part).get(case)
            if r and r["margin"] >= r["needs"] > r["margin"] / times:
                lines.append(f"\n{WORDS[case].capitalize()}: {times - 1:.0%} harder since the loads were recorded. `{part}` holds {number(r['margin'])} and would then have only {number(r['margin'] / times)} of {r['needs']}.")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Is every printed frame part strong enough for the robot as it is now?")
    parser.add_argument("parts", nargs="*", metavar="part", help=", ".join(PARTS))
    parser.add_argument("--minutes", type=float, default=1e6, help="start nothing new after this long")
    parser.add_argument("--threads", type=int, default=4, help="how many processors it may use, 4 if not given")
    parser.add_argument("--same-loads", action="store_true", help="judge with loads.json as it is")
    parser.add_argument("--keep", action="store_true", help="keep the solved parts in _out/solved")
    parser.add_argument("--table", action="store_true", help="only show what has been found so far")
    args = parser.parse_args()
    unknown = set(args.parts) - set(PARTS)
    assert not unknown, f"{unknown}? The parts are {', '.join(PARTS)}"
    parts, start = args.parts or list(PARTS), time.time()
    left = lambda: args.minutes - (time.time() - start) / 60

    if not args.table:
        OUT.mkdir(parents=True, exist_ok=True)
        if not args.same_loads and not record(args.threads, left()):
            print("Not everything is recorded yet. Run the same command again to go on.")
            return 3
        for program in dict.fromkeys(PARTS[p][1] for p in parts):
            print(f"Drawing with {program}", flush=True)
            subprocess.run(["uv", "run", str(FRAME / program)], cwd=HERE, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        done = lambda r, p: r.get("stamp") == stamp(p) and "worst" in r and (solved(p).exists() or not args.keep)
        todo = [p for p in parts if not done(saved(p), p)]
        at_once = max(1, args.threads // 6)
        with ThreadPoolExecutor(at_once) as pool:
            list(pool.map(lambda part: judge(part, args.threads // at_once, args.keep) if left() > 0 else None, todo))
    print("\n" + table(parts))
    done = [saved(p) for p in parts]
    if not all("worst" in r and r["stamp"] == stamp(p) for p, r in zip(parts, done)):
        print("\nNot every part is judged. Run the same command again to go on.")
        return 3
    if not all(r.get("singles") for r in done):
        print("\nNo verdict: the single falls aren't on this computer, and the selection in loads.json can be up to a tenth too kind. "
              "First `uv run fetch_falls.py`.")
        return 3
    return int(any(score(r[r["worst"]], CASES[r["worst"]]) < 1 for r in done))


if __name__ == "__main__":
    sys.exit(main())
