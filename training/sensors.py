"""What Bob's distance sensors would report in a simulated home, faults included.

ToF is the small one, ST's VL53L8CX: 8 x 8 zones, each about 5.6 degrees wide. DepthCamera
is the RealSense D421, which compares the pictures of two infrared cameras. Both follow
light through the home with MuJoCo's rays, from where the sensor really is at that moment,
so they sway with every step. Lengths are in metres and seconds.

Where the numbers come from:
  [ST]      VL53L8CX datasheet, https://www.st.com/resource/en/datasheet/vl53l8cx.pdf
  [Oxford]  a VL53L5CX, its older sister, measured on a robot arm, https://doi.org/10.3390/s26051639
  [ETH]     a VL53L5CX measured and flown on a small drone, https://arxiv.org/abs/2208.12624
  [duck]    the same kind of sensor on another small walking robot, in a home,
            https://github.com/pollen-robotics/microduck/blob/main/docs/design/mapping-design.md
  [D421]    https://www.realsenseai.com/wp-content/uploads/2026/02/D421-Datasheet-v1.4.pdf
  [D400]    its family's datasheet, https://www.realsenseai.com/wp-content/uploads/2026/03/RealSense-D400-Series-Datasheet-Mar-2026.pdf
  [tuning]  https://dev.realsenseai.com/docs/tuning-depth-cameras-for-best-performance
  [stereo]  four stereo cameras measured, https://arxiv.org/abs/2501.07421
"""

from dataclasses import dataclass

import mujoco
import numpy as np

from rooms import FLOOR, STUFF, Home, furnish
from sim import place_on

# Where they sit in the head, in mm from the robot's base point: forward, left and up. Of
# the depth camera it is the left lens, which its picture is seen from (DEPTH and LENSES in
# hardware/body/design/new_head.py). The robot has no small sensor, that one is for comparing.
PLACES = {"depth camera": (102.5, 25, 217), "small sensor": (102, 26.5, 196)}

GLOSSY = np.radians(6)  # how far from head-on a shiny surface still flashes back
FAR = 6.0  # nothing further away matters here


@dataclass
class Echo:
    """What each ray hit."""

    what: np.ndarray  # number of the thing, 0 is the floor
    distance: np.ndarray  # inf where it hit nothing
    shine: np.ndarray  # share of the light that comes back, against a white sheet
    width: np.ndarray  # how thin the thing is


class World:
    """The home as light sees it. Light goes through glass, so glass is looked at separately."""

    def __init__(self, home: Home):
        spec = mujoco.MjSpec()
        spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0, 0, 1])
        furnish(spec, home)
        for geom in spec.geoms:
            geom.group = 1 if geom.material == "glass" else 0
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)
        mujoco.mj_forward(self.model, self.data)
        # By name, because MuJoCo puts what can move, like the person, behind everything else.
        things = {f"home {i}": thing for i, thing in enumerate(home.things)}
        things = [things.get(self.model.geom(i).name) for i in range(self.model.ngeom)]
        stuff = [STUFF[thing.stuff if thing else FLOOR] for thing in things]
        self.matte = np.array([one.matte for one in stuff])
        self.gloss = np.array([one.gloss for one in stuff])
        self.width = np.array([thing.width if thing else FAR for thing in things])

    def look(self, start: np.ndarray, ways: np.ndarray, glass: bool = False) -> Echo:
        """Follow rays from one point along these unit vectors, to the first thing behind
        any glass, or only to the glass itself."""
        many = len(ways)
        what, distance = np.zeros(many, np.int32), np.zeros(many)
        normal = np.zeros(3 * many)
        groups = np.array([not glass, glass, 0, 0, 0, 0], np.uint8)
        mujoco.mj_multiRay(
            self.model, self.data, start.astype(float), ways.astype(float).ravel(), groups, True,
            -1, what, distance, normal, many, FAR,
        )
        head_on = np.abs(np.einsum("ij,ij->i", normal.reshape(-1, 3), ways)).clip(0, 1)
        flash = np.exp(-np.square(np.arccos(head_on) / GLOSSY))
        shine = self.matte[what] * head_on + self.gloss[what] * flash
        nothing = what < 0
        return Echo(
            what, np.where(nothing, np.inf, distance), np.where(nothing, 0, shine),
            self.width[what],
        )


def mount(spec: mujoco.MjSpec, name: str, down: float):
    """Fixes a sensor to the head, looking this many rad down."""
    spot = place_on(spec)("head_assembly", f"{name} view", PLACES[name])
    spot.add_site(name=name, quat=[np.cos(down / 2), 0, np.sin(down / 2), 0])


def fan(wide: float, tall: float, across: int, down: int, flat: bool) -> tuple:
    """Directions of a picture's pixels, x ahead, y left and z up, row by row from the top
    left. flat spaces them like a camera does, otherwise the angles are equal."""

    def spread(angle, many):
        edge = (np.arange(many) + 0.5) / many * 2 - 1
        return np.tan(angle / 2) * edge if flat else np.tan(angle / 2 * edge)

    return -spread(wide, across), -spread(tall, down)


def unit(left: np.ndarray, up: np.ndarray) -> np.ndarray:
    ways = np.stack([np.ones_like(left), left, up], axis=-1)
    return ways / np.linalg.norm(ways, axis=-1, keepdims=True)


class ToF:
    """ST's VL53L8CX, told to report the closest thing it finds in each zone."""

    RATE = 15  # pictures a second [ST]
    LATE = 0.06  # from the middle of the measurement until we have it [duck]
    VIEW = np.radians(45)  # [ST]
    ZONES = 8
    RAYS = 6  # each way in a zone, so a 25 mm leg can't slip through nearer than 1.5 m
    LIGHT_TIME = 0.04  # it measures this long, while the head keeps moving

    # How much light has to come back for a reading, as shine / distance squared, averaged
    # over the zone. The datasheet's figures: a 17 % gray sheet up to 2.45 m in the dark and
    # 1.15 m in daylight. On a real walking robot it did worse: half of all readings were
    # under 0.42 to 0.56 m, nine of ten under 1 m, and 21 to 50 % of the zones stayed empty
    # [duck]. ON_A_ROBOT comes closest to that in our homes (0.64 m, 1.05 m, 53 %).
    DARK, DAYLIGHT, ON_A_ROBOT = 0.028, 0.13, 0.4
    PULSE = 0.3  # two things in a zone closer together than this read as one, in between
    LOST = 0.06  # share of readings it throws out for no visible reason [Oxford]

    def __init__(self, rng: np.random.Generator, need: float = ON_A_ROBOT, glass: bool = True):
        # Glass flashes back 90 % of the light head-on and 2.5 % at 10 degrees (see STUFF), so
        # it shows in the one zone that looks at it squarely, if there is one.
        self.rng, self.need, self.glass = rng, need, glass
        self.left, self.up = fan(self.VIEW, self.VIEW, self.ZONES, self.ZONES, flat=False)
        self.beams = unit(*np.meshgrid(self.left, self.up)).reshape(-1, 3)
        # One sensor differs from the next: 1 cm or so and 2 % after calibration [Oxford].
        self.offset, self.scale = rng.normal(0, 0.008), rng.normal(1, 0.015)

    def read(self, world: World, poses: list) -> np.ndarray:
        """Distance per zone, or nan. poses are (place, 3 x 3 turn) during the measurement."""
        zones, rays, rng = self.ZONES, self.RAYS, self.rng
        zone = self.VIEW / zones
        # Rays spread over each zone, shifted a little every time, shared out over the poses.
        inside = (np.arange(rays) + rng.random((2, zones * zones, rays))) / rays - 0.5
        column, row = np.meshgrid(np.arange(zones), np.arange(zones))
        middle = np.stack([column.ravel(), row.ravel()]) - (zones - 1) / 2
        angles = -(middle[:, :, None] + inside) * zone
        left = np.repeat(np.tan(angles[0])[:, None, :], rays, 1).reshape(zones * zones, -1)
        up = np.repeat(np.tan(angles[1])[:, :, None], rays, 2).reshape(zones * zones, -1)
        ways = unit(left, up)
        distance, light = np.empty(left.shape), np.empty(left.shape)
        turns = np.add.outer(np.arange(rays), np.arange(rays)).ravel() % len(poses)
        for i, (place, turn) in enumerate(poses):
            some = np.s_[:, turns == i]
            echo = world.look(place, ways[some].reshape(-1, 3) @ turn.T)
            distance[some] = echo.distance.reshape(zones * zones, -1)
            light[some] = echo.shine.reshape(zones * zones, -1)
        if self.glass:
            place, turn = poses[-1]
            echo = world.look(place, ways.reshape(-1, 3) @ turn.T, glass=True)
            distance = np.hstack([distance, echo.distance.reshape(zones * zones, -1)])
            light = np.hstack([light, echo.shine.reshape(zones * zones, -1)])
        light = light / np.maximum(distance, 0.02) ** 2 / rays**2

        # Take the closest group of echoes. When it is too weak, try the next one.
        found = np.full(zones * zones, np.nan)
        need = self.need * rng.lognormal(0, 0.15, zones * zones)
        for _ in range(3):
            first = distance.min(1, keepdims=True)
            group = distance < first + self.PULSE
            strength = np.where(group, light, 0).sum(1)
            with np.errstate(invalid="ignore", divide="ignore"):
                middle = np.where(group, light * np.minimum(distance, FAR), 0).sum(1) / strength
            good = np.isnan(found) & (strength > need)
            # Noise: 1 % of the distance, twice that when little light comes back [Oxford].
            spread = 0.002 + 0.01 * middle * (1 + np.sqrt(need / np.maximum(strength, 1e-9)))
            found = np.where(good, middle + rng.normal(size=len(found)) * spread, found)
            distance = np.where(group, np.inf, distance)
        found[rng.random(len(found)) < self.LOST] = np.nan
        return np.maximum(found * self.scale + self.offset, 0.02)


class DepthCamera:
    """RealSense D421 at 480 x 270, which it can do from the closest distance. It looks
    through glass: https://arxiv.org/abs/2608.29881 got a D435 past glass 1 time in 10.

    We work with blocks of 4 x 4 pixels, like the software on the robot would."""

    LATE = 0.06
    WIDE, TALL = np.radians(75), np.radians(50)  # [D421]
    PIXELS, BLOCK = (480, 270), 4
    BASELINE = 0.05  # between its two cameras [D421]
    CLOSEST = 0.15  # 20 cm at 640 x 480 [D421], and it shrinks with the picture [D400]
    MISMATCH = 0.08  # pixels: 0.05 to 0.1 on a good target [tuning], and it fits [stereo]
    MATCH = 5  # pixels: narrower things start to get lost, because it compares small patches
    HOLES = 0.01  # share of pixels without a reading on an easy surface [D400]
    DARK = 0.04  # shine that leaves half of the pixels empty. Our guess, no test found.
    PLAIN = 3.0  # m, how far its own light pattern helps on a plain wall [tuning]

    def __init__(self, rng: np.random.Generator, rate: int = 15):
        self.rng, self.RATE = rng, rate
        across, down = self.PIXELS[0] // self.BLOCK, self.PIXELS[1] // self.BLOCK
        self.shape = (down, across)
        left, up = np.meshgrid(*fan(self.WIDE, self.TALL, across, down, flat=True))
        self.focal = self.PIXELS[0] / 2 / np.tan(self.WIDE / 2)  # in pixels
        self.beams = unit(left, up).reshape(-1, 3)
        self.along = self.beams[:, 0]  # depth is measured straight ahead, not along the ray
        self.column = np.tile((np.arange(across) + 0.5) * self.BLOCK, (down, 1))
        # Its right eye never sees what is close at the left edge, so nothing there means
        # nothing. This is that strip for everything beyond 25 cm.
        self.sure = self.column.ravel() > self.focal * self.BASELINE / 0.25
        # One surface matches better than the next, all the time, so a hole stays a hole.
        self.luck = rng.lognormal(0, 0.7, 1000)

    def read(self, world: World, poses: list) -> np.ndarray:
        """Distance along each block's ray, or nan. It takes its picture in an instant."""
        rng, shape = self.rng, self.shape
        place, turn = poses[-1]
        shaken = self.beams + rng.uniform(-0.4, 0.4, self.beams.shape) * self.BLOCK / self.focal
        shaken /= np.linalg.norm(shaken, axis=1, keepdims=True)
        echo = world.look(place, shaken @ turn.T)
        depth = np.where(np.isfinite(echo.distance), echo.distance * self.along, FAR)

        # Dark, shiny and glancing surfaces, plain ones far away, and thin things stay empty.
        bright = np.square(echo.shine / self.DARK * self.luck[echo.what])
        seen = (1 - self.HOLES) * bright / (1 + bright)
        seen = seen / (1 + (depth / self.PLAIN / 1.5) ** 6)
        pixels = echo.width * self.focal / depth
        seen = seen * np.clip((pixels - 1) / (self.MATCH - 1), 0, 1)
        lost = rng.random(len(depth)) > seen
        lost |= (depth < self.CLOSEST) | ~np.isfinite(echo.distance)

        # The left camera's picture counts. What the right one can't see has no depth: a
        # strip at the left edge, and a shadow to the left of everything close [D400].
        shift = self.focal * self.BASELINE / depth.reshape(shape)
        other = self.column - shift
        nearest = np.minimum.accumulate(other[:, ::-1], axis=1)[:, ::-1]
        hidden = (other < 0) | (other > nearest + self.BLOCK)
        lost |= hidden.ravel()

        noise = rng.normal(size=len(depth)) * self.MISMATCH / (self.focal * self.BASELINE)
        depth = depth + noise * depth**2
        # At the edge of something close, a few pixels land between it and what is behind.
        picture = depth.reshape(shape)
        beside = np.roll(picture, 1, axis=1)
        between = (np.abs(picture - beside) > 0.1 * picture) & (rng.random(shape) < 0.15)
        picture = np.where(between, picture + rng.random(shape) * (beside - picture), picture)
        return np.where(lost, np.nan, picture.ravel() / self.along)
