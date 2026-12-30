"""Are the limits that keep Bob and his gears safe still right for this walk? They were found in simulation, so
every new walk has to be checked against them.

    uv run judge_safety.py                                  # everything, about 40 minutes with 4 jobs
    uv run judge_safety.py fall power --walk new.onnx       # only these, with another walk
    uv run judge_safety.py --sole v2.1 --tries 0.5            # on soft soles (sole.py), with half as many tries

    fall     from which lean on he can't be caught any more: robot/falling.py
    gears    what a fall costs the gears, held stiff or let go, and with room before the end stops or not
    shoves   whether letting go, or that room, ever costs him a shove he would have survived
    power    one servo or one cable without power, and how soon to let go: [silent_servos] in robot/power_board.toml
    slowly   getting up while his goals may only move slowly: [power_came_back] in robot/power_board.toml
    gain     the servos' position gain: [p] in robot/servo_settings.toml

Always with the measured servo. A line that starts with ! means that a limit doesn't hold any more.
robot/judge_servos.py and robot/judge_blocked.py check the rest of what depends on the walk.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product, repeat
from math import degrees, pi, radians
from pathlib import Path

import numpy as np

from judge import Setup, robot_for, survives, walk
from sim import GETUP, JOINTS, LEGS, SIM_DT, TICK, WALK, Bob
from sole import SOLES

# sim.py puts robot/ on the path
from falling import AGAIN, LEAN, SOON, TOO_FAR, lean, tipping
from servo_watch import NECK, PLUGS, SILENT_FOR, SLOWLY, STANDS_WITHOUT
from servo import Battery, settings

GEARS = [JOINTS.index(joint) for joint in LEGS]
HARD, VERY_HARD = 3.0, 6.0  # N·m that the gears carry, see "What breaks the gears" in README.md
NEVER = 10**6
NO_ROOM = radians(-90)  # as good as no limit


def some_walk(rng: np.random.Generator) -> np.ndarray:
    """Anything the walk was trained for, also faster than control.py lets him."""
    return rng.uniform(-1, 1, 3) * Bob.TOP_SPEED


def push(bob: Bob, rng: np.random.Generator, slowest: float, fastest: float):
    way, speed = rng.uniform(0, 2 * pi), rng.uniform(slowest, fastest)
    bob.shove(speed * np.cos(way), speed * np.sin(way))


class Gears:
    """Notes what the legs' gears carry, in every step of the simulation."""

    def __init__(self, bob: Bob):
        self.bob, self.plain, self.loads = bob, bob.step, []
        bob.step = self.step

    def step(self):
        self.plain()
        self.loads.append(np.abs(self.bob.servos.load[self.bob.ctrl][GEARS]))

    def hits(self, *over: float) -> list[int]:
        """How often a servo's load went over each of these."""
        self.bob.step = self.plain
        loads = np.array(self.loads)
        return [int(((loads[1:] > most) & (loads[:-1] <= most)).sum()) for most in over]


# --- fall


def lean_over(task) -> tuple[np.ndarray, bool]:
    """Shoved while walking: how far he leaned and how fast that grew, tick by tick, and whether he fell."""
    setup, seed = task
    bob, rng = robot_for(replace(setup, getup=None)), np.random.default_rng(seed)
    bob.reset()
    bob.drive(*some_walk(rng) * rng.choice([0.3, 1]))
    for _ in range(int(rng.uniform(50, 120))):
        bob.tick()
    push(bob, rng, 0.2, 1.1)
    felt = []
    for _ in range(150):
        bob.tick()
        turning, down = bob.sense()[:2]
        felt.append((lean(down), tipping(down, turning)))
        if bob.fallen:
            break
    return np.array(felt), bool(bob.fallen)


def notices(felt: np.ndarray, too_far=TOO_FAR, soon=SOON, again=AGAIN, least=LEAN) -> int:
    """The tick at which falling.py gives up with these limits, or NEVER."""
    count = 0
    for tick, (now, faster) in enumerate(felt):
        count = count + 1 if now > least and faster > 0 and now + soon * faster > too_far else 0
        if count >= again:
            return tick
    return NEVER


def check_fall(setup: Setup, tries: float, pool) -> list[dict]:
    rows = []
    for title, change in (("as drawn", {}), ("20 ms late, battery at 9.9 V", {"delay": 20, "volts": 9.9})):
        tasks = zip(repeat(replace(setup, **change)), range(round(600 * tries)))
        found = list(pool.map(lean_over, tasks, chunksize=8))
        caught, fell = [f for f, down in found if not down], [f for f, down in found if down]
        for far in (40, 45, 50, 55, 60):
            wrong = sum(notices(felt, radians(far)) < NEVER for felt in caught)
            early = [1000 * TICK * (len(felt) - 1 - min(notices(felt, radians(far)), len(felt) - 1)) for felt in fell] or [0.0]
            rows.append({
                "robot": title, "gives up at, degrees": far, "in use": far == round(degrees(TOO_FAR)),
                "survived": len(caught), "given up wrongly": wrong, "fell": len(fell),
                "ms before he lies": float(np.median(early)), "in 19 of 20": float(np.percentile(early, 5)),
            })
    for row in rows:  # now and then a soft fall for nothing is cheaper than hard hits in every fall
        row["wrong"] = row["in use"] and row["given up wrongly"] > 0.01 * row["survived"]
    return rows


# --- gears


def fall_down(task) -> list[int] | None:
    """Falls from a hard shove, and counts the hits until he starts to get up. None if he never fell."""
    setup, let_go, room, seed = task
    bob, rng = robot_for(setup), np.random.default_rng(seed)
    usual = bob.LET_GO, bob.ROOM
    try:
        for _ in range(20):
            bob.LET_GO, bob.ROOM = False, usual[1] if room else NO_ROOM
            bob.reset()
            bob.drive(*some_walk(rng))
            for _ in range(int(rng.uniform(50, 150))):
                bob.tick()
            push(bob, rng, 0.6, 1.6)
            bob.LET_GO, fell, gears = let_go, False, Gears(bob)
            for _ in range(110):
                bob.tick()
                fell |= bob.fallen or bob.doing == "falling"
                if bob.doing == "getting up":
                    break
            hits = gears.hits(HARD, VERY_HARD)
            if fell:
                return hits
        return None
    finally:
        bob.LET_GO, bob.ROOM = usual


def check_gears(setup: Setup, tries: float, pool) -> list[dict]:
    rows = []
    for title, let_go, room in (
        ("held stiff, no room", False, False), ("let go, no room", True, False),
        ("held stiff, with room", False, True), ("let go, with room", True, True),
    ):
        tasks = zip(repeat(setup), repeat(let_go), repeat(room), range(round(70 * tries)))
        hits = np.array([found for found in pool.map(fall_down, tasks, chunksize=2) if found])
        rows.append({
            "falling": title, "in use": let_go and room, "falls": len(hits),
            f"hits over {HARD:.0f} N m": float(hits[:, 0].mean()), f"over {VERY_HARD:.0f} N m": float(hits[:, 1].mean()),
        })
    worst = rows[0][f"over {VERY_HARD:.0f} N m"]
    rows[-1]["wrong"] = rows[-1][f"over {VERY_HARD:.0f} N m"] > 0.6 * worst
    return rows


# --- shoves


def keeps_walking(task) -> bool:
    """One of the shoves that judge.py gives a walk, but letting go counts as falling."""
    setup, let_go, room, way, speed, moment = task
    bob = robot_for(setup)
    usual = bob.LET_GO, bob.ROOM
    bob.LET_GO, bob.ROOM = let_go, usual[1] if room else NO_ROOM
    try:
        bob.reset()
        for i in range(60 + moment):
            if i == 30:
                bob.drive(0.15)
            bob.tick()
        bob.shove(speed * np.cos(way), speed * np.sin(way))
        for _ in range(150):
            bob.tick()
            if bob.doing != "walking":
                return False
        return True
    finally:
        bob.LET_GO, bob.ROOM = usual


def check_shoves(setup: Setup, tries: float, pool) -> list[dict]:
    ways = np.linspace(0, 2 * pi, max(round(24 * tries), 2), endpoint=False)
    shoves = list(product(ways, (0.3, 0.4, 0.5, 0.6), (0, 9, 18)))
    found = {}
    for title, let_go, room in (
        ("lets go, with room", True, True), ("never lets go", False, True), ("no room", True, False),
    ):
        tasks = [(setup, let_go, room, *shove) for shove in shoves]
        found[title] = np.array(list(pool.map(keeps_walking, tasks, chunksize=4)))
    now = found["lets go, with room"]
    rows = [
        {"rule": title, "in use": title == "lets go, with room", "shoves": len(shoves), "survived": int(up.sum()),
         "only survived like this": int((up & ~now).sum()), "only survived as in use": int((now & ~up).sum())}
        for title, up in found.items()
    ]
    for row in rows[1:]:  # a few either way are chance
        row["wrong"] = row["only survived like this"] - row["only survived as in use"] > 0.02 * len(shoves)
    return rows


# --- power


def loses_power(task) -> dict:
    """Walks, stands or turns, and these servos lose their power. wait: s until all others let go, or None."""
    setup, joints, wait, seed = task
    bob, rng = robot_for(setup), np.random.default_rng(seed)
    bob.reset()
    bob.drive(*rng.choice([[0.25, 0, 0], [0.4, 0, 0], [-0.2, 0, 0], [0, 0.12, 0], [0, 0, 0.8], [0, 0, 0]]))
    for _ in range(int(rng.uniform(60, 130))):
        bob.tick()
    dead, sense = [JOINTS.index(joint) for joint in joints], bob.sense
    last = [part.copy() for part in sense()]

    def feel():  # he only knows where they were
        turning, down, angles, speeds = sense()
        angles, speeds = angles.copy(), speeds.copy()
        angles[dead], speeds[dead] = last[2][dead], 0
        return [turning, down, angles, speeds]

    bob.sense = feel
    bob.live[dead] = 0
    bob.push()
    gears, lies = Gears(bob), None
    try:
        for tick in range(200):
            if wait is not None and tick * TICK >= wait:
                bob.limp = True
            bob.tick()
            if bob.fallen and lies is None:
                lies = tick * TICK
    finally:
        del bob.sense
        bob.live[:], bob.limp = 1, False
        hits = gears.hits(HARD, VERY_HARD)
        bob.push()
    return {"lies": lies, "hits": hits}


def check_power(setup: Setup, tries: float, pool) -> list[dict]:
    kinds = {joint.replace("left_", ""): [joint] for joint in LEGS[:5]}
    kinds |= {joint: [joint] for joint in NECK}
    kinds |= {f"{plug.removeprefix('left ')} plug": PLUGS[plug] for plug in ("left hip", "left knee", "neck")}
    many, rows = round(20 * tries), []
    for name, joints in kinds.items():
        walks_on = list(pool.map(loses_power, [(setup, joints, None, seed) for seed in range(many)]))
        lies = [one["lies"] for one in walks_on if one["lies"] is not None]
        stands = len(joints) == 1 and joints[0] in STANDS_WITHOUT
        rows.append({
            "without power": name.replace("_", " "), "all others": "walk on for 4 s", "tries": many, "falls": len(lies),
            "soonest, s": min(lies, default=None), "latest, s": max(lies, default=None),
            f"hits over {VERY_HARD:.0f} N m": float(np.mean([one["hits"][1] for one in walks_on])),
            # He may walk on without one of the neck's, and only stand without a hip's turn or lean. Without the others
            # he must have let go before he falls. robot/judge_servos.py tries all of that with the real rule.
            "wrong": bool(lies) and (joints[0] in NECK if stands else min(lies) < SILENT_FOR + 0.2),
        })
        if lies and not stands:
            for wait in (0.1, SILENT_FOR, 0.5):
                found = list(pool.map(loses_power, [(setup, joints, wait, seed) for seed in range(many)]))
                rows.append({
                    "without power": name.replace("_", " "), "all others": f"let go after {wait} s", "in use": wait == SILENT_FOR,
                    "tries": many, f"hits over {VERY_HARD:.0f} N m": float(np.mean([one["hits"][1] for one in found])),
                })
    return rows


# --- slowly


def gets_up(task) -> tuple[bool, float]:
    """Whether he walks again within 15 s after a fall, with goals no faster than this, and after how long."""
    setup, slowly, seed = task
    bob, rng = robot_for(setup), np.random.default_rng(seed)
    for _ in range(20):
        bob.reset()
        bob.drive(*some_walk(rng))
        for _ in range(int(rng.uniform(50, 150))):
            bob.tick()
        push(bob, rng, 0.8, 1.6)
        for _ in range(75):
            bob.tick()
            if bob.doing != "walking":
                break
        else:
            continue
        break
    bob.slowly = slowly
    for tick in range(750):
        if bob.doing == "walking":
            return True, tick * TICK
        bob.tick()
    return False, 15.0


def check_slowly(setup: Setup, tries: float, pool) -> list[dict]:
    rows, many = [], round(24 * tries)
    for slowly in (np.inf, 3.0, SLOWLY, 1.5, 1.0, 0.5):
        found = list(pool.map(gets_up, [(setup, slowly, seed) for seed in range(many)], chunksize=2))
        up = sum(up for up, _ in found)
        rows.append({
            "goals at most, rad/s": slowly if slowly < np.inf else "any", "in use": slowly == SLOWLY, "falls": many,
            "gets up": up, "s, middle": float(np.median([s for _, s in found])), "wrong": slowly == SLOWLY and up < many,
        })
    return rows


# --- gain


def shaken(task) -> float:
    """How much his joints shake, in rad/s, when he stands and every goal jumps about by 0.03 rad, 50 times a second."""
    setup, seed = task
    bob, rng, shake = robot_for(setup), np.random.default_rng(seed), []
    bob.reset()
    for tick in range(225):
        bob.data.ctrl[bob.ctrl] = bob.stand + (rng.normal(size=len(JOINTS)) * 0.03 if tick >= 25 else 0)
        for _ in range(round(TICK / SIM_DT)):
            bob.step()
            if tick >= 25:
                shake.append(np.square(bob.data.qvel[bob.qvel]).mean())
    return float(np.sqrt(np.mean(shake)))


def check_gain(setup: Setup, tries: float, pool) -> list[dict]:
    rows, used = [], settings().legs_p
    ways = np.arange(max(round(8 * tries), 2)) * 2 * pi / max(round(8 * tries), 2)
    shoves = list(product(ways, (0.4, 0.5, 0.6), range(0, 27, 6)))
    for p in (12, 16, 20, 24, 32):
        this = replace(setup, p=p)
        ahead, side = pool.map(walk, [(this, "forward 0.25"), (this, "left 0.15")])
        up = sum(stays for stays, _ in pool.map(survives, [(this, *shove) for shove in shoves], chunksize=4))
        rows.append({
            "p": p, "in use": p == used, "0.25 m/s ahead gives": ahead.get("forward"), "0.15 sideways gives": side.get("sideways"),
            f"hits over {HARD:.0f} N m a minute": ahead.get("hits"), "shoves": len(shoves), "survived": up,
            "joints shake, rad/s": float(np.mean(list(pool.map(shaken, [(this, seed) for seed in range(4)])))),
        })
    best = max(row["survived"] for row in rows)
    for row in rows:
        row["wrong"] = row["in use"] and (row["0.25 m/s ahead gives"] is None or row["survived"] < best - 0.07 * len(shoves))
    return rows


CHECKS = {
    "fall": check_fall, "gears": check_gears, "shoves": check_shoves, "power": check_power, "slowly": check_slowly,
    "gain": check_gain,
}


def show(rows: list[dict]):
    """As a table. > is what the robot does now, ! what doesn't hold any more."""
    names = [name for name in dict.fromkeys(name for row in rows for name in row) if name not in ("in use", "wrong")]

    def text(value) -> str:
        return "" if value is None else f"{value:.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)

    lines = [names, *([text(row.get(name)) for name in names] for row in rows)]
    wide = [max(len(line[i]) for line in lines) for i in range(len(names))]
    for row, line in zip([{}, *rows], lines, strict=True):
        mark = "!" if row.get("wrong") else ">" if row.get("in use") else " "
        print(mark, "  ".join(cell.rjust(w) if i else cell.ljust(w) for i, (cell, w) in enumerate(zip(line, wide))), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checks", nargs="*", metavar="CHECK", help=f"some of: {', '.join(CHECKS)}")
    parser.add_argument("--walk", default=str(WALK))
    parser.add_argument("--getup", default=str(GETUP))
    parser.add_argument("--sole", choices=list(SOLES), help="stand on springs like the drawn sole, not on MuJoCo's soft floor")
    parser.add_argument("--volts", type=float, default=Battery.volts, help="of the battery without load")
    parser.add_argument("--tries", type=float, default=1.0, help="times the usual number")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--save", help="file to write everything to, as JSON")
    args = parser.parse_args()
    if unknown := set(args.checks) - set(CHECKS):
        parser.error(f"no such check: {', '.join(unknown)}")
    setup = Setup(args.walk, args.getup, servo="measured", volts=args.volts, sole=args.sole)
    found = {}
    print(f"Walk {Path(args.walk).name}, get-up {Path(args.getup).name}, sole {args.sole or 'as MuJoCo has it'}, {args.volts} V", flush=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        for name in args.checks or CHECKS:
            print(f"\n{name}", flush=True)
            found[name] = CHECKS[name](setup, args.tries, pool)
            show(found[name])
            if args.save:
                Path(args.save).write_text(json.dumps({"setup": vars(args), "found": found}, indent=1), encoding="utf-8")
    wrong = [name for name, rows in found.items() if any(row.get("wrong") for row in rows)]
    print("\n" + (f"Look at: {', '.join(wrong)}" if wrong else "Every limit still holds."))


if __name__ == "__main__":
    main()
