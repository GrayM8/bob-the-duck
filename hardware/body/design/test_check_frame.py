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
import os, sys, tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from build123d import Cone, Cylinder, Plane, Polygon, Pos, Rot, Shell, export_step, extrude, mirror
import check_frame as c
from check_frame import BAD, block, rod


SUNK = 2.87   # from where the parts meet to the mouth of a countersunk screw's cone
def screw_holes(part, name, grip, hole={"M3": 3.4, "PA2": 2.5}, pocket={"M3": 6.5, "PA2": 4.8}, insert=(4.2, 7)):
    """Cut what the table of screws asks for: a hole with a way in for the driver on one side, an insert's hole on the other."""
    for s in c.SCREWS:
        at, way, kind = np.array(s.at, float), np.array(s.way, float), c.INTO[s.into][0]; g = grip if isinstance(grip, (int, float)) else grip.get(s.into, grip.get(kind))
        if s.through == name and s.sunk: part = part - rod(at + way, at - way * 3, 3.4) - Plane(origin=tuple(at - way * SUNK), z_dir=tuple(way)) * Pos(0, 0, .88) * Cone(3.46, 1.7, 1.76)
        elif s.through == name: part = part - rod(at + way, at - way * (g + .01), hole[kind]) - rod(at - way * g, at - way * 75, pocket[kind] + 1.1 * bool(s.washer))
        if s.hold == name: part = part - rod(at - way, at + way * insert[1], insert[0])
    return part


def trunk_bottom(bore=32.15, rim=-15.4, insert=(4.2, 7), notch=True, depth=0.0):
    side = Plane.XZ * Polygon((-36.5, -23.9), (0, -23.9), (0, 25), (15, 40), (15, 44.79), (-50.9, 44.79), (-50.9, 40.1), (-36.5, 25.7), align=None); part = extrude(side, 12.95, both=True)
    for y in (35, -35): part += Pos(-19, y, (rim - 23.9) / 2) * Cylinder(18.4, rim + 23.9) + block((-36.5, 0, -23.9), (-1, y, rim))
    for y in (35, -35):
        part -= rod((-19, y, -20.4 - depth), (-19, y, 0), bore) + rod((-19, y, -30), (-19, y, 0), 26)
        if notch: part -= Pos(-19, y, 0) * (Rot(0, 0, 165 if y > 0 else 195) * block((14, -11.5, -18.3), (30, 11.5, 0)))   # the hip bracket swings through here
    wide = Plane.YZ * Polygon((-12.9, 27), (12.9, 27), (22.5, 36.6), (22.5, 44.79), (-22.5, 44.79), (-22.5, 36.6), align=None)   # ears for the four screws
    long = Plane.XZ * Polygon((-35, 20), (0, 20), (18, 38), (18, 44.79), (-54, 44.79), (-54, 39), align=None)   # behind it is the battery cradle
    part += (extrude(wide, 80, both=True) & extrude(long, 40, both=True)) - block((-41, 13, 0), (5, 40, 50)) - block((-41, -40, 0), (5, -13, 50))
    part -= block((-47, -9, 40), (-39, 9, 50))   # the heads of the two screws from below hang in here
    return screw_holes(part, "trunk_bottom", 5.4)


def trunk_top_front(roof=81.09, floor=48.89, neck=(16.2, -16.0), grip={"servo front": 2.25, "servo back": 2.9, "M3": 4.1}, insert=(4.2, 7), slot=True, back=-54.3, horn=21.2, wall=19.64):
    part = block((-59.11, -22.4, 44.79), (-11.55, 22.4, 85)) + block((-59.11, -50, 44.79), (back, 50, 85)) + block((-12, -19.9, 44.79), (15.5, 19.9, 72.6))
    part -= block((-11.55, neck[1], 54.7), (30, neck[0], 90)) + block((-6.2, 0, 54.7), (8.2, 17.4, 90)) + block((-8.4, -18, 60), (10.4, 0, 90))
    for y in (35, -35):
        part += block((-59, y - 13 * np.sign(y), 44.79), (-12, 50 * np.sign(y), floor)) + block((-59, y - 13 * np.sign(y), roof), (-23.2, 50 * np.sign(y), 85))
        part -= rod((-19, y, 40), (-19, y, floor + 1), horn) + block((-19, y - horn / 2, 40), (0, y + horn / 2, floor + 1)) + block((-54.3, y - 7.2, 47.7), (0, y + 7.2, 60)) + block((-49, y - 9.4, 70), (0, y + 9.4, 83.1))
        part -= rod((-19, y, 40), (-19, y, 46.1), 23.4) + block((-19, y - 11.7, 40), (0, y + 11.7, 46.1))   # room for the cone of the hip below
        for d in (10.25, -10.25): part -= block((-27.3, y + d - 2.4, 40), (0, y + d + 2.4, 46.74))   # and for the front screws' heads
        if slot: part -= block((-36.1, y - 10.1, 70), (-30.2, y + 10.1, 90))
        s = np.sign(y); part -= block((-60, 44.6 * s, 81.5), (-54.7, 51 * s, 90)) + block((-60, 49.9 * s, 81), (0, 51 * s, 90))   # the middle cover sits in these corners and closes round the roof's edge
        part += block((-12, 13 * np.sign(y), 44.79), (18, 22 * np.sign(y), 54.6)); part -= rod((-49, 13 * np.sign(y), 40), (-49, 13 * np.sign(y), 50), 3.4)
    part -= block((-60, -wall, 48.89), (-38.5, wall, 72.6))   # the foot of trunk_top_back goes in here
    for y in (1, -1): part -= block((-60, 22.4 * y, 54), (-49, 60 * y, 75))   # the way to the four screws from the sides
    return screw_holes(part, "trunk_top_front", grip, insert=insert)


def trunk_top_back(post=79.5, hole=4.2, sensor=10.16, shelf=8.0, foot=19.55):
    part = block((-62.3, -17, 47.77), (-59.11, 17, 82)) + block((-109, -34, 55.79 - shelf), (-59.2, 34, 55.79))
    posts = [s.at for s in c.SCREWS if s.id in ("P1", "P2", "P3", "P4")]
    for x, y, z in posts: part += rod((x, y, 52), (x, y, post), 7.4)
    part += block((-62, -foot, 48.89), (-39.2, foot, 72.4))
    for x in (-76.94, -97.26):
        for y in (sensor, -sensor): part += rod((x, y, 44.79), (x, y, 50), 5.4)
    for s in c.SCREWS:
        if s.through == "trunk_top_back": at, way = np.array(s.at), np.array(s.way); g = 3.18 if s.id[0] == "J" else 8.02; part -= rod(at + way, at - way * (g + .01), 3.4); part -= rod(at - way * g, at - way * 75, 6.5)
    for x, y, z in posts: part -= rod((x, y, z + 1), (x, y, z - 8), hole)
    for x, y in ((-49, 13), (-49, -13), (-43, 5), (-43, -5)): part -= rod((x, y, 48), (x, y, 56.4), 4.2)
    for y in (19.55, -19.55):
        for z in (60, 68.5): part -= rod((-53.5, y * 1.1, z), (-53.5, y * .64, z), 4.2)
    for x in (-76.94, -97.26):
        for y in (sensor, -sensor): part -= rod((x, y, 44), (x, y, 50), 2.1)
    return part


def right_shin_inner_plate(face=-72.15, thick=5.4, pad=-75.25, grip={"M3": 4.9, "PA2": 2.5}, shift=0.0, hole={"M3": 3.4, "PA2": 2.5}, top=-67.5, pocket={"M3": 6.5, "PA2": 4.8}):
    part = block((-48, face, -138), (-22.1, face + thick, top)) + block((-49.5, pad, -133), (-20.7, face + thick, -122.4)) - block((-42.3, -85, -150), (-27.8, -74, -122)) - rod((-35.06, -85, -78.72), (-35.06, -69.6, -78.72), 7)
    return Pos(shift, 0, 0) * screw_holes(part, "right_shin_inner_plate", grip, hole, pocket)


def right_shin_plate(face=-109.35, thick=5.4, narrow=True, grip={"M3": 4.9, "PA2": 2.4}):
    part = block((-46.8, face, -138), (-22.1, face - thick, -90)) + block((-49.5, -107.35, -130), (-20.7, face - thick, -119.5)) - block((-44.5, -109.4, -150), (-25.6, -100, -127.5))
    part += rod((-35.06, face, -78.72), (-35.06, face - thick, -78.72), 22) + block((-41, face, -95), (-29, face - thick, -82)) if narrow else block((-48, face, -91), (-22.1, face - thick, -67.5))
    return screw_holes(part - rod((-35.06, -100, -78.72), (-35.06, -111.8, -78.72), 8), "right_shin_plate", grip)


def right_shin_spacer(long=37.2):
    return screw_holes(block((-48, -72.15 - long, -103.9), (-22, -72.15, -95.4)), "right_shin_spacer", 0, insert=(4.2, 7.2))


def leg(**given):
    """Both plates and the spacer of the right leg."""
    return {"right_shin_plate": right_shin_plate(), "right_shin_inner_plate": right_shin_inner_plate(), "right_shin_spacer": right_shin_spacer()} | given
def other_side(parts): return {n.replace("right_", "left_"): mirror(p, about=Plane.XZ) for n, p in parts.items()}


def bearing_mount(bore=27.15, shoulder=-43.8, opening=25):
    part = rod((-49.4, .1, 193.85), (-40.4, .1, 193.85), 37) + block((-50.3, -28.4, 202), (-40.4, 28.6, 214.6)) - rod((shoulder, .1, 193.85), (-30, .1, 193.85), bore) - rod((-60, .1, 193.85), (-30, .1, 193.85), opening)
    return screw_holes(part, "bearing_mount", 0, insert=(4.2, 7.2))


PLAIN = {f.__name__: f for f in (trunk_bottom, trunk_top_front, trunk_top_back, right_shin_plate, right_shin_inner_plate, right_shin_spacer, bearing_mount)}


def torn(part): return Shell(part.faces()[1:])   # one face missing
def teardrops(part):
    """A roof over each round hole, as a hole lying on its side needs."""
    for s in c.SCREWS:
        if s.through == "right_shin_inner_plate" and s.into != "servo front": x, y, z = s.at; part -= extrude(Plane((x, y - 1, z), x_dir=(1, 0, 0), z_dir=(0, 1, 0)) * Polygon((-1.2, 1.2), (1.2, 1.2), (0, 2.4), (0, 2.4), align=None), 3)
    return part


# name: the solids to check together, joints that moved, print direction, then what has to fail: (start of the check's name, some of its words). No list: everything must pass
F, B, K, I, R, M = trunk_top_front, trunk_bottom, trunk_top_back, right_shin_inner_plate, right_shin_plate, bearing_mount
TESTS = {
    "plain trunk, three parts": (lambda: dict(trunk_bottom=B(), trunk_top_front=F(), trunk_top_back=K()), {}, None),
    "plain right shin": (lambda: leg(), {}, None), "plain left shin": (lambda: other_side(leg()), {}, None), "plain head": (lambda: dict(bearing_mount=M()), {}, None),
    "inner shin with teardrop holes": (lambda: dict(right_shin_inner_plate=teardrops(I())), {}, None),
    "two top parts in one": (lambda: {"trunk_top_front+trunk_top_back": F() + K() + block((-60, -8, 60), (-50, 8, 80))}, {}, None, ("PRINT", "supports")),
    "holes 0.5 mm off": (lambda: dict(right_shin_inner_plate=I(shift=.5)), {}, None, ("KRi1", "off by up to"), ("SRi1", "off by"), ("ARic", "no solid ring")),
    "holes too small": (lambda: dict(right_shin_inner_plate=I(hole={"M3": 3.0, "PA2": 2.0})), {}, None, ("KRi1", "only 3.00"), ("ARic", "only 2.00")),
    "holes too wide": (lambda: dict(right_shin_inner_plate=I(hole={"M3": 4.4, "PA2": 2.5})), {}, None, ("KRi1", "4.40 mm wide")),
    "a hole forgotten": (lambda: dict(right_shin_inner_plate=I() + rod((-35.06, -72.15, -71.72), (-35.06, -66.75, -71.72), 6.5)), {}, None, ("KRi1", "")),
    "plate too thick under the heads": (lambda: dict(right_shin_inner_plate=I(thick=9, grip=7.3)), {}, None, ("KRi1", "reaches 0.20"), ("ARic", "reaches -1.30")),
    "plate too thin under the heads": (lambda: dict(right_shin_plate=R(grip={"M3": 3.9, "PA2": 2.4})), {}, None, ("KR1", "reaches 1.60")),
    "servo pad 0.5 mm off": (lambda: dict(right_shin_inner_plate=I(pad=-74.8)), {}, None, ("ARic", "short of")),
    "no room for the centre screw": (lambda: dict(right_shin_inner_plate=I() + rod((-35.06, -72.15, -78.72), (-35.06, -66.75, -78.72), 7)), {}, None, ("ROOM", "centre screw")),
    "a square top in the way of the knee's plugs": (lambda: dict(right_shin_plate=R(narrow=False)), {}, None, ("ROOM", "swinging past")),
    "spacer 0.5 mm too short": (lambda: leg(right_shin_spacer=right_shin_spacer(36.7)), {}, None, ("SR1 insert", "no flat face")),
    "plate reaches into the spacer": (lambda: dict(right_shin_inner_plate=I() + block((-40, -76, -103), (-30, -70, -96)), right_shin_spacer=right_shin_spacer()), {}, None, ("NEIGHBOUR", "right_shin_spacer")),
    "plate 5 mm too long": (lambda: dict(right_shin_inner_plate=I() + block((-46, -72.15, -146), (-24, -66.75, -137))), {}, None, ("MOVING", "foot_shell")),
    "a wall of 0.8 mm": (lambda: dict(right_shin_inner_plate=I() - block((-42, -71.35, -118), (-28, -60, -106))), {}, None, ("WALLS", "0.80")),
    "a loose lump": (lambda: dict(right_shin_inner_plate=I() + block((-40, -62, -118), (-30, -60, -110))), {}, None, ("SOLID", "2 pieces")),
    "a surface with a hole in it": (lambda: dict(right_shin_inner_plate=torn(I())), {}, None, ("SOLID", "NOT")),
    "printed the wrong way up": (lambda: dict(trunk_bottom=B()), {}, "-z", ("PRINT", "needs supports")),
    "bearing bore too tight": (lambda: dict(trunk_bottom=B(bore=31.7)), {}, None, ("bearing left", "only 31.70"), ("bearing right", "only 31.70")),
    "bearing bore too wide": (lambda: dict(bearing_mount=M(bore=27.6)), {}, None, ("bearing", "27.60 mm wide")),
    "bearing shoulder 0.5 mm low": (lambda: dict(trunk_bottom=B(depth=.5)), {}, None, ("bearing left", "shoulder is -0.5")),
    "shoulder touches the inner ring": (lambda: dict(bearing_mount=M(opening=22)), {}, None, ("bearing", "outer ring only")),
    "round bearing seat, no notch": (lambda: dict(trunk_bottom=B(notch=False)), {}, None, ("MOVING", "left_bracket_left_roll_to_pitch hits"), ("MOVING", "right_bracket_right_roll_to_pitch hits")),
    "no room for a countersunk head": (lambda: dict(trunk_top_front=F() - rod((-53.5, 20.8, 60), (-53.5, 30, 60), 7)), {}, None, ("J4.1", "ring under the screw head")),
    "the cage's feet too narrow for the screws from the sides": (lambda: dict(trunk_top_back=K(foot=19.0)), {}, None, ("J4.1 insert", "no flat face")),
    "insert hole too shallow, seen from both parts": (lambda: dict(trunk_bottom=B(), trunk_top_front=F(insert=(4.2, 4))), {}, None, ("J1.1 insert", "4.00 mm deep"), ("J2.1 insert", "4.00 mm deep"), ("J1.1", "reaches")),
    "insert hole too wide": (lambda: dict(trunk_top_front=F(insert=(4.8, 7))), {}, None, ("J1.1 insert", "4.80 mm wide")),
    "servo bay 0.6 mm too low": (lambda: dict(trunk_top_front=F(roof=80.4)), {}, None, ("SERVO left yaw", "doesn't fit")),
    "servo bay 0.6 mm too high": (lambda: dict(trunk_top_front=F(roof=81.6)), {}, None, ("YL-back-c", "short of")),
    "servo bay with no room beside the case": (lambda: dict(trunk_top_front=F(back=-54.12)), {}, None, ("SERVO left yaw", "less than 0.15")),
    "servo bays shut in front": (lambda: dict(trunk_top_front=F() + block((-8, 25, 44.79), (-5, 50, 85)) + block((-59, 48, 82), (-5, 50, 85))), {}, None, ("SERVO left yaw", "can't be put in")),
    "no way out for the plugs": (lambda: dict(trunk_top_front=F(slot=False)), {}, None, ("ROOM", "left yaw servo: its two plugs")),
    "a lip in the screwdriver's way": (lambda: dict(trunk_top_front=F() + block((9, 47, 44.79), (13, 50, 64)) + block((-13, 47, 44.79), (13, 50, 48))), {}, None, ("N-front-c", "driver runs into")),
    "power board stands too low": (lambda: dict(trunk_top_back=K(post=78)), {}, None, ("P1 insert", "no flat face")),
    "power board's insert holes too wide": (lambda: dict(trunk_top_back=K(hole=4.8)), {}, None, ("P1 insert", "4.80 mm wide")),
    "a screw hole cut open under its head": (lambda: dict(trunk_top_front=F() - block((-53, 25.3, 82), (-42, 44.7, 90))), {}, None, ("YL-back-c", "cut open"), ("YL-back-d", "cut open")),
    "sensor holes fit no board": (lambda: dict(trunk_top_back=K(sensor=9)), {}, None, ("SENSOR", "LSM6DSV16X")),
    "shelf 0.4 mm high": (lambda: dict(trunk_top_back=K(shelf=7.6)), {}, None, ("C1", "short of")),
    "joint moved in one part only": (lambda: dict(trunk_bottom=B()), {"J1": [[13, 17.5, 44.79], [13, -17.5, 44.79], [-49, 15.5, 44.79], [-49, -15.5, 44.79]]}, None, ("J1.3", "no solid ring")),
    "no hole for a brass insert": (lambda: dict(bearing_mount=M() + block((-48, 20.5, 207), (-42.6, 26.5, 214.6))), {}, None, ("NEIGHBOUR", "inside head_screw_insert_0")),
    "two new parts overlap": (lambda: dict(trunk_bottom=B() + block((-30, -5, 44), (-10, 5, 46)), trunk_top_front=F()), {}, None, ("NEIGHBOUR", "inside trunk_top_front")),
}
SUPPORTED = {"plain trunk, three parts"}   # may print with supports: these blocks are about fit. The real parts print without


def run(name):
    """One test: its name, whether it did what it should, and the lines that say so."""
    robot = run.robot = getattr(run, "robot", None) or c.Robot()
    if name == "a STEP file from the command line":
        with tempfile.TemporaryDirectory() as d: export_step(R(), f := str(Path(d) / "r.step")); good = c.main([f"right_shin_plate={f}@+y"]); return name, good == 0, []
    else:
        make, moved, up, *wants = TESTS[name]; parts = {n: c.Part(p) for n, p in make().items()}; wants = [("", *w) for w in wants]; args = {n: p for m, p in parts.items() for n in m.split("+")}, c.rearrange(c.SCREWS, moved), moved, c.ORDER, None if up is None else c.way_up(up), name in SUPPORTED
    lines = [(n, *line) for n, p in parts.items() for line in c.check(n, p, robot, *args)]; fails = [x for x in lines if x[1] == BAD]
    found = [next((x for x in fails if n in x[0] and x[2].startswith(what) and words in x[3]), None) for n, what, words in wants]
    return name, all(found) if wants else not fails, [f"{x[2]}: {x[3]}" for x in found if x] + [f"NOT FOUND: {w[1]} {w[2]!r}, only {[f[3] for f in fails if f[2].startswith(w[1])]}" for w, x in zip(wants, found) if not x] + ([f"should pass, but {x[0]} {x[2]}: {x[3]}" for x in fails] if not wants else [])


if __name__ == "__main__":
    names = [n for n in ["a STEP file from the command line", *TESTS] if all(w in n for w in sys.argv[1:])]; wrong = 0
    c.Robot()  # stops here and says why if design.py hasn't placed the robot yet; in the pool it would wait for ever
    with Pool(min(int(os.environ.get("JOBS", 7)), len(names))) as pool:   # JOBS=2 leaves room for other work
        for name, good, lines in pool.imap(run, names): wrong += not good; print(f"{'ok  ' if good else 'WRONG'} {name}", *[f"\n       {x[:230]}" for x in lines], sep="", flush=True)
    print(f"\n{len(names) - wrong} of {len(names)} tests did what they should"); sys.exit(1 if wrong else 0)
