"""The same card for every state of a walk somebody wants to talk about, next to the card of the walk in use.

    uv run walk_card.py new.onnx                  # about 5 minutes with 10 jobs
    uv run walk_card.py new.onnx --quick          # only speeds and feet, half a minute
    uv run walk_card.py walk.onnx --save card.json    # the card to compare with, for --against

It ends with 3 if he falls, is too slow or lifts his feet too little: then a training should stop. With 4 if he is only too
fast: no walk to use yet, but one that can still get there.

On December 31, 2026 a state seemed to take a hand's pushes far better than walk v3.2. It only shuffled at a third of the
speed it was told, and that is hard to topple. So speeds and feet come first here. In every way of walking he has to
reach 90 % of the speed he is told, or of the other walk's if that is slower, and go no faster than 110 % of it, or than
the other walk does. And he has to lift his feet 90 % as high as the other walk. Otherwise he is out, whatever else he
can do.

Hits and landings are counted twice: while he just walks, and from a push on until a second after it, where he may step
hard to catch himself. There the sole is often squeezed flat, on a block that is rigid in the simulation. So the most N
and N·m after a push are far too high, 945 N for walk v3.2. Only compare them with the other walk's. What the parts really
have to carry, measure_loads.py says.
"""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "robot"))

import judge
import judge_push
from day_current import DAY, STARTS, drive
from pick_walk import CHANGES, WAYS  # which also tells judge.py these ways
from sim import GETUP, TICK
from sole import IN_USE

ENOUGH = 0.9  # of the speed he is told or the other walk's, and of its lift
TOO_FAST = 1.1  # of the speed he is told, if the other walk isn't faster still
HIT = 3.0  # N·m on a gear, as in judge.py
TOO_FAR = "too fast"
HAND = 0.5  # s, how long it pushes
QUICK = ["forward 0.10", "forward 0.25", "forward 0.30", "backward 0.10", "left 0.15", "turn left 0.5"]
FROM = ["ahead", "ahead left", "left", "back left", "back", "back right", "right", "ahead right"]  # where the hand pushes him
STANDS = 10.0  # s


def reached(way: str, one: dict) -> float:
    """m/s in the direction he was told, or rad/s."""
    asked = np.array(WAYS[way])
    return float((one["forward"] * asked[0] + one["sideways"] * asked[1]) / np.hypot(*asked[:2]) if asked[:2].any() else one["turn"] * np.sign(asked[2]))


def stands(walk: str) -> dict:
    """He walks, is told to stop, and then should stand still: mm he still moves, and steps he takes, after the first 1.5 s."""
    robot = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole=IN_USE))
    robot.reset()
    robot.drive(0.25)
    for _ in range(round(4 / TICK)):
        robot.tick()
    robot.drive()
    at, steps, before = None, 0, [True, True]
    for i in range(round((1.5 + STANDS) / TICK)):
        robot.tick()
        now = robot.feet_down()
        if i * TICK >= 1.5:
            at = robot.position[:2].copy() if at is None else at
            steps += sum(was and not is_ for was, is_ in zip(before, now))
        before = now
    return {"moved": 1000 * float(np.hypot(*(robot.position[:2] - at))), "steps": steps, "fell": bool(robot.fallen)}


def pushed(task) -> tuple[bool, int, float, float]:
    """Like topples() in judge_push.py. Also the hits, the most N·m on a gear and the hardest landing in N, from the push on
    until a second after it."""
    walk, doing, place, newtons, side, moment = task
    robot = judge.robot_for(judge.Setup(walk, str(GETUP), servo="measured", sole=judge_push.PLANNED))
    robot.reset()
    for i in range(60 + moment):
        if i == 30:
            robot.drive(judge_push.SPEEDS[doing])
        robot.tick()
    body, before, loads, landing = robot.model.body(judge_push.PLACES[place]).id, len(robot.soles.landings), [], 0.0
    for i in range(round(judge_push.WATCH / TICK)):
        way = robot.heading + side * np.pi / 4
        robot.push_at(body, robot.data.xipos[body].copy(), newtons * np.array([np.cos(way), np.sin(way), 0.0]) * (i * TICK < HAND))
        now = [judge.strain(robot) for _ in judge.steps(robot)]
        if i * TICK < HAND + 1:
            loads += now
            still = [one for one in robot.soles.now if one]
            landing = max([landing, *(newton for *_, newton in [*robot.soles.landings[before:], *still])])
        if robot.fallen:
            break
    above = np.array(loads) > HIT
    return bool(robot.fallen), int((above[1:] & ~above[:-1]).sum()), float(np.max(loads)), float(landing)


def measure(walk: str, jobs: int, quick: bool) -> dict:
    setup = judge.Setup(walk, str(GETUP), servo="measured", sole=IN_USE)
    ways, changes = (QUICK, CHANGES[:1]) if quick else (list(WAYS), CHANGES)
    card = {"ways": {}}
    with ProcessPoolExecutor(jobs) as pool:
        got = iter(pool.map(judge.walk, [(replace(setup, **change), way) for way in ways for change in changes]))
        for way in ways:
            row = [next(got) for _ in changes]
            fine = [one for one in row if "fell" not in one]
            card["ways"][way] = {"fell": len(row) - len(fine)} | ({} if not fine else {
                "speed": None if way == "stop and go" else float(np.mean([reached(way, one) for one in fine])),
                "lift": float(np.mean([one["lift"] for one in fine])),
                "hits": float(np.mean([one["hits"] for one in fine])),
                "landing": float(max((newton for one in fine for *_, newton in one["landings"]), default=0)),
            })
            if way in QUICK and "fell" not in row[0]:  # the robot as drawn, for --quick
                card["ways"][way]["drawn"] = {"speed": reached(way, row[0]), "lift": float(row[0]["lift"])}
        if quick:
            return card
        card["stands"] = pool.submit(stands, walk).result()
        days = [(walk, None, way, seed) for way in DAY for seed in range(STARTS)]
        amps = np.reshape([one["amps"] for one in pool.map(drive, days)], (len(DAY), STARTS)).mean(1)
        card["day"] = float(sum(a * share for a, (_, share) in zip(amps, DAY.values())))
    with ProcessPoolExecutor(jobs, initializer=judge_push.wear, initargs=(judge_push.PLANNED,)) as pool:
        pushes = [(walk, doing, place, newtons, side, moment) for newtons in (3.0, 5.0) for doing in judge_push.SPEEDS
                  for place in judge_push.PLACES for side in judge_push.SIDES for moment in judge_push.MOMENTS]
        card["pushes"] = [[*task[1:], *got] for task, got in zip(pushes, pool.map(pushed, pushes, chunksize=2))]
    return card


def asked_for(way: str) -> float:
    forward, sideways, turn = WAYS[way]
    return float(np.hypot(forward, sideways) or abs(turn))


def misses(way: str, one: dict, was: dict) -> list[str]:
    """Why this way of walking puts him out. See above."""
    out = []
    if one["speed"] is not None and was.get("speed") is not None:
        asked = asked_for(way)
        least, most = ENOUGH * min(asked, was["speed"]), max(TOO_FAST * asked, was["speed"])
        if not least - 1e-9 <= one["speed"] <= most + 1e-9:
            out.append(f"{way}: reaches {one['speed']:.3f}, {'too slow' if one['speed'] < least else TOO_FAR}, not {least:.3f} to {most:.3f}")
    if "lift" in was and one["lift"] < ENOUGH * was["lift"]:
        out.append(f"{way}: lifts {one['lift']:.1f} mm, not {ENOUGH * was['lift']:.1f}")
    return out


def after_pushes(card: dict, newtons: float) -> str:
    """Only where he stays up. Where he falls, he lands on more than his feet."""
    stood = [one[6:] for one in card["pushes"] if one[2] == newtons and not one[5]]
    if not stood:
        return "he never stays up"
    hits, loads, landings = np.array(stood).T
    return f"{(hits > 0).sum()} of {len(stood)} with a hit, {loads.max():.1f} N·m and {landings.max():.0f} N at most"


def show(name: str, card: dict, other: dict | None, quick: bool) -> list[str]:
    """Prints it, the other walk's in brackets, and returns what puts this one out."""
    out, old = [], (other or {}).get("ways", {})
    print(f"== {name}\n   {'':16} {'asked':>5}  {'reached':>14}  {'lifts, mm':>11}  {'hits a minute':>13}  {'landing, N':>10}")
    for way, one in card["ways"].items():
        was = old.get(way, {})
        was = was | was.get("drawn", {}) if quick else was
        if "lift" not in one:
            print(f"   {way:16} falls")
            out.append(f"{way}: falls")
            continue
        cell = lambda key, form: f"{one[key]:{form}}" + (f" ({was[key]:{form}})" if key in was else "")
        speed = "" if one["speed"] is None else cell("speed", ".2f")
        asked = "" if one["speed"] is None else f"{asked_for(way):.2f}"
        print(f"   {way:16} {asked:>5}  {speed:>14}  {cell('lift', '.0f'):>11}  {cell('hits', '.0f'):>13}  {cell('landing', '.0f'):>10}" + (f"   falls {one['fell']} times" if one["fell"] else ""))
        out += [f"{way}: falls {one['fell']} times"] if one["fell"] else []
        out += misses(way, one, was)
    if "stands" in card:
        last = (other or {}).get("stands")
        one = card["stands"]
        print(f"   told to stand, for {STANDS:.0f} s: moves {one['moved']:.0f} mm and takes {one['steps']} steps" + (f" (the other {last['moved']:.0f} mm, {last['steps']})" if last else "") + (", and falls" if one["fell"] else ""))
        for newtons in (3.0, 5.0):
            count = lambda c, side=None: sum(one[5] for one in c["pushes"] if one[2] == newtons and side in (None, one[3]))
            total = f"{count(card)} of 96" + (f" ({count(other)})" if other and "pushes" in other else "")
            print(f"   a hand of {newtons:.0f} N topples him {total}, pushing him " + ", ".join(f"{side} {count(card, i)}" + (f" ({count(other, i)})" if other and "pushes" in other else "") for i, side in enumerate(FROM)))
            print(f"      until a second after it, where he stays up: {after_pushes(card, newtons)}" + (f" ({after_pushes(other, newtons)})" if other and "pushes" in other else ""))
        print(f"   current on his day {card['day']:.2f} A" + (f" ({other['day']:.2f})" if other and "day" in other else ""))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("walk")
    parser.add_argument("--against", type=Path, default=Path(__file__).parent / "walk_card.json", help="the card of the walk to compare with")
    parser.add_argument("--save", type=Path)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--jobs", type=int, default=10)
    args = parser.parse_args()
    card = measure(str(Path(args.walk).resolve()), args.jobs, args.quick)
    if args.save:
        args.save.write_text(json.dumps(card, indent=1) + "\n", encoding="utf-8")
    other = json.loads(args.against.read_text(encoding="utf-8")) if args.against.exists() else None
    out = show(Path(args.walk).name, card, other, args.quick)
    print("   OUT, it doesn't walk as well:\n" + "\n".join(f"      {why}" for why in out) if out else "   Speeds and feet are fine." if other else "   Nothing to compare with.")
    sys.exit(0 if not out else 4 if all(TOO_FAR in why for why in out) else 3)


if __name__ == "__main__":
    main()
