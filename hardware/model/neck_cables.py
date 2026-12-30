"""The ways of the wires through the neck and into the head.

    uv run neck_cables.py                       finds all of them again and writes neck_cables.json. Takes a while
    uv run neck_cables.py bundle "nod to deck"  only these

Run it after a change to the neck's links or cover, the front deck, the turn and tilt links or the head's floor.
wire_check.py then says whether they are clear of everything. The guesses below only say on which side of a part a
cable goes by.

From the front deck up, the head's wires lie side by side in one flat bundle: bundle.py has its way along the nod link
and in the tray, and here is the loose loop below that. It hangs through the notch in the back of the neck's cover.
"""

import sys
from pathlib import Path

import numpy as np

import bundle
from core import Loop
from hip_cables import INSIDE, SOFT, Lead, Loose, field, lying, read, solve, solve_lead, tidy, write

FILE = Path(__file__).with_suffix(".json")
LEAN, NOD, TURN, TILT = "neck_pitch", "head_pitch", "head_yaw", "head_roll"
LEANS = (-20.0, -12.4, -4.8, 2.8, 10.4, 18.0, 25.6, 29.4, 33.2)
NODS = (-45.0, -36.0, -27.0, -18.0, -9.0, -4.5, 0.0, 9.0, 18.0, 27.0, 36.0, 45.0)  # between -9 and 0 the shape changes fast when he leans far back
TILTS = tuple(range(-30, 31, 6))
TURNS = tuple(np.linspace(-108.9, 108.9, 25).round(2).tolist())

PAD = 174.8  # top of the pad on the head's floor, at the right rear, where the thin cables are tied down
FLAT = (0, 1, 0)  # the nod servo's cables lie flat against the neck's right plate

# Which wire lies where in the bundle: across, over (see bundle.py), and where it leaves the tray's lip, in degrees from straight back
ROWS = {
    "head_yaw_servo_cable": (-4.25, 0.0, -119),
    "neck_ground": (-0.85, 0.0, -119),
    "regulator_minus": (1.7, 0.0, -38),
    "regulator_plus": (5.1, 0.0, -38),
    "sensor_cable": (1.7, 1.3, -38),  # the two thin cables lie on top of the regulator's wires. This one on ground: if the bundle got crushed, 12 V in it could kill the computer
    "servo_link": (5.1, 1.3, -38),
}
MIDDLE = 1.2  # mm from the parts to the middle of the bundle, with both its layers
LONG = 117.0  # mm of it hang loose between the front deck and the nod link
ON_DECK = (bundle.DECK[0], 0.0, bundle.DECK[1] + MIDDLE), (1, 0, 0)
ON_RAMP = (-29.6, 0.0, 162.4), (0.454, 0, 0.891)
OUT = 5.0 - INSIDE - 1  # mm from a socket to the first point of its cable. Halfway to the next one, still inside the plug's housing, it may begin to bend
SIDE = 15.9 + OUT  # how far to the right that is at the neck's and the nod servo's sockets


def deck(name: str) -> tuple:
    """Where a wire of the bundle comes to the tie on the front deck."""
    return (bundle.DECK[0] - 3, ROWS[name][0], bundle.DECK[1] + bundle.LIFT + ROWS[name][1])


def _window(name: str) -> tuple:
    """Where a wire has just left the tie at the tray's window, and which way it goes on."""
    a = np.radians(ROWS[name][2] - 4)
    return bundle.tied(*ROWS[name])[-1][1], (float(-np.sin(a)), float(-np.cos(a)), 0.0)


def _round_the_tray(name: str, wide: float, soft: float, more: float = 0, beside=()) -> Loose:
    """The loose loop that rolls along in the tray as the head turns. wide: mm from the cable's middle to its outer wires.
    more: mm it is longer than the guess."""
    across, over, angle = ROWS[name]
    (x, z), (forward, up) = bundle.ramp(bundle.TONGUE, over)
    guess = bundle.in_tray(across, over, angle + 4)
    long = float(np.linalg.norm(np.diff(guess, axis=0), axis=1).sum()) + more
    way = np.radians(angle + 4)
    arc = (bundle.CORNER[0] - across) * np.pi / 2 + 5  # mm until it lies in the tray
    return Loose(
        (TURN,), (TURNS,), "neck_yaw", ("neck_upper", (x, across, z), (forward, 0, up)), ("neck_yaw", bundle.tied(across, over, angle)[0][1], (float(-np.sin(way)), float(-np.cos(way)), 0.0)), long,
        (("neck_yaw", (), 0), ("neck_upper", (), 0), ("neck_yaw", ("neck_lower", "head"), 0.5)), tuple(map(tuple, guess)),
        box=((-48, -48, 160), (50, 50, 206)), step=0.5, piece=2.6, room=1.0, ends=1.0, soft=soft, flat=(3 / long, arc / long, bundle.faces, wide), upright=(arc / long, 1.0, wide, bundle.lies(across)), beside=beside, apart=1.2)  # fmt: skip


def _to_the_regulator(name: str, y: float, more: dict) -> Loose:
    """The loose bit across the head's tilting."""
    (x0, y0, z0), way = _window(name)
    return Loose(
        (TILT,), (TILTS,), "neck_yaw", ("neck_yaw", (x0, y0, z0), way), ("head", (-34, y, 190.2), (-1, 0, 0)), 70,
        (("neck_yaw", (), -0.9), ("head", (), 0), ("neck_yaw", ("neck_upper", "neck_lower"), 0)),
        ((x0, y0, z0), (x0 + 10 * way[0], y0 + 10 * way[1], z0), (-20, -42, z0 - 7), (-14, -46, z0 - 6), (-12, -47.5, 185), (-15, -47, 193), (-23, -46, 196), (-28, -48, 193), (-34, y, 190.2)),
        box=((-75, -85, 160), (40, -8, 236)), step=0.5, piece=1.6, room=2.2, soft=7.0, apart=2.0, count=80, flat=(0.04, 0.3, bundle.tied(*ROWS[name])[-1][2], 0.85, True), rooms=("computer",), **more)  # fmt: skip


def _to_the_floor(name: str, x: float, half: float, long: float, more: dict) -> Loose:
    """A thin cable's loose bit across the head's tilting, from the tray's window to the tie on the head's floor."""
    (x0, y0, z0), way = _window(name)
    return Loose(
        (TILT,), (TILTS,), "neck_yaw", ("neck_yaw", (x0, y0, z0), way), ("head", (x, -60, PAD + 0.6), (0, -1, 0)), long,
        (("neck_yaw", (), 0), ("head", (), 0), ("neck_yaw", ("neck_upper", "neck_lower"), 0.6)),
        ((x0, y0, z0), (x0 + 8 * way[0], y0 + 8 * way[1], z0), (-14, -43, z0 - 1), (x + 5, -46, z0 - 6), (x + 3, -47, 166), (x, -49, 160), (x, -54, 162), (x, -56.5, 168), (x, -60, PAD + 0.6)),
        box=((-75, -85, 145), (40, -8, 236)), step=0.5, piece=1.6, room=1.4, soft=8.0, count=80, flat=(0.03, 0.2, bundle.tied(*ROWS[name])[-1][2], half, True), rooms=("computer",), apart=2.0, **more)  # fmt: skip


RIBBON = "color camera's flat cable"  # not one of ours, but a loop goes round it
LOOPS = {
    "neck servo to nod servo": Loose(
        (LEAN,), (LEANS,), "trunk", ("trunk", (6, -SIDE, 76.7), (0, -1, 0)), ("neck_lower", (6, -SIDE, 142.7), (0, 1, 0)), 92,
        (("trunk", (), 0), ("neck_lower", (), 0), ("neck_lower", ("neck_upper", "neck_yaw", "head"), 0.5)),
        ((6, -SIDE, 76.7), (8, -23, 78), (12.5, -23, 84), (14, -22, 92), (11.5, -22, 104), (8, -22.5, 114), (4.5, -23.2, 122), (4, -24.5, 132), (5, -24.5, 138), (6, -22.5, 141.5), (6, -SIDE, 142.7)),
        box=((-75, -32, 68), (32, 24, 152)), step=0.5, room=((0, 2.3), (0.36, 2.3), (0.42, 0.95), (1, 0.95)), piece=2.0, soft=7.8, flat=(0.4, 0.93, FLAT, 1.55)),
    "nod servo to deck": Loose(
        (LEAN,), (LEANS,), "trunk", ("neck_lower", (-4, -SIDE, 142.7), (0, -1, 0)), ("trunk", deck("head_yaw_servo_cable"), (1, 0, 0)), 135,
        (("trunk", (), 0), ("neck_lower", (), 0), ("neck_lower", ("neck_upper", "neck_yaw", "head"), 0.5)),
        ((-4, -SIDE, 142.7), (-4, -22.5, 141.5), (-3, -24.5, 138), (-2, -24.5, 132), (-2.5, -23.2, 122), (-6.5, -22.5, 114), (-10, -22, 105), (-14, -21, 98), (-22, -17, 95), (-34, -12, 96), (-50, -8, 97), (-59, -5, 91), (-56, -4.25, 85.5), (-49, -4.25, 85.2)),
        box=((-75, -32, 68), (32, 24, 152)), step=0.5, room=((0, 0.95), (0.36, 0.95), (0.43, 2.4), (1, 2.4)), piece=2.0, flat=(0.05, 0.38, FLAT, 1.55), soft=7.8, beside=("neck servo to nod servo",), apart=4.6),
    "tray, regulator_plus": _round_the_tray("regulator_plus", 0.85, 6.7),
    "tray, regulator_minus": _round_the_tray("regulator_minus", 0.85, 6.7),
    "tray, head_yaw_servo_cable": _round_the_tray("head_yaw_servo_cable", 1.55, 6.5, 1.5),
    "tray, neck_ground": _round_the_tray("neck_ground", 0, 6.7),
    "tray to blank plug": Loose(  # on the right of the tilt servo, where the head leaves the most room as it tilts
        (TILT,), (TILTS,), "neck_yaw", ("neck_yaw", *_window("neck_ground")), ("head", (77 + 3.4, -7.4, 207.1), (-1, 0, 0)), 104,
        (("neck_yaw", (), 0), ("head", (), 0.3), ("neck_yaw", ("neck_upper", "neck_lower"), 0.6)),
        ((29, -32, 184.2), (35, -28.5, 184), (41, -28, 188), (47, -24, 194), (53, -23, 198), (62, -23, 199), (71, -23, 198), (78, -21, 196), (83, -16, 195), (86, -11, 197), (87, -8, 202), (85, -7.4, 206), (80.4, -7.4, 207.1)),
        box=((-46, -60, 164), (100, 30, 225)), step=0.5, piece=2.0, room=1.8, soft=7.0, count=100),
    "window to regulator_minus": _to_the_regulator("regulator_minus", -50.8, {}),
    "window to regulator_plus": _to_the_regulator("regulator_plus", -53.3, {"beside": ("window to regulator_minus",)}),
    "window to floor, sensor_cable": _to_the_floor("sensor_cable", -12.6, 1.2, 90, {"beside": (("window to regulator_minus", 2.4), ("window to regulator_plus", 3.4), ("tray to turn servo", 3.6))}),  # far from what carries 11.1 V
    "window to floor, servo_link": _to_the_floor("servo_link", -15.8, 0.8, 82, {"beside": ("window to regulator_minus", "window to regulator_plus", "window to floor, sensor_cable")}),
    "turn servo to tilt servo": Loose(  # through the channel under the front box of the turn and tilt link. Beside the box the bundle comes by on the left, and the head's floor when it tilts on the right
        (TILT,), (TILTS,), "neck_yaw", ("neck_yaw", (14.3, 5, 184.4 - OUT), (0, 0, -1)), ("head", (77 + OUT, 5, 207.1), (-1, 0, 0)), 108,
        (("neck_yaw", (), 0), ("head", (), 0.3), ("neck_yaw", ("neck_upper", "neck_lower"), 0.6)),
        ((14.3, 5, 182.3), (14.3, 5, 180), (15.5, 3.8, 177), (19, 2, 175.2), (24, -0.5, 174.9), (30, -2.5, 175.6), (41, -4, 175.6), (50, -4, 176), (60, -4, 177), (72, -3.5, 178.5), (80, -2, 181), (84.5, 0.5, 188), (85.5, 3, 197), (83.5, 5, 205), (79.1, 5, 207.1)),  # and up behind the depth camera's USB plug, on the right of the color camera's flat cable
        box=((-46, -48, 164), (96, 48, 222)), step=0.5, piece=2.0, room=((0, 1.7), (0.62, 1.7), (0.7, 2.0), (1, 2.0)), soft=6.2, count=100, flat=(0.12, 0.66, (0, 0, 1), 1.4), beside=(("tray to blank plug", 3.0), (RIBBON, 2.2))),
}  # fmt: skip
# The thin cables are tied to a pair of thick ones with thread every 2 cm, so that they roll along with it in the tray and
# the order stays. Tie it loosely: on their side of the pair the way is 5 mm longer with the head turned to one side than
# to the other. Name: the pair's loop. How far they lie above its middle is in ROWS
RIDES = {"tray, sensor_cable": "tray, regulator_minus", "tray, servo_link": "tray, regulator_plus"}
LEADS = {
    "tray to turn servo": Lead("neck_yaw", _window("head_yaw_servo_cable")[0], _window("head_yaw_servo_cable")[1], "head_yaw_servo.a", None, ((-46, -48, 164), (60, 48, 200)), ("neck_upper", "neck_lower", "head"), count=200, beside=("turn servo to tilt servo",),  # in a bow round the corner of the front box
                               flat=(((32, -30, 185), (33, -26, 181), (30, -21, 177.5), (25, -15, 176), (19, -9, 175.3), (15, -5.8, 176.5)), 60, 1.55, bundle.tied(*ROWS["head_yaw_servo_cable"])[-1][2])),
}  # fmt: skip


# ---------------------------------------------------------------- the bundle's loose loop
class Across:
    """A field as a flat bundle sees it that only moves in the plane y = 0: the least room anywhere across its width."""

    def __init__(self, field, half=7.0):
        self.field, self.sides = field, np.linspace(-half, half, 7)

    def all(self, points: np.ndarray) -> np.ndarray:
        return np.stack([self.field.at(points + [0, y, 0]) for y in self.sides])

    def at(self, points: np.ndarray) -> np.ndarray:
        return self.all(points).min(0)

    def slope(self, points: np.ndarray) -> np.ndarray:
        y = self.sides[self.all(points).argmin(0)]
        return self.field.slope(points + np.column_stack([0 * y, y, 0 * y])) * [1, 0, 1]


def _tilt_there(lean: float, nod: float) -> float:
    """How far the head may tilt there at most, by the rules in joints.head_may()."""
    both = lean + nod
    return max(0.0, min(30, 60 - abs(nod), 2 * (30 - both), (55 + both) / 2))


def solve_bundle() -> dict:
    """The middle of the bundle, as the trunk sees it. A joint's pose that the software doesn't allow gets a shape too, because those next to it are mixed with it."""
    import joints
    from check import between, length
    from lead_wire import rod, spread, tightest

    box = (-95, -9, 78), (35, 9, 200)
    solid = {body: Across(field(body, *box, 0.5)) for body in ("trunk", "neck_lower", "neck_upper")}
    turning = tuple(np.linspace(-108.9, 108.9, 19))
    passing = {most: Across(field("neck_upper", *box, 1.0, ("neck_yaw", "head"), tuple(Pose(head_yaw=turn, head_roll=tilt) for turn in turning for tilt in np.linspace(-most, most, 5)))) for most in (6, 15, 22, 30)}
    (start, first), (end, last) = ON_DECK, ON_RAMP
    x = start[0]
    guess = [start, (x + 14, 0, 85.6), (-26, 0, 88), (-19, 0, 97), (-20, 0, 108), (-31, 0, 124), (-36, 0, 138), (-31.5, 0, 155), end]
    guess = spread(np.array(guess, float), round(LONG / 2.8) + 1)
    far = np.minimum(np.arange(len(guess)), np.arange(len(guess))[::-1]) * LONG / (len(guess) - 1)
    shapes, told = {}, []
    for at in sorted(((lean, nod) for lean in LEANS for nod in NODS if -57 <= lean + nod <= 34), key=lambda at: abs(at[0]) + abs(at[1])):
        moved = joints.pose({LEAN: at[0], NOD: at[1]})
        head = [("neck_upper", passing[next(most for most in passing if most >= _tilt_there(*at) - 0.01)], 0.8)] if joints.head_may(*at, 0) else []  # it never gets into the others
        views = [(seen, *between(moved[body], moved["trunk"]), more) for body, seen, more in (("trunk", solid["trunk"], 0.2), ("neck_lower", solid["neck_lower"], 0.4), ("neck_upper", solid["neck_upper"], 0.2), *head)]
        turn, shift = between(moved["trunk"], moved["neck_upper"])
        near = min(shapes, key=lambda other: np.hypot(other[0] - at[0], other[1] - at[1]), default=None)
        line = guess.copy() if near is None else shapes[near].copy()
        share = np.linspace(0, 1, len(line))[:, None]
        line = line + share * (turn @ np.array(end) + shift - line[-1])
        line = rod(line, first, turn @ np.array(last), LONG, np.minimum(1.6, 0.4 + 0.5 * far), views, soft=7.2)
        shapes[at] = line
        if joints.head_may(*at, 0):
            told.append((at, tightest(line), min(float(seen.at(line[3:-3] @ turn.T + shift).min()) for seen, turn, shift, _ in views), length(line)))
    (bend, a), (room, b) = min((t[1], t[0]) for t in told), min((t[2], t[0]) for t in told)
    if "--each" in sys.argv:
        for at, bent, free, long in sorted(told):
            print(tidy(at), f"bend {bent:.1f}, room {free:.1f}, {long:.1f} mm")
    print(f"bundle: tightest bend {bend:.1f} mm at {tidy(a)}, least room {room:.1f} mm at {tidy(b)}, length off by {max(abs(t[3] - LONG) for t in told):.1f} mm, {len(told)} poses", flush=True)
    grid = [[shapes.get((lean, nod)) for nod in NODS] for lean in LEANS]
    while any(shape is None for row in grid for shape in row):  # go straight on from the shapes beside it
        for i, j in [(i, j) for i in range(len(LEANS)) for j in range(len(NODS)) if grid[i][j] is None]:
            for di, dj in ((-1, -1), (1, 1)):
                if 0 <= i + di < len(LEANS) and 0 <= j + dj < len(NODS) and all(shape is not None for shape in (grid[i + di][j], grid[i][j + dj], grid[i + di][j + dj])):
                    grid[i][j] = grid[i + di][j] + grid[i][j + dj] - grid[i + di][j + dj]
                    break
    return {"joints": (LEAN, NOD), "on": "trunk", "angles": (LEANS, NODS), "points": [shape.round(2).tolist() for row in grid for shape in row]}


# ---------------------------------------------------------------- the thin cables on top of the thick ones
def ride(name: str) -> dict:
    """A thin cable's loop in the tray: its pair's, moved over to the side that lies up on the post and inside in the roll."""
    from lead_wire import tightest

    pair, over = RIDES[name], ROWS[name.removeprefix("tray, ")][1]
    (told,) = get(pair, on="neck_upper")  # on the nod link's post it is easy to say which way is up
    shapes = []
    for shape, known in zip(np.array(told.shapes), _known()[pair]["points"]):
        along = np.gradient(shape, axis=0)
        along /= np.linalg.norm(along, axis=1)[:, None]
        up = np.abs(along[:, 2:]) ** 2 * bundle.faces(shape) + np.cross((0, 0, 1), along)
        up -= along * (up * along).sum(1)[:, None]
        moved = shape + over * up / np.linalg.norm(up, axis=1)[:, None]
        turn, shift = _onto(shape, np.array(known))
        shapes.append(moved @ turn.T + shift)
    print(f"{name}: tightest bend {min(map(tightest, shapes)):.1f} mm", flush=True)
    return _known()[pair] | {"points": [shape.round(2).tolist() for shape in shapes]}


def _onto(here: np.ndarray, there: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The turn and the shift that bring the same points from one body to another."""
    a, b = here.mean(0), there.mean(0)
    u, _, v = np.linalg.svd((here - a).T @ (there - b))
    turn = v.T @ np.diag([1, 1, np.sign(np.linalg.det(v.T @ u.T))]) @ u.T
    return turn, b - turn @ a


class Pose(dict):
    """A pose that can be told from others, so that a field for it is only made once."""

    def __hash__(self):
        return hash(tuple(sorted(self.items())))


# ---------------------------------------------------------------- handing them to the robot
def get(name: str, first=0, last=0, thin=None, on=None) -> tuple:
    """One of the ways, for a wire's `via`, from point `first` on and without the `last` ones. thin: the way a flat cable's
    thin side faces. on: tell it on this body instead of its own."""
    one = _known().get(name)
    if not one:  # not found yet
        return ()
    shapes = [np.array(shape)[first : len(shape) - last] for shape in one["points"]]
    if on:
        import joints
        from check import between

        for number, angle in enumerate(one["angles"][0]):
            moved = joints.pose({one["joints"][0]: angle})
            turn, shift = between(moved[on], moved[one["on"]])
            shapes[number] = shapes[number] @ turn.T + shift
    shapes = [tuple(tuple(round(float(value), 2) for value in point) for point in shape) for shape in shapes]
    if "joints" in one:
        return (Loop(tuple(one["joints"]), on or one["on"], tuple(map(tuple, one["angles"])), tuple(shapes), thin),)
    if "thin" in one:
        return tuple((one["on"], point, tuple(way)) for point, way in zip(shapes[0], one["thin"][first:]))
    return tuple((one["on"], point, thin) if thin else (one["on"], point) for point in shapes[0])


def flat_in_the_middle(name: str, first: int, last: int) -> tuple:
    """One of the loose bits that lie flat for a part of the way. Before and after that the cable twists."""
    if name not in _known():
        return ()
    count = len(_known()[name]["points"][0])
    a, b = lying(LOOPS[name], count)
    return (*get(name, first, count - a), *get(name, a, count - b, LOOPS[name].flat[2]), *get(name, b, last))


def _known() -> dict:
    return read(FILE)


def up_the_neck(name: str) -> tuple:
    """A wire of the bundle, from the tie on the front deck to where it leaves the tray."""
    across, over, angle = ROWS[name]
    off, one, shapes = bundle.LIFT + over - MIDDLE, _known().get("bundle"), []
    if not one:
        return ()
    for shape in np.array(one["points"], float):
        x, z = shape[:, 0], shape[:, 2]
        along = np.column_stack([np.gradient(x), np.gradient(z)])
        along /= np.linalg.norm(along, axis=1)[:, None]
        line = np.column_stack([x - off * along[:, 1], np.full(len(x), across), z + off * along[:, 0]])
        shapes.append(tuple(tuple(round(float(value), 2) for value in point) for point in line[2:-1]))
    x, y, z = deck(name)
    return (*(("trunk", (x + far, y, round(z, 2)), (0, 0, 1)) for far in (0, 3, 6)), Loop((LEAN, NOD), "trunk", tuple(map(tuple, one["angles"])), tuple(shapes)),
            *bundle.post(across, over), *_in_the_tray(name), *bundle.tied(across, over, angle))  # fmt: skip


def _in_the_tray(name: str) -> tuple:
    """The rolling loop. Its first bit lies on the nod link's post, so it is told on that. From where it no longer climbs, it stands on edge."""
    key = f"tray, {name}"
    if key not in _known():
        return ()
    (told,) = get(key, on="neck_upper")
    shapes = np.array(told.shapes)
    along = shapes[:, 2:] - shapes[:, :-2]
    along /= np.linalg.norm(along, axis=2)[:, :, None]
    a = int(np.flatnonzero((np.abs(along[:, :, 2]) < 0.15).all(0))[0]) + 1
    count, x, y = shapes.shape[1], *along[:, a - 1, :2].mean(0)
    edge = np.array([y, -x, 0]) / np.hypot(x, y)

    def bit(first, last, thin):
        return get(key, first, count - last, tuple(round(float(value), 3) for value in thin), "neck_upper")

    climbing = [bit(n, min(n + 3, a), bundle.faces(shapes[:, n : min(n + 3, a)].mean(0)).mean(0)) for n in range(1, a, 3)]
    return (*sum(climbing, ()), *bit(a, a + 2, edge), *get(key, a + 2, 1))


def way(wire: str) -> tuple | None:
    """The way of one of the neck's wires, from the front deck on. None for others."""
    if wire == "head_pitch_servo_cable":
        return flat_in_the_middle("neck servo to nod servo", 2, 2)
    if wire == "head_yaw_servo_cable":
        return (*flat_in_the_middle("nod servo to deck", 2, 1), *up_the_neck(wire), *get("tray to turn servo", 1, 1))
    if wire == "head_roll_servo_cable":
        return flat_in_the_middle("turn servo to tilt servo", 2, 2)
    if wire == "neck_ground":
        return (*up_the_neck(wire), *get("tray to blank plug", 1, 1))
    if f"window to floor, {wire}" in LOOPS:
        return (*up_the_neck(wire), *flat_in_the_middle(f"window to floor, {wire}", 1, 1), *(("head", (LOOPS[f"window to floor, {wire}"].end[1][0], y, PAD + 0.6), (0, 0, 1)) for y in (-60, -62, -64)))
    if wire in ROWS:
        return (*up_the_neck(wire), *flat_in_the_middle(f"window to {wire}", 1, 0))
    return None


def ribbon() -> dict:
    """The color camera's flat cable where a loop comes near it, as one line that goes to and fro across it."""
    import head_cables

    laid = head_cables.camera_ribbon()
    far = np.r_[0, np.linalg.norm(np.diff(laid.points, axis=0), axis=1).cumsum()]
    near = far < 75
    across = np.cross(np.gradient(laid.points, axis=0), laid.thin)[near]
    across *= np.where(far[near] < head_cables.WIDE, 8, 5.75)[:, None] / np.linalg.norm(across, axis=1)[:, None]
    line = [point + side * out for n, (point, out) in enumerate(zip(laid.points[near], across)) for side in ((-1, 1) if n % 2 else (1, -1))]
    return {RIBBON: {"on": "head", "points": [np.array(line).round(2).tolist()]}}


def main():
    every = [*LOOPS, *RIDES, "bundle", *LEADS]
    for name in [name for name in every if name in sys.argv[1:]] or every:
        known = read(FILE) | ribbon()
        found = solve_bundle() if name == "bundle" else ride(name) if name in RIDES else solve(name, LOOPS[name], known) if name in LOOPS else solve_lead(name, LEADS[name], known)
        write(read(FILE) | {name: found}, FILE)  # read again: another one may have been found meanwhile


if __name__ == "__main__":
    main()
