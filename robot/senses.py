"""What the simulated robot senses while it wanders: pictures from its distance sensors, and
its own idea of where it is. Both come late and a little wrong, like on a real robot."""

import math
import sys
from collections import deque
from pathlib import Path

import numpy as np

from nearby import Sight, feet_of_gaps, wide_gaps

sys.path.append(str(Path(__file__).parent.parent / "training"))
from sensors import DepthCamera, ToF, World
from sim import JOINTS, TICK

MAKES = {"depth camera": DepthCamera, "small sensor": ToF}

# When it walks into something it keeps pushing: its body leans forward and the head is
# pressed back. Averaged over one left and one right step, neither happens on free floor.
STEPS = round(0.5 / TICK)
LEANING = 0.15  # rad. Walking freely it is 0.03, pushing against something about 0.16.
AT_LEAST = round(0.3 / TICK)  # so long, because a rug's edge makes it stumble for a moment
NECK = 0.02  # N·m in the servo at the bottom of the neck. Freely 0.16, pushing -0.21.

# Standing, its two knees carry at least 1.4 N·m. Held up in the air it is 0.1. While it
# still tries to walk up there, this can't tell.
KNEES = [JOINTS.index("left_knee"), JOINTS.index("right_knee")]
CARRIED = 0.5  # N·m
ANKLE = 0.0385  # m, how high the part a foot turns on is over the floor


class Senses:
    """Call tick() after every tick of the robot."""

    def __init__(self, bob, world: World, sensors: list[str], seed: int, options: dict):
        self.bob, self.world = bob, world
        self.rng = rng = np.random.default_rng([seed, 7])
        self.sensors = {name: MAKES[name](rng, **options.get(name, {})) for name in sensors}
        self.next = {name: rng.uniform(0, 1 / one.RATE) for name, one in self.sensors.items()}
        self.now = 0.0
        self.waiting = deque()  # pictures on their way: when they arrive, and the picture
        self.poses = deque(maxlen=4)

        # It counts its steps a bit long or short, and its compass creeps.
        self.stride = rng.normal(1, 0.05)
        self.creep = rng.normal(0, math.radians(1) / 60)  # rad/s
        # The head's angle is off by the play in the servos, and by how things are mounted.
        self.head_off = {name: rng.normal(0, math.radians(0.8), 2) for name in sensors}
        self.lean_off = np.zeros(2)  # and the lean the motion sensor reports wobbles
        self.body = deque(maxlen=STEPS)  # how it leans, and the load on its neck
        self.pressed = 0  # ticks since that began to look like pushing
        self.knees = deque(maxlen=round(0.4 / TICK))
        self.where = np.zeros(3)  # x, y and facing by its own count
        self.last = bob.position[:2], bob.heading

    def moved(self):
        place, facing = self.bob.position[:2], self.bob.heading
        step, turn = place - self.last[0], facing - self.last[1]
        turn = (turn + math.pi) % (2 * math.pi) - math.pi
        c, s = math.cos(self.last[1]), math.sin(self.last[1])
        ahead, left = c * step[0] + s * step[1], -s * step[0] + c * step[1]
        ahead, left = np.array([ahead, left]) * self.stride + self.rng.normal(0, 0.0004, 2)
        c, s = math.cos(self.where[2]), math.sin(self.where[2])
        self.where = self.where + [c * ahead - s * left, s * ahead + c * left,
                                   turn + self.creep * TICK]
        self.last = place, facing

    def tick(self) -> list[Sight]:
        """The pictures that have arrived by now."""
        self.now += TICK
        self.moved()
        neck = self.bob.data.actuator("neck_pitch").force[0]
        self.body.append((-self.bob.sense()[1][0], neck))
        lean, neck = np.mean(self.body, axis=0)
        pressed = len(self.body) == STEPS and (lean > LEANING or neck < NECK)
        self.pressed = self.pressed + 1 if pressed else 0
        self.knees.append(np.abs(self.bob.data.actuator_force[self.bob.ctrl][KNEES]).sum())
        self.lean_off += -self.lean_off * TICK / 0.5 + self.rng.normal(0, math.radians(0.12), 2)
        sites = {name: self.bob.data.site(name) for name in self.sensors}
        self.poses.append({
            name: (site.xpos.copy(), site.xmat.reshape(3, 3).copy()) for name, site in sites.items()
        } | {"robot": (self.bob.position, self.bob.heading, self.where, self.floor())})
        for name, sensor in self.sensors.items():
            if self.now >= self.next[name]:
                self.next[name] += 1 / sensor.RATE
                self.waiting.append((self.now + sensor.LATE, self.picture(name, sensor)))
        arrived = [sight for when, sight in self.waiting if when <= self.now]
        self.waiting = deque(one for one in self.waiting if one[0] > self.now)
        return arrived

    def pushing(self) -> bool:
        """Whether it feels like it is walking against something."""
        return self.pressed >= AT_LEAST

    def floor(self) -> float:
        """How high the floor is that it stands on, by its lower foot."""
        return min(self.bob.data.xpos[foot][2] for foot in self.bob.feet) - ANKLE

    def lifted(self) -> bool:
        """Whether nothing presses on its feet, so somebody carries it."""
        return len(self.knees) == self.knees.maxlen and np.mean(self.knees) < CARRIED

    def picture(self, name: str, sensor) -> Sight:
        reach = sensor.read(self.world, [pose[name] for pose in list(self.poses)[-3:]])
        # Where the robot thinks the sensor was. It may be one tick off about when that was.
        pose = self.poses[-1 - (self.rng.random() < 0.5) * (len(self.poses) > 1)]
        (place, turn), (middle, facing, where, floor) = pose[name], pose["robot"]
        c, s = math.cos(facing), math.sin(facing)
        level = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        nod, tilt = self.head_off[name] + self.lean_off
        wrong = np.array([[1, 0, nod], [0, 1, -tilt], [-nod, tilt, 1]])
        start = wrong @ level @ (place - [*middle[:2], floor])
        dense = name == "depth camera"
        gaps = blank = None
        if dense:
            empty = np.isnan(reach).reshape(sensor.shape)
            blank = wide_gaps(empty).ravel() & sensor.sure
            gaps = feet_of_gaps(empty).ravel() & sensor.sure
        return Sight(start, sensor.beams @ (wrong @ level @ turn).T, reach, where,
                     points=2 if dense else 1, dense=dense, gaps=gaps, blank=blank)
