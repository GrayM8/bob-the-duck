"""What our frame parts have to do, as plain numbers. FRAME.md explains them and check_frame.py checks a design against them.

Millimeters, newtons, newton meters. Robot frame: x forward, y to the robot's left, z up, straight-legged. Needs nothing but Python,
so any script can import it. A "way" is the direction a screw travels, from its head to its tip.
"""
from dataclasses import dataclass, field, replace

PARTS = {"trunk_bottom": "trunk", "trunk_top_front": "trunk", "trunk_top_back": "trunk", "bearing_mount": "head",   # part: the moving section it belongs to
         **{f"{s}_{p}": f"{s}_shin" for s in ("left", "right") for p in ("shin_plate", "shin_inner_plate", "shin_spacer")},
         **{f"{s}_{p}": f"{s}_foot" for s in ("left", "right") for p in ("foot_plate", "foot_outer_arm", "foot_inner_arm")}}


@dataclass(frozen=True)
class Box: lo: tuple; hi: tuple
@dataclass(frozen=True)
class Rod: a: tuple; b: tuple; d: float   # a cylinder from a to b
@dataclass(frozen=True)
class Turned: box: Box; about: tuple; degrees: float   # a box turned about the y axis through a point: more is forward and up, as the knee bends


# ------------------------------------------------------------------ sizes as drawn. A printed hole comes out 0.1 to 0.35 smaller
WALL = 1.6           # thinnest wall that carries load: 4 lines of a 0.4 nozzle
FIT = .15            # least room between a servo's case and a wall beside it, each side
TURN = .5            # least room to anything that moves
SCREW = {            # hole (least, aim, most), largest head (across, tall), room for head and driver, radius the head presses at, thinnest wall round the hole
    "M3": dict(hole=(3.3, 3.4, 3.8), head=(5.6, 3.1), room=6.1, press=2.35, wall=WALL),
    "M3 countersunk": dict(hole=(3.3, 3.4, 3.8), head=(5.6, 1.01), room=6.9, press=2.35, wall=WALL, cone=1.01),   # the head lies in its cone. cone: how far its top is above the ring at `press`
    "PA2": dict(hole=(2.3, 2.5, 2.8), head=(3.7, 1.9), room=4.4, press=1.65, wall=1.2),   # the servo's own 2 x 6 self-tappers
    "M2.5": dict(hole=(2.0, 2.15, 2.3), deep=5, wall=1.4),   # cuts its own thread in the plastic: the hole is the pilot
}
INSERT = dict(hole=(4.0, 4.2, 4.3), deep=6.7, wall=1.6)   # M3 heat-set insert, ruthex RX-M3x5.7, 4.6 across
INTO = {             # what a screw bites into: thread, lengths sold, and how far past the meeting face it must (least) and may (most) reach
    "drive horn": ("M3", (6, 8), 2.0, 3.5), "passive horn": ("M3", (6, 8), 2.0, 2.7),
    "servo front": ("PA2", (6,), 3.0, 3.8), "servo back": ("PA2", (6,), 3.0, 4.5),
    "cradle foot": ("M3", (8, 10, 12, 16, 20), 5.0, 9.0),
    "insert": ("M3", (8, 10, 12, 16, 20), 4.5, None), "head roof": ("M3", (8, 10, 12, 16), 4.5, 6.5),   # None: as deep as the hole allows
}
WASHER = (7.0, .5)   # M3, ISO 7089: how wide, how thick
BEARING = dict(inside=20, outside=32, wide=7, bore=(32.0, 32.15, 32.3), deep=5, wall=2, opening=(25, 26, 30))   # 6804ZZ in the hips, and the seat it wants
HEAD_BEARING = dict(inside=20, outside=27, wide=4, bore=(27.0, 27.15, 27.3), deep=3.3, wall=2, opening=(24.0, 25.0, 25.6))   # 6704ZZ in the head, 12 g lighter


# ------------------------------------------------------------------ the servo, STS3215-C018
@dataclass(frozen=True)
class Servo:
    """One servo in place. Its own frame: x from the shaft along the case, y along the shaft toward the splined (drive) horn, z across.
    mid: on the shaft axis, halfway through the case. drive: the way the splined horn faces. along: from the shaft along the case."""
    mid: tuple; drive: tuple; along: tuple
    def at(s, x, y, z):
        a, d = s.along, s.drive; w = (a[1] * d[2] - a[2] * d[1], a[2] * d[0] - a[0] * d[2], a[0] * d[1] - a[1] * d[0])
        return tuple(round(m + x * i + y * j + z * k, 4) for m, i, j, k in zip(s.mid, a, d, w))
    def box(s, x0, x1, y0, y1, z):
        p, q = s.at(x0, y0, -z), s.at(x1, y1, z); return Box(tuple(map(min, p, q)), tuple(map(max, p, q)))
    def rod(s, d, y0, y1): return Rod(s.at(0, y0, 0), s.at(0, y1, 0), d)
    def case(s, room=0.0):
        """Case, mounting lands, label plate and rear cover, with room beside them but not on the lands."""
        r = room; return [s.box(-10.11 - r, 35.11 + r, -14.5, 14.5, 12.36 + r), s.box(5.46 - r, 35.11 + r, -16, 16, 12.36 + r), s.box(9.2 - r, 35.11 + r, 16, 17.1, 7 + r), s.box(17.45 - r, 29.7 + r, -17.9, -16, 9.24 + r)]
    def shafts(s): return [s.rod(6, 14, 17.9), s.rod(6, -18.6, -14)]
    def drive_horn(s): return [s.rod(19.95, 16.55, DRIVE_HORN)]
    def passive_horn(s): return [s.rod(19.95, PASSIVE_HORN, -15.7)]
    def plugs(s, y0, y1): return s.box(11.4, 16.9, y0, y1, 9.9)


DRIVE_HORN, PASSIVE_HORN = 19.05, -17.8   # outer faces of the horns from the middle of the case. Both +-0.25: measure on a real servo
LAND = 16.0                               # mounting faces from the middle of the case
CASE_HOLES = {"servo front": [(8.3, LAND, 10.25), (8.3, LAND, -10.25), (29, LAND, 10.25), (29, LAND, -10.25)],       # drive side, 4.1 deep, gears 1.0 behind
              "servo back": [(8.3, -LAND, 10.25), (8.3, -LAND, -10.25), (32.75, -LAND, 10.25), (32.75, -LAND, -10.25)]}   # rear side, 5.0 deep, 0.5 floor
HORN_HOLES = [(7, 0), (-7, 0), (0, 7), (0, -7)]   # M3 on a 14 circle, x and z in the servo's frame
SERVOS = {
    "left yaw": Servo((-19, 35, 64.99), (0, 0, -1), (-1, 0, 0)), "right yaw": Servo((-19, -35, 64.99), (0, 0, -1), (-1, 0, 0)), "neck": Servo((1, .1, 90), (0, 1, 0), (0, 0, -1)),
    # The left lower leg is the right one's mirror image: on both, the driving horns face the other leg and the sockets face out, under the covers
    "left knee": Servo((-35.06, 91.2, -78.72), (0, -1, 0), (0, 0, 1)), "right knee": Servo((-35.06, -91.2, -78.72), (0, 1, 0), (0, 0, 1)),
    "left ankle": Servo((-35.06, 91.3, -157.37), (0, -1, 0), (0, 0, 1)), "right ankle": Servo((-35.06, -91.3, -157.37), (0, 1, 0), (0, 0, 1)),
}


# ------------------------------------------------------------------ every screw
@dataclass(frozen=True)
class Screw:
    """at: on the face where the two sides meet. through: our part under the head. hold: our part with the insert. step: when in ORDER it goes in.
    gap: how far our part's face may stay off the meeting face. round: how much of the way round the hole has to be solid.
    washer: how thick a metal washer under the head is. It keeps the plastic from giving way under the screw.
    middle, thick: a third part that the screw passes on its way and clamps, and its thickness there.
    lengths: if not the usual ones for what it goes into.
    sunk: a countersunk head, level with the plastic. Its length counts from the top of the head."""
    id: str; at: tuple; way: tuple; into: str; through: str | None; hold: str | None; step: int; gap: tuple = (-.02, .06); round: float = .9; washer: float = 0; middle: str | None = None; thick: float = 0.0; lengths: tuple = (); sunk: bool = False
    @property
    def kind(s): return INTO[s.into][0] + " countersunk" * s.sunk


def back(v): return tuple(-x for x in v)
def grid(xs, ys): return [(x, y) for x in xs for y in ys]
def servo_screws(name, servo, part, step, into, which, long=()):
    """long: the ones that are 2 x 8 through thicker plastic."""
    s = SERVOS[servo]; return [Screw(f"{name}{'abcd'[i]}", s.at(*CASE_HOLES[into][i]), back(s.drive) if into == "servo front" else s.drive, into, part, None, step, (-.02, .26), lengths=(6, 8) if i in long else ()) for i in which]
def horn_screws(name, servo, part, face, into):
    """Horn and leg spacer lie in one plane on the real leg, so the face is given: the published model has them up to 0.25 mm apart."""
    s = SERVOS[servo]; return [Screw(f"{name}{i + 1}", (p[0], face, p[2]), back(s.drive) if into == "drive horn" else s.drive, into, part, None, 1, washer=WASHER[1]) for i, (x, z) in enumerate(HORN_HOLES) for p in [s.at(x, 0, z)]]


LEG_IN, LEG_OUT = 72.15, 109.35   # how far from the robot's middle the two shin plates meet their knee horn and the spacer. 37.2 apart: the free horn slides to fit
LEGS = (("L", "left", 1), ("R", "right", -1))
FOOT_FORWARD = 6.0   # how far foot plate, sole, cover and toe cap sit forward of the published robot's, under the same ankle. He gets up more surely with it
FOOT_IN, FOOT_OUT = 75.2, 107.4   # the same for the sides of the foot plate, where the two arms are screwed on
SCREWS = [
    # carrier: the front two end in trunk_top_front. The rear two pass its floor and end in the feet of trunk_top_back, so they clamp all three
    *[Screw(f"J1.{i + 1}", (13, y, 44.79), (0, 0, 1), "insert", "trunk_bottom", "trunk_top_front", 5) for i, y in enumerate((17.5, -17.5))],
    *[Screw(f"J1.{i + 3}", (-49, y, 44.79), (0, 0, 1), "insert", "trunk_bottom", "trunk_top_back", 5, middle="trunk_top_front", thick=4.1) for i, y in enumerate((13, -13))],
    *[Screw(f"J2.{i + 1}", (-59.11, y, 76.5), (1, 0, 0), "insert", "trunk_top_back", "trunk_top_front", 1) for i, y in enumerate((12.5, -12.5))],
    *[Screw(f"J3.{i + 1}", (-43, y, 48.89), (0, 0, 1), "insert", "trunk_top_front", "trunk_top_back", 1) for i, y in enumerate((5, -5))],   # from below, before the carrier goes on
    # two on each side, through the deck's wall into the foot of trunk_top_back. The gap is the room the foot needs to slide in; the deck's wall bends that little
    *[Screw(f"J4.{i + 1}", (-53.5, k * 19.55, z), (0, -k, 0), "insert", "trunk_top_front", "trunk_top_back", 1, (-.02, .12), lengths=(8,), sunk=True) for i, (k, z) in enumerate(grid((1, -1), (60, 68.5)))],
    *[Screw(f"P{i + 1}", (x, y, 79.5), (0, 0, -1), "insert", None, "trunk_top_back", 6) for i, (x, y) in enumerate(grid((-69, -102), (21.5, -21.5)))],   # power board, or a plate with ready-made modules
    # neck servo: all four that lie in its pocket. The rear pair can only be reached while the hip servos are out, but without it the front pair tears out in a hard fall
    *servo_screws("N-front-", "neck", "trunk_top_front", 2, "servo front", (2, 3), (2, 3)), *servo_screws("N-back-", "neck", "trunk_top_front", 2, "servo back", (2, 3), (2, 3)),
    # yaw servos: on top only the pair at the back. The raised rear cover slides through where a and b would be, so those holes could never be whole
    *servo_screws("YL-front-", "left yaw", "trunk_top_front", 3, "servo front", (1, 2, 3)), *servo_screws("YL-back-", "left yaw", "trunk_top_front", 3, "servo back", (2, 3), (2, 3)),
    *servo_screws("YR-front-", "right yaw", "trunk_top_front", 3, "servo front", (0, 2, 3)), *servo_screws("YR-back-", "right yaw", "trunk_top_front", 3, "servo back", (2, 3), (2, 3)),
    *[Screw(f"C{i + 1}", (x, y, 47.77), (0, 0, -1), "cradle foot", "trunk_top_back", None, 6) for i, (x, y) in enumerate(grid((-73, -101), (29.5, -29.5)))],
    *[q for n, side, y in LEGS for q in horn_screws(f"K{n}", f"{side} knee", f"{side}_shin_plate", y * LEG_OUT, "passive horn") + horn_screws(f"K{n}i", f"{side} knee", f"{side}_shin_inner_plate", y * LEG_IN, "drive horn")],
    *[Screw(f"S{n}{i}{k + 1}", (x, y * far, -99.05), (0, y * way, 0), "insert", f"{side}_shin{part}_plate", f"{side}_shin_spacer", 1) for n, side, y in LEGS for i, far, way, part in (("", LEG_OUT, -1, ""), ("i", LEG_IN, 1, "_inner")) for k, x in enumerate((-27.06, -43.06))],
    *[q for n, side, _ in LEGS for q in servo_screws(f"A{n}", f"{side} ankle", f"{side}_shin_plate", 1, "servo back", (2, 3)) + servo_screws(f"A{n}i", f"{side} ankle", f"{side}_shin_inner_plate", 1, "servo front", (2, 3))],
    *[q for n, side, y in LEGS for q in horn_screws(f"F{n}", f"{side} ankle", f"{side}_foot_outer_arm", y * LEG_OUT, "passive horn") + horn_screws(f"F{n}i", f"{side} ankle", f"{side}_foot_inner_arm", y * LEG_IN, "drive horn")],
    *[Screw(f"P{n}{i}{k + 1}", (x, y * far, z), (0, y * way, 0), "insert", f"{side}_foot_{arm}_arm", f"{side}_foot_plate", 1) for n, side, y in LEGS for i, far, way, arm in (("", FOOT_OUT, -1, "outer"), ("i", FOOT_IN, 1, "inner")) for k, (x, z) in enumerate(((-52.56, -183.4), (-17.56, -183.4), (-35.06, -178.6)))],
    *[Screw(f"B{i + 1}", (-45.3, y, 214.6), (0, 0, -1), "insert", "head_cowl", "bearing_mount", 1) for i, y in enumerate((23.5, -23.5))],
]
FREE = {"J1": "the joint between trunk_bottom and trunk_top_front", "J2": "the joint between the two top parts", "J3": "the same joint, from below", "J4": "the same joint, from the sides", "B": "the joint between bearing_mount and the head shell", "C": "the feet of the battery cradle", "sensor": "the motion sensor"}   # ours to move, if both sides agree
ORDER = {   # what is on the bench when a screw of that step goes in, besides the parts of earlier steps
    1: ("trunk_top_front", "trunk_top_back", "*_shin_servo*", "*_thigh_servo*", "*_thigh_*_sheet", "neck_yaw_*", "head_roll_bearing"),
    2: ("trunk_servo_1",), 3: ("trunk_servo_[23]",), 4: ("*_hip_roll_motor*", "*_hip_servo*", "*_hip_*palonier"), 5: ("trunk_bottom", "trunk_roll_bearing*", "*_bracket_*"), 6: ("battery_cradle", "charging_jack", "button_*"),
}
BENCH = {"trunk": ("trunk", "*_hip", "*_bracket"), "left_shin": ("left_thigh", "left_shin"), "right_shin": ("right_thigh", "right_shin"), "left_foot": ("left_shin", "left_foot"), "right_foot": ("right_shin", "right_foot"), "head": ("head", "neck_yaw")}   # built as separate lumps, each with these sections


# ------------------------------------------------------------------ bearings, boards, servos going in
@dataclass(frozen=True)
class Seat:
    """at: middle of the shoulder the bearing's far face rests on. out: the way the bearing comes out. slack: how far along out the shoulder may be."""
    id: str; part: str; at: tuple; out: tuple; slack: tuple; bearing: dict = field(default_factory=lambda: BEARING)


SEATS = [Seat("bearing left", "trunk_bottom", (-19, 35, -20.38), (0, 0, 1), (-.15, .05)), Seat("bearing right", "trunk_bottom", (-19, -35, -20.38), (0, 0, 1), (-.15, .05)),
         Seat("bearing", "bearing_mount", (-44.1, .1, 193.85), (1, 0, 0), (-.9, .9), HEAD_BEARING)]   # the head bearing floats: the roll servo holds the head front to back
SENSOR = {"SparkFun LSM6DSV16X": [(x, y, 44.79) for x, y in grid((-76.94, -97.26), (10.16, -10.16))]}   # top of the motion sensor board, which hangs under the shelf
GOES_IN = [   # part, servo, ways it may come in from
    ("trunk_top_front", "neck", ((0, 0, 1), (1, 0, 0))), ("trunk_top_front", "left yaw", ((1, 0, 0), (0, 1, 0))), ("trunk_top_front", "right yaw", ((1, 0, 0), (0, -1, 0))),
    *[(f"{side}_shin{part}_plate", f"{side} ankle", ((0, 0, -1),)) for _, side, _ in LEGS for part in ("", "_inner")],   # from below, so it can be swapped with the leg on the robot
]


# ------------------------------------------------------------------ room that has to stay empty: part, what for, shapes. The motion sensor's moves with it
L, R, N, AL, AR, KL, KR = (SERVOS[k] for k in ("left yaw", "right yaw", "neck", "left ankle", "right ankle", "left knee", "right knee"))
LEAN = (-55, 30)   # degrees: how far neck and nod together may lean the head forward (minus) or back. The robot's software keeps to it, or the head would hit the body
KEEP_OUT = [
    *[("trunk_top_front", f"{n} yaw servo: its two plugs and their wires, straight up", [s.plugs(-15.9, -30)]) for n, s in (("left", L), ("right", R))],
    *[("trunk_top_front", f"{n} yaw servo: end of its rear shaft", [s.rod(7, -19, -16)]) for n, s in (("left", L), ("right", R))],
    *[("trunk_top_front", f"{n} yaw servo: its horn turning", [s.rod(20.75, 16.3, 19.3)]) for n, s in (("left", L), ("right", R))],
    ("trunk_top_front", "neck servo: its two plugs and their wires", [N.plugs(-15.8, -26)]),
    ("trunk_top_front", "neck servo: its horns turning", [N.rod(20.75, 16.3, 19.3), N.rod(20.75, -18.1, -15.4)]),
    ("trunk_top_back", "power board: solder joints and small parts under it", [Box((-105.4, -17.6, 77.2), (-65.6, 17.6, 79.4)), *[Box((-92, min(k * 19.9, k * 22.1), 77.4), (-74.3, max(k * 19.9, k * 22.1), 79.4)) for k in (1, -1)]]),
    ("trunk_top_back", "power board: its parts, and the plugs that point up", [Box((-105.6, -25.1, 79.6), (-65.4, 25.1, 100))]),
    ("trunk_top_back", "motion sensor with its pins", [Box((-97.4, -13.6, 38.5), (-76.8, 13.6, 44.77))]),
    *[(f"{side}_shin_plate", what, shapes) for side, K, A in (("left", KL, AL), ("right", KR, AR)) for what, shapes in (
        ("ankle servo: its free horn turning", [A.rod(21, -21, -15.4)]), ("ankle servo: its two plugs", [A.plugs(-15.8, -30)]), ("knee servo: end of its rear shaft and its screw", [K.rod(6.6, -19.2, -17), K.rod(7.6, -20.4, -18.1)]),
        ("knee servo: its two plugs, swinging past as the knee bends", [Turned(K.box(11.6, 16.5, -30, -16, 9.95), K.mid, -a) for a in range(-42, 91, 4)]))],
    *[(f"{side}_shin_inner_plate", what, shapes) for side, K, A in (("left", KL, AL), ("right", KR, AR)) for what, shapes in (("ankle servo: its driving horn turning", [A.rod(21, 16.3, 22)]), ("knee servo: end of its centre screw", [K.rod(6.5, 19, 21.4)]))],
    *[(f"{side}_foot_outer_arm", what, shapes) for side, A in (("left", AL), ("right", AR)) for what, shapes in (("ankle servo: end of its rear shaft and its screw", [A.rod(6.6, -19.2, -17), A.rod(7.6, -20.4, -18.1)]), ("ankle servo: its two plugs, swinging past as the ankle turns", [Turned(A.box(11.6, 16.5, -30, -16, 9.95), A.mid, -a) for a in range(-54, 61, 3)]))],
    *[(f"{side}_foot_inner_arm", "ankle servo: end of its centre screw", [A.rod(6.5, 19, 21.4)]) for side, A in (("left", AL), ("right", AR))],
]
HIP_SWING = [   # how close the hip bracket comes to a hip bearing's axis anywhere in its range: z from, z to, then the radius in front, outboard and behind
    (-24, -23, 22.6, 20.5, 20.9), (-23, -22, 23.1, 20.8, 21.2), (-22, -21, 23.0, 21.2, 21.6), (-21, -20, 21.6, 21.5, 20.5), (-20, -19, 20.8, 21.0, 19.7), (-19, -18, 20.3, 21.0, 19.1),
    (-18, -17, 19.9, 21.0, 18.7), (-17, -16, 19.6, 21.0, 18.3), (-16, -15, 19.2, 21.0, 18.0), (-15, -13, 19.1, 21.0, 17.8),
]   # in front: 15 degrees inboard of straight ahead to 45 outboard. outboard: 45 to 120. behind: 120 to 210. The inboard side is free


# ------------------------------------------------------------------ flat faces that have to lie in one plane: part, what rests there, axis, place, most it may be off
FACES = [
    ("trunk_bottom", "trunk_top_front", "z", 44.79, .06), ("trunk_top_front", "trunk_bottom", "z", 44.79, .06), ("trunk_top_front", "trunk_top_back", "x", -59.11, .06), ("trunk_top_back", "trunk_top_front", "x", -59.11, .06),
    ("trunk_top_front", "yaw servos, drive side (floor of the bay)", "z", 48.99, .26), ("trunk_top_front", "yaw servos, rear side (roof of the bay)", "z", 80.99, .26),
    ("trunk_top_front", "neck servo, drive side", "y", 16.1, .26), ("trunk_top_front", "neck servo, rear side", "y", -15.9, .26),
    ("trunk_top_back", "feet of the battery cradle", "z", 47.77, .06), ("trunk_top_back", "power board", "z", 79.5, .06), ("trunk_top_back", "motion sensor", "z", 44.79, .06),
    *[q for _, side, y in LEGS for q in ((f"{side}_shin_plate", "knee horn and spacer", "y", y * LEG_OUT, .06), (f"{side}_shin_plate", "ankle servo", "y", y * 107.3, .26), (f"{side}_shin_inner_plate", "knee horn and spacer", "y", y * LEG_IN, .06), (f"{side}_shin_inner_plate", "ankle servo", "y", y * 75.3, .26))],
    ("bearing_mount", "the posts of the head's back", "z", 214.6, .06),
]


# ------------------------------------------------------------------ loads from our own simulation: walking and shoves, then falls and getting up. Largest single moment in each
LOADS = {   # joint: part that takes it, {kind: (walking, falling)} in N or N m. The simulated ground is hard, so the fall numbers are rough
    "hip, up through the yaw servo": ("trunk_top_front", {"push": (114, 237), "tilt": (4.5, None)}),
    "hip bearing, sideways": ("trunk_bottom", {"push": (75, 163)}),
    "neck": ("trunk_top_front", {"push": (45, 171), "tilt": (2.9, 8.8)}),
    "knee": ("*_shin_inner_plate", {"push": (137, 147), "twist": (7.1, 7.8), "tilt": (3.2, None)}),
    "ankle": ("*_shin_inner_plate", {"push": (144, None), "twist": (4.8, None)}),
    "head bearing, sideways": ("bearing_mount", {"push": (11, 219)}),
}   # the outer shin plate shares the push, but the inner one takes the twist
SERVO_STALL = 2.94   # N m at 12 V. A fall can twist a joint harder than that


# ------------------------------------------------------------------ the parts we have now join each other in another way
OLD_J1 = [Screw(f"J1.{i + 1}", (5.28, y, 44.79), (0, 0, -1), "insert", "trunk_top_front", "trunk_bottom", 0) for i, y in enumerate((7, -7))]   # plus a hook at the back
OLD_J2 = [Screw(f"J2.{i + 1}", (-59.11, y, 60.54), (1, 0, 0), "insert", "trunk_top_back", "trunk_top_front", 1) for i, y in enumerate((10, -10))] + [Screw(f"J2.{i + 3}", (-59.11, y, 53.19), (-1, 0, 0), "insert", "trunk_top_front", "trunk_top_back", 1) for i, y in enumerate((27.03, -27.03))]
OLD_ORDER = {0: ("trunk_bottom", "trunk_roll_bearing*"), **ORDER, 3: ORDER[3] + ORDER[4], 5: ("*_bracket_*",)}   # as the published build guide has it
