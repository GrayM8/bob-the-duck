"""What holds every frame part, and which of the robot's loads go through each connection. In mm, robot coordinates.

NEW   the parts we are drawing ourselves, with the screws of hardware/body/design/FRAME.md. Draw a part, then
      `uv run strength.py trunk_bottom --shape mine.step`. If you move a screw, move it here too.
TODAY the six parts from community mods that they replace
STOCK the Open Duck Mini v2 parts that carry a servo. The right leg's are mirror images
"""
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from loads import PLACES, REST, On
from strength import Contact, Glue, Print, Screw, Seat, Spot, Thread
sys.path.append(str(Path(__file__).parents[1] / "body" / "design"))
from frame_spec import FOOT_FORWARD

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
def neg(v): return tuple(-a for a in v)


@dataclass
class FramePart:
    piece: str  # its name in design.pkl
    holds: dict  # connection -> what touches the part there
    loads: dict  # connection -> On, a list of On, or REST for whatever is left over
    how: Print = field(default_factory=Print)
    temp: float = 60  # degrees C it can reach: 60 next to a servo, 40 for the rest
    note: str = ""
    mesh: tuple = (2.5, .7)  # mm, in general and at holes. Coarser for big parts, or it takes an hour
    drill: list = field(default_factory=list)  # holes design.py adds to the exact solid: (x, y, z0, z1, r)
    second: tuple = ()  # for two parts screwed together in one shape: the plastic of the other, and the boxes it fills, each as its two far corners. It is judged as a part of its own


def horn(c, out, head=3.25, hole=1.6, turned=0):
    """Four M3 screws on a 14 mm circle into a servo's metal horn. c: middle of the horn's face. turned: by how many degrees."""
    i, j = [k for k in range(3) if abs(out[k]) < .5]; r = []; d, e = 7 * math.cos(math.radians(turned)), 7 * math.sin(math.radians(turned))
    for a, b in (d, -e), (-e, -d), (-d, e), (e, d):
        p = list(c); p[i] += a; p[j] += b; r.append(Screw(tuple(p), out, hole, head))
    return r
def free_horn(c, out, seat, hole=4.5, head=2.85):
    """The horn on the servo's other side. It turns freely, so it carries everything but the torque: its face pushes, its four screws
    pull, and its middle, which reaches into the part's middle hole, stands for the screws' push sideways. hole=None: the part has no
    such hole. Then the screws push in their own, straight toward the middle or away from it, for the horn gives way when they push round it."""
    i, j = [k for k in range(3) if abs(out[k]) < .5]; r = [Contact(tuple(c), out, 9.9)] + ([Seat(tuple(c), out, hole, 3)] if hole else [])
    for k in (i, j):
        for s in (-7, 7):
            p = [a + seat * o for a, o in zip(c, out)]; p[k] += s
            r.append(Contact(tuple(p), tuple(-o for o in out), head))
            if not hole: q = list(c); q[k] += s; r.append(Seat(tuple(q), out, 1.7, seat - .6, tuple(float(n == k) for n in range(3))))
    return r
def case(points, out): return [Screw(p, out, 1.25, 2.0, 4.0, 6e4) for p in points]   # M2 self-tapping screws into the servo's case


def sheet(side, knee_y, face, heads_out, servo_y, servo_z, z, joint, end, extra=()):
    """The four kinds of leg plate: a horn at the top, the spacer in the middle, the next servo's case at the bottom."""
    out = Y if heads_out > 0 else neg(Y)
    return dict(holds={joint: horn((-35.1, knee_y, z), out), "leg": [*(Screw((x, face, z - 20.3), out, 1.6, 3.25) for x in (-27.1, -43.1)), *(Screw((x, servo_y, servo_z), out, 1.25, 2.5, 4.0, 6e4) for x in (-24.8, -45.3)), *extra]},
                loads={joint: On(joint, "child", end), "leg": REST})

BEARINGS = [On("left_hip_yaw", "parent", "second"), On("right_hip_yaw", "parent", "second")]
HIPS = {f"{s}_hip_yaw": On(f"{s}_hip_yaw", "parent", "drive") for s in ("left", "right")}

TODAY = {
    "bearing_mount": FramePart("bearing_mount",
        {"head_roll": [Seat((-47.9, .1, 193.9), X, 16.1, 7.1)], "head": [Screw((-45.3, y, 214.6), neg(Z), 1.7, 3.0) for y in (-23.4, 23.6)]},
        {"head_roll": On("head_roll", "child", "second"), "head": REST}, Print(up=X)),
    "trunk_bottom": FramePart("trunk_bottom",
        {**{f"{s}_hip_yaw": [Seat((-19, y, -14.9), neg(Z), 16.1, 5.5)] for s, y in (("left", 35), ("right", -35))},
         "trunk_top_front": [*(Thread((5.3, y, 44.8), neg(Z), 2.0, 5.8) for y in (-7, 7)), Contact((-11, 0, 44.79), neg(Z), (27, 12.7, 1)), Contact((-30.75, 0, 47.3), (.839, 0, .545), (30, 10, 2.3)),
                             Contact((-24, 10, 47.3), neg(Y), (8, 1, 2.4)), Contact((-24, -10, 47.3), Y, (8, 1, 2.4))]},
        {**{f"{s}_hip_yaw": On(f"{s}_hip_yaw", "parent", "second") for s in ("left", "right")}, "trunk_top_front": REST}, Print(up=Z),
        note="held by two screws in front and a hook behind", mesh=(3.5, 1)),
    "trunk_top_front": FramePart("trunk_top_front",
        {**{f"{s}_hip_yaw": [*case([(x, k * y, 48.8) for x in (-27.3, -48) for y in (24.8, 45.2)], neg(Z)), *case([(x, k * y, 81) for x in (-27.3, -51.8) for y in (24.8, 45.2)], Z),
                             Contact((-54.11, k * 35, 65), neg(X), (1, 12.4, 14)), Contact((-31, k * 22.63, 65), (0, -k, 0), (22, 1, 14))] for s, k in (("left", 1), ("right", -1))},
         "neck_pitch": [*(Screw((x, 16.1, 61), Y, 1.25, 2.4, 4.0, 6e4) for x in (-9.2, 11.2)), *(Screw((x, -16.1, 57.3), neg(Y), 1.25, 2.4, 4.0, 6e4) for x in (-9.2, 11.2)),
                        Contact((1, 0, 54.89), neg(Z), (12.4, 14.3, 1)), Contact((-11.39, 0, 65), neg(X), (1, 14.3, 10.5))],
         "trunk_bottom": [*(Screw((5.3, y, 44.8), Z, 1.6, 3.25) for y in (-7, 7)), Contact((-11, 0, 44.79), Z, (27, 12.6, 1)), Contact((-30.85, 0, 47.3), (-.839, 0, -.545), (30, 10, 2.3)),
                          Contact((-24, 10.1, 47.3), Y, (8, 1, 2.4)), Contact((-24, -10.1, 47.3), neg(Y), (8, 1, 2.4))],
         "trunk_top_back": [*(Screw((-59.1, y, 53.2), X, 1.6, 3.25) for y in (-27, 27)), *(Thread((-59.1, y, 60.5), X, 2.1, 5.7) for y in (-10, 10)), Contact((-59.11, 0, 55), X, (1, 36, 10))]},
        {**{f"{s}_hip_yaw": On(f"{s}_hip_yaw", "parent", "drive") for s in ("left", "right")}, "neck_pitch": On("neck_pitch", "parent", "both"),
         "trunk_bottom": BEARINGS, "trunk_top_back": On("payload", "parent")}, Print(up=Z), mesh=(8, 2.2)),
    "trunk_top_back": FramePart("trunk_top_back",
        {"trunk_top_front": [*(Thread((-59.1, y, 53.2), neg(X), 2.1, 5.7) for y in (-27, 27)), *(Screw((-59.1, y, 60.5), neg(X), 1.6, 3.25) for y in (-10, 10)), Contact((-59.11, 0, 55), neg(X), (1, 36.7, 10.3))],
         "battery_cradle": [Screw((x, y, 47.8), Z, 1.7, 2.75) for x in (-101, -73) for y in (-20.5, 20.5)]},
        {"battery_cradle": On("payload", "parent"), "trunk_top_front": REST}, Print(up=Z),
        drill=[(x, y, 40, 70, 1.7) for x in (-101, -73) for y in (-20.5, 20.5)]),
    "left_shin_plate": FramePart("left_shin_plate", **sheet("left", 109.05, 109.05, 1, 105.9, -128.4, -78.7, "left_knee", "drive"), how=Print(up=Y)),
    "right_shin_plate": FramePart("right_shin_plate", **sheet("right", -109.25, -109.25, -1, -107.3, -124.6, -78.7, "right_knee", "second"), how=Print(up=Y)),
}

STOCK = {
    "left_hip_roll_motor_top": FramePart("left_hip_roll_motor_top",
        {"left_hip_yaw": horn((-19, 35, 45.94), neg(Z)), "left_hip_roll": [*case([(-3, y, 28.9) for y in (24.7, 45.3)], X), *case([(-35, y, 32.7) for y in (24.7, 45.3)], neg(X)), Contact((-19.4, 35, 35.2), Z, (14, 12.4, 1))]},
        {"left_hip_yaw": On("left_hip_yaw", "child", "drive"), "left_hip_roll": REST}, Print(up=Z)),
    "left_hip_roll_motor_bottom": FramePart("left_hip_roll_motor_bottom",
        {"left_hip_yaw": [Seat((-19, 35, -13.4), neg(Z), 9.97, 6.8)], "left_hip_roll": [*case([(-35, y, 8.2) for y in (24.7, 45.3)], neg(X)), Contact((-19.4, 35, -10.18), neg(Z), (14, 12.4, 1)),
                          Contact((-19.4, 47.47, 0), Y, (14, 1, 10)), Contact((-19.4, 22.53, 0), neg(Y), (14, 1, 10))]},
        {"left_hip_yaw": On("left_hip_yaw", "child", "second"), "left_hip_roll": REST}, Print(up=Z), note="its two screws are both on one side"),
    "left_roll_to_pitch": FramePart("left_bracket_left_roll_to_pitch",
        {"left_hip_roll": horn((.05, 35, -.1), X), "left_hip_roll_idler": horn((-36.8, 35, -.1), neg(X)),
         "left_hip_pitch": [*case([(-26.8, 106.1, 10.2), (-6.1, 106.1, 10.2), (-6.1, 106.1, -10.3)], Y), Contact((-15, 73.9, 0), neg(Y), (15, 1, 12.6)), Contact((.05, 90, 0), X, (1, 14, 12.3)),
                            Contact((-15, 90, 12.49), Z, (15, 14, 1)), Contact((-3, 90, -12.36), neg(Z), (4, 14, 1))]},
        {"left_hip_roll": On("left_hip_roll", "child", "drive"), "left_hip_roll_idler": On("left_hip_roll", "child", "second"), "left_hip_pitch": REST}, Print(up=Z)),
    "left_thigh_outer": FramePart("left_thigh_left_knee_to_ankle_left_sheet", **sheet("left", 109.15, 109.15, 1, 106.0, -49.7, -.1, "left_hip_pitch", "drive"), how=Print(up=Y)),
    "left_thigh_inner": FramePart("left_thigh_left_knee_to_ankle_right_sheet", **sheet("left", 72.05, 72.05, -1, 74.0, -46.0, -.1, "left_hip_pitch", "second"), how=Print(up=Y)),
    "left_shin_inner": FramePart("left_shin_left_knee_to_ankle_right_sheet", **sheet("left", 71.95, 71.95, -1, 73.9, -124.6, -78.7, "left_knee", "second"), how=Print(up=Y)),
    "right_shin_inner": FramePart("right_shin_left_knee_to_ankle_left_sheet", **sheet("right", -72.2, -72.2, 1, -75.3, -128.4, -78.7, "right_knee", "drive"), how=Print(up=Y)),
    "neck_left_sheet": FramePart("neck_lower_neck_left_sheet",
        {"neck_pitch": horn((1, 19.15, 90), Y), "head_pitch": [*(Screw((x, 16.1, 127), Y, 1.25, 2.4, 4.0, 6e4) for x in (-9.2, 11.2)), Contact((1, 16.1, 112), Y, (12.4, 1, 10))]},
        {"neck_pitch": On("neck_pitch", "child", "drive"), "head_pitch": REST}, Print(up=Y)),
    "neck_right_sheet": FramePart("neck_lower_neck_right_sheet",
        {"neck_pitch": horn((1, -17.7, 90), neg(Y)), "head_pitch": [*(Screw((x, -15.9, 123.3), neg(Y), 1.25, 2.4, 4.0, 6e4) for x in (-9.3, 11.2)), Contact((1, -15.9, 112), neg(Y), (12.4, 1, 10))]},
        {"neck_pitch": On("neck_pitch", "child", "second"), "head_pitch": REST}, Print(up=Y)),
    "head_pitch_to_yaw": FramePart("neck_upper_head_pitch_to_yaw",
        {"head_pitch": horn((1, 19.15, 156), Y, 2.7), "head_pitch_idler": horn((1, -17.75, 156), neg(Y), 2.7), "head_yaw": horn((1, .1, 213), Z, 2.7), "head_yaw_idler": horn((1, .1, 176.1), neg(Z), 2.7)},
        {"head_pitch": On("head_pitch", "child", "drive"), "head_pitch_idler": On("head_pitch", "child", "second"), "head_yaw": On("head_yaw", "parent", "drive"), "head_yaw_idler": On("head_yaw", "parent", "second")}, Print(up=X)),
    "head_yaw_to_roll": FramePart("neck_yaw_head_yaw_to_roll",
        {"head_roll": horn((41.95, .1, 193.9), neg(X), 2.7), "head_roll_bearing": [Seat((-39.2, .1, 193.9), neg(X), 9.97, 6.8)],
         "head_yaw": [*case([(30, y, 210) for y in (-10.2, 10.3)], Z), *case([(33.7, y, 177.8) for y in (-10.1, 10.3)], neg(Z)), Contact((36.11, .1, 194), X, (1, 12.4, 14))]},
        {"head_roll": On("head_roll", "parent", "drive"), "head_roll_bearing": On("head_roll", "parent", "second"), "head_yaw": REST}, Print(up=Z)),
    "head_roll_mount": FramePart("head_head_roll_mount",
        {"head_roll": [*case([(45, y, 222.9) for y in (-10.2, 10.3)], neg(X)), *case([(77, y, 226.6) for y in (-10.1, 10.3)], X), Contact((61, .1, 228.96), Z, (14, 12.4, 1))],
         "head": [Screw((x, y, 223.8), neg(Z), 1.8, 2.7) for x in (46, 76) for y in (-27.3, 27.5)]},
        {"head_roll": On("head_roll", "child", "drive"), "head": REST}, Print(up=Z)),
    "left_foot_shell": FramePart("left_foot_shell",
        {"left_ankle": [Glue((-35.1, 109.6, -157.4), Y, 9.9)], "left_ankle_idler": [Glue((-35.1, 71.4, -157.4), neg(Y), 9.9)], "sole": [Glue((-34, 90, -187.6), Z, (47, 27, 1))]},
        {"left_ankle": On("left_ankle", "child", "drive"), "left_ankle_idler": On("left_ankle", "child", "second"), "sole": REST}, Print(up=Z), note="its screws aren't designed yet, so the horns and the sole hold it as if glued"),
}
def m3(at, out): return Screw(at, out, 1.7, 2.75)
def washer(at, out): return Screw(at, out, 1.7, 3.5)   # M3 on a 7 mm washer
def on_horn(x, y, z, out): return [washer((x + a, y, z + b), out) for a, b in ((7, 0), (-7, 0), (0, 7), (0, -7))]
def insert(at, out): return Thread(at, out, 2.1, 5.7)
def pa2(points, out): return [Screw(p, out, 1.25, 1.9, 4.0, 6e4) for p in points]

def shin(face, out, servo_y, servo_z, end):
    """Our shin plates, printed solid: four screws on a knee horn, two into the spacer and two into the ankle servo's case."""
    x, z = -35.06, -78.72
    return FramePart("right_shin_plate", {"right_knee": on_horn(x, face, z, out),
                                          "leg": [*(m3((x + a, face, z - 20.33), out) for a in (8, -8)), *pa2([(x + a, servo_y, servo_z) for a in (10.25, -10.25)], out)]},
                     {"right_knee": On("right_knee", "child", end), "leg": REST}, Print(up=out, infill=1))
def thigh(face, out, servo_y, servo_z, end):
    """Our thigh plates, printed solid: the same, one joint further up."""
    return FramePart("right_thigh_plate", **sheet("right", face, face, 1 if out[1] > 0 else -1, servo_y, servo_z, -.07, "right_hip_pitch", end), how=Print(up=out, infill=1))
FOOT_SCREWS = (-17.5, -183.4), (17.5, -183.4), (0, -178.6)   # x from the ankle, z
def foot_arm(name, face, out, edge, end):
    """The arms of our feet, printed solid: four screws on an ankle horn and three into the foot plate, whose side they lie on."""
    x, z = -35.06, -157.37
    return FramePart(name, {"right_ankle": on_horn(x, face, z, out), "foot": [*(m3((x + a, edge, b), out) for a, b in FOOT_SCREWS), Contact((x, edge, -181.3), out, (24, 1, 6))]},
                     {"right_ankle": On("right_ankle", "child", end), "foot": REST}, Print(up=neg(out), infill=1))
def foot_side(edge, out):
    """One side of the foot plate, where an arm is screwed on."""
    return [*(insert((-35.06 + a, edge, b), out) for a, b in FOOT_SCREWS), Contact((-35.06, edge, -181.3), out, (24, 1, 6))]
def hip_servo(k):
    """A hip-turn servo in the deck, left (1) or right (-1): five screws, the walls beside it, and the roof it pushes up against in front."""
    return [*pa2([(x, k * y, 48) for x, y in ((-27.3, 45.25), (-48, 24.75), (-48, 45.25))], neg(Z)), *pa2([(-51.75, k * y, 82) for y in (24.75, 45.25)], Z),
            Contact((-31, k * 22.63, 65), (0, -k, 0), (22, 1, 14), maybe=True), Contact((-31, k * 47.36, 65), (0, k, 0), (22, 1, 14), maybe=True), *(Contact((-18.5, k * (35 + d), 81.09), Z, (6.5, 1.3, 1)) for d in (11, -11))]
# What of trunk_top is the back cage: all behind the front deck, and the two feet that stand on the deck's floor
# The cradle hangs under the back cage and carries only the battery and what is fastened to it. Hits on the covers go past it
UNDER = On("payload", "parent")
# Where the trunk's covers lean on the frame, see SHARES in loads.py: on the roof of the front deck, with hooks in the openings of its outer
# walls, with two ribs on the rear ends of the cage's towers and round their outside, and on the back of the hip carrier. One screw in the
# right tower holds the tail. In trunk_top the push on the towers' outside goes in at that screw too: there they only pass it on
ON_CAGE, TOWER_SIDES = {"tail screw": [insert((-109.5, -21, 63), X)]}, {}
ON_DECK, ON_CARRIER = {}, {"belly screw": [insert((-45, 0, -26.9), Z)], "front belly screw": [insert((9, 0, -26.9), Z)], "foot": [Contact((12.8, 0, -22.8), neg(X), (1, 3.8, 4.1))]}
for side, k in (("left", 1), ("right", -1)):
    ON_CAGE |= {f"tower {side}": [Contact((-109.5, k * 21.35, 71.7), X, (1, 3.65, 4.7))]}
    TOWER_SIDES |= {f"tower side {side}": [Contact((-106.5, k * 25.4, 71.7), (0, -k, 0), (3, 1, 4.7))]}
    ON_DECK |= {f"roof edge {side}": [Contact((-59.1, k * 41.3, 83.6), X, (1, 3.3, 2))], f"roof side {side}": [Contact((-49.7, k * 49.8, 83.5), (0, -k, 0), (4.2, 1, 2))],
                f"roof {side}": [Contact((-49.7, k * 48.8, 85.8), neg(Z), (4.3, 1.3, 1))], f"front roof {side}": [Contact((-16.3, k * 48.8, 85.8), neg(Z), (4.3, 1.3, 1))],
                f"rear hook {side}": [Spot((x, k * 48.7, 27.5 - x), (-1, 0, -1), 2.2) for x in (-51.7, -47.7)], f"front hook {side}": [Spot((x, k * 48.7, x + 94.45), (1, 0, -1), 2.2) for x in (-15.2, -19.3)]}
    ON_CARRIER |= {f"carrier {side}": [Contact((-43, k * 9.2, -20), X, (1, 3.9, 6.5))]}
# A steel screw M2.5 x 30 lies lengthwise in each foot of the back cage, like a bar in concrete. Nothing else is fastened to it: it only pulls
# when the foot stretches between its head and its thread. The last number is how stiff it is, in N/mm
LONG_SCREWS = {f"long screw {side}": [Screw((-44.5, y, 52), X, 1.35, 2.25, 4.0, 2.5e4), Thread((-64, y, 52), neg(X), 1.1, 10.5, 4.0)] for side, y in (("left", 17.25), ("right", -17.25))}
def leans(places): return {place: [On(cover, "parent", place) for cover, all_places in PLACES.items() if place in all_places] for place in places}
UNDER_CAGE = [*(Screw((x, y, 50), Z, 1.7, 2.75) for x in (-101, -73) for y in (29.5, -29.5)), *(Contact((x, y, 47.78), Z, (4.7, 4.5, 1)) for x in (-101, -73) for y in (29.5, -29.5))]
BACK_CAGE = ("ASA", (((-200, -60, 40), (-59.05, 60, 90)), ((-60, -19.7, 48.95), (-49, 19.7, 90))))
# The neck servo: four screws, its pocket, and the pad of neck_plate in front of it
NECK = [*pa2([(x, 17.5, 61) for x in (11.25, -9.25)], Y), *pa2([(x, -17.3, 57.25) for x in (11.25, -9.25)], neg(Y)), Contact((1, 0, 54.69), neg(Z), (12.4, 14.3, 1)), Contact((-11.56, 0, 65), neg(X), (1, 16, 10.5)),
        Contact((1, 16.2, 63), Y, (12.3, 1, 12.5)), Contact((1, -16, 63), neg(Y), (12.3, 1, 12.5)), Contact((13.46, 0, 67), X, (1, 12, 14))]

NEW = {
    # The trunk, from hardware/body/frame/. Its deck and cage only make sense together: bolted.py there joins them into one file
    "trunk_bottom": FramePart("trunk_bottom",
        {**{f"{s}_hip_yaw": [Seat((-19, y, -15.1), neg(Z), 16.07, 5.3)] for s, y in (("left", 35), ("right", -35))},
         "trunk_top_front": [*(m3((13, y, 40), neg(Z)) for y in (17.5, -17.5)), *(m3((-49, y, 42.5), neg(Z)) for y in (13, -13)), *(Contact((x, 0, 44.79), neg(Z), (half, 30, 1)) for x, half in ((11, 9), (-18, 18), (-46, 9)))],
         **ON_CARRIER},
        {**{f"{s}_hip_yaw": On(f"{s}_hip_yaw", "parent", "second") for s in ("left", "right")}, **leans(ON_CARRIER), "trunk_top_front": REST}, Print(up=Z, walls=5), mesh=(3.2, .9)),
    "trunk_top": FramePart("trunk_top",
        {"left_hip_yaw": hip_servo(1), "right_hip_yaw": hip_servo(-1), "neck_pitch": NECK,
         "trunk_bottom": [*(insert((13, y, 44.79), Z) for y in (17.5, -17.5)), *(insert((-49, y, 48.89), Z) for y in (13, -13)), Contact((13, 0, 44.79), Z, (4.6, 22, 1)), Contact((-48, 0, 44.79), Z, (6, 20, 1)), Contact((-18, 0, 44.79), Z, (22, 13.6, 1))],
         "battery_cradle": UNDER_CAGE, **ON_CAGE, **ON_DECK},
        {**HIPS, "neck_pitch": On("neck_pitch", "parent", "both"), "battery_cradle": UNDER, **leans(ON_CAGE), **leans(ON_DECK), "tail screw": [on for place in leans(["tail screw", *TOWER_SIDES]).values() for on in place],
         "trunk_bottom": [*BEARINGS, *(on for place in leans(ON_CARRIER).values() for on in place)]}, Print(up=X, walls=5, infill=1), mesh=(5, 1.3), second=BACK_CAGE),
    # The back cage of trunk_top by itself, held by its screws and pushed where it touches the front deck. Grown together with the deck it
    # would look too strong: the battery's pull in a fall bends it just there, at the root of its two feet. Tight screws don't help: each
    # foot has to take about 300 N sideways, and friction holds a third of that at most. The deck's walls push where the four screws from the sides pull them on
    "trunk_top_back": FramePart("trunk_top_back",
        {"battery_cradle": UNDER_CAGE, **ON_CAGE, **TOWER_SIDES, **LONG_SCREWS,
         "trunk_top_front": [*(insert((-53.5, y, z), (0, -y / 19.55, 0)) for y in (19.55, -19.55) for z in (60, 68.5)), *(Contact((-53.5, y, 64.25), (0, -y / 19.55, 0), (4.4, 1, 8.65)) for y in (19.55, -19.55)),
                             *(insert((x, y, 48.89), Z) for x, y in ((-49, 13), (-49, -13), (-43, 5), (-43, -5))), *(m3((-59.11, y, 76.5), neg(X)) for y in (12.5, -12.5)), Contact((-49, 0, 48.89), Z, (11, 20, 1)), Contact((-59.11, 0, 65), neg(X), (1, 60, 26))]},
        {"battery_cradle": UNDER, **leans({**ON_CAGE, **TOWER_SIDES}), **dict.fromkeys(LONG_SCREWS, []), "trunk_top_front": REST}, Print(up=X, walls=5), mesh=(3, .9)),
    "battery_cradle": FramePart("battery_cradle",
        {"trunk_top_back": [t for x in (-101, -73) for y in (29.5, -29.5) for t in (insert((x, y, 47.77), neg(Z)), Contact((x, y, 47.77), neg(Z), (4.7, 4.5, 1)))],
         "battery": [Contact((-91, 0, 8.5), neg(Z), (36, 29, 1)), Contact((-91, 0, 32.5), Z, (36, 29, 1)), Contact((-91, 30.5, 20.5), Y, (36, 1, 10)), Contact((-91, -30.5, 20.5), neg(Y), (36, 1, 10)),
                     Contact((-53.2, 0, 20.5), X, (1, 28, 9)), *(Contact((-136.85, y, 21), neg(X), (1, 1.2, 8)) for y in (31.7, -31.7))],
         "cradle's back": [Contact((-145.1, -15, 44), X, (1, 8, 6))]},   # the tail's wall, when it bends in
        {"battery": On("payload", "parent"), "cradle's back": On("tail", "parent", "cradle's back"), "trunk_top_back": REST}, Print(up=X, walls=5), temp=50, mesh=(3.5, 1)),
    # The two links in the neck, from hardware/body/frame/neck_links.py. Each is two parts that bolted.py joins into one
    "nod_link": FramePart("nod_link",
        {"head_pitch": [*horn((1, 18.9, 156), Y, 3.0), *free_horn((1, -17.6, 156), neg(Y), 3.6)], "head_yaw": [*horn((1, .1, 219.25), Z, 3.0, turned=45), *free_horn((1, .1, 182.75), neg(Z), 5.5, hole=None)]},
        {"head_pitch": On("head_pitch", "child", "both"), "head_yaw": On("head_yaw", "parent", "both")}, Print(up=neg(Y), walls=5, infill=1), mesh=(3, .8)),
    "turn_link": FramePart("turn_link",
        {"head_roll": [*horn((42.2, .1, 193.85), neg(X), 3.0, turned=58), Seat((-40.1, .1, 193.85), neg(X), 9.97, 4)],
         "head_yaw": [*pa2([(30, y, 216.6) for y in (-10.15, 10.35)], Z), *(Screw((33.75, y, 184.3), neg(Z), 1.15, 1.9, 4.0, 6e4) for y in (-10.15, 10.35)), Contact((36.4, .1, 200.45), X, (1, 12.4, 14)), Contact((31, 12.66, 200.45), Y, (5, 1, 14)), Contact((31, -12.46, 200.45), neg(Y), (5, 1, 14)),
                      Contact((31, .1, 216.45), Z, (5.5, 12.4, 1)), Contact((31, .1, 184.45), neg(Z), (5.5, 12.4, 1))]},
        {"head_roll": On("head_roll", "parent", "both"), "head_yaw": REST}, Print(up=(0, -.7071, -.7071), walls=5, infill=1), mesh=(3, .8)),   # upside down and tilted by 45 degrees
    # The neck plates under them, from neck_plates.py, and the tilt servo's holder on them, from head_holder.py
    "neck_left_plate": FramePart("neck_left_plate",
        {"neck_pitch": horn((1, 18.9, 90), Y, 3.0), "head_pitch": [*case([(x, 16.1, 127) for x in (-9.25, 11.25)], Y), Contact((1, 16.1, 129), Y, (12.4, 1, 8.4)), Contact((1, 14.6, 120.7), neg(Z), (11.5, 1.5, 1)), Contact((13.56, 14.6, 127), X, (1, 1.5, 5.5)), Contact((-11.56, 14.6, 127), neg(X), (1, 1.5, 5.5))]},
        {"neck_pitch": On("neck_pitch", "child", "drive"), "head_pitch": REST}, Print(up=neg(Y), walls=5, infill=1)),
    "neck_right_plate": FramePart("neck_right_plate",
        {"neck_pitch": horn((1, -17.6, 90), neg(Y), 3.0), "head_pitch": [*case([(x, -15.9, 123.26) for x in (-9.25, 11.25)], neg(Y)), Contact((1, -15.9, 129), neg(Y), (12.4, 1, 8.4)), Contact((1, -14.4, 120.7), neg(Z), (11.5, 1.5, 1)), Contact((13.56, -14.4, 127), X, (1, 1.5, 5.5)), Contact((-11.56, -14.4, 127), neg(X), (1, 1.5, 5.5))]},
        {"neck_pitch": On("neck_pitch", "child", "second"), "head_pitch": REST}, Print(up=Y, walls=5, infill=1)),
    "head_servo_mount": FramePart("head_servo_mount",
        {"head_roll": [*case([(45, y, 222.84) for y in (-10.15, 10.35)], neg(X)), *case([(77, y, 226.6) for y in (-10.15, 10.35)], X), Contact((61, .1, 229.25), Z, (15, 12, 1)),
                       Contact((61, 12.66, 216), Y, (15, 1, 12)), Contact((61, -12.46, 216), neg(Y), (15, 1, 12)), Contact((77, .1, 220), X, (1, 12, 9)), Contact((45, .1, 217), neg(X), (1, 12, 11))],
         "head": [Screw((x, y, 223.8), neg(Z), 1.7, 3.0) for x in (46, 76) for y in (-27.4, 27.4)]},
        {"head_roll": On("head_roll", "child", "drive"), "head": REST}, Print(up=Z, walls=5, infill=1), mesh=(2.8, .75)),
    # The upper hip block, from hip_upper.py. The right one is its mirror image, like all of these
    "left_hip_upper": FramePart("left_hip_upper",
        {"left_hip_yaw": horn((-19, 35, 46.19), neg(Z), 3.0),
         "left_hip_roll": [*case([(-3, y, 28.92) for y in (24.75, 45.25)], X), *case([(-35, y, 32.67) for y in (24.75, 45.25)], neg(X)), Contact((-19, 35, 35.25), Z, (15, 12, 1)),
                           Contact((-19, 47.5, 30), Y, (15, 1, 5)), Contact((-19, 22.5, 30), neg(Y), (15, 1, 5)), Contact((-2.9, 35, 30), X, (1, 12, 5)), Contact((-35.1, 35, 31), neg(X), (1, 12, 5))]},
        {"left_hip_yaw": On("left_hip_yaw", "child", "drive"), "left_hip_roll": REST}, Print(up=neg(Z), walls=5, infill=1), mesh=(2.6, .75)),
    # Of the hip brackets only the left one: the right is its mirror image. hardware/body/frame/hips.py draws it
    "left_hip_bracket": FramePart("left_hip_bracket",
        {"left_hip_roll": horn((.05, 35, -.075), X), "left_hip_roll_idler": horn((-36.8, 35, -.075), neg(X)),
         "left_hip_pitch": [*case([(-26.8, 106.1, 10.2), (-6.1, 106.1, 10.2), (-6.1, 106.1, -10.3)], Y), Contact((-15, 73.9, 0), neg(Y), (15, 1, 12.6)), Contact((.05, 90, 0), X, (1, 14, 12.3)),
                            Contact((-22, 90, 12.49), Z, (22, 14, 1)), Contact((-4, 90, -12.36), neg(Z), (4, 14, 1)), Contact((-37, 104.7, 11.5), Y, (6.5, 1, .8), maybe=True)]},
        {"left_hip_roll": On("left_hip_roll", "child", "drive"), "left_hip_roll_idler": On("left_hip_roll", "child", "second"), "left_hip_pitch": REST}, Print(up=neg(Z), infill=1), mesh=(3.4, 1)),
    # The same for the lower hip blocks. Their screws are countersunk: here only the inner half of each cone carries
    "left_hip_lower": FramePart("left_hip_lower",
        {"left_hip_yaw": [Seat((-19, 35, -13.4), neg(Z), 9.97, 6.8)],
         "left_hip_roll": [*(Screw((-35, y, 8.22), neg(X), 1.25, 1.65, 4.0, 6e4) for y in (24.75, 45.25)), *(Screw((-3, y, 8.22), X, 1.25, 1.65, 4.0, 6e4) for y in (24.75, 45.25)),
                           *(Contact((-35, y, 0), neg(X), (1, 1.6, 9)) for y in (24.1, 45.9)), *(Contact((-3, y, 0), X, (1, 1.6, 9)) for y in (24.1, 45.9)),
                           Contact((-19.4, 35, -10.18), neg(Z), (14, 12.4, 1)), Contact((-19.4, 47.47, 0), Y, (14, 1, 10)), Contact((-19.4, 22.53, 0), neg(Y), (14, 1, 10))]},
        {"left_hip_yaw": On("left_hip_yaw", "child", "second"), "left_hip_roll": REST}, Print(up=Z, infill=1)),
    # Of the legs only the right one, and the left is its mirror image. thighs.py and legs.py there draw them
    "right_thigh_outer_plate": thigh(-109.2, neg(Y), -107.2, -45.97, "drive"), "right_thigh_inner_plate": thigh(-72.0, Y, -75.2, -49.72, "second"),
    "right_shin_plate": shin(-109.35, neg(Y), -107.3, -124.62, "second"), "right_shin_inner_plate": shin(-72.15, Y, -75.3, -128.37, "drive"),
    # and of the feet, from hardware/body/frame/feet.py
    "right_foot_outer_arm": foot_arm("right_foot_outer_arm", -109.35, neg(Y), -107.4, "second"), "right_foot_inner_arm": foot_arm("right_foot_inner_arm", -72.15, Y, -75.2, "drive"),
    "right_foot_plate": FramePart("right_foot_plate", {"right_ankle": foot_side(-75.2, neg(Y)), "right_ankle_idler": foot_side(-107.4, Y), "sole": [Contact((FOOT_FORWARD - 22.5, -90.25, -188.2), Z, (50, 19, 1)), *(insert((FOOT_FORWARD + x, -90.25, -188.2), Z) for x in (-45.26, -5.26))]},
        {"right_ankle": On("right_ankle", "child", "drive"), "right_ankle_idler": On("right_ankle", "child", "second"), "sole": REST}, Print(up=Z, infill=1), temp=50),
    "bearing_mount": FramePart("bearing_mount", {"head_roll": [Seat((-44.1, .1, 193.85), X, 13.57, 4.0)], "head": [insert((-45.3, y, 214.6), neg(Z)) for y in (-23.5, 23.5)]},
        {"head_roll": On("head_roll", "child", "second"), "head": REST}, Print(up=X, infill=1), temp=40),
}

ALL = {**NEW, **{f"{k}_today": p for k, p in TODAY.items()}, **STOCK}
