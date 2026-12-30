"""Tries several guides for one wire side by side, when head_cables.py or board_cables.py alone finds no good way for it.

    uv run cable_tries.py head_cables lamp_switch "dict(soft=4)" "dict(by=(((94.9, 22, 179.4), (0, 1, 0)),), soft=3.8)"
    uv run cable_tries.py head_cables lamp_switch --take 2     writes the second try of the last round into the file
    uv run cable_tries.py head_cables --near                   which of the ways come closest to each other, and to the loops

Each try is a change to the wire's Way, as in one_body.py. All other wires stay where they are, and the wire goes round them.
The map of the room takes a few minutes. It is kept until --fresh, so ask for that after any change to a part or to another
wire. What you take belongs into WAYS as well, or the next search finds another way.
"""

import argparse
import contextlib
import importlib
import io
import json
import os
import pickle
import tempfile
from dataclasses import replace
from itertools import combinations
from multiprocessing import get_context
from pathlib import Path

import numpy as np

import one_body
from hip_cables import read, write

KEPT = Path(tempfile.gettempdir()) / "bob-cable-tries"


def map_without(cables, wire: str, fresh: bool) -> Path:
    """The room with every wire in it but this one."""
    file = KEPT / f"{cables.__name__}-{wire}.pkl"
    if fresh or not file.exists():
        room = cables.room()
        for name, one in read(cables.FILE).items():
            if name in cables.WAYS and name != wire:
                room.add(one_body.strands(one["points"][0], one.get("thin"), cables.WAYS[name].half), cables.WAYS[name].d / 2)
        room.field.__dict__.pop("slopes", None)
        KEPT.mkdir(exist_ok=True)
        file.write_bytes(pickle.dumps(room))
    return file


def one_try(job: tuple) -> str:
    cables, wire, number, change, file = job
    way = replace(importlib.import_module(cables).WAYS[wire], **change)
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            found = one_body.solve(wire, way, pickle.loads(file.read_bytes()))
    except (SystemExit, ValueError) as gone:
        return f"{number}: {gone}"
    (KEPT / f"{cables}-{wire}-{number}.json").write_text(json.dumps(found))
    return f"{number}: {said.getvalue().strip()}"


def points(one: dict, half: float) -> np.ndarray:
    """Points on a wire, at most 1 mm apart, and on all of a flat cable's width."""
    lines = one_body.strands(one["points"][0], one.get("thin"), half)
    return np.vstack([np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / 0.5) + 2)) for line in lines for a, b in zip(line, line[1:])])


def near(cables, closer: float = 0.25) -> list[tuple[float, str, str, np.ndarray]]:
    """Pairs of wires with less air than this between them, the closest first. Less than 0: they lean on each other."""
    from scipy.spatial import cKDTree

    spots = {name: points(one, cables.WAYS[name].half) for name, one in read(cables.FILE).items() if name in cables.WAYS}
    trees, found = {name: cKDTree(spot) for name, spot in spots.items()}, []
    for a, b in combinations(spots, 2):
        far, _ = trees[a].query(spots[b])
        air = float(far.min()) - (cables.WAYS[a].d + cables.WAYS[b].d) / 2
        if air < closer:
            found.append((air, a, b, spots[b][far.argmin()]))
    return sorted(found, key=lambda pair: pair[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cables", choices=("head_cables", "board_cables"))
    parser.add_argument("wire", nargs="?")
    parser.add_argument("tries", nargs="*", metavar="CHANGE")
    parser.add_argument("--take", type=int, metavar="NUMBER")
    parser.add_argument("--near", action="store_true")
    parser.add_argument("--fresh", action="store_true", help="make the map anew")
    parser.add_argument("--helpers", type=int, default=max(1, (os.cpu_count() or 2) // 4))
    args = parser.parse_args()
    cables = importlib.import_module(args.cables)
    if args.near:
        for air, a, b, at in near(cables):
            print(f"{a} and {b}: {air:.1f} mm at {at.round().astype(int).tolist()}")
    elif args.wire not in cables.WAYS:
        parser.error(f"which wire? {', '.join(cables.WAYS)}")
    elif args.take:
        found = json.loads((KEPT / f"{args.cables}-{args.wire}-{args.take}.json").read_text())
        write(read(cables.FILE) | {args.wire: found}, cables.FILE)
        print(f"{args.wire}: try {args.take} is in {cables.FILE.name}. Put its change into WAYS too.")
    else:
        changes = [eval(text, vars(cables)) for text in args.tries] or [{}]  # what stands in WAYS is code as well
        file = map_without(cables, args.wire, args.fresh)
        jobs = [(args.cables, args.wire, number, change, file) for number, change in enumerate(changes, 1)]
        with get_context("spawn").Pool(min(args.helpers, len(jobs))) as pool:
            for said in pool.imap_unordered(one_try, jobs):
                print(said, flush=True)


if __name__ == "__main__":
    main()
