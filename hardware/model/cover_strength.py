# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "ngsolve==6.2.2608", "pypardiso==0.4.7", "gmsh==5.0.0", "tetgen==0.8.4", "pytetwild==0.4.2", "mmgpy==0.18.0",
#     "trimesh==5.2.6", "numpy==2.6.0", "scipy==1.18.1", "pyvista==0.49.3", "pillow==13.0.0",
# ]
# ///
"""Do the mounts of the body's covers hold when he is lifted by them, and in his hardest fall?

    uv run cover_shapes.py FOLDER              writes the shapes into FOLDER
    uv run cover_strength.py FOLDER            all of them
    uv run cover_strength.py FOLDER trunk_mid  only some
    uv run cover_strength.py FOLDER --hits     how soft they are where the floor hits them, and where that push goes
    uv run cover_strength.py FOLDER --hits back_half --round -49.7 50 85    and how much the plastic has to spare within 11 mm of a place

Lifted: two hands carry three times his weight, one at the front half of the body and one at the back. Each cover also gets
all of one hand's share alone. Falling: every cover pulls on its mounts with its own weight times FALL, in each direction.
FALL is what the battery feels in the hardest of all falls. A margin of 1 is where the plastic cracks.
Hits: chest and front belly count as one piece, and so do tail, middle and rear belly, because they lean on each other then.
Where the floor hits, a cover may crack. What matters there is which part of the frame gets how much of the push.
"""

import sys

import numpy as np

import strength as S
from strength import Contact, Print, Screw, Spot, Thread

WEIGHT = 3.05 * 9.81  # N
LIFT = 3 * WEIGHT / 2  # N in one hand
FALL = 135  # times its weight
LAP = 0.3  # mm of air where two covers lie on each other

UP, DOWN, FRONT, BACK = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0)
LEAN = np.array((0, 124, -10)) / np.hypot(124, 10)
STEEP = np.array((0.9659, 0, -0.2588))
SIDE, LOW = np.array((24, 59.516, 84)), np.array((59.55, 35, 53))
R2 = 0.7071


def both(make):
    return [make(1), make(-1)]


def m(v, s):
    return np.array(v, float) * (1, s, 1)


def flat(at, out, r, air=0.0):
    return Contact(tuple(at), tuple(out), r, True, air)


def loose(screw, air):
    """A screw with so much air in its hole. The solver gives the same air to its head."""
    screw.air = air
    return screw


CHEST = {
    "frame": [*both(lambda s: Screw(tuple(m(SIDE - 1.3 * LEAN, s)), tuple(m(LEAN, s)), 1.7, 2.85)), *both(lambda s: Screw(tuple(m(LOW + 0.2 * STEEP, s)), tuple(m(STEEP, s)), 1.7, 2.85)),
              *both(lambda s: flat(m(SIDE - 3.4 * LEAN, s), m(LEAN, s), 3.8)), *both(lambda s: flat(m(LOW - 2.4 * STEEP, s), m(STEEP, s), 3.8))],
    "hand": [*both(lambda s: Spot(tuple(m((40, 53.5, 9), s)), (0, 0, -1), 9))],
}  # fmt: skip
FRONT_HALF = {  # chest and front belly, held together by the chest's two lower screws
    "frame": [*CHEST["frame"][:2], *CHEST["frame"][4:6], Screw((9, 0, -30), DOWN, 1.7, 2.85), flat((13.1, 0, -23), FRONT, (3, 3.7, 3.8), 0.3), *both(lambda s: flat((9, s * 4.1, -23), (0, s, 0), (3.5, 1, 3.8), 0.3))],
    "hand": [*both(lambda s: Spot(tuple(m((27.5, 48, -28), s)), DOWN, 9))],
}  # fmt: skip
REAR = {
    "frame": [loose(Screw((-45, 0, -30.4), DOWN, 1.9, 2.85), 0.4), *both(lambda s: flat((-43.3, s * 9, -20.2), BACK, (3, 3.8, 6.2), 0.1)), *both(lambda s: flat((-122, s * 45.4, 9.5), DOWN, (10, 3, 1), 0.3)), *both(lambda s: flat((-148.8, s * 19, 2.5), DOWN, (1.3, 18, 1), 0.4)),
              *both(lambda s: flat((-102, s * 47.7, 7.2), (0.062, -s * 0.9948, 0.08), (30, 9, 2.4), 0.4))],
    "hand": [Spot((-90, 0, -23.2), DOWN, 9)],
}  # fmt: skip
MIDDLE = {
    "frame": [*both(lambda s: flat((-49.7, s * 48.9, 76.6), (-R2, 0, -R2), (4.5, 1.2, 4.5), 0.3)), *both(lambda s: flat((-16.3, s * 48.9, 75.6), (R2, 0, -R2), (4.5, 1.2, 4.5))), *both(lambda s: flat((-49.7, s * 48.8, 85.9), UP, (4.5, 1.3, 1))), *both(lambda s: flat((-16.3, s * 48.8, 85.9), UP, (4.5, 1.3, 1))),
              *(flat((x, s * 49.95, 83.5), (0, s, 0), (4.4, 1, 2), 0.15) for x in (-49.7, -16.3) for s in (1, -1)),
              *both(lambda s: flat((-59.15, s * 41.3, 83.6), BACK, (1, 3.4, 2.1))), *both(lambda s: flat((-64, s * 54.8, 60), -m(LEAN, s), (3, 9, 20), LAP)), *both(lambda s: flat((18, s * 54.87, 60), -m(LEAN, s), (3, 9, 12), LAP))],
    "chest": both(lambda s: Thread(tuple(m(SIDE - 3.7 * LEAN, s)), tuple(m(LEAN, s)), 2.1, 5.7, 3.9)),
    "tail": both(lambda s: flat((-65.35, s * 30, 104.95), (R2, 0, R2), 5)),
}  # fmt: skip
# the tail's edge against the middle's: the screw pulls it there, which takes 0.4 of the 1.2 mm of air between its ribs and the cage
RIM = [*(flat((-62, s * y, z), BACK, (1, 1.3, 10)) for y, z in ((53.9, 30), (56, 55), (58, 80)) for s in (1, -1)), *both(lambda s: flat((-62, s * 25, 108.8), BACK, (1, 12, 1.4)))]
TAIL = {
    "frame": [Screw((-115.8, -21, 63), BACK, 2.5, 3.5, 2.5), *both(lambda s: flat((-110.7, s * 21.35, 71.7), BACK, (3, 3.6, 4.6), 0.8)), *both(lambda s: flat((-106.5, s * 25.7, 68.5), (0, s, 0), (3.2, 3, 6), 0.3)),
              *both(lambda s: flat((-65.3, s * 30, 104.5), (-R2, 0, -R2), 5)), *both(lambda s: flat((-64.3, s * 51, 41), -m(LEAN, s), 5)), flat((-64.3, 0, 106.9), (-0.2588, 0, 0.9659), (2, 30, 9), LAP),
              *both(lambda s: flat((-64.3, s * 55.05, 60), m(LEAN, s), (2.2, 9, 14), LAP)), *RIM, *both(lambda s: flat((-105, s * 48.27, 7.75), (-0.062, s * 0.9948, -0.08), (25, 9, 1.8), 0.4))],
    "hand": both(lambda s: Spot((-105, s * 51.5, 6), DOWN, 9)),
}  # fmt: skip


BACK_HALF = {  # tail, middle and rear belly in one piece. The tail's screw has play, so it only holds the tail back
    "frame": [*MIDDLE["frame"][:14], flat((-115.8, -21, 63), FRONT, 2.85), *TAIL["frame"][1:5], *REAR["frame"][:3],
              *both(lambda s: flat((-147.6, -7.5 + s * 7.5, 44), BACK, (1, 7, 6), 2.45))],
}  # fmt: skip   # the last two are the battery cradle's back plate, right behind the tail's wall


def force(f, at=(0, 0, 0)):
    return np.r_[f, np.cross(at, f)]


def cases(name, holds, grams, middle):
    own = FALL * grams / 1000 * 9.81
    out = {}
    rest = [o for o in holds if o != "frame"]
    none = {o: np.zeros(6) for o in rest}
    if "hand" in holds:
        spots = [np.array(h.at) for h in holds["hand"]]
        out["lifted by it"] = [{**none, "hand": sum(force((0, 0, LIFT / len(spots)), at) for at in spots)}]
        out["lifted by one side"] = [{**none, "hand": force((0, 0, LIFT), spots[0])}] if len(spots) > 1 else []
    if name == "trunk_mid":
        at = [np.array(h.at) for h in holds["chest"]]
        out["the chest lifts it"] = [{**none, "chest": sum(force((0, 0, LIFT / 2), p) for p in at)}]
        out["the tail lifts it"] = [{**none, "tail": sum(force((LIFT / 2, 0, LIFT / 2), h.at) for h in holds["tail"])}]
    for word, way in (("forward", BACK), ("backward", FRONT), ("to a side", (0, 1, 0)), ("down", UP), ("upside down", DOWN)):
        out[f"stopped falling {word}"] = [{**none, "frame": force(np.array(way) * own, middle)}]  # the frame stops it, and its own weight pushes back everywhere
    return {k: {"loads": v} for k, v in out.items() if v}


HITS = {  # where the floor hits him in his hardest falls, how hard in N, and which way: training/measure_loads.py, 31 December 2026
    "back_half": {"tail's face": ((-150, -28, 74), (1000, 58, -78)), "tail's corner": ((-144, -50, 75), (785, 618, -56))},
    "back_half_apart": {"belly's corner, under the soft strip": ((-145.7, 42, 0.65), (930, -360, 0)), "belly, sideways": ((-143, 45.6, 1), (100, -475, 0))},
    "front_half": {"chest": ((69, 32, 81), (-290, 0, 0)), "front belly": ((42, -50, -11), (-280, 0, 0))},
}


def hit(name, holds, up, shape, place=None):
    """How the cover gives there, in N/mm, which margin it has, and how much of the push arrives where."""
    for word, (at, push) in HITS[name].items():
        frame = {"frame": holds["frame"], "floor": [Spot(at, tuple(-np.array(push) / np.linalg.norm(push)), 6)]}
        body = S.Part(shape, frame, "ASA", Print(up=up), size=5, fine=1.0, name=f"{name}, {word}", finer=[] if place is None else [place])
        for share in (0.5, 1.0):
            load = share * force(push, at)
            h = body.hold({"floor": load})
            way = np.array(push) / np.linalg.norm(push)
            hit_here = np.unique(np.concatenate([body.tris[p.tris].ravel() for p in body.patches if p.owner == "floor"]))
            spots, rest = body.P[hit_here], h["move"][body.owners.index("frame")]
            went = body.moves[hit_here] @ h["f"].astype(np.float32) - rest[:3] - np.cross(np.broadcast_to(rest[3:], spots.shape), spots)  # against the frame
            soft = abs(went.mean(0) @ way)
            used = np.maximum(*body.use(h["f"]))
            most, spot = body.elsewhere(used)
            print(f"{name:15} {word:18} {share * np.linalg.norm(push):5.0f} N: gives {soft:.2f} mm, {share * np.linalg.norm(push) / soft:.0f} N/mm, margin {1 / most:.2f} at {spot.round(1).tolist()}, lost {max(h['lost'].values()):.2f}", flush=True)
            if place is not None:
                near = np.where(body.away() & (np.linalg.norm(body.P - place, axis=1) < 11), used.max(0), 0)
                print(f"      round {place.tolist()}: margin {1 / near.max():.2f} at {body.P[near.argmax()].round(1).tolist()}")
        print("      along and across the screws:", ", ".join(f"{along:.0f} and {across:.0f} N" for along, across in body.screws(h["f"][None]).values()))
        for i, f in enumerate(holds["frame"]):
            j = [k for k, p in enumerate(body.patches) if p.owner == "frame" and p.feature == i]
            if j:
                total = np.sum([h["f"][k] * body.patches[k].push for k in j], 0)
                print(f"      {type(f).__name__:8} at {np.round(f.at, 1).tolist()}: {total.round().tolist()} N on the cover")


PARTS = {  # holds, which way up it prints
    "front_half": (FRONT_HALF, (0, 0, 1)), "pan_rear": (REAR, (R2, 0, R2)), "trunk_mid": (MIDDLE, (0, 0, -1)), "trunk_tail": (TAIL, (0.2588, 0, -0.9659)), "back_half": (BACK_HALF, (0.2588, 0, -0.9659)),
    "back_half_apart": (BACK_HALF, (0.2588, 0, -0.9659)),
}  # fmt: skip


def main():
    folder, *names = sys.argv[1:]
    if names[:1] == ["--hits"]:
        names, place = (names[1:-4], np.array(names[-3:], float)) if "--round" in names else (names[1:], None)
        for name in names or HITS:
            holds, up = PARTS[name]
            hit(name, holds, up, f"{folder}/{name}.step", place)
        return
    for name in names or [name for name in PARTS if not name.startswith("back_half")]:
        holds, up = PARTS[name]
        body = S.Part(f"{folder}/{name}.step", holds, "ASA", Print(up=up), size=5, fine=1.0, name=name)
        found = {}
        for p in body.patches:
            found.setdefault((p.owner, p.feature), set()).add(p.kind)
        missing = [(o, i) for o, fs in holds.items() for i in range(len(fs)) if (o, i) not in found]
        if missing:
            print("   NOT FOUND", missing)
        grams = body.grams()
        out = body.check(cases(name, holds, grams, body.P.mean(0)))
        for case, r in out.items():
            print(f"{name:12} {case:30} margin {r['margin_elsewhere']:.2f} at {r['at_elsewhere']}, bends {r['bend']:.1f} mm, lost {r['lost']:.2f}, screws " + ", ".join(f"{k} {a:.0f}/{b:.0f} N" for k, (a, b) in r["screws"].items()), flush=True)


if __name__ == "__main__":
    main()
