# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#     "build123d==0.15.0", "trimesh==5.2.6", "python-fcl==0.7.0.11", "manifold3d==4.0.0", "scipy==1.18.1", "numpy==2.6.0",
# ]
# ///
"""Tests check_frame.py: plain blocks that only do the job must pass, and every way of breaking them must be caught.

    uv run test_check_frame.py            everything, a few minutes
    uv run test_check_frame.py shin       only the tests with "shin" in their name

The blocks here are not designs. They are as crude as the rules allow, to show that the rules can be met at all.
"""
import sys, tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from build123d import Cylinder, Plane, Polygon, Pos, Rot, Shell, export_step, extrude
import check_frame as c
from check_frame import BAD, block, rod


def screw_holes(part, name, grip, hole={"M3": 3.4, "PA2": 2.5}, pocket={"M3": 6.5, "PA2": 4.8}, insert=(4.2, 7)):
    """Cut what the table of screws asks for: a hole with a way in for the driver on one side, an insert's hole on the other."""
    for s in c.SCREWS:
        at, way, kind = np.array(s.at, float), np.array(s.way, float), c.INTO[s.into][0]; g = grip if isinstance(grip, (int, float)) else grip.get(s.into, grip.get(kind))
        if s.through == name: part = part - rod(at + way, at - way * (g + .01), hole[kind]) - rod(at - way * g, at - way * 75, pocket[kind])
        if s.hold == name: part = part - rod(at - way, at + way * insert[1], insert[0])
    return part


def trunk_bottom(bore=32.15, rim=-15.4, insert=(4.2, 7), notch=True, depth=0.0):
    side = Plane.XZ * Polygon((-36.5, -23.9), (0, -23.9), (0, 25), (15, 40), (15, 44.79), (-50.9, 44.79), (-50.9, 40.1), (-36.5, 25.7), align=None); part = extrude(side, 12.95, both=True)
    for y in (35, -35): part += Pos(-19, y, (rim - 23.9) / 2) * Cylinder(18.4, rim + 23.9) + block((-36.5, 0, -23.9), (-1, y, rim))
    for y in (35, -35):
        part -= rod((-19, y, -20.4 - depth), (-19, y, 0), bore) + rod((-19, y, -30), (-19, y, 0), 26)
        if notch: part -= Pos(-19, y, 0) * (Rot(0, 0, 165 if y > 0 else 195) * block((14, -11.5, -18.3), (30, 11.5, 0)))   # the hip bracket swings through here
    return screw_holes(part, "trunk_bottom", 5.4)


def trunk_top_front(roof=81.09, floor=48.89, neck=(16.2, -16.0), grip={"servo front": 2.25, "servo back": 2.9}, insert=(4.2, 7), slot=True, back=-54.3, horn=21.2):
    part = block((-59.11, -22.4, 44.79), (-11.55, 22.4, 85)) + block((-59.11, -50, 44.79), (back, 50, 85)) + block((-12, -19.9, 44.79), (15.5, 19.9, 72.6))
    part -= block((-11.55, neck[1], 54.7), (30, neck[0], 90)) + block((-6.2, 0, 54.7), (8.2, 17.4, 90)) + block((-8.4, -18, 60), (10.4, 0, 90))
    for y in (35, -35):
        part += block((-59, y - 13 * np.sign(y), 44.79), (-12, 50 * np.sign(y), floor)) + block((-59, y - 13 * np.sign(y), roof), (-23.2, 50 * np.sign(y), 85))
        part -= rod((-19, y, 40), (-19, y, floor + 1), horn) + block((-19, y - horn / 2, 40), (0, y + horn / 2, floor + 1)) + block((-54.3, y - 7.2, 47.7), (0, y + 7.2, 60)) + block((-49, y - 9.4, 70), (0, y + 9.4, 83.1))
        part -= rod((-19, y, 40), (-19, y, 46.1), 23.4) + block((-19, y - 11.7, 40), (0, y + 11.7, 46.1))   # room for the cone of the hip below
        for d in (10.25, -10.25): part -= block((-27.3, y + d - 2.4, 40), (0, y + d + 2.4, 46.74))   # and for the front screws' heads
        if slot: part -= block((-36.1, y - 10.1, 70), (-30.2, y + 10.1, 90))
    return screw_holes(part, "trunk_top_front", grip, insert=insert)


def trunk_top_back(pilot=2.15, stand=3.0, sensor=10.16, shelf=8.0):
    part = block((-63.3, -14.5, 44.79), (-59.11, 14.5, 82)) + block((-109, -25.5, 55.79 - shelf), (-59.11, 25.5, 55.79))
    for x, y, z in c.BOARD: part += rod((x, y, 52), (x, y, 55.79 + stand), 6)
    for x in (-79.48, -94.72):
        for y in (sensor, -sensor): part += rod((x, y, 44.79), (x, y, 50), 5.4)
    for s in c.SCREWS:
        if s.through == "trunk_top_back": at, way = np.array(s.at), np.array(s.way); g = 4.1 if s.id[0] == "J" else 8.02; part -= rod(at + way, at - way * (g + .01), 3.4); part -= rod(at - way * g, at - way * 75, 6.5)
    for x, y, z in c.BOARD: part -= rod((x, y, z + 1), (x, y, z - 5.5), pilot)
    for x in (-79.48, -94.72):
        for y in (sensor, -sensor): part -= rod((x, y, 44), (x, y, 50), 2.1)
    return part


def left_shin_plate(face=109.05, thick=4.4, pad=105.95, grip={"M3": 3.5, "PA2": 2.5}, shift=0.0, hole={"M3": 3.4, "PA2": 2.5}, top=-67.5, pocket={"M3": 6.5, "PA2": 4.8}):
    part = block((-48, face, -138), (-22.1, face + thick, top)) + block((-49.5, pad, -133), (-20.7, face + thick, -122.4)) - block((-42.3, 100, -150), (-27.8, 107.2, -122)) - rod((-35.06, 100, -78.72), (-35.06, 111.6, -78.72), 7)
    return Pos(shift, 0, 0) * screw_holes(part, "left_shin_plate", grip, hole, pocket)


def right_shin_plate(face=-109.25, thick=4.4, channel=True, grip={"M3": 3.5, "PA2": 2.4}):
    part = block((-48, face, -138), (-22.1, face - thick, -67.5)) + block((-49.5, -107.35, -130), (-20.7, face - thick, -119.5)) - block((-44.5, -109.4, -150), (-25.6, -100, -127.5)) - rod((-35.06, -100, -78.72), (-35.06, -111.8, -78.72), 8)
    if channel: part -= block((-39.2, -111.7, -145), (-30.9, -100, -119.2))
    return screw_holes(part, "right_shin_plate", grip)


def bearing_mount(bore=32.15, shoulder=-46.8, opening=26):
    part = rod((-49.4, .1, 193.85), (-40.4, .1, 193.85), 37) + block((-50.3, -28.4, 202), (-40.4, 28.6, 214.62)) - rod((shoulder, .1, 193.85), (-30, .1, 193.85), bore) - rod((-60, .1, 193.85), (-30, .1, 193.85), opening)
    return screw_holes(part, "bearing_mount", 5.5)


PLAIN = {f.__name__: f for f in (trunk_bottom, trunk_top_front, trunk_top_back, left_shin_plate, right_shin_plate, bearing_mount)}


def torn(part): return Shell(part.faces()[1:])   # one face missing
def teardrops(part):
    """A roof over each round hole, as a hole lying on its side needs."""
    for s in c.SCREWS:
        if s.through == "left_shin_plate" and s.into != "servo front": x, y, z = s.at; part -= extrude(Plane((x, y - 1, z), x_dir=(1, 0, 0), z_dir=(0, 1, 0)) * Polygon((-1.2, 1.2), (1.2, 1.2), (0, 2.4), (0, 2.4), align=None), 3)
    return part


# name: the solids to check together, joints that moved, print direction, then what has to fail: (start of the check's name, some of its words). No list: everything must pass
F, B, K, L, R, M = trunk_top_front, trunk_bottom, trunk_top_back, left_shin_plate, right_shin_plate, bearing_mount
TESTS = {
    "plain trunk, three parts": (lambda: dict(trunk_bottom=B(), trunk_top_front=F(), trunk_top_back=K()), {}, None),
    "plain left shin": (lambda: dict(left_shin_plate=L()), {}, None), "plain right shin": (lambda: dict(right_shin_plate=R()), {}, None), "plain head": (lambda: dict(bearing_mount=M()), {}, None),
    "left shin with teardrop holes": (lambda: dict(left_shin_plate=teardrops(L())), {}, None),
    "sensor holes for the other board": (lambda: dict(trunk_top_back=K(sensor=10.795)), {}, None),
    "two top parts in one": (lambda: {"trunk_top_front+trunk_top_back": F() + K() + block((-60, -8, 60), (-50, 8, 80))}, {}, None, ("PRINT", "supports")),
    "holes 0.5 mm off": (lambda: dict(left_shin_plate=L(shift=.5)), {}, None, ("KL1", "off by up to"), ("SL1", "off by"), ("ALc", "no solid ring")),
    "holes too small": (lambda: dict(left_shin_plate=L(hole={"M3": 3.0, "PA2": 2.0})), {}, None, ("KL1", "only 3.00"), ("ALc", "only 2.00")),
    "holes too wide": (lambda: dict(left_shin_plate=L(hole={"M3": 4.4, "PA2": 2.5})), {}, None, ("KL1", "4.40 mm wide")),
    "a hole forgotten": (lambda: dict(left_shin_plate=L() + rod((-35.06, 109.05, -71.72), (-35.06, 113.45, -71.72), 6.5)), {}, None, ("KL1", "")),
    "plate too thick under the heads": (lambda: dict(left_shin_plate=L(thick=8, grip=6.5)), {}, None, ("KL1", "reaches 1.50"), ("ALc", "reaches -0.50")),
    "plate too thin under the heads": (lambda: dict(right_shin_plate=R(grip={"M3": 2.6, "PA2": 2.4})), {}, None, ("KR1", "reaches 3.40")),
    "servo pad 0.5 mm off": (lambda: dict(left_shin_plate=L(pad=106.4)), {}, None, ("ALc", "short of")),
    "no room for the centre screw": (lambda: dict(left_shin_plate=L() + rod((-35.06, 109.05, -78.72), (-35.06, 113.45, -78.72), 7)), {}, None, ("ROOM", "centre screw")),
    "no way for the ankle cable": (lambda: dict(right_shin_plate=R(channel=False)), {}, None, ("ROOM", "cable")),
    "plate reaches into the spacer": (lambda: dict(left_shin_plate=L() + block((-40, 106, -103), (-30, 110, -95))), {}, None, ("NEIGHBOUR", "leg_spacer")),
    "plate 5 mm too long": (lambda: dict(left_shin_plate=L() + block((-46, 109.05, -143), (-24, 113.45, -137))), {}, None, ("MOVING", "foot_shell")),
    "a wall of 0.8 mm": (lambda: dict(left_shin_plate=L() - block((-42, 109.85, -118), (-28, 120, -106))), {}, None, ("WALLS", "0.80")),
    "a loose lump": (lambda: dict(left_shin_plate=L() + block((-40, 118, -118), (-30, 120, -110))), {}, None, ("SOLID", "2 pieces")),
    "a surface with a hole in it": (lambda: dict(left_shin_plate=torn(L())), {}, None, ("SOLID", "NOT")),
    "printed the wrong way up": (lambda: dict(trunk_bottom=B()), {}, "-z", ("PRINT", "needs supports")),
    "bearing bore too tight": (lambda: dict(trunk_bottom=B(bore=31.7)), {}, None, ("bearing left", "only 31.70"), ("bearing right", "only 31.70")),
    "bearing bore too wide": (lambda: dict(bearing_mount=M(bore=32.6)), {}, None, ("bearing", "32.60 mm wide")),
    "bearing shoulder 0.5 mm low": (lambda: dict(trunk_bottom=B(depth=.5)), {}, None, ("bearing left", "shoulder is -0.5")),
    "shoulder touches the inner ring": (lambda: dict(bearing_mount=M(opening=22)), {}, None, ("bearing", "outer ring only")),
    "round bearing seat, no notch": (lambda: dict(trunk_bottom=B(notch=False)), {}, None, ("MOVING", "left_bracket_left_roll_to_pitch hits"), ("MOVING", "right_bracket_right_roll_to_pitch hits")),
    "insert hole too shallow, seen from both parts": (lambda: dict(trunk_bottom=B(), trunk_top_front=F(insert=(4.2, 4))), {}, None, ("J1.1 insert", "4.00 mm deep"), ("J2.1 insert", "4.00 mm deep"), ("J1.1", "reaches")),
    "insert hole too wide": (lambda: dict(trunk_top_front=F(insert=(4.8, 7))), {}, None, ("J1.1 insert", "4.80 mm wide")),
    "servo bay 0.6 mm too low": (lambda: dict(trunk_top_front=F(roof=80.4)), {}, None, ("SERVO left yaw", "doesn't fit")),
    "servo bay 0.6 mm too high": (lambda: dict(trunk_top_front=F(roof=81.6)), {}, None, ("YL-back-c", "short of")),
    "servo bay with no room beside the case": (lambda: dict(trunk_top_front=F(back=-54.12)), {}, None, ("SERVO left yaw", "less than 0.15")),
    "servo bays shut in front": (lambda: dict(trunk_top_front=F() + block((-8, 25, 44.79), (-5, 50, 85)) + block((-59, 48, 82), (-5, 50, 85))), {}, None, ("SERVO left yaw", "can't be put in")),
    "no way out for the plugs": (lambda: dict(trunk_top_front=F(slot=False)), {}, None, ("ROOM", "left yaw servo: its two plugs")),
    "a lip in the screwdriver's way": (lambda: dict(trunk_top_front=F() + block((9, 47, 44.79), (13, 50, 64)) + block((-13, 47, 44.79), (13, 50, 48))), {}, None, ("N-front-c", "driver runs into")),
    "board stands too low": (lambda: dict(trunk_top_back=K(stand=1.5)), {}, None, ("BOARD", "no flat face")),
    "board holes too wide": (lambda: dict(trunk_top_back=K(pilot=2.7)), {}, None, ("BOARD", "hole 2.70")),
    "sensor holes fit no board": (lambda: dict(trunk_top_back=K(sensor=9)), {}, None, ("SENSOR", "#2472")),
    "shelf 0.4 mm high": (lambda: dict(trunk_top_back=K(shelf=7.6)), {}, None, ("C1", "short of")),
    "joint moved in one part only": (lambda: dict(trunk_bottom=B()), {"J1": [[10, 8, 44.79], [10, -8, 44.79], [-46, 6, 44.79], [-46, -6, 44.79]]}, None, ("J1.3", "no solid ring")),
    "two new parts overlap": (lambda: dict(trunk_bottom=B() + block((-30, -5, 44), (-10, 5, 46)), trunk_top_front=F()), {}, None, ("NEIGHBOUR", "inside trunk_top_front")),
}
OLD = [("trunk_bottom", "MOVING", "roll_to_pitch hits"), ("trunk_bottom", "NEIGHBOUR", "trunk_top_front"), ("trunk_top_front", "YL-front-a", "can't get a screwdriver in"), ("trunk_top_front", "N-front-c", "reaches 2.47"), ("trunk_top_front", "J2.3", "driver runs into"),
       ("trunk_top_back", "WALLS", "under 1.6"), ("left_shin_plate", "MOVING", "foot_shell"), ("right_shin_plate", "WALLS", "under 1.6")]   # what has to be found in the parts we have now


def run(name):
    """One test: its name, whether it did what it should, and the lines that say so."""
    robot = run.robot = getattr(run, "robot", None) or c.Robot()
    if name == "the parts we have now":
        parts, wants = {n: c.old_part(n) for n in c.PARTS}, OLD; args = "old", [s for s in c.SCREWS if s.id[:2] not in ("J1", "J2")] + c.spec.OLD_J1 + c.spec.OLD_J2, {}, c.spec.OLD_ORDER, None
    elif name == "a STEP file from the command line":
        with tempfile.TemporaryDirectory() as d: export_step(R(), f := str(Path(d) / "r.step")); good = c.main([f"right_shin_plate={f}@+y"]); return name, good == 0, []
    else:
        make, moved, up, *wants = TESTS[name]; parts = {n: c.Part(p) for n, p in make().items()}; wants = [("", *w) for w in wants]; args = {n: p for m, p in parts.items() for n in m.split("+")}, c.rearrange(c.SCREWS, moved), moved, c.ORDER, None if up is None else c.way_up(up)
    lines = [(n, *line) for n, p in parts.items() for line in c.check(n, p, robot, *args)]; fails = [x for x in lines if x[1] == BAD]
    found = [next((x for x in fails if n in x[0] and x[2].startswith(what) and words in x[3]), None) for n, what, words in wants]
    return name, all(found) if wants else not fails, [f"{x[2]}: {x[3]}" for x in found if x] + [f"NOT FOUND: {w[1]} {w[2]!r}, only {[f[3] for f in fails if f[2].startswith(w[1])]}" for w, x in zip(wants, found) if not x] + ([f"should pass, but {x[0]} {x[2]}: {x[3]}" for x in fails] if not wants else [])


if __name__ == "__main__":
    names = [n for n in ["the parts we have now", "a STEP file from the command line", *TESTS] if all(a in n for a in sys.argv[1:])]; wrong = 0
    with Pool(min(7, len(names))) as pool:
        for name, good, lines in pool.imap(run, names): wrong += not good; print(f"{'ok  ' if good else 'WRONG'} {name}", *[f"\n       {x[:230]}" for x in lines], sep="", flush=True)
    print(f"\n{len(names) - wrong} of {len(names)} tests did what they should"); sys.exit(1 if wrong else 0)
