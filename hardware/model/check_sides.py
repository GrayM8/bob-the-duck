# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Does a part that is the same on both sides hold the same on both sides? If not, its mesh is too coarse.

    uv run check_sides.py trunk_top

It takes a part that judge_frame.py --keep has judged and solved, and compares the hardest fall at its weakest place with the mirror image
at the place across. A minute or two. judge_frame.py does it by itself and warns. On December 31, 2026 a front deck held 1.12 on the left and
1.36 on the right in the same fall, 1 mm beside a small screw hole: the stress falls steeply there, and the mesh at the holes was 1.3 mm wide.
Since then strength.py makes the mesh finer until its numbers settle, and this is the second look from outside. Most parts aren't the same on
both sides, and there it says so.
"""

import argparse
import json
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from loads import CASES, events_on

HERE = Path(__file__).parent
JUDGED, SOLVED = HERE / "_out" / "judged", HERE / "_out" / "solved"
MIRROR = np.array([1, -1, 1])
ALIKE = 0.05  # how far the two sides may differ
AROUND = 2.5  # mm: this close together, it's the same place


def holds_at(body, used: np.ndarray, place) -> float:
    """How many times the load the part holds at one place. Like Part.elsewhere(), which looks everywhere."""
    body.elsewhere(used[None])  # finds the rim, 1 mm beside everything that touches the part
    (near, far), t = body.rim[0].T, body.rim[1]
    rim = body.P[near] * (1 - t)[:, None] + body.P[far] * t[:, None]
    close = lambda points: np.linalg.norm(points - place, axis=1) < AROUND
    most = max(used[body.away() & close(body.P)].max(initial=0), (used[near] * (1 - t) + used[far] * t)[close(rim)].max(initial=0))
    return 1 / max(float(most), 1e-3)


def same_on_both_sides(holds: dict, place) -> bool:
    """Is there a partner on the other side for everything that touches the part near this place?"""
    every = [(type(q), np.array(q.at, float), S.unit(q.out)) for features in holds.values() for q in features]
    partner = lambda kind, at, out: any(kind is k and np.linalg.norm(at * MIRROR - a) < 0.6 and out * MIRROR @ o > 0.97 for k, a, o in every)
    place = np.asarray(place, float)
    return all(partner(*one) for one in every if min(np.linalg.norm(one[1] - place), np.linalg.norm(one[1] - place * MIRROR)) < 12)


def sides(body, part, material: str, verdict: dict) -> dict | None:
    """The hardest fall at its weakest place, and its mirror image at the place across. None if the part isn't the same on both sides there."""
    left = S.as_judged(body, part, material)
    event, way = verdict["fall"]["event"].split(", ")
    other = "mirrored" if way == "as it was" else "as it was"
    events = events_on(part.loads, "fall")
    share = left if CASES["fall"].often else 1.0
    one, two = (body.check({"fall": dict(loads=events[event, w], left=share)})["fall"] for w in (way, other))
    at = np.array(one["at_elsewhere"])
    if not same_on_both_sides(part.holds, at):
        return None
    return {"event": event, "at": at.round(1).tolist(), way: round(one["margin_elsewhere"], 3), other: round(holds_at(body, two["used"], at * MIRROR), 3)}


def apart(a: float, b: float) -> float:
    return max(a, b) / min(a, b) - 1


def main():
    from frame_parts import ALL
    from judge_frame import PARTS
    from stress_pictures import open_solved

    parser = argparse.ArgumentParser(description="Does a part hold the same on both sides?")
    parser.add_argument("parts", nargs="+", metavar="part", help=", ".join(PARTS))
    for name in parser.parse_args().parts:
        file = JUDGED / f"{name}.json"
        verdict = json.loads(file.read_text(encoding="utf-8"))
        found = sides(open_solved(SOLVED / f"{name}.pkl"), ALL[name], PARTS[name][0], verdict)
        if found is None:
            print(f"{name}: not the same on both sides, so there's nothing to compare")
            continue
        a, b = found["as it was"], found["mirrored"]
        print(f"{name}: {found['event']} at {found['at']}: {a:.2f} as it was, {b:.2f} mirrored" + (f". THEY DIFFER BY {apart(a, b):.0%}, so the mesh is too coarse there" if apart(a, b) > ALIKE else ""))
        file.write_text(json.dumps(verdict | {"sides": found}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
