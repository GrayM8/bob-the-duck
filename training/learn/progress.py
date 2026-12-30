"""How is a training doing? Reads what it printed: how far it is, how long it still takes, and how it developed. Needs only Python.

    uv run walk.py 2>&1 | tee walk.log      # keeps what it prints
    python progress.py walk.log
    python progress.py walk.log older.log --show Heat/ankle Episode_Reward/lift_feet
    python progress.py walk.log --names     # everything there is to --show

Watch the speed he follows, not only the reward: standing still costs nothing, so a walk that gives up can look fine.
"""

import argparse
import re
from pathlib import Path

SHOWN = [
    "Mean reward",
    "Mean episode length",
    "Mean action std",
    "Episode_Reward/follow_speed",
    "Episode_Reward/step_in_time",
    "Episode_Termination/tipped_over",
    "Heat/ankle",
    "Heat/knee",
    "Curriculum/shoves",
]
AROUND = 5  # rounds before and after that are averaged, because one round jumps about


def rounds(text: str) -> list[dict]:
    """One dict for each round, with its number, its times and every value it printed."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text).replace("\r", "\n")
    _, *blocks = re.split(r"Learning iteration (?=\d+/\d+)", text)
    found = []
    for block in blocks:
        number, last = re.match(r"(\d+)/(\d+)", block).groups()
        values = dict(re.findall(r"^\s*([\w./ -]+?): +(\S+)", block, re.MULTILINE))
        found.append({"number": int(number), "last": int(last)} | values)
    return found


def average(rows: list[dict], at: int, name: str) -> str:
    near = [float(row[name]) for row in rows[max(0, at - AROUND) : at + AROUND + 1] if name in row]
    return f"{sum(near) / len(near):.3g}" if near else "-"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs", nargs="+")
    parser.add_argument("--show", nargs="+", default=SHOWN, metavar="NAME")
    parser.add_argument("--rows", type=int, default=10, help="how many moments of the training to show")
    parser.add_argument("--names", action="store_true")
    args = parser.parse_args()
    for log in args.logs:
        text = Path(log).read_text(encoding="utf-8", errors="replace")
        rows = rounds(text)
        if not rows:
            print(f"{log}: no round is finished yet")
            continue
        now = rows[-1]
        if args.names:
            print("\n".join(sorted(name for name in now if name not in ("number", "last"))))
            continue
        print(f"{log}: round {now['number']} of {now['last']}, {now.get('Iteration time', '?')} each. {now.get('Time elapsed', '?')} so far, {now.get('ETA', '?')} to go")
        for line, count in sorted({(line.strip(), text.count(line)) for line in text.splitlines() if re.search(r"Traceback|\bError\b|\bnan\b", line)})[:5]:
            print(f"   look at this, {count} times: {line[:150]}")
        names = [name for name in args.show if any(name in row for row in rows)]
        short = [name.split("/")[-1].removeprefix("Mean ").replace("_", " ") for name in names]
        print("   round " + "".join(f"{name:>{max(9, len(name) + 2)}}" for name in short))
        for at in sorted({round(i * (len(rows) - 1) / max(1, args.rows - 1)) for i in range(args.rows)}):
            print(f"   {rows[at]['number']:5} " + "".join(f"{average(rows, at, name):>{max(9, len(head) + 2)}}" for name, head in zip(names, short)))


if __name__ == "__main__":
    main()
