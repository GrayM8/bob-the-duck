"""Builds the whole board from the text files and checks it with KiCad, in one go. Stops at the first step that fails.

    python build_all.py <kicad>                         # circuit, then the board with the thin wires in routed.ses, then all checks
    python build_all.py <kicad> --route <freerouting>   # finds the thin wires anew first: up to an hour. The path of freerouting-cli
    python build_all.py <kicad> --check                 # only checks the files as they are

<kicad> is the folder KiCad 10 is installed in. The reports land in _out/. It needs uv too. simulate.py, drops.py and handout.py come after this.
KiCad writes the board in another order with new ids every time, so git shows a big change even when nothing is different.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "_out"
NAME = "power-board-v3"


def program(folder: Path, name: str) -> str:
    return str(next(file for file in (folder / f"{name}.exe", folder / name) if file.exists()))


def run(title: str, *words, **more):
    print(f"{title} ...", flush=True)
    done = subprocess.run([str(word) for word in words], cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace", **more)
    if done.returncode:
        sys.exit(f"{(done.stdout + done.stderr)[-3000:]}\n{title}: failed")


def told(file: Path) -> bool:
    """Prints what KiCad found, by kind. True if there is an error in it."""
    found = json.loads(file.read_text(encoding="utf-8"))
    lists = [found.get(name, []) for name in ("violations", "unconnected_items", "schematic_parity")] + [sheet["violations"] for sheet in found.get("sheets", [])]
    every = [one for some in lists for one in some]
    for (how, kind), count in sorted(Counter((one["severity"], one["type"]) for one in every).items()):
        example = next(one for one in every if (one["severity"], one["type"]) == (how, kind))
        print(f"   {count} x {how}, {kind}: {example['description'][:110]}, such as at {'; '.join(item['description'][:60] for item in example['items'][:2])}")
    print(f"   {len(every)} in all. More in _out/{file.name}" if every else "   nothing found")
    return any(one["severity"] == "error" for one in every)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kicad", type=Path)
    parser.add_argument("--route", type=Path, metavar="FREEROUTING")
    parser.add_argument("--passes", type=int, default=30, help="of the router")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    cli, python, share = program(args.kicad / "bin", "kicad-cli"), program(args.kicad / "bin", "python"), args.kicad / "share" / "kicad"
    settings = OUT / "kicad" / "10.0"  # KiCad's own, so that yours stay as they are. Without the two lists it waits for an answer
    settings.mkdir(parents=True, exist_ok=True)
    for file in ("sym-lib-table", "fp-lib-table"):
        shutil.copy(share / "template" / file, settings)
    env = os.environ | {"KICAD_CONFIG_HOME": str(OUT / "kicad"), **{f"KICAD10_{what}_DIR": str(share / folder) for what, folder in (("FOOTPRINT", "footprints"), ("SYMBOL", "symbols"), ("3DMODEL", "3dmodels"))}}

    if not args.check:
        run("List of parts", sys.executable, "design.py", env=env)
        run("Footprints", sys.executable, "make_footprints.py", env=env)
        run("Circuit drawing", sys.executable, "make_schematic.py", share / "symbols", env=env)
        run("In KiCad's own format", cli, "sch", "upgrade", f"{NAME}.kicad_sch", env=env)
        if args.route:
            run("Board without thin wires", python, "build_board.py", env=env)
            (OUT / f"{NAME}.ses").unlink(missing_ok=True)
            run("Thin wires", args.route, "-de", OUT / f"{NAME}.dsn", "-do", OUT / f"{NAME}.ses", "-mp", args.passes, "-mt", 3, "--router.optimizer.enabled=false", env=env)
            shutil.copy(OUT / f"{NAME}.ses", HERE / "routed.ses")
        run("Board", python, "build_board.py", "routed.ses", env=env)

    run("KiCad's check of the circuit", cli, "sch", "erc", "--severity-all", "--format", "json", "-o", OUT / "erc.json", f"{NAME}.kicad_sch", env=env)
    wrong = told(OUT / "erc.json")
    run("KiCad's check of the board", cli, "pcb", "drc", "--severity-all", "--schematic-parity", "--format", "json", "-o", OUT / "drc.json", f"{NAME}.kicad_pcb", env=env)
    wrong |= told(OUT / "drc.json")
    run("The board's copper as numbers", python, "build_board.py", "--shapes", env=env)
    print("Narrow places in the wide copper ...", flush=True)
    hot = subprocess.run(["uv", "run", "narrow_copper.py"], cwd=HERE).returncode
    sys.exit("KiCad found errors." if wrong else hot)


if __name__ == "__main__":
    main()
