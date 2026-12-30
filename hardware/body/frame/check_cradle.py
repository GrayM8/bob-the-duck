# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["build123d==0.15.0", "numpy", "scipy", "python-fcl", "manifold3d"]
# ///
"""Checks the battery cradle and its bar, with the same tests as ../design/check_frame.py and a few of their own.

    uv run check_cradle.py          after `uv run ../design/design.py --no-pictures --no-check`, which places the rest of the robot
"""
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "design"), str(HERE.parents[1] / "model")]
import check_frame as cf
import numpy as np
import power_button
from battery_cradle import *
from trunk_top_back import CRADLE, POWER
from parts.power_board import POWER_BOARD

BATTERY = box(-128, -56, -29, 29, 10, 31)
WIRES = [((-128, y, 20.5), (BACK + 3, y, 20.5)) for y in (4, -4)]
OLD = {"battery_cradle", "battery_bar", "charging_jack", "button_switch", "button_key", "button_housing", "light_bar", *cf.PARTS}
MINE = "trunk_bottom", "trunk_top_front", "trunk_top_back"


def volume(a, b):
    shared = a & b
    return sum(s.volume for s in shared.solids()) if shared else 0


def fuse_all(shapes):
    first, *rest = shapes
    return first.fuse(*rest)


def bend(wire, steps=200):
    """The smallest radius along a curve."""
    p = np.array([tuple(wire @ (i / steps)) for i in range(steps + 1)])
    a, b, c = p[:-2], p[1:-1], p[2:]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    return float((np.linalg.norm(b - a, axis=1) * np.linalg.norm(c - b, axis=1) * np.linalg.norm(c - a, axis=1) / (4 * np.maximum(area, 1e-12))).min())


def lines(cradle, bar):
    normal = cf.WALL
    for name, up, least in (("button_housing", 1, normal), ("button_key", -1, rules.WALL_THIN), ("light_bar", 1, rules.WALL_THIN)):  # up: out of the tail's face, or into it
        shape = cf.load(HERE / "_out" / f"{name}.step").whole
        part = cf.Part(Plane(origin=power_button.FACE, x_dir=(0, -1, 0), z_dir=power_button.OUT).to_local_coords(shape))
        cf.WALL = least  # the key and the bead carry nothing
        yield from ((s, name + " " + w, t) for s, w, t in [*cf.check_solid(part), *cf.check_walls(part), *cf.check_print(part, np.array([0, 0, up]), False)])
    cf.WALL = normal
    yield from ((s, "cradle " + w, t) for s, w, t in [*cf.check_solid(cradle), *cf.check_walls(cradle), *cf.check_print(cradle, UP, False)])
    yield from ((s, "bar " + w, t) for s, w, t in [*cf.check_solid(bar), *cf.check_walls(bar), *cf.check_print(bar, UP_BAR, False)])
    c, b = cradle.whole, bar.whole
    for i, (x, y) in enumerate(CRADLE, 1):
        s = cf.spec.Screw(f"C{i}", (x, y, DECK), (0, 0, -1), "M3x16", None, "battery_cradle", 0)
        yield from cf.check_insert(cradle, s, {})
    yield from cf.check_insert(cradle, cf.spec.Screw("bar", (*EAR, PRONGS[0][0] - .05), (0, 0, -1), "M3x8", None, "battery_cradle", 0), {})

    # sliding out
    hit = max(volume(BATTERY.moved(Location((-d, 0, 0))), c) for d in range(0, 100, 10))
    yield cf.judge(hit < .01, "BATTERY", f"slides out backward past {hit:.1f} mm3 of the cradle")
    wires = [rod(1.7, *w) for w in WIRES]
    worst = max(sum(volume(b.moved(Location((0, d, 0))), q) for q in (BATTERY, c, *wires)) for d in range(0, 80, 4))
    yield cf.judge(worst < .01, "BAR", f"goes in from the left, past {worst:.1f} mm3 of cradle, battery and wires")
    room = min(w.distance_to(b) for w in wires)
    yield cf.judge(room >= 1.5, "WIRES", f"{room:.1f} mm between the bar and the battery's wires")
    away = min(BATTERY.distance_to(q) for q in (c, b))
    yield cf.judge(away >= FOAM - .05, "FOAM", f"{away:.2f} mm round the battery")

    # jack and power button
    jy, jz = JACK
    jack = rod(7.94, (BACK - 3, jy, jz), (BACK + JACK_PLATE, jy, jz)) + rod(11, (BACK + JACK_PLATE, jy, jz), (BACK + JACK_PLATE + 2.7, jy, jz)) + rod(8.4, (BACK + JACK_PLATE, jy, jz), (BACK + JACK_PLATE + 15.2, jy, jz))
    yield cf.judge(volume(jack, c) < .01, "JACK", f"plate {JACK_PLATE} thick, hole {JACK_HOLE}")
    button = [power_button.housing(), power_button.switch()]
    seat = power_button.BOARD - power_button.BOARD_SIZE[2]
    solder = power_button.block(seat - 5, seat, power_button.cut_corners(9, 12, 1.5), power_button.BOARD_UP)
    for what, q in (("housing", button[0]), ("little board", button[1]), ("solder and wires", solder)):
        yield cf.judge(volume(q, c) < .05, "POWER BUTTON", f"room for the {what}: {volume(q, c):.2f} mm3 in the way")
    for i, right in enumerate((power_button.EARS, -power_button.EARS), 1):
        place = power_button.at(seat, power_button.SCREW_UP, right).origin
        yield from cf.check_insert(cradle, cf.spec.Screw(f"button {i}", tuple(place), tuple(power_button.OUT * -1), "M3x10", None, "battery_cradle", 0), {})

    # the later power board on trunk_top_back, its plugs, and the way of the battery's wires from its notch down to the plug
    cage = cf.load(HERE / "_out" / "trunk_top_back.step").whole
    at = Location((-85.5, 0, 81.1))
    board = [b.solid.moved(at) for b in POWER_BOARD.bodies()]
    yield cf.judge(sum(volume(q, p) for q in board for p in (cage, c)) < .1, "POWER BOARD", "fits on its four posts")
    under = box(-105, -66, -18.4, 18.4, 77.2, 79.4) - fuse_all(rod(7.5, (x, y, 77), (x, y, 80)) for x, y in POWER) + both(box(-81.2, -74.3, 19.9, 22.1, 77.4, 79.4) + box(-91.9, -85, 19.9, 22.1, 77.4, 79.4))
    yield cf.judge(volume(under, cage) < .1, "POWER BOARD", f"{volume(under, cage):.1f} mm3 in the way of its solder joints and small parts underneath")
    for room in POWER_BOARD.rooms():
        full = volume(room.solid.moved(at), cage) + volume(room.solid.moved(at), c) + sum(volume(room.solid.moved(at), q) for q in button)
        yield cf.judge(full < .1, "POWER BOARD", f"{room.name}: {full:.1f} mm3 in the way")
    for name, y, side in (("plus", 1.2, 12), ("minus", -4.8, 15)):
        lead = Bezier((-102, y, 79), (-102, y, 38), (-140.5, side, 69), (-140.5, side, 28))
        tight = bend(lead)
        full = sum(volume(sweep(Plane(origin=lead @ 0, z_dir=lead % 0) * Circle(1.5), path=lead), q) for q in (cage, c, b, *button))
        yield cf.judge(full < .1 and tight > 7, "BATTERY LEAD", f"{name}: {lead.length:.0f} mm long, tightest bend {tight:.0f} mm, {full:.1f} mm3 in the way")

    # everything round it
    robot = cf.Robot()
    others = {n: p[1:3] for n, p in robot.pieces.items() if p[0] == "trunk" and n not in OLD and not any(cf.fnmatch(n, k) for k in cf.SKIP)}
    others |= {n: cf.load(HERE / "_out" / f"{n}.step").mesh for n in MINE}
    for name, part in (("cradle", cradle), ("bar", bar)):
        me, clean = cf.solid_mesh(*part.mesh), True
        for n, mesh in others.items():
            shared = me ^ cf.solid_mesh(*mesh)
            if shared.volume() > .5:
                clean = False; q = shared.bounding_box()
                yield cf.BAD, name + " NEIGHBOUR", f"{shared.volume():.1f} mm3 inside {n}, round {cf.spot((np.array(q[:3]) + q[3:]) / 2)}"
        if clean: yield cf.OK, name + " NEIGHBOUR", "clear of everything fixed to the body"
    yield from ((s, "cradle " + w, t) for s, w, t in cf.check_moving("trunk_top_back", cradle, robot, {}))


if __name__ == "__main__":
    fails = 0
    for state, what, words in lines(cf.load(HERE / "_out" / "battery_cradle.step"), cf.load(HERE / "_out" / "battery_bar.step")):
        fails += state == cf.BAD
        print(f"  {state:5}{what:20} {words}", flush=True)
    print(f"\nFAILED: {fails} things to fix" if fails else "\nAll good")
    sys.exit(bool(fails))
