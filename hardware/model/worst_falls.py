# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""The hardest single walks, get-ups and falls for a part, as they happened and in the mirror image. strength.py and judge_frame.py use this
for every verdict.

    uv run judge_frame.py --same-loads --keep trunk_top_back     solves a part and keeps it
    uv run worst_falls.py trunk_top_back                          its hardest falls, with the full load of the worst moment, and all weak places
    uv run worst_falls.py turn_link --case getup

loads.json holds the hardest moments of all events, but only a selection, and each one just as it happened. A part may do up to a tenth
worse in a single fall that isn't in it, or when he falls the same way to the other side. So every event counts here, and both ways.

How: all moments of all events are tried, the largest loads first, but only at the places of the part that come near their limit in some
of them. That is quick. It stops when the rest are too small to matter. Then the hardest events are judged in full, everywhere in the
part. If one of them is weaker at a place that wasn't looked at, that place joins in and the search starts again.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import strength as S  # first: it limits how many threads the others use

import numpy as np

from loads import CASES, MAY_MISS, ONE_BY_ONE, events_on

HERE = Path(__file__).parent
FULL = 8  # so many of the hardest events are judged in full, or more if more of them may miss
SAFE = 1.2  # what is left out would be at least this many times too small


@dataclass
class Event:
    name: str  # "fall 49"
    way: str  # "as it was" or "mirrored"
    result: dict  # from Part.check(): margin_elsewhere, at_elsewhere, ...
    moment: dict  # the load of its worst moment


class Places:
    """The places of a part that come near their limit, and how much of its strength is used there."""

    def __init__(self, body: S.Part, left: float):
        self.body, self.left, self.at = body, left, np.zeros(0, int)
        body.elsewhere(np.zeros((1, len(body.P))))  # finds the rim, 1 mm from the screws
        self.away = body.away()
        self.counts = self.away.copy()
        self.counts[body.rim[0]] = True  # the points on both sides of the rim

    def add(self, used: np.ndarray) -> bool:
        """All places with at least half of the largest share, for one load or for several. False if they were there already."""
        used = np.where(self.counts, used, 0)
        before, self.at = len(self.at), np.union1d(self.at, np.flatnonzero((used >= used.max(1, keepdims=True) / 2).any(0) & self.counts))
        self.stress = self.body.S[self.at]
        near, far = self.body.rim[0].T
        inside = np.isin(near, self.at) & np.isin(far, self.at)
        self.near, self.far, self.t = np.searchsorted(self.at, near[inside]), np.searchsorted(self.at, far[inside]), self.body.rim[1][inside]
        return len(self.at) > before

    def share(self, forces: np.ndarray) -> np.ndarray:
        """The largest share of the strength that is used at these places, for each load."""
        used = np.maximum(*self.body.use(forces, self.left, self.at, self.stress))
        most = np.where(self.away[self.at], used, 0).max(1)
        if len(self.t):
            most = np.maximum(most, (used[:, self.near] * (1 - self.t) + used[:, self.far] * self.t).max(1))
        return most


def size(load: dict, middle: np.ndarray) -> float:
    """Roughly how large a load is: its forces, and its moments about the part's middle at a lever of 30 mm."""
    return sum(np.linalg.norm(w[:3]) + np.linalg.norm(w[3:] - np.cross(middle, w[:3])) / 30 for w in load.values())


def may_miss(case: str, events: int) -> int:
    """How many of so many events may be harder than the part holds `needs` times."""
    return int(MAY_MISS * events) if CASES[case].hardest else 0


def hardest(body: S.Part, loads: dict, case: str, left: float) -> tuple[list[Event], int, int]:
    """The hardest events of a case for a solved part, hardest first, how many are too hard for it, and how many there are."""
    events, needs, middle = events_on(loads, case), CASES[case].needs, body.P.mean(0)
    sizes = {key: np.array([size(load, middle) for load in found]) for key, found in events.items()}
    order = sorted(events, key=lambda key: -sizes[key].max())
    full = max(FULL, may_miss(case, len(events)) + 1)

    def push(loads: list[dict]) -> np.ndarray:
        forces, on = [], None
        for load in loads:
            held = body.hold(load, on)
            on = held["on"]
            forces.append(held["f"])
        return np.array(forces, np.float32)

    places = Places(body, left)
    first = [events[key][int(sizes[key].argmax())] for key in [*order[:24], *order[24 :: max(1, len(order) // 24)]]]
    for force in push(first):
        places.add(np.maximum(*body.use(force[None], left)))

    kept = {}  # event: which of its moments were tried, and the patches' forces in them
    results = {}  # event: judged in full
    while True:
        found, ratio = {}, 0.0  # the largest share in each event, and for a load of size 1
        for key in order:
            enough = min(sorted(found.values(), reverse=True)[full - 1] if len(found) >= full else 0, 1 / needs)
            if ratio * SAFE * sizes[key].max() < enough:
                break
            if key not in kept:
                tried = np.flatnonzero(ratio * SAFE * sizes[key] >= enough)
                kept[key] = tried, push([events[key][i] for i in tried])
            tried, forces = kept[key]
            shares = places.share(forces)
            found[key] = float(shares.max())
            ratio = max(ratio, float((shares / sizes[key][tried]).max()))
        new = False
        for key in sorted(found, key=lambda key: -found[key])[:full]:
            if key not in results:
                results[key] = body.check({case: dict(loads=events[key], left=left)})[case]
            if 1 / results[key]["margin_elsewhere"] > 1.01 * found[key]:
                new |= places.add(results[key]["used"][None])
        if not new:
            break
    best = sorted(results, key=lambda key: results[key]["margin_elsewhere"])
    found |= {key: 1 / results[key]["margin_elsewhere"] for key in results}  # the full answer is a little higher where the rim beside a screw decides
    return [Event(*key, results[key], events[key][results[key]["load"]]) for key in best], sum(share > 1 / needs for share in found.values()), len(events)


def weak_places(body: S.Part, events: list[Event], needs: float, apart: float = 8.0) -> list[tuple[float, list, Event]]:
    """Every place that holds less than `needs` in one of these events, weakest first: how much it holds, where, and the event. Whoever
    strengthens only the weakest one finds the next one in the next round, so look at all of them. apart: mm between two places."""
    used = np.array([event.result["used"] for event in events])
    body.elsewhere(used)  # finds the rim: where the millimeter beside screws and contacts ends, between two corners of the mesh
    (near, far), t = body.rim[0].T, body.rim[1]
    places = np.concatenate([body.P, body.P[near] * (1 - t)[:, None] + body.P[far] * t[:, None]])
    used = np.concatenate([used * body.away(), used[:, near] * (1 - t) + used[:, far] * t], axis=1)
    most, which, found = used.max(0), used.argmax(0), []
    while most.max() > 1 / needs:
        k = int(most.argmax())
        found.append((float(1 / most[k]), places[k].round(1).tolist(), events[which[k]]))
        most[np.linalg.norm(places - places[k], axis=1) < apart] = 0
    return found


def main():
    from frame_parts import ALL
    from judge_frame import PARTS
    from stress_pictures import open_solved

    parser = argparse.ArgumentParser(description="The hardest single events for a part, to both sides")
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("--case", choices=ONE_BY_ONE, default="fall")
    args = parser.parse_args()
    part, body = ALL[args.part], open_solved(HERE / "_out" / "solved" / f"{args.part}.pkl")
    often = S.as_judged(body, part, PARTS[args.part][0])
    found, short, of = hardest(body, part.loads, args.case, often if CASES[args.case].often else 1.0)
    case = CASES[args.case]
    allowed = f", {may_miss(args.case, of)} may be, and the hardest one needs {case.hardest}" if case.hardest else ""
    print(f"{args.part}, {args.case}: {short} of {of} are below {case.needs}{allowed}. Both ways counted")
    for event in found:
        print(f"{event.result['margin_elsewhere']:5.2f}  {event.name}, {event.way}, at {event.result['at_elsewhere']}")
        for name, w in event.moment.items():
            print(f"       {name}: {np.round(np.asarray(w) / [1, 1, 1, 1000, 1000, 1000], 1).tolist()}")
    print("\nEvery weak place in these events:")
    for holds, at, event in weak_places(body, found, CASES[args.case].needs):
        print(f"{holds:5.2f}  at {at}, {event.name}, {event.way}")


if __name__ == "__main__":
    main()
