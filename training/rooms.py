"""Furnished homes for the simulated robot to wander in, a different one for every number.

    uv run rooms.py 3      # look at home number 3, with Bob in it

A home is a living room and a bedroom with a doorway between them, made of simple shapes.
It has what is hard for a small walking robot: thin legs, a sofa and a bed with a gap under
them, cables, a rug's edge, a wall corner, a box, slippers, somebody's feet and a glass door.
Lengths are in metres.
"""

import sys
from dataclasses import dataclass, field, replace

import mujoco
import numpy as np

BOX = mujoco.mjtGeom.mjGEOM_BOX
CYLINDER = mujoco.mjtGeom.mjGEOM_CYLINDER
CAPSULE = mujoco.mjtGeom.mjGEOM_CAPSULE


@dataclass(frozen=True)
class Stuff:
    """What something is made of: its color, and how it looks to a sensor's infrared light.

    matte is the share of the light it scatters all around, and gloss what it reflects like
    a mirror, both against a perfectly white sheet. Rounded from measurements at 945 nm:
    https://zenodo.org/records/7467552
    """

    color: str
    matte: float
    gloss: float = 0.0


STUFF = {
    "wall paint": Stuff("#e3ded3", 0.86, 0.05),
    "parquet": Stuff("#c9b596", 0.68, 0.9),
    "light wood": Stuff("#c79a63", 0.68, 0.55),
    "brown veneer": Stuff("#7d5539", 0.63, 1.0),
    "black veneer": Stuff("#2a2624", 0.01, 1.0),
    "black metal": Stuff("#26282c", 0.01, 0.14),
    "steel": Stuff("#aab0b6", 0.035, 1.9),
    "green fabric": Stuff("#5f8268", 0.65),
    "grey fabric": Stuff("#7f868d", 0.30),
    "black foam": Stuff("#303236", 0.04),
    "white cotton": Stuff("#f1efe9", 0.86),
    "blue rug": Stuff("#5b7fa0", 0.80),
    "red rug": Stuff("#b06452", 0.80),
    "jeans": Stuff("#44597a", 0.76),
    "black rubber": Stuff("#25262a", 0.04),
    "cardboard": Stuff("#c39a68", 0.50, 0.12),
    "yellow plush": Stuff("#dcae4c", 0.75),
    "white plastic": Stuff("#efefec", 0.50, 0.9),
    "black plastic": Stuff("#222327", 0.027, 0.4),
    "tape": Stuff("#e08a3c", 0.50),
    "glass": Stuff("#a9c8d6", 0.0, 0.9),
    "nothing back": Stuff("#141416", 0.0),  # so dark, or so bright from the sun
}
LEGS = ("light wood", "black metal", "steel", "brown veneer")
FLOOR = "parquet"
# The same home with everything black or shiny, the hardest for these sensors to see
DARK = {
    "light wood": "black metal", "brown veneer": "steel", "green fabric": "black foam",
    "grey fabric": "black foam", "cardboard": "black plastic", "white plastic": "black plastic",
    "red rug": "black rubber", "blue rug": "black rubber", "yellow plush": "black foam",
}

OPEN_FLOOR = 0.35  # how far from everything the robot starts


@dataclass(frozen=True)
class Thing:
    kind: str  # what we call it when the robot bumps into it
    shape: int
    stuff: str
    at: tuple  # its middle
    half: tuple  # half its size, as MuJoCo wants it
    turn: float = 0.0  # rad about the vertical
    lying: bool = False  # a capsule along the floor instead of upright

    @property
    def width(self) -> float:
        """How thin it looks, for things like legs and cables."""
        return 2 * (self.half[0] if self.shape != BOX else sorted(self.half)[1])


@dataclass
class Home:
    things: list[Thing] = field(default_factory=list)
    footprints: list[tuple] = field(default_factory=list)  # x, y, half sizes and turn
    standing: tuple | None = None  # the person's footprint, one of these
    size: tuple = (0, 0, 0, 0)  # the outer walls: from x, to x, from y, to y
    start: tuple = (0, 0, 0)  # x, y and where the robot faces
    below: float = 0.0  # how far under the robot the floor is, when it stands on something

    def put(self, parts: list[Thing], x: float, y: float, turn: float):
        """Moves a piece of furniture, drawn around 0, 0, to its place."""
        c, s = np.cos(turn), np.sin(turn)
        for part in parts:
            px, py, pz = part.at
            at = (x + c * px - s * py, y + s * px + c * py, pz)
            self.things.append(replace(part, at=at, turn=part.turn + turn))

    def free(self, x: float, y: float, half_x: float, half_y: float, turn: float) -> bool:
        """Whether a rectangle this big stands clear of the furniture."""
        corners = rectangle(x, y, half_x, half_y, turn)
        return not any(overlap(corners, rectangle(*other)) for other in self.footprints)


def rectangle(x, y, half_x, half_y, turn) -> np.ndarray:
    c, s = np.cos(turn), np.sin(turn)
    corners = np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]]) * (half_x, half_y)
    return corners @ np.array([[c, s], [-s, c]]) + (x, y)


def overlap(a: np.ndarray, b: np.ndarray) -> bool:
    """Two rectangles overlap unless a line along one of their sides keeps them apart."""
    for corners in (a, b):
        for side in (corners[1] - corners[0], corners[2] - corners[1]):
            across = np.array([-side[1], side[0]])
            if (a @ across).max() < (b @ across).min() or (b @ across).max() < (a @ across).min():
                return False
    return True


# --- The furniture, each piece around 0, 0 with its front towards x


def legs(kind, stuff, thick, height, half_x, half_y, round_ones, bottom=0.0):
    shape = CYLINDER if round_ones else BOX
    up = (height - bottom) / 2
    half = (thick / 2, up, 0) if round_ones else (thick / 2, thick / 2, up)
    return [
        Thing(kind, shape, stuff, (x, y, bottom + up), half)
        for x in (-half_x, half_x)
        for y in (-half_y, half_y)
    ]


def table(rng):
    half_x, half_y, stuff = rng.uniform(0.35, 0.42), rng.uniform(0.55, 0.75), rng.choice(LEGS)
    thick = rng.uniform(0.03, 0.04)
    top = Thing("table", BOX, "light wood", (0, 0, 0.73), (half_x, half_y, 0.015))
    feet = legs("table", stuff, thick, 0.715, half_x - 0.04, half_y - 0.04, rng.random() < 0.5)
    return [top, *feet], (half_x, half_y)


def chair(rng, stuff, thick):
    seat = Thing("chair", BOX, "light wood", (0, 0, 0.455), (0.2, 0.2, 0.012))
    back = Thing("chair", BOX, "light wood", (-0.19, 0, 0.75), (0.01, 0.19, 0.12))
    parts = [seat, back, *legs("chair", stuff, thick, 0.445, 0.18, 0.18, True)]
    if rng.random() < 0.3:  # bars between the legs
        parts += [
            Thing("chair", BOX, stuff, (0, y, 0.17), (0.18, 0.008, 0.008)) for y in (-0.18, 0.18)
        ]
    return parts, (0.2, 0.2)


def sofa(rng):
    half_y, gap = rng.uniform(0.8, 1.0), rng.uniform(0.06, 0.16)
    stuff = rng.choice(["green fabric", "grey fabric", "black foam"], p=[0.45, 0.4, 0.15])
    up = (0.42 - gap) / 2
    return [
        Thing("sofa", BOX, stuff, (0, 0, gap + up), (0.42, half_y, up)),
        Thing("sofa", BOX, stuff, (-0.33, 0, 0.6), (0.09, half_y, 0.18)),
        Thing("sofa", BOX, stuff, (0, half_y - 0.08, 0.49), (0.42, 0.08, 0.07)),
        Thing("sofa", BOX, stuff, (0, 0.08 - half_y, 0.49), (0.42, 0.08, 0.07)),
        *legs("sofa", "brown veneer", 0.045, gap, 0.36, half_y - 0.08, True),
    ], (0.42, half_y)


def bed(rng):
    half_y, gap = rng.uniform(0.7, 0.8), rng.uniform(0.18, 0.30)
    stuff = rng.choice(["light wood", "black veneer", "brown veneer"])
    return [
        Thing("bed", BOX, stuff, (0, 0, gap + 0.05), (1.0, half_y, 0.05)),
        Thing("bed", BOX, "white cotton", (0, 0, gap + 0.19), (0.97, half_y - 0.03, 0.09)),
        Thing("bed", BOX, "yellow plush", (-0.75, 0, gap + 0.32), (0.18, half_y - 0.2, 0.05)),
        *legs("bed", stuff, 0.06, gap, 0.93, half_y - 0.07, False),
    ], (1.0, half_y)


def box(rng):
    half = tuple(rng.uniform(0.12, 0.22, 2))
    up = rng.uniform(0.08, 0.18)
    return [Thing("box", BOX, "cardboard", (0, 0, up), (*half, up))], half


def person(rng):
    apart = rng.uniform(0.1, 0.17)
    shoe = rng.choice(["black rubber", "white plastic"])
    parts = []
    for y in (-apart, apart):
        parts += [
            Thing("person", BOX, shoe, (0.05, y, 0.04), (0.14, 0.048, 0.04)),
            Thing("person", CYLINDER, "jeans", (0, y, 0.5), (0.06, 0.43, 0)),
        ]
    return parts, (0.19, apart + 0.05)


def slippers(rng):
    half = (0.13, 0.045, 0.025)
    return [
        Thing("slippers", BOX, "red rug", (rng.uniform(-0.04, 0.04), y, 0.025), half)
        for y in (-0.06, 0.06)
    ], (0.17, 0.11)


def rug(rng):
    half = (rng.uniform(0.5, 0.7), rng.uniform(0.7, 1.0))
    up = rng.uniform(0.003, 0.006)
    return [Thing("rug", BOX, rng.choice(["blue rug", "red rug"]), (0, 0, up), (*half, up))], half


def cable(rng):
    """A cable from a wall into the room, in a few bends."""
    x, y, way = 0.0, 0.0, 0.0
    stuff, thick = rng.choice(["white plastic", "black plastic"]), rng.uniform(0.0025, 0.004)
    parts = []
    for _ in range(rng.integers(4, 7)):
        long, way = rng.uniform(0.2, 0.4), way + rng.uniform(-0.7, 0.7)
        middle = (x + np.cos(way) * long / 2, y + np.sin(way) * long / 2, thick)
        parts.append(Thing("cable", CAPSULE, stuff, middle, (thick, long / 2, 0), way, lying=True))
        x, y = x + np.cos(way) * long, y + np.sin(way) * long
    return parts


# --- The home


def make_home(
    number: int, tape: bool = False, dark: bool = False, sun: bool = False, rugs: float = 0.0,
    sills: float = 0.0,
) -> Home:
    """Home number `number`, always the same one. tape puts a strip across the glass door,
    dark makes everything black or shiny, sun puts patches of light on the floor in which a
    depth camera sees nothing, rugs makes all of them this high, and sills puts a hard one this
    high into the doorway."""
    rng = np.random.default_rng([number, 2026])
    home = Home()
    living, sleeping = rng.uniform(3.6, 4.6), rng.uniform(2.9, 3.4)
    deep = rng.uniform(3.4, 4.2)
    west, east, south, north = -living, sleeping, -deep / 2, deep / 2
    home.size = (west, east, south, north)

    def wall(from_x, to_x, from_y, to_y, kind="wall", stuff="wall paint", low=0.0, high=2.4):
        middle = ((from_x + to_x) / 2, (from_y + to_y) / 2, (low + high) / 2)
        half = ((to_x - from_x) / 2, (to_y - from_y) / 2, (high - low) / 2)
        home.things.append(Thing(kind, BOX, stuff, middle, half))
        home.footprints.append((*middle[:2], *half[:2], 0.0))

    # The outer walls, with a glass door to the garden in the south wall of the living room.
    glass = rng.uniform(0.8, 1.3)
    hinge = rng.uniform(west + 0.5, -glass - 0.5)
    wall(west - 0.1, west, south - 0.1, north + 0.1)
    wall(east, east + 0.1, south - 0.1, north + 0.1)
    wall(west, east, north, north + 0.1)
    wall(west, hinge, south - 0.1, south)
    wall(hinge + glass, east, south - 0.1, south)
    # Every other home has a door with a frame at the bottom, the others glass to the floor.
    frame = 0.05 if number % 2 else 0.005
    wall(hinge, hinge + glass, south - 0.06, south - 0.05, "glass door", "glass", frame)
    wall(hinge, hinge + glass, south - 0.08, south - 0.03, "glass door", "white plastic", 0, frame)
    if tape:
        wall(hinge, hinge + glass, south - 0.05, south - 0.049, "glass door", "tape", 0.12, 0.3)

    # The wall between the rooms, with the doorway, and a pillar in a corner.
    door = rng.uniform(0.7, 0.9)
    beside = rng.uniform(south + 0.4, north - 0.4 - door)
    wall(-0.05, 0.05, south, beside, "doorway")
    wall(-0.05, 0.05, beside + door, north, "doorway")
    deep_x, deep_y = rng.uniform(0.3, 0.6, 2)
    wall(west, west + deep_x, north - deep_y, north, "wall corner")
    home.footprints.append((0, beside + door / 2, 0.45, door / 2, 0.0))  # keep the doorway free
    home.footprints.append((hinge + glass / 2, south + 0.2, glass / 2, 0.2, 0.0))

    def place(piece, x_range, y_range, turns, gap=0.05):
        """Puts a piece of furniture somewhere in this range where nothing else stands."""
        parts, (half_x, half_y) = piece
        for _ in range(60):
            x, y, turn = rng.uniform(*x_range), rng.uniform(*y_range), turns()
            if home.free(x, y, half_x + gap, half_y + gap, turn):
                home.put(parts, x, y, turn)
                home.footprints.append((x, y, half_x, half_y, turn))
                return x, y, turn

    def anywhere():
        return rng.uniform(-np.pi, np.pi)

    # The living room
    back = west + 0.42 + rng.uniform(0.02, 0.1)
    place(sofa(rng), (back, back), (south + 1.05, north - 1.05 - deep_y), lambda: 0.0, 0.0)
    middle_x, middle_y = (west + 1.0, -0.6), (south + 0.6, north - 0.6)
    spot = place(table(rng), middle_x, middle_y, lambda: rng.choice([0, np.pi / 2]))
    if spot:
        x, y, turn = spot
        stuff, thick = rng.choice(LEGS), rng.uniform(0.02, 0.03)
        for side in (0, np.pi):
            for along in rng.choice([-0.35, 0.3], rng.integers(1, 3), replace=False):
                out = rng.uniform(0.35, 0.75)  # tucked in, or pulled out
                seat = turn + side + np.pi
                cx = x - np.cos(seat) * out - np.sin(seat) * along
                cy = y - np.sin(seat) * out + np.cos(seat) * along
                parts, half = chair(rng, stuff, thick)
                seat += rng.normal(0, 0.2)
                if west + 0.3 < cx < -0.35 and south + 0.3 < cy < north - 0.3:
                    home.put(parts, cx, cy, seat)
                    home.footprints.append((cx, cy, *half, seat))
    inside_x, inside_y = (west + 0.3, -0.3), (south + 0.3, north - 0.3)
    place(box(rng), inside_x, inside_y, anywhere)
    if place(person(rng), inside_x, inside_y, anywhere):
        home.standing = home.footprints[-1]

    # The bedroom
    head = rng.choice([-1, 1])  # the bed's head is at the north or south wall
    y = head * (deep / 2 - 1.05)
    place(bed(rng), (1.5, sleeping - 0.85), (y, y), lambda: -head * np.pi / 2, 0.0)
    place(slippers(rng), (0.3, sleeping - 0.3), inside_y, anywhere)
    if rng.random() < 0.5:
        place(box(rng), (0.3, sleeping - 0.3), inside_y, anywhere)

    # Flat things, wherever they fall
    parts, _ = rug(rng)
    if rugs:
        parts = [replace(parts[0], at=(0, 0, rugs / 2), half=(*parts[0].half[:2], rugs / 2))]
    home.put(parts, rng.uniform(west + 1.2, -1.0), rng.uniform(-0.6, 0.6), rng.normal(0, 0.1))
    home.put(cable(rng), rng.uniform(west + 0.5, -0.5), north, -np.pi / 2)
    home.put(cable(rng), east, rng.uniform(south + 0.5, north - 0.5), np.pi)
    if sills:
        at, half = (0, beside + door / 2, sills / 2), (0.03, door / 2, sills / 2)
        home.things.append(Thing("sill", BOX, "light wood", at, half))
    if sun:  # through the glass door, and through a window in the bedroom
        for x, y in ((hinge + glass / 2, south + 0.9), (sleeping / 2, 0)):
            patch = Thing("sunlight", BOX, "nothing back", (0, 0, 0.0005), (0.25, 0.5, 0.0005))
            home.put([patch], x, y, 0.3)

    for _ in range(1000):
        x, y = rng.uniform(west + 0.4, -0.4), rng.uniform(*inside_y)
        if home.free(x, y, OPEN_FLOOR, OPEN_FLOOR, 0):
            home.start = (x, y, anywhere())
            if dark:
                home.things = [replace(t, stuff=DARK.get(t.stuff, t.stuff)) for t in home.things]
            return home
    return make_home(number + 100_000, tape, dark, sun, rugs, sills)  # no open floor left, so take another


# --- Things to fall off. The robot stands at height 0 and the floor is further down.

PLACES = ("small table", "table", "bed", "step", "stairs")
STAIR = 0.18, 0.26  # height and depth of a stair


def make_edge(place: str, number: int, dark: bool = False) -> Home:
    """Somewhere to fall off, always the same for the same number. dark makes the floor
    below it black, so that the depth camera sees nothing there."""
    rng = np.random.default_rng([number, PLACES.index(place), 5])
    stuff = str(rng.choice(["light wood", "brown veneer", "black veneer", "white plastic"]))
    sizes = {
        "small table": (0.45, 0.4, rng.uniform(0.42, 0.75)),
        "table": (rng.uniform(0.6, 0.9), rng.uniform(0.4, 0.5), rng.uniform(0.7, 0.76)),
        "bed": (1.0, rng.uniform(0.7, 0.8), rng.uniform(0.4, 0.55)),
        "step": (2.0, 2.0, rng.uniform(0.08, 0.2)),
        "stairs": (2.0, 2.0, 6 * STAIR[0]),
    }
    long, wide, below = sizes[place]
    home = Home(size=(-long, long, -wide, wide), below=below)
    if place == "bed":
        stuff = "white cotton"
    elif place in ("step", "stairs"):
        stuff = FLOOR

    def ground(from_x, to_x, from_y, to_y, high=0.0, kind="ground"):
        middle = ((from_x + to_x) / 2, (from_y + to_y) / 2, (high - below) / 2)
        half = ((to_x - from_x) / 2, (to_y - from_y) / 2, (high + below) / 2)
        home.things.append(Thing(kind, BOX, stuff, middle, half))

    if place != "stairs":
        ground(-long, long, -wide, wide)
    else:  # they start somewhere in the room and go down to the north, between two walls
        top, half = rng.uniform(0.0, 0.8), rng.uniform(0.4, 0.5)
        ground(-long, long, -wide, top)
        ground(-long, -half, top, wide)
        ground(half, long, top, wide)
        for i in range(1, 6):
            low = -i * STAIR[0]
            ground(-half, half, top + (i - 1) * STAIR[1], top + i * STAIR[1], low, "stair")
        for x in (-half - 0.05, half + 0.05):
            home.things.append(
                Thing("wall", BOX, "wall paint", (x, wide + 0.4, 1.2), (0.05, 0.4, 1.2))
            )
    if dark:
        home.things.append(Thing("dark floor", BOX, "nothing back", (0, 0, 0.001 - below),
                                 (long + 3, wide + 3, 0.001)))
    room = 0.22  # m that it starts from the edge, or more
    x, y = rng.uniform(-1, 1, 2) * (min(long, 1.2) - room, min(wide, 1.2) - room)
    if place == "stairs":
        y = rng.uniform(top - 1.2, top - room)
    home.start = (x, y, rng.uniform(-np.pi, np.pi))
    return home


def paint(spec: mujoco.MjSpec, stuff: str) -> str:
    if not spec.material(stuff):
        color = STUFF[stuff].color
        rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        spec.add_material(
            name=stuff,
            rgba=[*rgb, 0.25 if stuff == "glass" else 1],
            specular=0.6 if stuff in ("steel", "glass") else 0.1,
            shininess=0.6 if stuff in ("steel", "glass") else 0.1,
        )
    return stuff


def furnish(spec: mujoco.MjSpec, home: Home):
    """Puts the home into a simulated world. The parts are named after their number."""
    floor = spec.geom("floor")
    floor.pos = [0, 0, -home.below]
    feet = []
    if home.standing:
        feet = [spec.worldbody.add_body(name=f"foot {i}", mocap=True) for i in range(2)]
    person = [i for i, thing in enumerate(home.things) if thing.kind == "person"]
    for i, thing in enumerate(home.things):
        turned = np.array([np.cos(thing.turn / 2), 0, 0, np.sin(thing.turn / 2)])
        if thing.lying:
            tipped, both = np.array([np.sqrt(0.5), 0, np.sqrt(0.5), 0]), np.zeros(4)
            mujoco.mju_mulQuat(both, turned, tipped)
            turned = both
        body, at = spec.worldbody, thing.at
        if i in person:  # the feet can move, so each is a body of its own
            foot = person.index(i) // 2
            body, turned = feet[foot], [1, 0, 0, 0]
            at = (0.05 if thing.shape == BOX else 0.0, 0, thing.at[2])
            if thing.shape != BOX:
                body.pos = [*thing.at[:2], 0]
                body.quat = [np.cos(thing.turn / 2), 0, 0, np.sin(thing.turn / 2)]
        geom = body.add_geom(
            name=f"home {i}", type=thing.shape, pos=at, size=thing.half, quat=turned,
            material=paint(spec, thing.stuff), contype=1, conaffinity=0,
        )
        if thing.kind in ("ground", "stair", "dark floor"):  # as slippery as the floor
            geom.priority, geom.friction = floor.priority, floor.friction


class Stroll:
    """The person walks about: a few steps to another place, a pause, and on again. They
    look where they put their feet, so never on the robot, but often right next to it."""

    STEP, TAKES = 0.4, 0.45  # m and s
    KEEP_OFF = 0.36  # m from a foot to the robot's middle

    def __init__(self, home: Home, seed: int):
        self.rng = np.random.default_rng([seed, 11])
        self.home = Home(footprints=[one for one in home.footprints if one != home.standing])
        x, y, _, half_y, turn = home.standing
        self.apart = half_y - 0.05
        self.feet = [self.beside((x, y), turn, i) for i in range(2)]  # x, y and turn
        self.lift = [0.0, 0.0]
        self.steps, self.swing, self.pause = [], None, self.rng.uniform(1, 5)
        self.waited = 0.0  # s for the robot to get out of the way

    def beside(self, middle, turn, foot):
        side = self.apart * (-1, 1)[foot]
        return np.array([middle[0] - side * np.sin(turn), middle[1] + side * np.cos(turn), turn])

    def go_somewhere(self):
        self.at = (self.feet[0] + self.feet[1])[:2] / 2
        for _ in range(30):
            turn, far = self.rng.uniform(-np.pi, np.pi), self.rng.uniform(0.8, 2.5)
            ahead = np.array([np.cos(turn), np.sin(turn)])
            along = np.arange(0.2, far, 0.15)
            if all(self.home.free(*(self.at + a * ahead), 0.18, 0.18, turn) for a in along):
                stops = [*np.arange(self.STEP, far, self.STEP), far, far]
                self.steps = [(i % 2, self.beside(self.at + a * ahead, turn, i % 2))
                              for i, a in enumerate(stops)]
                return

    def tick(self, passed: float, robot: np.ndarray):
        if self.swing:
            foot, start, end, since = self.swing
            share = min(since / self.TAKES, 1.0)
            self.feet[foot] = start + share * (end - start)
            self.lift[foot] = 0.06 * np.sin(np.pi * share)
            self.swing = None if share == 1 else (foot, start, end, since + passed)
        elif self.steps:
            foot, end = self.steps[0]
            way = self.feet[foot][:2] + np.linspace(0, 1, 5)[:, None] * (end - self.feet[foot])[:2]
            if np.hypot(*(way - robot[:2]).T).min() > self.KEEP_OFF:
                self.steps.pop(0)
                now = self.feet[foot][2]  # turn the short way round
                end[2] = now + (end[2] - now + np.pi) % (2 * np.pi) - np.pi
                self.swing, self.waited = (foot, self.feet[foot].copy(), end, 0.0), 0.0
            else:
                self.waited += passed
                if self.waited > 2:  # then they rather go somewhere else
                    self.steps, self.waited = [], 0.0
        else:
            self.pause -= passed
            if self.pause < 0:
                self.pause = self.rng.uniform(2, 8)
                self.go_somewhere()

    def show(self, model: mujoco.MjModel, data: mujoco.MjData):
        for i in range(2):
            body = model.body(f"foot {i}").mocapid[0]
            x, y, turn = self.feet[i]
            data.mocap_pos[body] = x, y, self.lift[i]
            data.mocap_quat[body] = np.cos(turn / 2), 0, 0, np.sin(turn / 2)


class Busy(Stroll):
    """The same person, but they keep walking past the robot's feet, about six times as often."""

    def tick(self, passed: float, robot: np.ndarray):
        self.robot = np.array(robot[:2])
        if not self.steps and not self.swing:
            self.pause = min(self.pause, self.rng.uniform(0.3, 1.5))
        super().tick(passed, robot)

    def go_somewhere(self):
        self.at = (self.feet[0] + self.feet[1])[:2] / 2
        for _ in range(30):
            to = self.robot + self.rng.normal(0, 0.25, 2) - self.at
            turn = np.arctan2(to[1], to[0])
            far = max(float(np.hypot(*to)) + self.rng.uniform(-0.2, 0.8), 0.4)
            ahead = np.array([np.cos(turn), np.sin(turn)])
            if all(self.home.free(*(self.at + a * ahead), 0.18, 0.18, turn) for a in np.arange(0.2, far, 0.15)):
                stops = [*np.arange(self.STEP, far, self.STEP), far, far]
                self.steps = [(i % 2, self.beside(self.at + a * ahead, turn, i % 2)) for i, a in enumerate(stops)]
                return
        super().go_somewhere()


def stand_at(bob, x: float, y: float, facing: float, high: float = 0.0):
    """Puts the robot on its feet at this place, a little above the floor for the rug."""
    bob.reset()
    bob.data.qpos[:2] = x, y
    bob.data.qpos[2] += high + 0.015
    bob.data.qpos[3:7] = np.cos(facing / 2), 0, 0, np.sin(facing / 2)
    mujoco.mj_forward(bob.model, bob.data)


def main():
    import mujoco.viewer

    from sim import Bob, build_model, our_robot

    home = make_home(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    bob = Bob(build_model(our_robot(), lambda spec: furnish(spec, home)))
    stand_at(bob, *home.start)
    mujoco.viewer.launch(bob.model, bob.data)


if __name__ == "__main__":
    main()
