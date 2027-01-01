# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""How much of its strength every spot of a frame part uses, as a small file for the viewer's Stress button.

    uv run judge_frame.py                                   judges the parts, and writes stress/PART.npz for each by the way
    uv run stress_map.py turn_link --solved some.pkl        for a part that is solved already. Two minutes

judge_frame.py runs this in place of strength.py, with the same words behind it. It lets strength.py do all of the work and
only listens in, so it takes a few seconds more and changes no verdict. (strength.py could do it by itself, but every verdict
counts as out of date when that file changes.)

A solved part has up to 1.3 GB, its map about 30 kB: the space around the part is cut into boxes of 1.5 mm, and each box keeps
the highest value in it, for each kind of moment. 1 means that it cracks there, by our careful numbers. As in every verdict, the first
millimeter around screws and contacts doesn't count.

export.py puts all maps into one file for the viewer, see for_viewer(). It also finds out which of them are out of date: the part
looks different now, or it has to carry something else.
"""

import argparse
import base64
import gzip
import hashlib
import json
import re
import subprocess
import sys
import time
from functools import cache
from pathlib import Path

import strength  # first: it limits how many threads the others use

import numpy as np

HERE = Path(__file__).parent
MAPS = HERE / "stress"
BOX = 1.5  # mm
FINE = 100  # steps between 0 and 1. In the file 1 is nothing, 101 cracks, and 0 is a box without a value

KINDS = {"walk": ("steps", "walk"), "getup": ("getup",), "fall": ("fall",), "stall": ("stall",)}  # as the viewer shows them: which cases of loads.py
# the parts of the 3D model that a solved part shows, if that isn't the one with its own name
SHOWS = {
    "trunk_top": ("trunk_top_front", "neck_plate"),  # the cage is in there too, but it is judged by itself
    "nod_link": ("neck_head_link", "nod_cheek"),
    "turn_link": ("head_neck_link", "head_yoke"),
    "bearing_mount": ("head_bearing_mount",),
}
ALSO = {"trunk_top": ("trunk_top_back",)}  # what else is in its shape
# What the viewer says beside all numbers, as long as they may be wrong. Empty it together with the maps that are right again
DOUBT = "**All 20 parts are being checked once more,** because right beside screws these numbers still depend on how finely the program calculates."
OFF, MANY = 0.6, 0.03  # another shape: more than this share of the points on its skin are farther off than this, in mm


# ---------------------------------------------------------------- making the map


class Listener:
    """Hears what strength.py finds: the highest share at every corner of the mesh, over everything it tries on the last part it solved."""

    def __init__(self):
        self.body, self.used, check = None, {}, strength.Part.check

        def listened(body, cases):
            found = check(body, cases)
            if body is not self.body:
                self.body, self.used = body, {}
            for case, result in found.items():
                self.used[case] = np.maximum(self.used.get(case, 0), result["used"])
            return found

        strength.Part.check = listened


def in_boxes(body, used: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The highest value in every box, kinds x boxes, and the number of the first box in x, y and z. used: corners of the mesh x kinds."""
    P, T = body.P, body.T
    body.elsewhere(np.zeros((1, len(P))))  # finds out where the first millimeter ends
    (near, far), t = body.rim[0].T, body.rim[1][:, None]
    places, values = [P[near] * (1 - t) + P[far] * t], [used[near] * (1 - t) + used[far] * t]
    longest = np.max([np.linalg.norm(P[T[:, i]] - P[T[:, j]], axis=1) for i in range(4) for j in range(i)], axis=0)
    steps = np.clip(np.ceil(longest / BOX / 0.75), 1, 8).astype(int)
    for n in np.unique(steps):  # evenly spread points in each tetrahedron, so close that no box is missed
        shares = np.array([(i, j, k, n - i - j - k) for i in range(n + 1) for j in range(n + 1 - i) for k in range(n + 1 - i - j)]) / n
        some = T[steps == n]
        for few in np.array_split(some, len(some) * len(shares) // 1_000_000 + 1):
            counts = np.einsum("pc,tc->tp", shares, body.gap[few]) >= 1
            places.append(np.einsum("pc,tcx->tpx", shares, P[few])[counts])
            values.append(np.einsum("pc,tck->tpk", shares, used[few])[counts])
    places, values = np.concatenate(places), np.concatenate(values)
    first = np.floor(P.min(0) / BOX).astype(int)
    size = np.floor(P.max(0) / BOX).astype(int) + 1 - first
    box = np.ravel_multi_index(tuple(np.clip(np.floor(places / BOX).astype(int) - first, 0, size - 1).T), size)
    found = np.full((values.shape[1], size.prod()), -1.0, np.float32)
    for kind, highest in enumerate(found):
        np.maximum.at(highest, box, values[:, kind])
    return found.reshape(-1, *size), first


def skin(body, count: int = 500) -> np.ndarray:
    """Points spread over the part's surface, to tell later whether it still has this shape."""
    a, b, c = np.moveaxis(body.P[body.tris], 1, 0)
    wide, luck = np.linalg.norm(np.cross(b - a, c - a), axis=1), np.random.default_rng(0)
    which, (s, t) = luck.choice(len(a), count, p=wide / wide.sum()), luck.random((2, count, 1))
    s, t = np.where(s + t > 1, 1 - s, s), np.where(s + t > 1, 1 - t, t)
    return a[which] + s * (b - a)[which] + t * (c - a)[which]


def short(text: str) -> str:
    """A mark that changes with the text, but not with the last digits of a number: Linux and Windows calculate sine and cosine differently there."""
    even = re.sub(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?", lambda found: str(round(float(found[0]), 6) + 0.0) if set(found[0]) & set(".e") else found[0], text)
    return hashlib.sha256(even.encode()).hexdigest()[:12]


@cache
def carries(part: str) -> str:
    """Changes with everything that a part has to carry, and with what holds it and what it's made of."""
    import fetch_falls
    from frame_parts import ALL
    from judge_frame import PARTS
    from loads import CASES, on_part

    one, plastic = ALL[part], PARTS[part][0]
    loads = [[case, name, *np.round(np.asarray(load), 1).tolist()] for case in CASES for moment in on_part(one.loads, case) for name, load in moment.items()]
    needs = [(case.needs, case.hardest) for case in CASES.values()]
    return short(repr((loads, needs, one.holds, one.how, one.temp, one.second, strength.MATERIALS[plastic], fetch_falls.FALLS)))


def told(verdict: dict) -> dict:
    """What the viewer says about a part: for each kind of moment how much it holds, how much it needs, and where. verdict: strength.short()."""
    from loads import CASES

    kinds = {}
    for kind, cases in KINDS.items():
        case = min(cases, key=lambda case: verdict[case]["margin"] / CASES[case].needs)
        found, one = verdict[case], CASES[case]
        kinds[kind] = {"holds": round(found["margin"], 3), "needs": one.needs, "at": json.loads(found["at"])}
        if one.hardest:
            kinds[kind] |= {"hardest": round(found["hardest"], 3), "hardest_needs": one.hardest}
    return {"kinds": kinds, "worst": next(kind for kind, cases in KINDS.items() if verdict["worst"] in cases)}


def commit() -> str:
    """The last commit of main that this copy of the repo has in it."""
    asked = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=HERE, capture_output=True, text=True)
    return asked.stdout.strip()[:7]


def falls() -> str:
    """Which recording of his falls we use, such as falls-2."""
    from fetch_falls import RELEASE

    return RELEASE.rsplit("/", 1)[-1]


def write(part: str, heard: Listener, verdict: dict, folder: Path = MAPS) -> Path | None:
    """Writes one part's map, but only if it was tried with every single fall. A selection misses the hardest ones: the front deck of
    inner frame v1.8 held 1.36 times the falls of the selection, and only 0.80 times the hardest of all."""
    from judge_frame import called

    if not verdict["singles"]:
        print("nothing for the viewer: that takes every single fall, not a selection. fetch_falls.py gets them")
        return None
    used = np.stack([np.max([heard.used[case] for case in cases], axis=0) for cases in KINDS.values()], axis=1)
    highest, first = in_boxes(heard.body, used)
    steps = np.where(highest < 0, 0, np.clip(np.round(highest * FINE) + 1, 1, 255)).astype(np.uint8)
    about = {"part": part, "version": called(part).rsplit("`, ", 1)[-1], "when": time.strftime("%Y-%m-%d"), "commit": commit(), "falls": falls(), "carries": carries(part), **told(verdict)}
    file = folder / f"{part}.npz"
    print("for the viewer:", file, flush=True)
    folder.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(file, steps=steps, first=first, skin=np.round(skin(heard.body) * 100).astype(np.int16), about=json.dumps(about))
    return file


# ---------------------------------------------------------------- for the viewer


def shown_by(part: str, ids) -> list[tuple[str, bool]]:
    """The parts of the 3D model that a map belongs to, and whether as its mirror image: the other leg."""
    from judge_frame import PARTS

    found = [(id, False) for id in SHOWS.get(part, (part,))]
    side, _, rest = part.partition("_")
    other = f"{ {'left': 'right', 'right': 'left'}.get(side) }_{rest}"
    return [one for one in found + [(other, True)] * (other in ids and other not in PARTS) if one[0] in ids]


def off(point, solid) -> float:
    """How far a point is from a part's skin, in mm. 0 inside."""
    import fcl

    return max(0, fcl.distance(fcl.CollisionObject(fcl.Sphere(0.01), fcl.Transform(point)), fcl.CollisionObject(solid.tree), fcl.DistanceRequest(), fcl.DistanceResult()))


def another_shape(points: np.ndarray, solids: list) -> bool:
    """Do these points on a part's skin lie off the shapes that it has now?"""
    return bool(np.mean([min(off(point, solid) for solid in solids) > OFF for point in points]) > MANY)


def with_edge(steps: np.ndarray) -> np.ndarray:
    """The same boxes, ready to look up a color anywhere on the part's skin. There are two more on all sides, and empty ones next to
    the part get the value of the nearest full one. Then each takes the highest value of its six neighbors, if that is higher:
    colors in between are mixed, and a small red spot would turn yellow otherwise."""
    from scipy.ndimage import distance_transform_edt, generate_binary_structure, maximum_filter

    steps = np.pad(steps, ((0, 0), (2, 2), (2, 2), (2, 2)))
    far, nearest = distance_transform_edt(steps[0] == 0, return_indices=True)
    filled = np.where(far < 2.9, steps[:, *nearest], 0).astype(np.uint8)
    return np.stack([maximum_filter(kind, footprint=generate_binary_structure(3, 1)) for kind in filled])


def for_viewer(robot, folder: Path = MAPS) -> dict:
    """All maps in one: {"box": 1.5, "maps": [...], "parts": {id: ...}, "data": boxes of all maps, packed}. In the data x runs fastest,
    then y, z, the kind and the map."""
    import check
    import shapes
    from judge_frame import PARTS

    items = {item.id: item for item in robot.items}
    maps, parts, data = [], {}, []
    for file in sorted(folder.glob("*.npz")):
        saved = np.load(file)
        about = json.loads(str(saved["about"]))
        part = about["part"]
        ids = shown_by(part, items)
        if not ids:
            continue
        own = [id for id, mirrored in ids if not mirrored]
        solids = [check.Solid(id, shapes.build(items[id].part).bodies, items[id]) for id in (*own, *ALSO.get(part, ()))]
        old = ["shape"] * another_shape(saved["skin"] / 100, solids)
        for found in about["kinds"].values():  # of parts that are solved together, the one with the weakest spot
            found["on"] = min(solids[: len(own)], key=lambda solid: off(found["at"], solid)).id
        if about["carries"] != carries(part):
            old.append("loads")
        else:  # the first maps don't say which falls. Theirs are today's then
            about.setdefault("falls", falls())
        steps = with_edge(saved["steps"])
        for id, mirrored in ids:
            parts[id] = {"map": len(maps), "mirrored": mirrored}
        maps.append({"first": (saved["first"] - 2).tolist(), "size": list(steps.shape[1:]), "old": old, **{k: v for k, v in about.items() if k not in ("part", "carries")}})
        data.append(steps.transpose(0, 3, 2, 1).tobytes())
    return {"box": BOX, "fine": FINE, "doubt": DOUBT, "maps": maps, "parts": parts, "without": [id for part in PARTS for id, _ in shown_by(part, items) if id not in parts], "data": base64.b64encode(gzip.compress(b"".join(data), 9, mtime=0)).decode()}


def main():
    if "--solved" not in sys.argv:  # in place of strength.py
        heard = Listener()
        try:
            strength.main()
        finally:
            answer = Path(sys.argv[sys.argv.index("--json") + 1])
            if heard.used and answer.exists():
                part = sys.argv[1]
                write(part, heard, json.loads(answer.read_text(encoding="utf-8"))[part])
        return
    parser = argparse.ArgumentParser(description="How much of its strength every spot of a solved part uses, as a file for the viewer")
    parser.add_argument("part")
    parser.add_argument("--solved", type=Path, required=True, help="the solved part")
    args = parser.parse_args()
    from judge_frame import PARTS
    from stress_pictures import open_solved

    heard = Listener()
    found = strength.judge(args.part, material=PARTS[args.part][0], picture=False, body=open_solved(args.solved))
    strength.report(args.part, found)
    write(args.part, heard, strength.short(found))


if __name__ == "__main__":
    main()
